"""Luc-placed sportsbook opportunity channel: NHL shots on goal.

Per-slate pipeline (see ../README.md for the full spec):
  1. Build SOG-v2's frame (stage-1 structural mean) from the staged NHL
     masters, exactly as nhl-sog-borrow-lab/code/frame.py computes v2's
     core (same EW halflives, shrinkage, priors, stage-2 GLM form).
  2. Verify: refit stage-2/level/alpha on the outside window
     (date < 2025-10-01) and compare against the borrow lab's published
     targets (level 1.00000039, alpha 0.06135627). Logged every run.
  3. Served fit: stage-2/level/alpha on all rows with date < 2026-10-01
     (the stack's forward convention, cf. MOD-35 / SOG-v5 base fit),
     then price fixture rows for the target slate: NegBin(mu, alpha)
     over-probabilities at every rung.
  4. Snapshot the BestBook normalized tape (latest row per
     (bb_line, book, side); removed and placeholder prints dropped),
     full-period NHL player_shots_on_goal for the slate date only.
  5. Join tape to probs on game + line: exact normalized name first,
     name-form differences resolved through the master identity
     resolver (mlb_core.identity, OPS-213), fail-closed, with every
     tape line counted in a join bucket. Per (player, line),
     form the market reference as the median no-vig over probability
     across books posting both sides. Blend: p_blend = W * p_ours +
     (1 - W) * consensus, W = 0.20. A posted row surfaces when the
     blended fair exceeds the book's raw implied probability by at
     least FLOOR_PP (the desk's 2.5c fire floor, in probability points).
     Novig taker rows are excluded outright (RES-46 winner's curse).
  6. Size surfaced rows at quarter-Kelly off the blend, capped at 5%
     of bankroll; stakes are presented in units of 1% of bankroll
     (Luc sets his own dollar unit).
  7. Render only: cleared rows are deduped to best book odds, one row
     per (player, line, side); books tied at the best price are listed
     together. Pricing and floor logic are unaffected.

Usage: python3 run_card.py --date 2026-12-04
Outputs (../data/outputs/): probs_<date>.csv, joined_<date>.csv,
counts_<date>.json, and the card at ../card_<date>.md.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import unicodedata
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy import optimize, signal, stats

HERE = Path(__file__).resolve().parent
LANE = HERE.parent
DATA = LANE / "data"
NHL = DATA / "nhlroot" / "NHL"
OUT = DATA / "outputs"
TAPE = Path("/home/hatch/workspace/beezy/live-odds-measurement/bestbook_books.jsonl")

BLEND_W = 0.20          # our probability's weight in the blend (market: 0.80)
FLOOR_PP = 0.025        # blended fair must beat book implied by >= 2.5 points
KELLY_F = 0.25          # quarter-Kelly, the standing fractional-Kelly setting
STAKE_CAP = 0.05        # per-row cap, fraction of bankroll (caps refuse only)
RUNGS = [0.5, 1.5, 2.5, 3.5, 4.5, 5.5, 6.5]
EXCLUDED_BOOKS = {"novig"}   # RES-46: Novig taker is a proven loser (selection)
BOOK_NAMES = {"dk": "DraftKings", "fd": "FanDuel", "fan": "Fanatics",
              "hr": "Hard Rock", "mgm": "BetMGM", "czr": "Caesars",
              "novig": "Novig", "br": "BetRivers", "espnbet": "ESPN BET"}
# BestBook event codes vs NHL abbrevs for the same club
CODE_SYNONYMS = {"SJ": {"SJ", "SJS"}, "NJ": {"NJ", "NJD"}, "LA": {"LA", "LAK"},
                 "TB": {"TB", "TBL"}, "UTA": {"UTA", "UTAH"}}
VERIFY_TARGETS = {"level": 1.0000003877927757, "alpha": 0.06135626666183747}

# ---------------------------------------------------------------- goalie split
# The shard hunt's goalie addendum (GOALIE-ADDENDUM.md) certified one NHL
# lane: SOG over-fires against NON-PRIMARY goalies returned +11.9% per
# dollar at the best banked price (n=499, 95% interval +2.9% to +20.9%),
# while the same fires against primary goalies lost 2.5%. That lane was
# graded on REALIZED goalie identity (who actually started). The card is
# generated pregame, so the flag below uses the PROJECTED/CONFIRMED
# starter and is UNKNOWN whenever no confirmation exists. It never
# guesses a starter from the recent-starts pattern: that projection
# measures only ~62% class accuracy on 2026-27 games (72% on back-to-
# back legs), which would mislabel two of every five flagged games.
GOALIE_TABLE = Path(
    "/home/hatch/workspace/beezy/shard-hunt-2026-12-05/work/goalie_table.parquet")
# Season-to-date primary, NOT the table's career-based starter_class:
# that label is stale for 2026-27 (it still calls John Gibson Anaheim's
# primary). A team's primary here is its most-started goalie in the
# current season strictly before the slate date; a tie at the top means
# no primary can be named and the game is UNKNOWN.


def season_primaries(slate_date: str, table_path=GOALIE_TABLE):
    """{team_abbr: primary goalie_id or None} for the slate season,
    from starts strictly before the slate date."""
    tab = pd.read_parquet(table_path, columns=[
        "date", "season_year", "team_abbr", "game_goalie_id"])
    tab["date"] = pd.to_datetime(tab["date"])
    slate = pd.to_datetime(slate_date)
    season = int(slate_date[:4]) if slate.month >= 10 else int(slate_date[:4]) - 1
    prior = tab[(tab["season_year"] == season) & (tab["date"] < slate)]
    out = {}
    for abbr, g in prior.groupby("team_abbr"):
        cnt = g.groupby("game_goalie_id").size()
        top = int(cnt.max())
        leaders = [int(i) for i, c in cnt.items() if c == top]
        out[abbr] = leaders[0] if len(leaders) == 1 else None
    return out


def load_confirmations(date: str):
    """Latest logger record per (game, team): {(game_id, team_abbr):
    goalie_id}. File contract (RUL-20261202-G):
    DATA/goalie_confirmations_<date>.jsonl, one JSON object per line
    {game_id, goalie_id, status, confirm_ts_utc}. A goalie's team is
    resolved from his most recent row in the goalie table. Absent file
    -> no confirmations (all games UNKNOWN)."""
    path = DATA / f"goalie_confirmations_{date}.jsonl"
    if not path.exists():
        return {}
    tab = pd.read_parquet(GOALIE_TABLE, columns=[
        "date", "team_abbr", "game_goalie_id"])
    tab["date"] = pd.to_datetime(tab["date"])
    team_of = {}
    for gid, g in tab.sort_values("date").groupby("game_goalie_id"):
        team_of[int(gid)] = g["team_abbr"].iloc[-1]
    out = {}
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            abbr = team_of.get(int(r["goalie_id"]))
            if abbr is None:
                continue
            out[(int(r["game_id"]), abbr)] = int(r["goalie_id"])
    return out


def load_realized(path: str):
    """Verification-only stand-in for logger records: {game_id:
    {team_abbr: goalie_id}} of the goalies who actually started.
    Used to demonstrate the flag end to end on a past slate. Never a
    live path: realized identity is not knowable at card time."""
    raw = json.loads(Path(path).read_text())
    return {int(gid): {abbr: int(pid) for abbr, pid in teams.items()}
            for gid, teams in raw.items()}


def goalie_flag(opp_abbr: str, opp_goalie_id, primaries: dict) -> str:
    """Class of the opponent goalie for one game. opp_goalie_id is None
    when no confirmation exists -> UNKNOWN. A named goalie whose id
    equals the team's season-to-date primary is PRIMARY, anything else
    is NON-PRIMARY. A tied or missing primary is UNKNOWN."""
    if opp_goalie_id is None:
        return "UNKNOWN"
    primary = primaries.get(opp_abbr)
    if primary is None:
        return "UNKNOWN"
    return "PRIMARY" if int(opp_goalie_id) == int(primary) else "NON-PRIMARY"

# ---------------------------------------------------------------- v2 frame
def ew_prior(x, halflife):
    lam = 0.5 ** (1.0 / halflife)
    s = signal.lfilter([1.0], [1.0, -lam], x)
    return np.concatenate([[0.0], s[:-1]])


def add_ew(df, group, cols_halflives):
    df = df.copy()
    for col, hl in cols_halflives.items():
        df[f"ew_{col}"] = df.groupby(group)[col].transform(
            lambda s: ew_prior(s.values, hl))
    return df


def eff_mass(n, halflife):
    lam = 0.5 ** (1.0 / halflife)
    return (1 - lam ** np.maximum(n, 0)) / (1 - lam)


CORR_FEATS = ["log_mu", "toi_min", "att60", "onnet_sh", "opp_factor",
              "is_home", "posD", "log_gp"]


def fit_corr(trn, feats):
    X = trn[feats].values.astype(float)
    mu0 = np.maximum(trn.mu_raw.values, 1e-3)
    y = trn.sog.values.astype(float)
    ctr, scl = X.mean(0), X.std(0) + 1e-9
    Z = (X - ctr) / scl

    def nll(beta):
        eta = np.log(mu0) + beta[0] + Z @ beta[1:]
        eta = np.clip(eta, -8, 8)
        lam = np.exp(eta)
        return float(np.sum(lam - y * eta) + 1e-3 * np.sum(beta[1:] ** 2))

    r = optimize.minimize(nll, np.zeros(Z.shape[1] + 1), method="L-BFGS-B")
    return {"beta": r.x, "ctr": ctr, "scl": scl, "feats": feats}


def apply_corr(model, df):
    X = df[model["feats"]].values.astype(float)
    Z = (X - model["ctr"]) / model["scl"]
    eta = model["beta"][0] + Z @ model["beta"][1:]
    return df.mu_raw.values * np.exp(np.clip(eta, -1.5, 1.5))


def nb_alpha_mle(mu, y):
    mu = np.asarray(mu, float)
    y = np.asarray(y, float)

    def nll(loga):
        a = np.exp(loga)
        r = 1.0 / a
        return -np.sum(stats.nbinom.logpmf(y, r, r / (r + mu)))

    res = optimize.minimize_scalar(nll, bounds=(-6, 1), method="bounded")
    return float(np.exp(res.x))


def nb_p_over(mu, alpha, line):
    r = 1.0 / alpha
    return 1.0 - stats.nbinom.cdf(int(np.floor(line)), r, r / (r + mu))


def build_frame(fx: pd.DataFrame) -> pd.DataFrame:
    """v2's box frame with fixture dummy rows appended (their own
    att/toi/sog placeholders never enter their own features: every
    feature is an EW aggregate over strictly prior rows).
    fx is the team-level fixture frame from load_fixtures."""
    box = pd.read_csv(f"{NHL}/skater_boxscores_master.csv",
                      usecols=["game_id", "season_year", "game_type", "date",
                               "team_id", "team_abbr", "is_home", "player_id",
                               "name", "position", "toi_sec", "played",
                               "goals", "sog"])
    box = box[(box.game_type == 2) & (box.played == True)
              & (box.position != "G")].copy()
    box["date"] = pd.to_datetime(box.date)
    box = box[box.season_year >= 2023]
    # Strictly pre-slate rows only. On verification runs against an
    # already-banked slate the masters contain the slate's own games:
    # keeping them would duplicate the fixture rows in the priced set
    # and leak the slate's own game into its trailing features.
    slate_date = pd.to_datetime(fx.date_fx.iloc[0])
    box = box[box.date < slate_date]

    games = pd.read_csv(f"{NHL}/games_master.csv",
                        usecols=["game_id", "season_year", "date",
                                 "away_id", "home_id", "venue"])
    games["date"] = pd.to_datetime(games.date)
    fx_games = fx.drop_duplicates("game_id_fx")[[
        "game_id_fx", "season_year", "date_fx", "away_id", "home_id"]].rename(
        columns={"game_id_fx": "game_id", "date_fx": "date"}).copy()
    fx_games["date"] = pd.to_datetime(fx_games["date"])
    fx_games["venue"] = ""
    games = pd.concat([games, fx_games], ignore_index=True)

    # ---- fixture dummy rows: one per (player, fixture game)
    last_game = (box.sort_values("date").groupby("team_id").tail(1)
                 [["team_id", "game_id"]].rename(
                     columns={"game_id": "last_game_id"}))
    roster = box.merge(last_game, on="team_id")
    roster = roster[roster.game_id == roster.last_game_id]
    latest = (roster.sort_values("date").groupby(["team_id", "player_id"])
              .tail(1)[["team_id", "player_id", "name", "position"]])
    fx_rows = fx.merge(latest, on="team_id", how="inner")
    fx_rows["game_id"] = fx_rows.game_id_fx
    fx_rows["season_year"] = 2026
    fx_rows["game_type"] = 2
    fx_rows["date"] = pd.to_datetime(fx_rows.date_fx)
    fx_rows["is_home"] = fx_rows.is_home_fx
    fx_rows["team_abbr"] = ""
    fx_rows["toi_sec"] = 0.0
    fx_rows["played"] = True
    fx_rows["goals"] = 0
    fx_rows["sog"] = 0
    fx_rows = fx_rows[["game_id", "season_year", "game_type", "date",
                       "team_id", "team_abbr", "is_home", "player_id",
                       "name", "position", "toi_sec", "played", "goals",
                       "sog"]]
    n_fx_players = fx_rows.player_id.nunique()
    box = pd.concat([box, fx_rows], ignore_index=True)

    opp_map = {}
    for r in games.itertuples(index=False):
        opp_map[(r.game_id, r.away_id)] = r.home_id
        opp_map[(r.game_id, r.home_id)] = r.away_id
    box["opp_id"] = [opp_map.get((g, t)) for g, t in zip(box.game_id,
                                                         box.team_id)]
    box = box.dropna(subset=["opp_id"])
    box["opp_id"] = box.opp_id.astype(int)

    shots = []
    for yr in (2023, 2024, 2025, 2026):
        s = pd.read_csv(f"{NHL}/shots/shots_{yr}.csv",
                        usecols=["game_id", "event_id", "period", "time_sec",
                                 "event", "team_id", "shooter_id", "dist_ft",
                                 "angle_deg"])
        shots.append(s)
    shots = pd.concat(shots, ignore_index=True)
    shots["on_net"] = shots.event.isin(["sog", "goal"]).astype(int)
    shots["is_att"] = 1
    pa = shots.groupby(["game_id", "shooter_id"]).agg(
        att=("is_att", "sum"), onnet=("on_net", "sum")).reset_index()
    pa = pa.rename(columns={"shooter_id": "player_id"})
    box = box.merge(pa, on=["game_id", "player_id"], how="left")
    box["att"] = box.att.fillna(0.0)
    box["onnet"] = box.onnet.fillna(0.0)

    tsa = box.groupby(["game_id", "opp_id"]).sog.sum().rename(
        "sog_against").reset_index()
    tsa = tsa.rename(columns={"opp_id": "team_id"})
    team_games = box[["game_id", "date", "team_id"]].drop_duplicates().merge(
        tsa, on=["game_id", "team_id"]).sort_values(
            ["team_id", "date", "game_id"]).reset_index(drop=True)

    box = box.sort_values(["player_id", "date", "game_id"]).reset_index(
        drop=True)
    box["toi60"] = box.toi_sec / 3600.0
    box = add_ew(box, "player_id", {"att": 20, "onnet": 20, "toi60": 20,
                                    "toi_sec": 6})
    box["ew_gp"] = box.groupby("player_id").cumcount().astype(float)
    box["mass20"] = eff_mass(box.ew_gp.values, 20)
    box["mass6"] = eff_mass(box.ew_gp.values, 6)

    team_games = add_ew(team_games, "team_id", {"sog_against": 20})
    team_games["tg_gp"] = team_games.groupby("team_id").cumcount().astype(
        float)
    team_games["mass20"] = eff_mass(team_games.tg_gp.values, 20)
    opp_feat = team_games[["game_id", "team_id", "ew_sog_against",
                           "mass20"]].rename(
        columns={"team_id": "opp_id", "ew_sog_against": "opp_ew_sa",
                 "mass20": "opp_mass20"})
    box = box.merge(opp_feat, on=["game_id", "opp_id"], how="left")

    pos_of = box.groupby("player_id").position.agg(lambda s: s.mode().iloc[0])
    box["pos_group"] = np.where(pos_of[box.player_id].values == "D", "D", "F")
    tr = box[box.season_year == 2023]
    tr_pg = tr.pos_group
    priors = {}
    for pg in ("F", "D"):
        d = tr[tr_pg == pg]
        priors[pg] = {"att60": float(d.att.sum() / d.toi60.sum()),
                      "onnet": float(d.onnet.sum() / max(d.att.sum(), 1)),
                      "toi": float(d.toi_sec.mean())}
    league_sa_pg = float(team_games[team_games.game_id.isin(
        set(tr.game_id))].sog_against.mean())

    K_ATT, K_ONNET, K_TOI, K_OPP = 5.0, 150.0, 3.0, 10.0
    box["att60"] = (box.ew_att + K_ATT * box.pos_group.map(
        lambda p: priors[p]["att60"])) / (box.ew_toi60 + K_ATT)
    box["onnet_sh"] = (box.ew_onnet + K_ONNET * box.pos_group.map(
        lambda p: priors[p]["onnet"])) / (box.ew_att + K_ONNET)
    box["toi_ew_mean"] = np.where(
        box.mass6 > 0, box.ew_toi_sec / np.maximum(box.mass6, 1e-9), np.nan)
    box["toi_hat"] = np.where(
        box.mass6 > 0,
        (box.mass6 * box.toi_ew_mean + K_TOI * box.pos_group.map(
            lambda p: priors[p]["toi"])) / (box.mass6 + K_TOI),
        box.pos_group.map(lambda p: priors[p]["toi"]))
    box["opp_sa_rate"] = (box.opp_ew_sa + K_OPP * league_sa_pg) / (
        box.opp_mass20 + K_OPP)
    box["opp_factor"] = box.opp_sa_rate / league_sa_pg
    box["mu_raw"] = (box.toi_hat / 3600.0 * box.att60 * box.onnet_sh
                     * box.opp_factor)

    box["log_mu"] = np.log(np.maximum(box.mu_raw, 1e-3))
    box["toi_min"] = box.toi_hat / 60.0
    box["posD"] = (box.pos_group == "D").astype(float)
    box["log_gp"] = np.log1p(np.minimum(box.ew_gp, 82))
    box.attrs["n_fx_players"] = n_fx_players
    return box


# ---------------------------------------------------------------- fixtures
def load_fixtures(date: str) -> pd.DataFrame:
    cache = DATA / f"schedule_{date}.json"
    if not cache.exists():
        subprocess.run(
            ["curl", "-s", "--max-time", "30", "-A",
             "Beezy Research (beezy.fyi; research@beezy.fyi)",
             f"https://api-web.nhle.com/v1/schedule/{date}", "-o",
             str(cache)], check=True)
    d = json.loads(cache.read_text())
    rows = []
    for day in d["gameWeek"]:
        if day["date"] != date:
            continue
        for g in day["games"]:
            if g["gameType"] != 2:
                continue
            for team_id, opp_id, is_home in (
                    (g["awayTeam"]["id"], g["homeTeam"]["id"], False),
                    (g["homeTeam"]["id"], g["awayTeam"]["id"], True)):
                rows.append({"game_id_fx": g["id"], "date_fx": date,
                             "season_year": 2026, "team_id": team_id,
                             "opp_id_fx": opp_id, "is_home_fx": is_home,
                             "away_id": g["awayTeam"]["id"],
                             "home_id": g["homeTeam"]["id"],
                             "away_abbr": g["awayTeam"]["abbrev"],
                             "home_abbr": g["homeTeam"]["abbrev"],
                             "start_utc": g["startTimeUTC"]})
    fx = pd.DataFrame(rows)
    games = fx.drop_duplicates("game_id_fx")[["game_id_fx", "date_fx",
                                              "season_year", "away_id",
                                              "home_id"]].rename(
        columns={"game_id_fx": "game_id", "date_fx": "date"})
    return fx, games


# ---------------------------------------------------------------- tape
def norm_name(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s))
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.lower().replace(".", " ").replace("'", "").replace("-", " ")
    return " ".join(s.split())


def tape_snapshot(date: str, tape_path=TAPE):
    counts = {"tape_rows_slate_sog": 0, "placeholder_dropped": 0,
              "removed_keys": 0, "live_prints": 0}
    latest = {}
    with open(tape_path) as f:
        for line in f:
            if "player_shots_on_goal" not in line or f"nhl:{date}-" not in line:
                continue
            r = json.loads(line)
            if r.get("market") != "player_shots_on_goal":
                continue
            counts["tape_rows_slate_sog"] += 1
            if r.get("period") != "full":
                continue
            p = r.get("prob")
            if p is None or p >= 0.999 or p <= 0.001:
                counts["placeholder_dropped"] += 1
                continue
            # Key on the normalized market identity, newest ts wins:
            # witness key formats can vary across rotations for the
            # same market.
            key = (r["player"].lower(), float(r["line"]), r["book"],
                   r["side"])
            if key not in latest or r["ts"] >= latest[key]["ts"]:
                latest[key] = r
    live = []
    for key, r in latest.items():
        if r.get("removed"):
            counts["removed_keys"] += 1
            continue
        live.append(r)
    counts["live_prints"] = len(live)
    return live, counts


_CANON = {}
for _abbr, _syns in CODE_SYNONYMS.items():
    _CANON[_abbr] = _abbr
    for _s in _syns:
        _CANON[_s] = _abbr


def event_key(away: str, home: str) -> str:
    return "|".join(sorted([_CANON.get(away, away), _CANON.get(home, home)]))


def bb_event_key(e: str) -> str:
    # bb_event = nhl:YYYY-MM-DD-AWAY-HOME
    teams = e.split(":", 1)[1][11:]
    a, h = teams.split("-")
    return event_key(a, h)


# ---------------------------------------------------------------- identity
# OPS-213 (Dec 14, 2026): tape/model name resolution comes from the
# master identity resolver (mlb_core.identity in lmaynor/mlb-betting)
# instead of exact-only normalized matching. This card's join was
# audit item A2: normalized exact only, no alias resolver, no join
# buckets — a Zachary-vs-Zach line vanished invisibly. The resolver
# runs on a per-process COPY of the committed identity.sqlite:
# resolve misses write quarantine rows, and the committed DB is
# never written by a consumer. Loaded lazily so module import never
# pays for it. Ported from run_card.py's cutover block, unchanged.
_IDENTITY_RESOLVER = None
_IDENTITY_RESOLVE_CACHE: dict = {}


def _identity_resolver():
    global _IDENTITY_RESOLVER
    if _IDENTITY_RESOLVER is not None:
        return _IDENTITY_RESOLVER
    import shutil
    import tempfile

    root = None
    candidates = []
    env_root = os.environ.get("BEEZY_IDENTITY_REPO")
    if env_root:
        candidates.append(Path(env_root))
    candidates += [Path("/home/hatch/workspace/mlb-betting-ops213"),
                   Path("/home/hatch/workspace/mlb-betting-main")]
    for cand in candidates:
        if (cand / "mlb_core" / "identity" / "resolver.py").exists():
            root = cand
            break
    if root is None:
        raise ImportError(
            "mlb_core.identity not found in any candidate repo root")
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from mlb_core.identity import IdentityResolver, IdentityStore
    from mlb_core.identity.store import DEFAULT_DB_PATH

    tmp = Path(tempfile.mkdtemp(prefix="beezy-identity-"))
    db_copy = tmp / "identity.sqlite"
    shutil.copy2(DEFAULT_DB_PATH, db_copy)
    _IDENTITY_RESOLVER = IdentityResolver(IdentityStore(db_copy))
    return _IDENTITY_RESOLVER


def _master_resolve_nhl(raw_name: str, scope_teams: tuple,
                        game_date: str | None):
    """Master ResolutionResult for a name, cached per
    (name, event, date): a slate run resolves each distinct
    tape/model spelling once per event."""
    key = (raw_name, scope_teams, game_date)
    if key not in _IDENTITY_RESOLVE_CACHE:
        _IDENTITY_RESOLVE_CACHE[key] = _identity_resolver().resolve_player(
            "bestbook", "nhl", raw_name=raw_name,
            scope_team_ids=scope_teams, game_date=game_date)
    return _IDENTITY_RESOLVE_CACHE[key]


def resolve_tape_player_lines(
    tape_df: pd.DataFrame, probs: pd.DataFrame
) -> tuple[pd.DataFrame, dict, dict[str, set[str]]]:
    """Resolve tape prints against model probs per distinct tape
    player-line (player_norm, event_key, line). Exact name matches
    join directly; name-form differences are resolved within the
    same event_key by the OPS-213 master identity resolver,
    fail-closed (see the resolution block below).

    Returns (joined_df, join_counts, tape_names_by_model)."""
    join_counts = {
        "tape_player_lines_seen": 0,
        "join_exact_lines": 0,
        "join_alias_resolved_lines": 0,
        "join_failed_no_model_player": 0,
        "join_failed_alias_ambiguous": 0,
        "join_failed_alias_no_match": 0,
        "join_failed_line_not_priced": 0,
        "alias_resolutions": [],
        "unpriced_with_lines": [],
    }
    if not len(tape_df):
        return pd.DataFrame(), join_counts, {}

    tape_df = tape_df.copy()
    if "player_norm" not in tape_df.columns:
        tape_df["player_norm"] = tape_df["player"].map(norm_name)
    if "event_key" not in tape_df.columns:
        tape_df["event_key"] = tape_df["bb_event"].map(bb_event_key)

    probs = probs.copy()
    if "player_norm" not in probs.columns:
        probs["player_norm"] = probs["player"].map(norm_name)

    prob_players_by_event: dict[str, set[str]] = {}
    prob_lines_by_pe: dict[tuple[str, str], set[float]] = {}
    prob_surnames_by_event: dict[str, set[str]] = {}
    for pn_m, ek_m, line_m in zip(
            probs["player_norm"], probs["event_key"], probs["line"]):
        prob_players_by_event.setdefault(ek_m, set()).add(pn_m)
        prob_lines_by_pe.setdefault((pn_m, ek_m), set()).add(float(line_m))
        toks = str(pn_m).split()
        if toks:
            prob_surnames_by_event.setdefault(ek_m, set()).add(toks[-1])

    resolved_model_pn: dict[tuple[str, str, float], str] = {}
    alias_pairs: set[str] = set()
    unpriced_players: set[str] = set()

    grouped = tape_df.groupby(["player_norm", "event_key", "line"], sort=False)
    join_counts["tape_player_lines_seen"] = int(grouped.ngroups)

    for (pn, ek, line), grp in grouped:
        line_f = float(line)
        event_players = prob_players_by_event.get(ek, set())

        if pn in event_players:
            if line_f in prob_lines_by_pe.get((pn, ek), set()):
                join_counts["join_exact_lines"] += 1
                resolved_model_pn[(pn, ek, line_f)] = pn
            else:
                join_counts["join_failed_line_not_priced"] += 1
            continue

        parts = str(pn).split()
        surname = parts[-1] if parts else ""

        # OPS-213: identity comes from the master resolver. The
        # tape spelling and a priced model spelling in this event
        # are the same player iff the master resolves both to the
        # same canonical id (the event's two teams as scope).
        # Exactly one such model player resolves the line; a master
        # ambiguity verdict, or two model spellings collapsing to
        # the tape player's canonical id, fails closed as ambiguous.
        scope = tuple(ek.split("|"))
        bb_event = str(grp["bb_event"].iloc[0]) if "bb_event" in grp else ""
        game_date = bb_event.split(":", 1)[1][:10] if ":" in bb_event else None
        tape_res = _master_resolve_nhl(
            str(grp["player"].iloc[0]), scope, game_date)
        target_pn = None
        ambiguous = tape_res.reason == "AMBIGUOUS_PLAYER_MULTI_MATCH"
        if tape_res.ok:
            matches = []
            for mpn in sorted(event_players):
                mres = _master_resolve_nhl(mpn, scope, game_date)
                if mres.ok and mres.canonical_id == tape_res.canonical_id:
                    matches.append(mpn)
            if len(matches) == 1:
                target_pn = matches[0]
            elif len(matches) >= 2:
                ambiguous = True

        if target_pn is not None:
            alias_pairs.add(f"{pn} -> {target_pn}")
            if line_f in prob_lines_by_pe.get((target_pn, ek), set()):
                join_counts["join_alias_resolved_lines"] += 1
                resolved_model_pn[(pn, ek, line_f)] = target_pn
            else:
                join_counts["join_failed_line_not_priced"] += 1
        elif ambiguous:
            join_counts["join_failed_alias_ambiguous"] += 1
        else:
            if surname and surname in prob_surnames_by_event.get(ek, set()):
                join_counts["join_failed_alias_no_match"] += 1
            else:
                join_counts["join_failed_no_model_player"] += 1
                unpriced_players.update(grp["player"].astype(str).tolist())

    join_counts["alias_resolutions"] = sorted(alias_pairs)[:50]
    join_counts["unpriced_with_lines"] = sorted(unpriced_players)

    if not resolved_model_pn:
        return pd.DataFrame(), join_counts, {}

    tape_df["model_player_norm"] = [
        resolved_model_pn.get((pn, ek, float(ln)))
        for pn, ek, ln in zip(
            tape_df["player_norm"], tape_df["event_key"], tape_df["line"])
    ]
    matched = tape_df[tape_df["model_player_norm"].notna()].copy()
    probs_sub = probs[[
        "player_norm", "event_key", "line", "p_over", "mu",
        "team", "opp", "player"
    ]].rename(columns={"player_norm": "model_player_norm"})

    joined = matched.merge(
        probs_sub,
        on=["model_player_norm", "event_key", "line"],
        how="inner",
        suffixes=("", "_model"),
    )

    tape_names_by_model: dict[str, set[str]] = {}
    for mpn, tname in zip(joined["model_player_norm"], joined["player"]):
        tape_names_by_model.setdefault(mpn, set()).add(str(tname).lower())

    return joined, join_counts, tape_names_by_model


def dedupe_card_rows(df: pd.DataFrame) -> pd.DataFrame:
    """Render-time only: collapse cleared rows to one per (player, team,
    opp, line, side), keeping the best price for the bettor (lowest
    implied probability, i.e. highest decimal, which ranks plus and
    minus prices uniformly). The surviving row keeps its own price,
    blended fair, edge, EV and stake; books tied at the best price are
    combined into the row's book_label. Pricing, blending, the floor
    and candidate evaluation are untouched by this step."""
    df = df.copy()
    df["_implied"] = 1.0 / df["decimal"]
    keys = ["player", "team", "opp", "line", "side"]
    best = df.groupby(keys)["_implied"].transform("min")
    winners = df[df["_implied"] <= best + 1e-12]
    rows = []
    for _, grp in winners.groupby(keys, sort=False):
        top = grp.iloc[0].copy()
        names = []
        for b in grp["book"]:
            label = BOOK_NAMES.get(b, b)
            if label not in names:
                names.append(label)
        top["book_label"] = " / ".join(names)
        rows.append(top)
    out = pd.DataFrame(rows).drop(columns=["_implied"])
    return out.sort_values(["ev_pct", "gap_pp"], ascending=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--tape", default=str(TAPE),
                    help="normalized tape file to snapshot (default: live)")
    ap.add_argument("--goalie-source", choices=["logger", "realized"],
                    default="logger",
                    help="goalie flag source: logger (default; reads the "
                    "goalie-confirmation logger file, UNKNOWN when absent) "
                    "or realized (verification only; --realized-file)")
    ap.add_argument("--realized-file", default=None,
                    help="verification only: JSON {game_id: {team_abbr: "
                    "goalie_id}} of the goalies who actually started")
    ap.add_argument("--sample-dir", default=None,
                    help="verification only: write card, counts, probs and "
                    "joined outputs here instead of the lane directories")
    args = ap.parse_args()
    date = args.date
    out_dir = Path(args.sample_dir) / "outputs" if args.sample_dir \
        else OUT
    card_path = (Path(args.sample_dir) / f"card_{date}.md") \
        if args.sample_dir else (LANE / f"card_{date}.md")
    out_dir.mkdir(parents=True, exist_ok=True)
    counts = {"slate_date": date}

    fx, _fx_games = load_fixtures(date)
    counts["games"] = int(fx.game_id_fx.nunique())

    # ---- goalie split (render-time only; pricing untouched) ----------
    primaries = season_primaries(date)
    if args.goalie_source == "realized":
        if not args.realized_file:
            raise SystemExit("--realized-file is required with "
                             "--goalie-source realized")
        starters = {}
        for gid, teams in load_realized(args.realized_file).items():
            for abbr, pid in teams.items():
                starters[(gid, abbr)] = pid
        goalie_source_note = "realized starters (verification stand-in)"
    else:
        starters = load_confirmations(date)
        goalie_source_note = ("logger confirmations"
                              if starters else
                              "no logger file (all UNKNOWN)")
    # (event_key, team abbr) -> flag of that team's goalie in the game
    flag_of = {}
    for r in fx.drop_duplicates("game_id_fx").itertuples():
        ek = event_key(r.away_abbr, r.home_abbr)
        for abbr in (r.away_abbr, r.home_abbr):
            flag_of[(ek, abbr)] = goalie_flag(
                abbr, starters.get((int(r.game_id_fx), abbr)), primaries)
    box = build_frame(fx)
    counts["box_rows"] = int(len(box))
    banked_ids = set(pd.read_csv(f"{NHL}/games_master.csv",
                                 usecols=["game_id"]).game_id) \
        - set(fx.game_id_fx)
    counts["box_max_date"] = str(
        box.loc[box.game_id.isin(banked_ids), "date"].max().date())

    # verification fit (outside window) vs the borrow lab's targets
    pre = box[box.date < "2025-10-01"]
    cm_v = fit_corr(pre, CORR_FEATS)
    pre_mu = apply_corr(cm_v, pre)
    level_v = float(pre.sog.sum() / pre_mu.sum())
    alpha_v = nb_alpha_mle(pre_mu * level_v, pre.sog.values)
    counts["verify_level"] = level_v
    counts["verify_alpha"] = alpha_v
    counts["verify_level_delta"] = abs(level_v - VERIFY_TARGETS["level"])
    counts["verify_alpha_delta"] = abs(alpha_v - VERIFY_TARGETS["alpha"])

    # served fit: through the 2025-26 season (forward convention)
    trn = box[box.date < "2026-10-01"]
    cm = fit_corr(trn, CORR_FEATS)
    trn_mu = apply_corr(cm, trn)
    level = float(trn.sog.sum() / trn_mu.sum())
    alpha = nb_alpha_mle(trn_mu * level, trn.sog.values)
    counts["served_fit_n"] = int(len(trn))
    counts["served_level"] = level
    counts["served_alpha"] = alpha

    # price the fixture rows
    fx_ids = set(fx.game_id_fx)
    priced = box[box.game_id.isin(fx_ids)].copy()
    priced = priced.rename(columns={"name": "player_name"})
    priced["mu"] = apply_corr(cm, priced) * level
    counts["players_priced"] = int(priced.player_id.nunique())
    teams = pd.read_csv(f"{NHL}/teams_master.csv")
    abbr_of = dict(zip(teams.team_id, teams.abbrev))
    game_teams = {r.game_id_fx: (r.away_abbr, r.home_abbr)
                  for r in fx.drop_duplicates("game_id_fx").itertuples()}
    prob_rows = []
    for r in priced.itertuples():
        away, home = game_teams[r.game_id]
        for line in RUNGS:
            prob_rows.append({
                "player": r.player_name,
                "player_norm": norm_name(r.player_name),
                "team": abbr_of.get(r.team_id, str(r.team_id)),
                "opp": abbr_of.get(r.opp_id, str(r.opp_id)),
                "is_home": bool(r.is_home), "game_id": int(r.game_id),
                "event_key": event_key(away, home),
                "mu": float(r.mu), "line": line,
                "p_over": float(nb_p_over(r.mu, alpha, line))})
    probs = pd.DataFrame(prob_rows)
    probs.to_csv(out_dir / f"probs_{date}.csv", index=False)
    counts["prob_rows"] = int(len(probs))

    # tape snapshot + join (OPS-213: exact normalized match first;
    # name-form differences resolved through the master identity
    # resolver, fail-closed, every tape line in a counted bucket)
    live, tcounts = tape_snapshot(date, args.tape)
    counts.update(tcounts)
    tape_df = pd.DataFrame(live)
    joined = pd.DataFrame()
    card_rows = []
    if len(tape_df):
        tape_df["player_norm"] = tape_df.player.map(norm_name)
        tape_df["event_key"] = tape_df.bb_event.map(bb_event_key)
        joined, join_counts, _tape_names_by_model = \
            resolve_tape_player_lines(tape_df, probs)
        counts.update(join_counts)
    counts["live_player_lines"] = int(
        joined.drop_duplicates(["player_norm", "event_key", "line"]).shape[0]
    ) if len(joined) else 0

    evaluated = []
    if len(joined):
        for (pn, ek, line), grp in joined.groupby(
                ["player_norm", "event_key", "line"]):
            p_ours = float(grp.p_over.iloc[0])
            # consensus: median no-vig over across two-sided books
            novigs = []
            by_book = {}
            for book, bg in grp.groupby("book"):
                sides = {r.side: r for r in bg.itertuples()}
                if "yes" in sides and "no" in sides:
                    qo, qu = sides["yes"].prob, sides["no"].prob
                    novigs.append(qo / (qo + qu))
                    by_book[book] = sides
                else:
                    by_book[book] = sides
            if not novigs:
                counts["markets_no_consensus"] = counts.get(
                    "markets_no_consensus", 0) + 1
                continue
            consensus = float(np.median(novigs))
            p_blend_over = BLEND_W * p_ours + (1 - BLEND_W) * consensus
            p_blend = {"yes": p_blend_over, "no": 1 - p_blend_over}
            for r in grp.itertuples():
                q = float(r.prob)
                pb = p_blend[r.side]
                gap = pb - q
                ev = pb * float(r.decimal) - 1
                kelly = (pb * float(r.decimal) - 1) / (float(r.decimal) - 1) \
                    if float(r.decimal) > 1 else 0.0
                stake = min(KELLY_F * max(kelly, 0.0), STAKE_CAP)
                row = {"player": r.player_model, "team": r.team_model,
                       "opp": r.opp, "line": line,
                       "event_key": r.event_key,
                       "side": "Over" if r.side == "yes" else "Under",
                       "book": r.book, "american": r.american,
                       "decimal": float(r.decimal), "p_ours": p_ours,
                       "consensus": consensus, "p_blend": pb,
                       "gap_pp": gap * 100, "ev_pct": ev * 100,
                       "stake_units": round(stake * 100, 1),
                       "excluded_novig": r.book in EXCLUDED_BOOKS,
                       "clears_floor": bool(gap >= FLOOR_PP and ev > 0)}
                evaluated.append(row)
    ev_df = pd.DataFrame(evaluated)
    if len(ev_df):
        ev_df.to_csv(out_dir / f"joined_{date}.csv", index=False)
    counts["candidate_rows"] = int(len(ev_df))
    counts["rows_excluded_novig"] = int(ev_df.excluded_novig.sum()) \
        if len(ev_df) else 0
    if len(ev_df):
        card_rows = ev_df[(~ev_df.excluded_novig) & (ev_df.clears_floor)] \
            .sort_values(["ev_pct", "gap_pp"], ascending=False)
    counts["card_rows"] = int(len(card_rows))

    # display only: flatten the cleared rows to best book odds
    if isinstance(card_rows, pd.DataFrame) and len(card_rows):
        card_display = dedupe_card_rows(card_rows)
    else:
        card_display = card_rows
    counts["card_rows_deduped"] = int(len(card_display))

    # ---- the card
    now_ct = datetime.now(ZoneInfo("America/Chicago"))
    games_txt = []
    for r in fx.drop_duplicates("game_id_fx").sort_values(
            "start_utc").itertuples():
        t = datetime.fromisoformat(r.start_utc.replace("Z", "+00:00")) \
            .astimezone(ZoneInfo("America/Chicago"))
        games_txt.append(f"{r.away_abbr} @ {r.home_abbr} "
                         f"({t.strftime('%-I:%M %p')} CT)")
    lines = [f"# NHL SOG book card — {date}",
             "",
             f"Prices as of {now_ct.strftime('%b %-d, %Y, %-I:%M %p')} CT "
             f"(BestBook tape snapshot). Model: SOG v2 as served "
             f"(level {level:.4f}, alpha {alpha:.4f}, fit n="
             f"{counts['served_fit_n']:,}); box data through "
             f"{counts['box_max_date']}.",
             f"Slate: {'; '.join(games_txt)}.",
             ""]
    if len(card_rows):
        # goalie flags attach at render time only; pricing, blend,
        # floor and dedupe are untouched
        def flag_text(f):
            return {"NON-PRIMARY": "Non-primary",
                    "PRIMARY": "Primary"}.get(f, "Unknown")
        card_display = card_display.copy()
        card_display["goalie"] = [
            flag_of.get((ek, opp), "UNKNOWN")
            for ek, opp in zip(card_display.event_key, card_display.opp)]
        lane_rows = card_display[
            (card_display.goalie == "NON-PRIMARY")
            & (card_display.side == "Over")]
        counts["goalie_flagged_non_primary"] = int(
            (card_display.goalie == "NON-PRIMARY").sum())
        counts["goalie_flagged_primary"] = int(
            (card_display.goalie == "PRIMARY").sum())
        counts["goalie_flagged_unknown"] = int(
            (card_display.goalie == "UNKNOWN").sum())
        counts["goalie_lane_rows"] = int(len(lane_rows))
        lines.append(
            f"Rows deduped to best book odds: {counts['card_rows']} "
            f"cleared rows collapse to {counts['card_rows_deduped']} "
            f"shown, one per player, line, and side; books tied at the "
            f"best price are listed together.")
        lines.append("")
        lines.append("| Player | Team | Goalie | Line | Side | Book | "
                     "Price | Our prob | Blended fair | Edge | EV | "
                     "Stake |")
        lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
        for r in card_display.itertuples():
            lines.append(
                f"| {r.player} | {r.team} vs {r.opp} | "
                f"{flag_text(r.goalie)} | {r.line} | {r.side} "
                f"| {r.book_label} | "
                f"{r.american:+.0f} | {r.p_ours:.3f} | {r.p_blend:.3f} "
                f"| +{r.gap_pp:.1f} pts | +{r.ev_pct:.1f}% "
                f"| {r.stake_units:.1f}u |")
        lines.append("")
        if len(lane_rows):
            lines.append(
                f"Goalie-lane rows ({len(lane_rows)}): Over rows against "
                f"a non-primary goalie. The shard hunt graded these at "
                f"+11.9% per dollar at the best price (n=499, 95% "
                f"interval +2.9% to +20.9%); the same fires against "
                f"primary goalies lost 2.5%.")
            for r in lane_rows.itertuples():
                lines.append(f"- {r.player} {r.line} Over, "
                             f"{r.book_label} {r.american:+.0f} "
                             f"(EV +{r.ev_pct:.1f}%)")
        else:
            lines.append(
                "Goalie-lane rows (0): no Over row on this slate faces a "
                "non-primary goalie.")
        lines.append("")
        lines.append("Stake units: 1 unit = 1% of the bankroll you assign "
                     "this channel; quarter-Kelly off the blended fair, "
                     "capped at 5 units. You set the dollar unit.")
    else:
        lines.append(f"No legit opportunities on this slate: "
                     f"{counts['candidate_rows']} priced rows evaluated, "
                     f"none clears the floor after blending to the market.")
        lines.append("")
    lines += [
        "---",
        "How a row earns its place: our probability is blended 80% toward "
        "the market consensus before any edge is measured; a row surfaces "
        "only when the blended fair beats the book's price by at least "
        "2.5 points net of the vig. Novig is excluded as a taker venue "
        "(RES-46: the model's shots picks lost 9.9% at Novig prices, a "
        "book-specific winner's curse).",
        "Honesty: the +3.92% figure behind this channel is a historical "
        "study result (Nov 2-25 picks at non-Novig books, n=912), not a "
        "promise. The forward ledger is the proof from here. Prices move; "
        "a row is only a row at the timestamp above.",
        "Goalie split: the +11.9% goalie-lane figure is graded on realized "
        "goalie identity (who actually started). The Goalie column uses "
        f"the projected or confirmed starter ({goalie_source_note}); "
        "Unknown means no confirmation existed at card time, and the row "
        "stays on the card unflagged. A starter is never guessed from "
        "recent-starts pattern (that projection measures only ~62% "
        "accurate).",
        f"Pipeline counts: {counts['games']} games, "
        f"{counts['players_priced']} players priced at every rung "
        f"({counts['prob_rows']} probability rows); "
        f"{counts['tape_rows_slate_sog']} tape rows for the slate, "
        f"{counts['live_prints']} live full-game prints after snapshot "
        f"rules, {counts['live_player_lines']} player-lines joined to "
        f"the model, {counts['candidate_rows']} candidate rows evaluated, "
        f"{counts['rows_excluded_novig']} Novig rows excluded, "
        f"{counts['card_rows']} cleared the floor, "
        f"{counts['card_rows_deduped']} on the card after dedupe to "
        f"best odds.",
    ]
    card = "\n".join(lines) + "\n"
    card_path.write_text(card)
    (out_dir / f"counts_{date}.json").write_text(json.dumps(
        counts, indent=1, default=str))
    print(card)
    print(json.dumps(counts, indent=1, default=str))


if __name__ == "__main__":
    main()
