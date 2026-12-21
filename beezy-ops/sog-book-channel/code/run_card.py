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
  4. Snapshot the BestBook normalized tape (merged across the live
     tape file and recent gzipped rotation chunks by default, or a
     single file with --tape; latest print per (player, line, book,
     side) up to optional --tape-until; removed and placeholder prints
     dropped), full-period NHL player_shots_on_goal for the slate date,
     recording each print's age relative to the snapshot reference time.
  5. Join on normalized player name + game + line; name-form
     differences within the same game are resolved by the OPS-213
     master identity resolver (mlb_core.identity), fail-closed
     (never guessing on ambiguous matches; unpriced tape players
     logged). Per
     (player, line), form the market reference as the median no-vig
     over probability across books posting both sides. Blend:
     p_blend = W * p_ours + (1 - W) * consensus, W = 0.20. A posted row
     surfaces when the blended fair exceeds the book's raw implied
     probability by at least FLOOR_PP (the desk's 2.5c fire floor, in
     probability points). Novig taker rows are excluded outright
     (RES-46 winner's curse).
  6. Size surfaced rows at quarter-Kelly off the blend, capped at 5%
     of bankroll; stakes are presented in units of 1% of bankroll
     (Luc sets his own dollar unit).
  7. Render only: cleared rows are deduped to best book odds, one row
     per (player, line, side); books tied at the best price are listed
     together. Unless --no-verify-on-hit is set, each deduped row is
     re-verified before the emit gate and card rendering via a live
     tape heartbeat gate (<= 120s, fail-closed), a fresh 20-minute (15m
     within T-60m) latest-print fold across the live tape and recent
     rotation chunks requiring print_ts > bank_ts, and a single-event
     ParlayAPI live fallback (deduped by event, <= 20m book freshness),
     emitting a structured funnel receipt in counts and card footer.
     Books ParlayAPI's props payload never carries (Fanatics,
     DraftKings, Hard Rock) skip the fallback and resolve on the tape
     fold alone, labelled CONFIRMED_TAPE_ONLY; a fallback payload
     missing an asked bookmaker drops as DROP_COVERAGE_GAP, never as
     a player absence. Pricing and floor logic are unaffected.
  8. Control card (Dec 19, 2026, Astra profit-hunt ruling): a frozen
     consensus-only price-shopping control (rule
     consensus-shopping-v1) is selected from the same evaluated
     universe, rendered to its own file (card_control_<date>.md,
     evidence only, never a placement set), and banked in the
     prospective evidence bank under the control arm beside the
     model card's arm, so the two arms' realized returns can be
     compared on the identical universe. Fail-open: a control
     failure never touches the model card.

Usage: python3 run_card.py --date 2026-12-04
Outputs (../data/outputs/): probs_<date>.csv, joined_<date>.csv,
counts_<date>.json, and the card at ../card_<date>.md.
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
import zlib
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import requests
from scipy import optimize, signal, stats

HERE = Path(__file__).resolve().parent
LANE = HERE.parent
DATA = LANE / "data"
NHL = DATA / "nhlroot" / "NHL"
OUT = DATA / "outputs"
TAPE = Path("/home/hatch/workspace/beezy/live-odds-measurement/bestbook_books.jsonl")

BLEND_W = 0.20          # our probability's weight in the blend (market: 0.80)
FLOOR_PP = 0.025        # blended fair must beat book implied by >= 2.5 points
# Consensus-confirmation floor: a row the market itself does not
# confirm is model-only noise, so the card layer also requires the
# side's consensus-only gap to clear a floor of its own. This is the
# separation logic of the Dec 19, 2026 Astra profit-hunt control
# card applied as a card floor. Dose: the Dec 19, 2026 card-layer
# hillclimb measured the floor at 5.0 points (it beat 2.5 in both
# the capped and uncapped frames, leave-one-date-out 11/11 against
# the 2.5 stack; 7.5 collapses to a handful of extreme longshots).
CONSENSUS_CONFIRM_FLOOR_PP = 0.05


def side_cons_gap(consensus, side, decimal):
    """Consensus-only gap for one offer, in probability points
    (fraction form, like the blend gap): the side's consensus fair
    minus the offer's implied probability (1 / decimal). The side's
    consensus fair is `consensus` for an Over (tape side "yes") and
    `1 - consensus` for an Under (tape side "no")."""
    cons_fair = float(consensus) if side in ("yes", "Over") \
        else 1.0 - float(consensus)
    return cons_fair - 1.0 / float(decimal)


CARD_SLATE_CAP = 10     # per-slate emit cap on the deduped card: a slate's
                        # measured edge concentrates in its top rows by
                        # blend EV; rows past the cap are the card's weak
                        # tail, so the card is trimmed to the top rows
                        # before verify-on-hit spends its checks on them
MAX_PAIR_OVERROUND = 1.25   # a two-sided quote whose implied probs sum
                        # above this is not a simultaneous quote (one
                        # side is stale); it feeds no consensus number
KELLY_F = 0.25          # quarter-Kelly, the standing fractional-Kelly setting
STAKE_CAP = 0.05        # per-row cap, fraction of bankroll (caps refuse only)
RUNGS = [0.5, 1.5, 2.5, 3.5, 4.5, 5.5, 6.5]
EXCLUDED_BOOKS = {"novig"}   # RES-46: Novig taker is a proven loser (selection)
BOOK_NAMES = {"dk": "DraftKings", "fd": "FanDuel", "fan": "Fanatics",
              "hr": "Hard Rock", "mgm": "BetMGM", "czr": "Caesars",
              "novig": "Novig", "br": "BetRivers", "espnbet": "ESPN BET"}
PARLAY_BOOK_KEYS = {
    "dk": "draftkings",
    "fd": "fanduel",
    "mgm": "betmgm",
    "czr": "caesars",
    # ParlayAPI keys Hard Rock as "hardrock" in its own payloads, not
    # the Odds API's "hardrockbet" (SOG-API-MISSING-DIAGNOSIS-2026-12-14).
    "hr": "hardrock",
    "fan": "fanatics",
    "br": "betrivers",
    "espnbet": "espnbet",
    "bov": "bovada",
}
# ParlayAPI carries these books in its h2h payload but NOT in its
# player_shots_on_goal props payloads (SOG-API-MISSING-DIAGNOSIS,
# Dec 14, 2026: uniform across every event inspected), so the props
# fallback can never see them: _eval_api_book exited at the bookmaker
# lookup and all 23 Dec 14 DROP_API_MISSING rows were this coverage
# gap, at books the BestBook tape proves genuinely listed the rows.
# These books are gated out of the props fallback and resolve on the
# tape check alone, like the books with no PARLAY_BOOK_KEYS entry at
# all; a tape keep at one of them is labelled CONFIRMED_TAPE_ONLY so
# it is never reported as an independently verified keep. If the
# fallback is ever consulted for a book its payload does not carry
# (any book), the drop is DROP_COVERAGE_GAP, never DROP_API_MISSING.
PARLAY_PROPS_UNCOVERED_BOOKS = {"fan", "dk", "hr"}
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


_CHUNK_RE = re.compile(r"^bestbook_books\.jsonl\.(\d{8}T\d{6}Z)\.jsonl\.gz$")


def _parse_ts(ts: str) -> datetime:
    dt = datetime.fromisoformat(ts)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _ingest_tape_stream(fh, mkt_b: bytes, slate_b: bytes,
                        until_dt: datetime | None,
                        latest: dict, counts: dict) -> None:
    """Stream raw JSONL bytes, prefiltering before JSON decode."""
    for raw in fh:
        if mkt_b not in raw or slate_b not in raw:
            continue
        try:
            r = json.loads(raw)
        except json.JSONDecodeError:
            counts["tape_lines_unparseable"] += 1
            continue
        if r.get("market") != "player_shots_on_goal":
            continue
        ts_str = r.get("ts")
        if not ts_str:
            continue
        ts_dt = _parse_ts(ts_str)
        if until_dt is not None and ts_dt > until_dt:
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
        key = (r["player"].lower(), float(r["line"]), r["book"], r["side"])
        if key not in latest or ts_dt >= latest[key][0]:
            latest[key] = (ts_dt, r)


def _finalize_snapshot(latest: dict, counts: dict) -> list[dict]:
    live = []
    for _, (_, r) in latest.items():
        if r.get("removed"):
            counts["removed_keys"] += 1
            continue
        live.append(r)
    counts["live_prints"] = len(live)
    return live


def tape_snapshot(date: str, tape_path=TAPE, tape_until: str | None = None):
    counts = {"tape_rows_slate_sog": 0, "placeholder_dropped": 0,
              "removed_keys": 0, "live_prints": 0,
              "snapshot_source": "file", "snapshot_chunks_read": 0,
              "snapshot_chunks_failed": 0, "tape_lines_unparseable": 0}
    until_dt = _parse_ts(tape_until) if tape_until else None
    mkt_b = b"player_shots_on_goal"
    slate_b = f"nhl:{date}-".encode("ascii")
    latest = {}
    with open(tape_path, "rb") as f:
        _ingest_tape_stream(f, mkt_b, slate_b, until_dt, latest, counts)
    return _finalize_snapshot(latest, counts), counts


def banked_snapshot(date: str, tape_dir=TAPE.parent,
                    tape_until: str | None = None,
                    live_filename: str = TAPE.name):
    """Merged snapshot across recent gzipped rotation chunks plus the
    live tape file, streaming .gz chunks in binary with byte prefilters."""
    tape_dir = Path(tape_dir)
    slate_dt = datetime.strptime(date, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    min_rot_dt = slate_dt - timedelta(days=1)
    until_dt = _parse_ts(tape_until) if tape_until else None
    max_rot_dt = (until_dt + timedelta(hours=2)) if until_dt is not None else None

    chunks = []
    for p in tape_dir.iterdir():
        m = _CHUNK_RE.match(p.name)
        if not m:
            continue
        rot_dt = datetime.strptime(m.group(1), "%Y%m%dT%H%M%SZ").replace(
            tzinfo=timezone.utc)
        if rot_dt < min_rot_dt:
            continue
        if max_rot_dt is not None and rot_dt > max_rot_dt:
            continue
        chunks.append((rot_dt, p))
    chunks.sort(key=lambda item: item[0])

    counts = {"tape_rows_slate_sog": 0, "placeholder_dropped": 0,
              "removed_keys": 0, "live_prints": 0,
              "snapshot_source": "merged",
              "snapshot_chunks_read": len(chunks),
              "snapshot_chunks_failed": 0,
              "tape_lines_unparseable": 0}
    mkt_b = b"player_shots_on_goal"
    slate_b = f"nhl:{date}-".encode("ascii")
    latest = {}

    for _, chunk_path in chunks:
        try:
            with gzip.open(chunk_path, "rb") as f:
                _ingest_tape_stream(f, mkt_b, slate_b, until_dt, latest, counts)
        except (EOFError, OSError, zlib.error):
            counts["snapshot_chunks_failed"] += 1

    live_path = tape_dir / live_filename
    if live_path.exists():
        with open(live_path, "rb") as f:
            _ingest_tape_stream(f, mkt_b, slate_b, until_dt, latest, counts)

    return _finalize_snapshot(latest, counts), counts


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


def _first_compatible(a: str, b: str) -> bool:
    """First-name compatibility (OPS-201): either first name is a prefix
    of the other, or they share a common prefix of length >= 3.

    OPS-213 note: the tape join below no longer uses this — its
    alias resolution comes from the master identity resolver. This
    helper remains only for the OPS-211 verify-on-hit ParlayAPI
    description matcher (_api_player_matches), a different join
    that the OPS-213 parity gate did not cover."""
    if not a or not b:
        return False
    if a.startswith(b) or b.startswith(a):
        return True
    return len(a) >= 3 and len(b) >= 3 and a[:3] == b[:3]


# ---------------------------------------------------------------- identity
# OPS-213 (Dec 13, 2026): tape/model name resolution comes from the
# master identity resolver (mlb_core.identity in lmaynor/mlb-betting)
# instead of the OPS-201 local first-name fallback. The resolver runs
# on a per-process COPY of the committed identity.sqlite: resolve
# misses write quarantine rows, and the committed DB is never written
# by a consumer. Loaded lazily so module import never pays for it.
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

        # OPS-213: identity comes from the master resolver, not the
        # OPS-201 local first-name scan that used to run here. The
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
        books_all = []
        names = []
        for b in grp["book"]:
            if b not in books_all:
                books_all.append(b)
            label = BOOK_NAMES.get(b, b)
            if label not in names:
                names.append(label)
        top["book_label"] = " / ".join(names)
        top["books_all"] = books_all
        rows.append(top)
    out = pd.DataFrame(rows).drop(columns=["_implied"])
    return out.sort_values(["ev_pct", "gap_pp"], ascending=False).reset_index(
        drop=True)


def cap_card_rows(card_display: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Per-slate emit cap: trim the deduped card to the top
    CARD_SLATE_CAP rows by ev_pct (blend EV). dedupe_card_rows already
    returns the card sorted by ev_pct descending, so this keeps the
    head of that order. Returns (capped_df, n_trimmed); a card at or
    under the cap is returned unchanged with n_trimmed == 0."""
    if card_display is None or not len(card_display):
        return card_display, 0
    trimmed = max(0, len(card_display) - CARD_SLATE_CAP)
    if not trimmed:
        return card_display, 0
    return card_display.head(CARD_SLATE_CAP).reset_index(drop=True), trimmed


_VERIFY_HEARTBEAT_MAX_SEC = 120.0
_VERIFY_WINDOW_DEFAULT_MIN = 20
_VERIFY_WINDOW_T60_MIN = 15
_VERIFY_ABSENT_4M_SEC = 240.0
_VERIFY_API_STALE_SEC = 1200.0
_DROP_PRIORITY = {
    "DROP_PRICE_MOVED": 0,
    "DROP_OFF_BOARD": 1,
    "DROP_API_STALE": 2,
    "DROP_API_MOVED": 3,
    "DROP_API_MISSING": 4,
    "DROP_COVERAGE_GAP": 5,
    "DROP_NO_RECENT_PRINT": 6,
}
_TEAM_TAIL_RE = re.compile(r"\s*\([^)]*\)\s*$")


class ParlayEventVerifier:
    """Live single-event ParlayAPI verifier for NHL player_shots_on_goal."""

    BASE_URL = "https://parlay-api.com/v1"

    def __init__(
        self,
        team_names: dict[str, tuple[str, str]] | None = None,
        api_key: str | None = None,
        base: str = BASE_URL,
        session=None,
    ):
        self.team_names = team_names or {}
        self._api_key = api_key.strip() if api_key else None
        self.base = base.rstrip("/")
        self.session = session or requests.Session()
        self.calls_burned = 0
        self.last_error: str | None = None
        self._discovery_map: dict[frozenset[str], str] | None = None
        self._discovery_error: str | None = None
        self._props_cache: dict[str, dict] = {}

    @staticmethod
    def book_key(tape_book: str) -> str | None:
        return PARLAY_BOOK_KEYS.get(tape_book)

    def _resolve_api_key(self) -> str | None:
        if self._api_key:
            return self._api_key
        env_key = os.environ.get("PARLAY_API_KEY", "").strip()
        if env_key:
            self._api_key = env_key
            return self._api_key
        gcloud = Path.home() / "google-cloud-sdk" / "bin" / "gcloud"
        try:
            res = subprocess.run(
                [
                    str(gcloud),
                    "secrets",
                    "versions",
                    "access",
                    "latest",
                    "--secret=parlay-api-key",
                    "--project=concrete-crow-445205-m4",
                ],
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            if res.returncode == 0:
                val = res.stdout.strip()
                if val:
                    self._api_key = val
                    return self._api_key
            self.last_error = (
                f"ParlayAPI key unavailable (gcloud exit {res.returncode})"
            )
        except Exception as exc:
            self.last_error = (
                f"ParlayAPI key unavailable ({type(exc).__name__})"
            )
        return None

    def _get(self, path: str, params: dict | None = None):
        key = self._resolve_api_key()
        if not key:
            if not self.last_error:
                self.last_error = "ParlayAPI key unavailable"
            return None
        url = f"{self.base}/{path.lstrip('/')}"
        headers = {"X-API-Key": key}
        last_exc = None
        for attempt in range(2):
            try:
                self.calls_burned += 1
                resp = self.session.get(
                    url, params=params or {}, headers=headers, timeout=30
                )
                if resp.status_code in (401, 403, 404, 429):
                    self.last_error = f"ParlayAPI HTTP {resp.status_code}"
                    return None
                resp.raise_for_status()
                return resp.json()
            except (requests.RequestException, ValueError) as exc:
                last_exc = exc
                if attempt == 0:
                    time.sleep(1.0)
        self.last_error = (
            f"ParlayAPI request failed ({type(last_exc).__name__})"
        )
        return None

    def _ensure_discovery(self) -> dict[frozenset[str], str]:
        if self._discovery_map is not None:
            return self._discovery_map
        data = self._get(
            "sports/icehockey_nhl/odds",
            {"markets": "h2h", "regions": "us", "oddsFormat": "american"},
        )
        mapping: dict[frozenset[str], str] = {}
        if data is None:
            self._discovery_error = self.last_error or "ParlayAPI discovery failed"
        elif isinstance(data, list):
            for ev in data:
                eid = ev.get("id")
                away = ev.get("away_team")
                home = ev.get("home_team")
                if eid and away and home:
                    mapping[frozenset({norm_name(away), norm_name(home)})] = eid
        self._discovery_map = mapping
        return self._discovery_map

    def get_event_props(self, event_key_str: str) -> dict | None:
        self.last_error = None
        pair = self.team_names.get(event_key_str)
        if not pair:
            self.last_error = f"Unresolved event teams for {event_key_str}"
            return None
        away_full, home_full = pair
        discovery = self._ensure_discovery()
        if self._discovery_error:
            self.last_error = self._discovery_error
            return None
        event_id = discovery.get(
            frozenset({norm_name(away_full), norm_name(home_full)})
        )
        if not event_id:
            self.last_error = (
                f"Event not found in ParlayAPI discovery: {event_key_str}"
            )
            return None
        if event_id in self._props_cache:
            return self._props_cache[event_id]
        props = self._get(
            f"sports/icehockey_nhl/events/{event_id}/odds",
            {
                "markets": "player_shots_on_goal",
                "regions": "us",
                "oddsFormat": "american",
                "includeLinks": "true",
                "includeSids": "true",
            },
        )
        if props is not None:
            self._props_cache[event_id] = props
        return props


def _build_verify_counts(
    *,
    verify_on_hit: str,
    cleared_floor: int = 0,
    verify_checked: int = 0,
    kept_confirmed_tape: int = 0,
    kept_confirmed_tape_only: int = 0,
    kept_confirmed_api: int = 0,
    api_calls_burned: int = 0,
    drop_price_moved: int = 0,
    drop_off_board: int = 0,
    drop_tape_silent: int = 0,
    drop_no_recent_print: int = 0,
    drop_api_moved: int = 0,
    drop_api_missing: int = 0,
    drop_api_stale: int = 0,
    drop_coverage_gap: int = 0,
    diag_absent_4m_present_20m: int = 0,
    verify_dropped: list[str] | None = None,
    verify_error: str | None = None,
    verify_api_errors: list[str] | None = None,
) -> dict:
    kept = kept_confirmed_tape + kept_confirmed_tape_only + kept_confirmed_api
    dropped_total = (
        drop_price_moved
        + drop_off_board
        + drop_tape_silent
        + drop_no_recent_print
        + drop_api_moved
        + drop_api_missing
        + drop_api_stale
        + drop_coverage_gap
    )
    funnel = {
        "cleared_floor": int(cleared_floor),
        "verify_checked": int(verify_checked),
        "kept": int(kept),
        "kept_confirmed_tape": int(kept_confirmed_tape),
        "kept_confirmed_tape_only": int(kept_confirmed_tape_only),
        "kept_confirmed_api": int(kept_confirmed_api),
        "api_calls_burned": int(api_calls_burned),
        "dropped_total": int(dropped_total),
        "price_moved": int(drop_price_moved),
        "off_board": int(drop_off_board),
        "tape_silent": int(drop_tape_silent),
        "no_recent_print": int(drop_no_recent_print),
        "api_moved": int(drop_api_moved),
        "api_missing": int(drop_api_missing),
        "api_stale": int(drop_api_stale),
        "coverage_gap": int(drop_coverage_gap),
        "diag_absent_4m_present_20m": int(diag_absent_4m_present_20m),
    }
    out = {
        "verify_on_hit": verify_on_hit,
        "verify_checked": int(verify_checked),
        "verify_kept": int(kept),
        "verify_kept_confirmed_tape": int(kept_confirmed_tape),
        "verify_kept_confirmed_tape_only": int(kept_confirmed_tape_only),
        "verify_kept_confirmed_api": int(kept_confirmed_api),
        "verify_api_calls_burned": int(api_calls_burned),
        "verify_dropped_total": int(dropped_total),
        "verify_drop_price_moved": int(drop_price_moved),
        "verify_drop_off_board": int(drop_off_board),
        "verify_drop_tape_silent": int(drop_tape_silent),
        "verify_drop_no_recent_print": int(drop_no_recent_print),
        "verify_drop_api_moved": int(drop_api_moved),
        "verify_drop_api_missing": int(drop_api_missing),
        "verify_drop_api_stale": int(drop_api_stale),
        "verify_drop_coverage_gap": int(drop_coverage_gap),
        "verify_diag_absent_4m_present_20m": int(diag_absent_4m_present_20m),
        "verify_dropped": list(verify_dropped or []),
        "verify_funnel": funnel,
    }
    if verify_error:
        out["verify_error"] = verify_error
    if verify_api_errors:
        out["verify_api_errors"] = list(verify_api_errors)
    return out


def _format_verify_funnel_line(vcounts: dict) -> str:
    vf = vcounts["verify_funnel"]
    if vcounts.get("verify_on_hit") == "skipped":
        return (
            f"Verify funnel: skipped (reconstruction/verification mode); "
            f"cleared_floor {vf['cleared_floor']}; "
            f"rows are pre-verification candidates."
        )
    return (
        f"Verify funnel: cleared_floor {vf['cleared_floor']}; "
        f"verify_checked {vf['verify_checked']}; "
        f"kept {vf['kept']} (tape {vf['kept_confirmed_tape']}, "
        f"tape_only {vf['kept_confirmed_tape_only']}, "
        f"api {vf['kept_confirmed_api']}, "
        f"api_calls_burned {vf['api_calls_burned']}); "
        f"dropped_total {vf['dropped_total']} ("
        f"price_moved {vf['price_moved']}, "
        f"off_board {vf['off_board']}, "
        f"tape_silent {vf['tape_silent']}, "
        f"no_recent_print {vf['no_recent_print']}, "
        f"api_moved {vf['api_moved']}, "
        f"api_missing {vf['api_missing']}, "
        f"api_stale {vf['api_stale']}, "
        f"coverage_gap {vf['coverage_gap']}); "
        f"diag_absent_4m_present_20m {vf['diag_absent_4m_present_20m']}."
    )


def _scan_verify_fold_stream(
    fh,
    mkt_b: bytes,
    slate_b: bytes,
    global_window_start: datetime,
    prints_by_key: dict[tuple, list[tuple[datetime, int, dict]]],
    newest_print_ts: datetime | None,
    seq_start: int,
) -> tuple[datetime | None, int]:
    seq = seq_start
    for raw in fh:
        if mkt_b not in raw or slate_b not in raw:
            continue
        try:
            r = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if r.get("market") != "player_shots_on_goal":
            continue
        ts_str = r.get("ts")
        if not ts_str:
            continue
        try:
            ts_dt = _parse_ts(ts_str)
        except ValueError:
            continue
        if newest_print_ts is None or ts_dt > newest_print_ts:
            newest_print_ts = ts_dt
        if r.get("period") != "full":
            continue
        p = r.get("prob")
        if p is None or p >= 0.999 or p <= 0.001:
            continue
        if ts_dt >= global_window_start:
            key = (r["player"].lower(), float(r["line"]),
                   r["book"], r["side"])
            prints_by_key.setdefault(key, []).append((ts_dt, seq, r))
            seq += 1
    return newest_print_ts, seq


def _api_player_matches(desc: str, target_norms: set[str]) -> bool:
    if not desc:
        return False
    cleaned = _TEAM_TAIL_RE.sub("", str(desc)).strip()
    pn = norm_name(cleaned)
    if not pn:
        return False
    if pn in target_norms:
        return True
    parts = pn.split()
    if len(parts) < 2:
        return False
    first, rest = parts[0], " ".join(parts[1:])
    for tn in target_norms:
        tp = tn.split()
        if (len(tp) >= 2 and " ".join(tp[1:]) == rest
                and _first_compatible(first, tp[0])):
            return True
    return False


def _eval_api_book(
    event_obj: dict,
    parlay_bkey: str,
    target_norms: set[str],
    line_f: float,
    side_key: str,
    row_american: int,
    now_dt: datetime,
) -> str:
    bookmaker = None
    for bm in event_obj.get("bookmakers") or []:
        if bm.get("key") == parlay_bkey:
            bookmaker = bm
            break
    if bookmaker is None:
        # The fallback's payload does not carry this bookmaker at all:
        # a coverage gap in the verification source, not evidence the
        # player is off the board at the book (Dec 14, 2026 diagnosis).
        return "DROP_COVERAGE_GAP"

    sog_markets = [
        m for m in (bookmaker.get("markets") or [])
        if m.get("key") == "player_shots_on_goal"
    ]
    mkt_last_update = sog_markets[0].get("last_update") if sog_markets else None
    last_update_str = bookmaker.get("last_update") or mkt_last_update
    if not last_update_str:
        return "DROP_API_STALE"
    try:
        last_update_dt = _parse_ts(str(last_update_str))
    except ValueError:
        return "DROP_API_STALE"
    if (now_dt - last_update_dt).total_seconds() > _VERIFY_API_STALE_SEC:
        return "DROP_API_STALE"

    matched_prices: list[int] = []
    for mkt in sog_markets:
        for out in mkt.get("outcomes") or []:
            out_name = str(out.get("name") or "")
            if out_name.startswith("Over"):
                out_side = "yes"
            elif out_name.startswith("Under"):
                out_side = "no"
            else:
                continue
            if out_side != side_key:
                continue
            pt = out.get("point")
            if pt is None or abs(float(pt) - line_f) > 1e-9:
                continue
            if not _api_player_matches(out.get("description") or "", target_norms):
                continue
            price = out.get("price")
            if price is None:
                continue
            matched_prices.append(int(price))

    if not matched_prices:
        return "DROP_API_MISSING"
    if row_american in matched_prices:
        return "CONFIRMED_API"
    return "DROP_API_MOVED"


def verify_card_rows(
    card_display: pd.DataFrame,
    date: str,
    tape_names_by_model: dict[str, set[str]] | None = None,
    live_tape_path=TAPE,
    enabled: bool = True,
    now_dt: datetime | None = None,
    event_starts: dict[str, str] | None = None,
    bank_ts_by_book: dict[tuple[str, float, str, str], str] | None = None,
    api_verifier=None,
    cleared_floor: int = 0,
    parlay_team_names: dict[str, tuple[str, str]] | None = None,
) -> tuple[pd.DataFrame, dict]:
    """Verify deduped card rows with:
    (a) live-tape heartbeat gate (<= 120s, fail-closed),
    (b) fresh 20m (15m within T-60m) latest-print fold over live tape +
        recent rotation chunks requiring print_ts > bank_ts, and
    (c) ParlayAPI single-event live fallback (deduped by event),
        skipped for the books its props payload never carries
        (PARLAY_PROPS_UNCOVERED_BOOKS resolve on the fold alone and
        keep as CONFIRMED_TAPE_ONLY)."""
    if not enabled:
        return card_display, _build_verify_counts(
            verify_on_hit="skipped",
            cleared_floor=cleared_floor,
        )
    if card_display is None or not len(card_display):
        empty = card_display if card_display is not None else pd.DataFrame()
        return empty, _build_verify_counts(
            verify_on_hit="on",
            cleared_floor=cleared_floor,
        )

    if now_dt is None:
        now_dt = datetime.now(timezone.utc)
    elif now_dt.tzinfo is None:
        now_dt = now_dt.replace(tzinfo=timezone.utc)
    else:
        now_dt = now_dt.astimezone(timezone.utc)

    checked = int(len(card_display))
    live_path = Path(live_tape_path)
    global_window_start = now_dt - timedelta(minutes=_VERIFY_WINDOW_DEFAULT_MIN)
    chunk_min_rot = global_window_start - timedelta(minutes=10)

    prints_by_key: dict[tuple, list[tuple[datetime, int, dict]]] = {}
    newest_print_ts: datetime | None = None
    seq = 0
    heartbeat_err: str | None = None
    try:
        stat_res = live_path.stat()
        mtime_dt = datetime.fromtimestamp(stat_res.st_mtime, tz=timezone.utc)

        mkt_b = b"player_shots_on_goal"
        slate_b = f"nhl:{date}-".encode("ascii")

        chunks = []
        for p in live_path.parent.iterdir():
            m = _CHUNK_RE.match(p.name)
            if not m:
                continue
            rot_dt = datetime.strptime(m.group(1), "%Y%m%dT%H%M%SZ").replace(
                tzinfo=timezone.utc
            )
            if rot_dt >= chunk_min_rot:
                chunks.append((rot_dt, p))
        chunks.sort(key=lambda item: item[0])

        for _, chunk_path in chunks:
            try:
                with gzip.open(chunk_path, "rb") as f:
                    newest_print_ts, seq = _scan_verify_fold_stream(
                        f, mkt_b, slate_b, global_window_start,
                        prints_by_key, newest_print_ts, seq,
                    )
            except (EOFError, OSError, zlib.error):
                continue

        with open(live_path, "rb") as f:
            newest_print_ts, seq = _scan_verify_fold_stream(
                f, mkt_b, slate_b, global_window_start,
                prints_by_key, newest_print_ts, seq,
            )

        heartbeat_ts = (
            mtime_dt if newest_print_ts is None
            else max(mtime_dt, newest_print_ts)
        )
        hb_age = (now_dt - heartbeat_ts).total_seconds()
        if hb_age > _VERIFY_HEARTBEAT_MAX_SEC:
            heartbeat_err = (
                f"Live tape heartbeat stale ({hb_age:.0f}s > "
                f"{int(_VERIFY_HEARTBEAT_MAX_SEC)}s)"
            )
    except Exception as exc:
        heartbeat_err = str(exc)

    if heartbeat_err is not None:
        dropped = [
            f"{r.player} {r.line} {r.side} @ "
            f"{getattr(r, 'book_label', BOOK_NAMES.get(r.book, r.book))} "
            f"(DROP_TAPE_SILENT)"
            for r in card_display.itertuples()
        ]
        return card_display.iloc[0:0].copy(), _build_verify_counts(
            verify_on_hit="on",
            cleared_floor=cleared_floor,
            verify_checked=checked,
            drop_tape_silent=checked,
            verify_dropped=dropped,
            verify_error=heartbeat_err,
        )

    # Step (b): fresh-read latest-print fold per (row, book)
    row_records: list[dict] = []
    api_needed_books: list[tuple[int, str]] = []
    for row_pos, (_, row) in enumerate(card_display.iterrows()):
        ek = (
            str(row["event_key"])
            if "event_key" in row.index and pd.notna(row["event_key"])
            else event_key(str(row["team"]), str(row["opp"]))
        )
        window_min = _VERIFY_WINDOW_DEFAULT_MIN
        start_str = (event_starts or {}).get(ek)
        if start_str:
            start_dt = _parse_ts(str(start_str))
            secs_to_start = (start_dt - now_dt).total_seconds()
            if 0.0 <= secs_to_start <= 3600.0:
                window_min = _VERIFY_WINDOW_T60_MIN
        row_window_start = now_dt - timedelta(minutes=window_min)

        model_pn = norm_name(row["player"])
        tape_names = (tape_names_by_model or {}).get(model_pn)
        if not tape_names:
            tape_names = {str(row["player"]).lower()}
        target_norms = {model_pn} | {norm_name(tn) for tn in tape_names}
        side_str = str(row["side"])
        side_key = "yes" if side_str == "Over" else "no"
        books_all = (
            list(row["books_all"])
            if "books_all" in row.index
            else [row["book"]]
        )
        row_dec = float(row["decimal"])
        line_f = float(row["line"])

        book_outcomes: dict[str, str | None] = {}
        diag_absent_4m = False
        for b in books_all:
            matches = []
            for tname in tape_names:
                for item in prints_by_key.get((tname, line_f, b, side_key), ()):
                    if item[0] >= row_window_start:
                        matches.append(item)
            if not matches:
                book_outcomes[b] = None
                api_needed_books.append((row_pos, b))
                continue

            latest_ts, _, latest_rec = max(
                matches, key=lambda item: (item[0], item[1])
            )
            if latest_rec.get("removed"):
                book_outcomes[b] = "DROP_OFF_BOARD"
            elif abs(float(latest_rec["decimal"]) - row_dec) > 1e-9:
                book_outcomes[b] = "DROP_PRICE_MOVED"
            else:
                bank_ts_str = (bank_ts_by_book or {}).get(
                    (model_pn, line_f, side_str, b)
                )
                if (
                    not bank_ts_str
                    and "print_ts" in row.index
                    and pd.notna(row["print_ts"])
                ):
                    bank_ts_str = str(row["print_ts"])
                if bank_ts_str:
                    bank_ts_dt = _parse_ts(str(bank_ts_str))
                    if latest_ts > bank_ts_dt:
                        # Books the ParlayAPI props fallback cannot
                        # see (PARLAY_PROPS_UNCOVERED_BOOKS) resolve
                        # on this tape check alone; label the keep so
                        # it is never reported as independently
                        # verified.
                        book_outcomes[b] = (
                            "CONFIRMED_TAPE_ONLY"
                            if b in PARLAY_PROPS_UNCOVERED_BOOKS
                            else "CONFIRMED_TAPE"
                        )
                        if (now_dt - latest_ts).total_seconds() > _VERIFY_ABSENT_4M_SEC:
                            diag_absent_4m = True
                    else:
                        book_outcomes[b] = None
                        api_needed_books.append((row_pos, b))
                else:
                    book_outcomes[b] = None
                    api_needed_books.append((row_pos, b))

        row_records.append({
            "row": row,
            "ek": ek,
            "target_norms": target_norms,
            "line_f": line_f,
            "side_key": side_key,
            "books_all": books_all,
            "book_outcomes": book_outcomes,
            "diag_absent_4m": diag_absent_4m,
        })

    # Step (c): ParlayAPI live fallback (deduped by event)
    api_calls_burned = 0
    api_errors: list[str] = []
    # Books with no Parlay key, and the PARLAY_PROPS_UNCOVERED_BOOKS
    # the props payload never carries, are not consulted here at all:
    # they resolve on the tape fold alone (step b).
    mappable_needed = [
        (row_pos, b)
        for row_pos, b in api_needed_books
        if b not in PARLAY_PROPS_UNCOVERED_BOOKS
        and (
            api_verifier.book_key(b)
            if api_verifier is not None and hasattr(api_verifier, "book_key")
            else PARLAY_BOOK_KEYS.get(b)
        ) is not None
    ]
    if mappable_needed:
        verifier = (
            api_verifier
            if api_verifier is not None
            else ParlayEventVerifier(team_names=parlay_team_names)
        )
        start_burned = getattr(verifier, "calls_burned", None)
        event_props_cache: dict[str, dict | None] = {}
        for row_pos, b in mappable_needed:
            rec_info = row_records[row_pos]
            ek = rec_info["ek"]
            parlay_bkey = (
                verifier.book_key(b)
                if hasattr(verifier, "book_key")
                else PARLAY_BOOK_KEYS.get(b)
            )
            if parlay_bkey is None:
                continue
            if ek not in event_props_cache:
                if hasattr(verifier, "last_error"):
                    verifier.last_error = None
                try:
                    resp = verifier.get_event_props(ek)
                    if resp is None:
                        err = (
                            getattr(verifier, "last_error", None)
                            or f"ParlayAPI returned None for {ek}"
                        )
                        if err not in api_errors:
                            api_errors.append(err)
                    event_props_cache[ek] = resp
                except Exception as exc:
                    err = f"{type(exc).__name__}: {exc}"
                    if err not in api_errors:
                        api_errors.append(err)
                    event_props_cache[ek] = None

            event_obj = event_props_cache[ek]
            if event_obj is not None:
                rec_info["book_outcomes"][b] = _eval_api_book(
                    event_obj=event_obj,
                    parlay_bkey=parlay_bkey,
                    target_norms=rec_info["target_norms"],
                    line_f=rec_info["line_f"],
                    side_key=rec_info["side_key"],
                    row_american=int(rec_info["row"]["american"]),
                    now_dt=now_dt,
                )
        if isinstance(start_burned, int):
            api_calls_burned = int(getattr(verifier, "calls_burned", 0)) - start_burned
        else:
            api_calls_burned = len(event_props_cache)

    # Row aggregation across tied books (deterministic)
    kept_rows = []
    dropped = []
    kept_confirmed_tape = 0
    kept_confirmed_tape_only = 0
    kept_confirmed_api = 0
    diag_absent_4m_present_20m = 0
    drop_counts = {
        "DROP_PRICE_MOVED": 0,
        "DROP_OFF_BOARD": 0,
        "DROP_API_STALE": 0,
        "DROP_API_MOVED": 0,
        "DROP_API_MISSING": 0,
        "DROP_COVERAGE_GAP": 0,
        "DROP_NO_RECENT_PRINT": 0,
    }

    for rec_info in row_records:
        row = rec_info["row"]
        books_all = rec_info["books_all"]
        outcomes = rec_info["book_outcomes"]
        tape_books = [b for b in books_all if outcomes.get(b) == "CONFIRMED_TAPE"]
        tape_only_books = [
            b for b in books_all if outcomes.get(b) == "CONFIRMED_TAPE_ONLY"
        ]
        confirming_books = [
            b for b in books_all
            if outcomes.get(b) in (
                "CONFIRMED_TAPE", "CONFIRMED_TAPE_ONLY", "CONFIRMED_API")
        ]
        if confirming_books:
            names = []
            for b in confirming_books:
                label = BOOK_NAMES.get(b, b)
                if label not in names:
                    names.append(label)
            row_dict = row.to_dict()
            row_dict["book_label"] = " / ".join(names)
            row_dict["books_all"] = confirming_books
            row_dict["book"] = confirming_books[0]
            kept_rows.append(row_dict)
            if tape_books:
                kept_confirmed_tape += 1
                if rec_info["diag_absent_4m"]:
                    diag_absent_4m_present_20m += 1
            elif tape_only_books:
                kept_confirmed_tape_only += 1
                if rec_info["diag_absent_4m"]:
                    diag_absent_4m_present_20m += 1
            else:
                kept_confirmed_api += 1
        else:
            book_codes = [
                outcomes.get(b) or "DROP_NO_RECENT_PRINT"
                for b in books_all
            ]
            row_code = min(book_codes, key=lambda c: _DROP_PRIORITY[c])
            drop_counts[row_code] += 1
            book_str = row.get(
                "book_label", BOOK_NAMES.get(row["book"], row["book"])
            )
            dropped.append(
                f"{row['player']} {row['line']} {row['side']} "
                f"@ {book_str} ({row_code})"
            )

    out_df = (
        pd.DataFrame(kept_rows).reset_index(drop=True)
        if kept_rows
        else card_display.iloc[0:0].copy()
    )
    return out_df, _build_verify_counts(
        verify_on_hit="on",
        cleared_floor=cleared_floor,
        verify_checked=checked,
        kept_confirmed_tape=kept_confirmed_tape,
        kept_confirmed_tape_only=kept_confirmed_tape_only,
        kept_confirmed_api=kept_confirmed_api,
        api_calls_burned=api_calls_burned,
        drop_price_moved=drop_counts["DROP_PRICE_MOVED"],
        drop_off_board=drop_counts["DROP_OFF_BOARD"],
        drop_no_recent_print=drop_counts["DROP_NO_RECENT_PRINT"],
        drop_api_moved=drop_counts["DROP_API_MOVED"],
        drop_api_missing=drop_counts["DROP_API_MISSING"],
        drop_api_stale=drop_counts["DROP_API_STALE"],
        drop_coverage_gap=drop_counts["DROP_COVERAGE_GAP"],
        diag_absent_4m_present_20m=diag_absent_4m_present_20m,
        verify_dropped=dropped,
        verify_api_errors=api_errors or None,
    )


def emit_gate(card_display) -> tuple[bool, float]:
    """Owner-approved emit gate (Dec 5, 2026): a card with more than
    100 deduped rows or any row EV above +200% is corrupt by
    construction and is withheld, never presented as opportunities.
    Returns (tripped, max_ev_pct)."""
    if card_display is None or not len(card_display):
        return False, 0.0
    max_ev = float(card_display["ev_pct"].max())
    return bool(len(card_display) > 100 or max_ev > 200.0), max_ev


def landed_config_rows(card_display) -> pd.DataFrame:
    """Render-time only: the RES-51 landed-configuration subset of the
    deduped card rows. The card's rows are already fire-rule-cleared,
    so the landed subset is exactly: Over rows against a NON-PRIMARY
    opposing goalie, plus every Under row (unders are unrestricted
    under RES-51). Over rows against a PRIMARY or UNKNOWN goalie are
    excluded. Requires the render-time `goalie` column (raw flags:
    NON-PRIMARY / PRIMARY / UNKNOWN). Owner decision Dec 6, 2026:
    these rows are the placement set, flagged at a flat $25 each.
    Pricing, blending, the floor and dedupe are untouched."""
    if card_display is None or not len(card_display):
        return card_display
    return card_display[
        ((card_display.side == "Over")
         & (card_display.goalie == "NON-PRIMARY"))
        | (card_display.side == "Under")]


# ------------------------------------------------- consensus-only control
# Astra's profit-hunt ruling (Dec 19, 2026): the card channel's edge
# has never been separated from price shopping, because no
# consensus-only control card existed. The control below is that
# control. It is EVIDENCE ONLY: produced from the same evaluated
# universe, banked in the prospective bank under the control arm and
# rendered to its own file (card_control_<date>.md), never merged
# into the model card and never part of any placement set. The rule
# is frozen in code (CONTROL_RULE_ID); no parameter is tuned against
# outcomes.
CONTROL_RULE_ID = "consensus-shopping-v1"
CONTROL_MAX_ROWS = 100        # the emit gate's row ceiling, as a cap
CONTROL_MAX_EV_PCT = 200.0    # the emit gate's corruption bound, per row


def build_control_card(ev_df) -> tuple[pd.DataFrame, dict]:
    """Consensus-only price-shopping control over the SAME evaluated
    offer universe the model card draws from (every offer row with a
    valid multi-book consensus, Novig excluded). A row qualifies when
    the side's consensus fair alone (Over: the median no-vig
    consensus; Under: 1 - consensus) beats the book's implied
    probability by at least FLOOR_PP and prices at positive consensus
    EV: exactly the model card's floor, measured against the market
    instead of the blend. No model probability enters anywhere.
    Survivors are deduped exactly like the model card (best odds per
    player/line/side, tied books listed together); rows whose
    consensus EV exceeds the emit gate's +200% corruption bound are
    dropped as corrupt, and the emit gate's 100-row ceiling caps the
    card, keeping the top rows by consensus EV. The model card is
    withheld whole when it trips those bounds because Luc might act
    on it; the control is only ever evidence, so it is trimmed and
    the trim is counted instead. Returns (display_df, info)."""
    info = {"rule": CONTROL_RULE_ID, "status": "ok",
            "offers_evaluated": 0, "offers_qualified": 0, "rows": 0,
            "dropped_corrupt": 0, "trimmed_to_cap": 0}
    empty = pd.DataFrame()
    if ev_df is None or not isinstance(ev_df, pd.DataFrame) \
            or not len(ev_df):
        return empty, info
    info["offers_evaluated"] = int(len(ev_df))
    cand = ev_df[~ev_df.excluded_novig].copy()
    if not len(cand):
        return empty, info
    fair = np.where(cand.side.to_numpy() == "Over",
                    cand.consensus.to_numpy(),
                    1.0 - cand.consensus.to_numpy())
    implied = 1.0 / cand.decimal.to_numpy(dtype=float)
    gap = fair - implied
    ev = fair * cand.decimal.to_numpy(dtype=float) - 1.0
    qual = (gap >= FLOOR_PP) & (ev > 0)
    info["offers_qualified"] = int(qual.sum())
    if not qual.any():
        return empty, info
    cand = cand[qual].copy()
    cand["cons_fair"] = fair[qual]
    cand["p_blend"] = cand["cons_fair"]
    cand["gap_pp"] = gap[qual] * 100
    cand["ev_pct"] = ev[qual] * 100
    cand["clears_floor"] = True
    disp = dedupe_card_rows(cand)
    corrupt = disp.ev_pct > CONTROL_MAX_EV_PCT
    info["dropped_corrupt"] = int(corrupt.sum())
    disp = disp[~corrupt].reset_index(drop=True)
    if len(disp) > CONTROL_MAX_ROWS:
        info["trimmed_to_cap"] = int(len(disp) - CONTROL_MAX_ROWS)
        disp = disp.head(CONTROL_MAX_ROWS).reset_index(drop=True)
    info["rows"] = int(len(disp))
    return disp, info


def render_control_card(date: str, control_display,
                        info: dict) -> str:
    """The control card as its own file: clearly labelled evidence
    only, its rows in the model card's $25 placement shape."""
    now_ct = datetime.now(ZoneInfo("America/Chicago"))
    lines = [
        f"# NHL SOG CONTROL card — {date} — EVIDENCE ONLY, "
        "DO NOT PLACE",
        "",
        "Consensus-only price-shopping control for the model card of "
        "the same slate, built under Astra's Dec 19, 2026 "
        "profit-hunt ruling to separate the model's edge from price "
        "shopping. This is never a placement set. Both cards' rows "
        "are banked in the prospective evidence bank, labelled by "
        "arm (model vs control), so their realized returns can be "
        "compared on the identical universe.",
        "",
        f"Prices as of {now_ct.strftime('%b %-d, %Y, %-I:%M %p')} CT "
        "(the same BestBook tape snapshot as the model card).",
        f"Rule ({CONTROL_RULE_ID}, frozen): from the same evaluated "
        "offer universe as the model card (Novig excluded), a row "
        "qualifies when the multi-book consensus alone, with no "
        "model probability anywhere, beats the book's implied "
        f"probability by at least {FLOOR_PP * 100:.1f} points at "
        "positive consensus EV; rows dedupe to best book odds "
        "exactly like the model card; a row whose consensus EV "
        "exceeds +200% is dropped as corrupt and the card is "
        "capped at 100 rows.",
        "",
    ]
    if info.get("status") == "error":
        lines += [f"Control card failed this run: {info.get('error')}",
                  "The model card is unaffected.", ""]
        return "\n".join(lines) + "\n"
    lines.append("## Control rows — $25 each (hypothetical, "
                 "evidence only)")
    lines.append("")
    if control_display is not None and len(control_display):
        for r in control_display.itertuples():
            lines.append(
                f"- {r.player} {r.line} {r.side}, {r.book_label} "
                f"{r.american:+.0f} — $25")
        lines.append("")
        lines.append("| Player | Team | Line | Side | Book | Price "
                     "| Consensus fair | Edge | EV |")
        lines.append("|---|---|---|---|---|---|---|---|---|")
        for r in control_display.itertuples():
            lines.append(
                f"| {r.player} | {r.team} vs {r.opp} | {r.line} "
                f"| {r.side} | {r.book_label} | {r.american:+.0f} "
                f"| {r.cons_fair:.3f} | +{r.gap_pp:.1f} pts "
                f"| +{r.ev_pct:.1f}% |")
        lines.append("")
    else:
        lines.append("None today.")
        lines.append("")
    lines.append(
        f"Control funnel: {info.get('offers_evaluated', 0)} offers "
        f"in the shared universe, {info.get('offers_qualified', 0)} "
        "qualified on consensus alone, "
        f"{info.get('dropped_corrupt', 0)} dropped as corrupt "
        "(consensus EV above +200%), "
        f"{info.get('trimmed_to_cap', 0)} trimmed at the 100-row "
        f"cap, {info.get('rows', 0)} control rows banked.")
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--tape", default=None,
                    help="single normalized tape file to snapshot "
                    "(default: merged live + rotation chunks in tape dir)")
    ap.add_argument("--tape-until", default=None,
                    help="ISO 8601 UTC cutoff for merged snapshot prints "
                    "(e.g. 2026-12-12T14:45:00Z); default None")
    ap.add_argument("--no-verify-on-hit", action="store_true",
                    help="skip live verify-on-hit check "
                    "(reconstruction/verification mode)")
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

    # tape snapshot + join
    if args.tape is not None:
        live, tcounts = tape_snapshot(
            date, args.tape, tape_until=args.tape_until)
    else:
        live, tcounts = banked_snapshot(
            date, tape_dir=TAPE.parent, tape_until=args.tape_until)
    counts.update(tcounts)

    if args.tape_until:
        ref_ts = _parse_ts(args.tape_until)
    elif live:
        ref_ts = max(_parse_ts(r["ts"]) for r in live)
    else:
        ref_ts = None

    tape_df = pd.DataFrame(live)
    joined, jcounts, tape_names_by_model = resolve_tape_player_lines(
        tape_df, probs)
    counts.update(jcounts)
    card_rows = []
    counts["live_player_lines"] = int(
        joined.drop_duplicates(
            ["model_player_norm", "event_key", "line"]).shape[0]
    ) if len(joined) else 0

    evaluated = []
    if len(joined):
        for (pn, ek, line), grp in joined.groupby(
                ["model_player_norm", "event_key", "line"]):
            p_ours = float(grp.p_over.iloc[0])
            # consensus: median no-vig over across two-sided books
            novigs = []
            by_book = {}
            for book, bg in grp.groupby("book"):
                sides = {r.side: r for r in bg.itertuples()}
                if "yes" in sides and "no" in sides:
                    qo, qu = sides["yes"].prob, sides["no"].prob
                    # A two-sided quote is only a quote if its sides
                    # can be simultaneous: every legitimate book in
                    # the tape posts pairs summing to ~1.05-1.15, and
                    # none above 1.25. A pair summing higher has at
                    # least one stale side (Dec 5, 2026: the px feed
                    # carried pairs summing to a median 1.59, its "no"
                    # side frozen near 0.996 at every deep line, which
                    # dragged the consensus for deep lines to ~0.42
                    # and printed a 367-row card of phantom edges).
                    # Such a pair contributes no no-vig number; a
                    # market left with no valid pair is skipped like
                    # any market without consensus.
                    if qo + qu <= MAX_PAIR_OVERROUND:
                        novigs.append(qo / (qo + qu))
                    else:
                        counts["pairs_rejected_invalid"] = counts.get(
                            "pairs_rejected_invalid", 0) + 1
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
                print_age_min = (
                    max(0.0, round(
                        (ref_ts - _parse_ts(r.ts)).total_seconds() / 60.0, 1))
                    if ref_ts is not None else 0.0
                )
                cons_gap = side_cons_gap(
                    consensus, r.side, float(r.decimal))
                row = {"player": getattr(r, "player_model", r.player),
                       "team": getattr(r, "team_model", r.team),
                       "opp": r.opp, "line": line,
                       "event_key": r.event_key,
                       "side": "Over" if r.side == "yes" else "Under",
                       "book": r.book, "american": r.american,
                       "decimal": float(r.decimal), "p_ours": p_ours,
                       "consensus": consensus, "p_blend": pb,
                       "gap_pp": gap * 100, "ev_pct": ev * 100,
                       "cons_gap_pp": cons_gap * 100,
                       "stake_units": round(stake * 100, 1),
                       "excluded_novig": r.book in EXCLUDED_BOOKS,
                       "clears_floor": bool(
                           gap >= FLOOR_PP and ev > 0
                           and cons_gap >= CONSENSUS_CONFIRM_FLOOR_PP),
                       "print_ts": r.ts,
                       "print_age_min": print_age_min}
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
        card_display, slate_cap_trimmed = cap_card_rows(card_display)
        counts["card_slate_cap_trimmed"] = int(slate_cap_trimmed)
        counts["card_print_age_max_min"] = float(
            card_display["print_age_min"].max())
    else:
        card_display = pd.DataFrame()
        counts["card_slate_cap_trimmed"] = 0
        counts["card_print_age_max_min"] = None

    name_of_abbr = dict(zip(teams.abbrev, teams.name))
    event_starts: dict[str, str] = {}
    parlay_team_names: dict[str, tuple[str, str]] = {}
    for r in fx.drop_duplicates("game_id_fx").itertuples():
        ek = event_key(r.away_abbr, r.home_abbr)
        if ek not in event_starts:
            event_starts[ek] = str(r.start_utc)
        if ek not in parlay_team_names:
            parlay_team_names[ek] = (
                name_of_abbr.get(r.away_abbr, r.away_abbr),
                name_of_abbr.get(r.home_abbr, r.home_abbr),
            )
    bank_ts_by_book: dict[tuple[str, float, str, str], str] = {}
    if isinstance(card_rows, pd.DataFrame) and len(card_rows):
        for r in card_rows.itertuples():
            bank_ts_by_book[
                (norm_name(r.player), float(r.line), str(r.side), str(r.book))
            ] = str(r.print_ts)
    cleared_floor = (
        int(len(card_rows)) if isinstance(card_rows, pd.DataFrame) else 0
    )

    card_display, vcounts = verify_card_rows(
        card_display,
        date=date,
        tape_names_by_model=tape_names_by_model,
        live_tape_path=TAPE,
        enabled=not args.no_verify_on_hit,
        event_starts=event_starts,
        bank_ts_by_book=bank_ts_by_book,
        api_verifier=None,
        cleared_floor=cleared_floor,
        parlay_team_names=parlay_team_names,
    )
    counts.update(vcounts)
    counts["card_rows_deduped"] = int(len(card_display))
    funnel_line = _format_verify_funnel_line(vcounts)

    # ---- consensus-only control card (Astra profit hunt, Dec 19,
    # 2026): a frozen price-shopping control over the same evaluated
    # universe, evidence only. Fail-open like the bank hook: a
    # control failure is recorded in counts and never touches the
    # model card.
    control_display = pd.DataFrame()
    control_info = {"rule": CONTROL_RULE_ID, "status": "not_computed"}
    try:
        control_display, control_info = build_control_card(ev_df)
    except Exception as _e:  # noqa: BLE001
        control_info = {"rule": CONTROL_RULE_ID, "status": "error",
                        "error": f"{type(_e).__name__}: {_e}"}
    counts["control_card"] = control_info

    # ---- prospective evidence bank (Astra priority, Dec 18, 2026):
    # bank this run's full prediction set at prediction time, with
    # prediction-time role state and goalie status. A bank failure
    # must never break the card, so every failure is recorded in
    # counts and swallowed.
    try:
        import importlib.util as _ilu
        _pb_path = ("/home/hatch/workspace/beezy/"
                    "nhl-sog-prospective-bank/code/prospective_bank.py")
        _spec = _ilu.spec_from_file_location("prospective_bank",
                                             _pb_path)
        _pb = _ilu.module_from_spec(_spec)
        _spec.loader.exec_module(_pb)
        _root = ((Path(args.sample_dir) / "prospective_bank")
                 if args.sample_dir else _pb.BANK_ROOT)
        _man = _pb.capture_slate(
            date, probs=probs, ev_df=ev_df, priced=priced,
            counts=counts, fx=fx, starters=starters, flag_of=flag_of,
            out_root=_root,
            mode=("reconstruction_dry_run" if args.sample_dir
                  else "production"),
            card_model=card_display, card_control=control_display)
        counts["prospective_bank"] = {
            "status": "banked", "rows": _man["rows"],
            "games": _man["games"], "mode": _man["mode"]}
    except FileExistsError:
        counts["prospective_bank"] = {"status": "already_banked"}
    except Exception as _e:  # noqa: BLE001
        counts["prospective_bank"] = {
            "status": "error",
            "error": f"{type(_e).__name__}: {_e}"}

    # ---- control card file: its own file beside the model card,
    # which is byte-for-byte unaffected by this section; fail-open
    # for the same reason as everything in this section
    control_path = (Path(args.sample_dir) / f"card_control_{date}.md") \
        if args.sample_dir else (LANE / f"card_control_{date}.md")
    try:
        control_path.write_text(
            render_control_card(date, control_display, control_info))
        counts["control_card"] = {
            **control_info, "file": control_path.name}
    except Exception as _e:  # noqa: BLE001
        counts["control_card"] = {
            **control_info,
            "file_error": f"{type(_e).__name__}: {_e}"}

    # ---- emit gate: a tripped card is withheld, not rendered
    gate_tripped, gate_max_ev = emit_gate(card_display)
    counts["emit_gate_tripped"] = bool(gate_tripped)
    counts["emit_gate_max_ev_pct"] = round(gate_max_ev, 1)
    if gate_tripped:
        withheld = "\n".join([
            f"# NHL SOG book card — {date} — WITHHELD BY EMIT GATE",
            "",
            "This card tripped the emit gate and its rows are not "
            "shown: a card with more than 100 deduped rows or any row "
            "EV above +200% is corrupt by construction (Dec 5, 2026 "
            "ProphetX tape incident).",
            f"Deduped rows: {counts['card_rows_deduped']}; max row EV: "
            f"+{gate_max_ev:.1f}%; pairs rejected as invalid this run: "
            f"{counts.get('pairs_rejected_invalid', 0)}.",
            "Treat the slate as no card. The pipeline counts are in "
            f"counts_{date}.json for diagnosis.",
            funnel_line,
        ]) + "\n"
        card_path.write_text(withheld)
        (out_dir / f"counts_{date}.json").write_text(json.dumps(
            counts, indent=1, default=str))
        print(withheld)
        print(json.dumps(counts, indent=1, default=str))
        return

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
    if len(card_display):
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
        # landed-config placement section (render only): the RES-51
        # subset, flagged at a flat $25 per the Dec 6 owner decision;
        # printed above the full card rows
        landed = landed_config_rows(card_display)
        counts["landed_config_rows"] = int(len(landed))
        lines.append("## Landed-config rows — place at $25")
        lines.append("")
        if len(landed):
            lines.append(
                "The placement set (RES-51 landed configuration): Over "
                "rows against a non-primary goalie, plus all Under "
                "rows. Flat $25 each.")
            for r in landed.itertuples():
                if r.side == "Over":
                    lines.append(
                        f"- {r.player} {r.line} Over, {r.book_label} "
                        f"{r.american:+.0f} — goalie: "
                        f"{flag_text(r.goalie)} — $25")
                else:
                    lines.append(
                        f"- {r.player} {r.line} Under, {r.book_label} "
                        f"{r.american:+.0f} — $25")
        else:
            lines.append("None today.")
        lines.append("")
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
        counts["landed_config_rows"] = 0
        lines.append("## Landed-config rows — place at $25")
        lines.append("")
        lines.append("None today.")
        lines.append("")
        if counts["card_rows"] > 0:
            lines.append(
                f"No live opportunities remain: {counts['card_rows']} "
                f"priced row(s) cleared the floor but all were dropped by "
                f"verify-on-hit (see pipeline counts below).")
        else:
            lines.append(
                f"No legit opportunities on this slate: "
                f"{counts['candidate_rows']} priced rows evaluated, "
                f"none clears the floor after blending to the market.")
        lines.append("")
    pipeline_parts = [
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
        f"best odds."
    ]
    if counts["verify_on_hit"] == "skipped":
        pipeline_parts.append(
            "Verify-on-hit skipped on this run "
            "(reconstruction/verification mode); rows are pre-verification "
            "candidates.")
    elif counts["verify_dropped"]:
        pipeline_parts.append(
            f"Verify-on-hit dropped {len(counts['verify_dropped'])} row(s): "
            f"{'; '.join(counts['verify_dropped'])}.")
    elif counts["verify_checked"] > 0:
        pipeline_parts.append(
            f"Verify-on-hit: all {counts['verify_checked']} card row(s) "
            f"re-verified live at card time.")
    if counts["unpriced_with_lines"]:
        u_names = counts["unpriced_with_lines"]
        u_str = ", ".join(u_names[:25])
        if len(u_names) > 25:
            u_str += f", +{len(u_names) - 25} more"
        pipeline_parts.append(
            f"Unpriced with lines (tape lines exist, no model price; "
            f"box data through {counts['box_max_date']}): {u_str}")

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
        " ".join(pipeline_parts),
        funnel_line,
    ]
    card = "\n".join(lines) + "\n"
    card_path.write_text(card)
    (out_dir / f"counts_{date}.json").write_text(json.dumps(
        counts, indent=1, default=str))
    print(card)
    print(json.dumps(counts, indent=1, default=str))


if __name__ == "__main__":
    main()
