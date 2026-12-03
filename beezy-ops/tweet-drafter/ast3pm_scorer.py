"""Per-slate probability row-builder for MOD-AST-v2 / MOD-3PM-v2.

The Dec 2 refits (~/workspace/beezy/mod-ast-3pm-v2/) are batch fit/grade
pipelines: they grade the fitted models on priced archive rows but ship
no per-slate scorer. This module is that scorer. It consumes ONLY the
fitted artifacts and the same banked inputs the refits consumed, and
rolls the ENGINE-01 state machines forward to the requested slate:

  * priors v2 (stage 1): each player's diagonal-Kalman per-36 state is
    seeded from priors_v2_final.parquet (the engine's own state after
    the last banked DUCK-02 game, end of 2025-26) and updated game by
    game over the player's 2026-27 box-master games, with the stage-1
    gap process noise applied to the slate date. Population priors and
    observation-noise scales are recomputed from the DUCK-02 fit window
    with stage 1's exact formulas (they are not saved anywhere else).
    Players with no DUCK-02 history start from the population prior,
    which is stage 1's own new-player behavior.
  * T1 (stage 2): the walk-forward is re-run with the chosen halflife
    (25 games, from t1_metrics.json) over team_game, the second-stage
    constants are refit on the fit window exactly as stage 2 does, and
    the team states are then rolled through the 2026-27 team games
    derived from the box master (points from player sums; possessions
    from the standard box formula FGA + 0.44*FTA - OREB + TOV, because
    the archive's stint-summed possessions do not exist for 2026-27 —
    the formula's error against the archive is measured in the
    validation run and reported, not hidden).
  * T2 (stage 3): tonight's minutes-mixture components are built with
    stage 3's prediction math and its fitted constants (read from
    t2_metrics.json): role from the pre-game started-share EWM (seeded
    from the player's DUCK-02 started history, continued over box-master
    starter flags), closing five from rolled minutes means, regime
    means normalized to the regime totals over tonight's core rotation.
    The archive roster for a game is exactly the players who played it
    (10.7 rows per team-game, priors minutes summing to ~240), so the
    core is the set of players who played in the team's most recent
    banked game — measured against wider unions on 2025-26 archive
    games, the last-game core is the most faithful (mean absolute
    mixture-minutes error 2.15 vs 3.54 for a last-three union; see
    validate_ast3pm_scorer.py check 6). Fringe and returning players
    are scored with the core's scale factors but do not enter the
    sums. Players the desk injury bank reports Out for tonight are
    excluded entirely; Doubtful players are scored but dropped from
    the core.
  * The refit itself: rate = r_pop + s*(priors_mu - r_pop), per-row
    alpha_eff with the priors posterior variance term, probabilities
    integrated over the T2 mixture with 9-point Gauss-Hermite, then the
    fitted M5 hinge calibration. Assists early-season rows get the
    adopted TransferSportal anchor (k_a = 5) exactly as the refit's
    ablation implemented it. Fitted constants come from
    mod-ast-3pm-v2/outputs/fitted_params.json and metrics.json.

Identity bridge: the box master keys players by UUID, DUCK-02 by NBA
person_id. The bridge matches a box player to a person_id by surname +
2025-26 team (the box master's own 2025-26 rows against DUCK-02's),
disambiguating same-surname teammates by their 2025-26 stat profile;
anything still ambiguous is left unbridged (population-prior seed) and
counted in the metadata.

Freshness discipline: every feature above ends at the box master's
last banked date. The builder states that date in its metadata and
refuses the whole slate (raises SlateNotScorable) when the slate is
more than FRESHNESS_TOLERANCE_DAYS past it, rather than scoring stale
silently. Dates are the box master's own dates, the same convention
the drafter's evidence path uses.

Output rows (one per player, market, strike, side):
  {date, player, player_key, market, game, strike, side, p_model_cal,
   mu, rate_used, alpha_eff, anchor_applied, features_through}
where p_model_cal is the calibrated model probability for THAT side
(over: the hinge-calibrated P(Y > strike); under: 1 - that - push,
push being the raw mixture mass on an integer strike, zero for .5
strikes). run_daily consumes these only as the stated blends
(BLEND_WEIGHTS below, inside the sanctioned [0.15, 0.25] band).

Blend weights: assists uses its earned c* = 0.21. Threes earned
c* = 0.26, but the sanctioned consumption band in the wiring matrix
and in drafter.check_eligibility is [0.15, 0.25]; threes is therefore
consumed at the band edge 0.25, NOT at 0.26, and this module does not
widen the band. See FEED-WIRING-REPORT.md.
"""

from __future__ import annotations

import json
import math
import unicodedata
from datetime import date as _date
from pathlib import Path

import numpy as np
import pandas as pd
from numpy.polynomial.hermite_e import hermegauss
from scipy.stats import nbinom

BASE = Path("/home/hatch/workspace/beezy")
ENG_TABLES = BASE / "engine-build" / "tables"
ENG_OUTPUTS = BASE / "engine-build" / "outputs"
DUCK02 = BASE / "refit-program" / "duck02"
REFIT = BASE / "mod-ast-3pm-v2" / "outputs"
BOX_CSV = BASE / "modeling-build1-cache" / "NBA" / "player_boxscores_master.csv"
DESK_INJURY_OFFICIAL = (
    BASE / "live-sniper-signals" / "nba" / "props_taker_desk"
    / "cache" / "injuries" / "NBA" / "injuries" / "official"
)
FIT_CUTOFF = pd.Timestamp("2024-10-01")
FRESHNESS_TOLERANCE_DAYS = 5
BLEND_WEIGHTS = {"assists": 0.21, "threes": 0.25}  # threes: band edge; c* = 0.26
EARNED_CSTAR = {"assists": 0.21, "threes": 0.26}
ALPHA_BASE = {"assists": 0.08, "threes": 0.13}
RATE_COL = {"assists": "ast36", "threes": "fgm336"}
STATE_KEY = {"assists": "ast", "threes": "fgm3"}
ANCHOR_KA = 5.0
EARLY_SEASON_DAYS = 45

# DUCK-02 team_id -> abbr (build_refits' empirically derived map).
TEAM_ABBR = {1610612737: "ATL", 1610612738: "BOS", 1610612739: "CLE",
             1610612740: "NOP", 1610612741: "CHI", 1610612742: "DAL",
             1610612743: "DEN", 1610612744: "GSW", 1610612745: "HOU",
             1610612746: "LAC", 1610612747: "LAL", 1610612748: "MIA",
             1610612749: "MIL", 1610612750: "MIN", 1610612751: "BKN",
             1610612752: "NYK", 1610612753: "ORL", 1610612754: "IND",
             1610612755: "PHI", 1610612756: "PHX", 1610612757: "POR",
             1610612758: "SAC", 1610612759: "SAS", 1610612760: "OKC",
             1610612761: "TOR", 1610612762: "UTA", 1610612763: "MEM",
             1610612764: "WAS", 1610612765: "DET", 1610612766: "CHA"}
ABBR2ID = {v: k for k, v in TEAM_ABBR.items()}
ABBR2ID.update({"GS": 1610612744, "NY": 1610612752, "SA": 1610612759,
                "UTAH": 1610612762, "WSH": 1610612764, "BRK": 1610612751,
                "CHO": 1610612766, "NO": 1610612740, "PHO": 1610612756})

SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "v"}


class SlateNotScorable(Exception):
    """The slate cannot be honestly scored from banked data."""


def _fold(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    return s.lower().strip()


def surname(full) -> str:
    toks = [t.strip(".,") for t in _fold(full).split()]
    toks = [t for t in toks if t and t not in SUFFIXES]
    return toks[-1] if toks else ""


def _minutes_float(s) -> float:
    try:
        a, b = str(s).split(":")
        return int(a) + int(b) / 60.0
    except Exception:
        return 0.0


# ---------------------------------------------------------------------
# Refit core math, copied from mod-ast-3pm-v2/build_refits.py. The
# validation script proves these reproduce the refit's own holdout
# probabilities from its saved inputs before any forward row is trusted.
# ---------------------------------------------------------------------

def alpha_eff_of(alpha, rate_used, var_r, s):
    rel = np.clip((s ** 2) * var_r / np.clip(rate_used, 0.05, None) ** 2, 0.0, 0.50)
    return np.clip(alpha + rel, alpha, 0.65)


def _nb_sf(mu, alpha, line):
    n = 1.0 / alpha
    return nbinom.sf(np.floor(line), n, n / (n + mu))


def _nb_pmf(mu, alpha, k):
    n = 1.0 / alpha
    return nbinom.pmf(k, n, n / (n + mu))


GH_X, GH_W = hermegauss(9)
GH_W = GH_W / GH_W.sum()


def p_over_mixture(rate36, comps, alpha, line):
    line = np.asarray(line, float)
    total = np.zeros(len(rate36))
    for w, mm, ss in comps:
        w = np.asarray(w, float)
        if np.all(w == 0):
            continue
        acc = np.zeros(len(rate36))
        for x, gw in zip(GH_X, GH_W):
            mins = np.clip(mm + ss * x, 0.25, None)
            acc += gw * _nb_sf(rate36 * mins / 36.0, alpha, line)
        total += w * acc
    return total


def p_push_mixture(rate36, comps, alpha, k):
    """Mixture mass on exactly k (for integer strikes)."""
    total = np.zeros(len(rate36))
    for w, mm, ss in comps:
        w = np.asarray(w, float)
        if np.all(w == 0):
            continue
        acc = np.zeros(len(rate36))
        for x, gw in zip(GH_X, GH_W):
            mins = np.clip(mm + ss * x, 0.25, None)
            acc += gw * _nb_pmf(rate36 * mins / 36.0, alpha, k)
        total += w * acc
    return total


def mu_mixture(rate36, comps):
    m = np.zeros(len(rate36))
    for w, mm, ss in comps:
        m = m + np.asarray(w, float) * np.asarray(mm, float)
    return rate36 * m / 36.0


def _clip(p, lo=1e-6, hi=1 - 1e-6):
    return np.clip(p, lo, hi)


def _logit(p):
    p = _clip(p)
    return np.log(p / (1 - p))


def hinge_apply(p_raw, a, b, c):
    x = _logit(np.asarray(p_raw, float))
    return _clip(1 / (1 + np.exp(-(a + b * x + c * np.clip(x, 0, None)))))


# ---------------------------------------------------------------------
# Stage-1 constants, recomputed with stage 1's exact formulas.
# ---------------------------------------------------------------------

def _wmean_a(vals):
    v = np.asarray(vals, dtype=float)
    v = v[np.isfinite(v)]
    cap = np.quantile(v, 0.99)
    return float(np.mean(np.minimum(v, cap)))


def stage1_constants() -> dict:
    """Population priors and observation-noise scales for ast / fgm3 /
    minutes, from the DUCK-02 fit window (game_date < 2024-10-01)."""
    pg = pd.read_parquet(
        DUCK02 / "player_game_repaired.parquet",
        columns=["game_id", "person_id", "ast", "ast_official", "fgm3",
                 "minutes", "minutes_official"])
    tg = pd.read_parquet(ENG_TABLES / "team_game.parquet",
                         columns=["game_id", "game_date"])
    dates = tg.drop_duplicates("game_id").set_index("game_id")["game_date"]
    pg["game_date"] = pd.to_datetime(pg["game_id"].map(dates))
    pg["ast"] = pg["ast_official"].fillna(pg["ast"])
    pg["exposure"] = pg["minutes_official"].fillna(pg["minutes"])
    fit = pg[(pg["game_date"] < FIT_CUTOFF) & (pg["exposure"] >= 10)].copy()
    out: dict = {"pop": {}, "a_stat": {}}
    for s in ("ast", "fgm3"):
        r = 36.0 * fit[s] / fit["exposure"]
        w = fit["exposure"]
        mu = float(np.average(r, weights=w))
        var = float(np.average((r - mu) ** 2, weights=w))
        out["pop"][s] = (mu, var)
        f = fit.copy()
        f["r"] = 36.0 * f[s] / f["exposure"]
        g = f.groupby("person_id")["r"]
        f["pmean"] = g.transform("mean")
        cnt = g.transform("count")
        f = f[cnt >= 10]
        out["a_stat"][s] = _wmean_a((f["r"] - f["pmean"]) ** 2 * f["exposure"])
    min_fit = pg[(pg["game_date"] < FIT_CUTOFF) & (pg["exposure"] > 0)]["exposure"]
    out["pop_min"] = (float(min_fit.mean()), float(min_fit.var()))
    gm = pg[(pg["game_date"] < FIT_CUTOFF) & (pg["exposure"] > 0)].copy()
    gm["pmean"] = gm.groupby("person_id")["exposure"].transform("mean")
    gcnt = gm.groupby("person_id")["exposure"].transform("count")
    gsel = gm[gcnt >= 10]
    out["a_min"] = _wmean_a((gsel["exposure"] - gsel["pmean"]) ** 2)
    return out


# ---------------------------------------------------------------------
# Box-master 2026-27 (current season) extraction.
# ---------------------------------------------------------------------

_BOX_COLS = ["game_id", "season_year", "season_type", "date", "team_abbr",
             "is_home", "player_id", "name", "starter", "played", "points",
             "minutes", "assists", "three_points_made", "fouls",
             "field_goals_attempted", "free_throws_attempted",
             "rebounds_offensive", "turnovers"]


def load_box_season(season_year: int) -> pd.DataFrame:
    frames = []
    for chunk in pd.read_csv(BOX_CSV, usecols=_BOX_COLS, chunksize=400_000,
                             low_memory=False):
        sub = chunk[(chunk["season_year"] == season_year)
                    & (chunk["season_type"] == "Regular Season")]
        if len(sub):
            frames.append(sub)
    if not frames:
        return pd.DataFrame(columns=_BOX_COLS)
    df = pd.concat(frames, ignore_index=True)
    df["minutes_f"] = df["minutes"].apply(_minutes_float)
    df["date"] = df["date"].astype(str)
    return df


def load_box_prior_season_profiles(season_year: int) -> pd.DataFrame:
    """Per box player_id aggregates over a past season, for the bridge:
    surname, team set, and a stat profile for disambiguation."""
    frames = []
    cols = ["season_year", "season_type", "team_abbr", "player_id", "name",
            "minutes", "assists", "three_points_made"]
    for chunk in pd.read_csv(BOX_CSV, usecols=cols, chunksize=400_000,
                             low_memory=False):
        sub = chunk[(chunk["season_year"] == season_year)
                    & (chunk["season_type"] == "Regular Season")]
        if len(sub):
            frames.append(sub)
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames, ignore_index=True)
    df["minutes_f"] = df["minutes"].apply(_minutes_float)
    g = df.groupby("player_id")
    prof = g.agg(name=("name", "first"), games=("minutes_f", "size"),
                 min_sum=("minutes_f", "sum"), ast_sum=("assists", "sum"),
                 fg3_sum=("three_points_made", "sum")).reset_index()
    prof["teams"] = g["team_abbr"].agg(lambda s: sorted(set(s))).values
    prof["surname"] = prof["name"].map(surname)
    prof["mpg"] = prof["min_sum"] / prof["games"].clip(lower=1)
    prof["ast36"] = 36.0 * prof["ast_sum"] / prof["min_sum"].clip(lower=1.0)
    prof["fgm336"] = 36.0 * prof["fg3_sum"] / prof["min_sum"].clip(lower=1.0)
    return prof


# ---------------------------------------------------------------------
# Identity bridge: box player_id (UUID) -> DUCK-02 person_id.
# ---------------------------------------------------------------------

def build_bridge(prior_season: str, box_profiles: pd.DataFrame) -> dict:
    """Returns {box_player_id: person_id or None} plus stats."""
    pg = pd.read_parquet(
        DUCK02 / "player_game_repaired.parquet",
        columns=["person_id", "player_name", "team_id", "season", "ast",
                 "ast_official", "fgm3", "minutes", "minutes_official"])
    s = pg[pg["season"] == prior_season].copy()
    s["ast"] = s["ast_official"].fillna(s["ast"])
    s["exposure"] = s["minutes_official"].fillna(s["minutes"])
    s["surname"] = s["player_name"].map(lambda x: _fold(x) if isinstance(x, str) else "")
    cand = s.groupby(["surname", "person_id"]).agg(
        teams=("team_id", lambda v: sorted(set(v))),
        games=("exposure", "size"), min_sum=("exposure", "sum"),
        ast_sum=("ast", "sum"), fg3_sum=("fgm3", "sum")).reset_index()
    cand["mpg"] = cand["min_sum"] / cand["games"].clip(lower=1)
    cand["ast36"] = 36.0 * cand["ast_sum"] / cand["min_sum"].clip(lower=1.0)
    cand["fgm336"] = 36.0 * cand["fg3_sum"] / cand["min_sum"].clip(lower=1.0)
    by_surname: dict[str, list] = {}
    for row in cand.itertuples(index=False):
        by_surname.setdefault(row.surname, []).append(row)

    bridge: dict = {}
    stats = {"matched": 0, "matched_unique_surname": 0, "disambiguated": 0,
             "ambiguous": 0, "no_candidate": 0}
    for bp in box_profiles.itertuples(index=False):
        cands = by_surname.get(bp.surname, [])
        team_ids = {ABBR2ID.get(t) for t in bp.teams} - {None}
        pool = [c for c in cands if team_ids & set(c.teams)] or []
        if not pool:
            if len(cands) == 1:
                bridge[bp.player_id] = int(cands[0].person_id)
                stats["matched_unique_surname"] += 1
            elif not cands:
                bridge[bp.player_id] = None
                stats["no_candidate"] += 1
            else:
                bridge[bp.player_id] = None
                stats["ambiguous"] += 1
            continue
        if len(pool) == 1:
            bridge[bp.player_id] = int(pool[0].person_id)
            stats["matched"] += 1
            continue

        def dist(c) -> float:
            return (abs(c.mpg - bp.mpg) / 5.0 + abs(c.ast36 - bp.ast36) / 2.0
                    + abs(c.fgm336 - bp.fgm336) / 1.0)

        ranked = sorted(pool, key=dist)
        if dist(ranked[0]) < 1.0 and dist(ranked[0]) < 0.5 * dist(ranked[1]):
            bridge[bp.player_id] = int(ranked[0].person_id)
            stats["disambiguated"] += 1
        else:
            bridge[bp.player_id] = None
            stats["ambiguous"] += 1
    return bridge, stats


# ---------------------------------------------------------------------
# Priors v2 roll-forward.
# ---------------------------------------------------------------------

class PriorsRoll:
    """Stage-1 Kalman states rolled from priors_v2_final through the
    current season's box games."""

    STATS = ("ast", "fgm3")

    def __init__(self, consts: dict, final: pd.DataFrame, bridge: dict):
        self.pop = consts["pop"]
        self.a_stat = consts["a_stat"]
        self.pop_min = consts["pop_min"]
        self.a_min = consts["a_min"]
        self.state: dict = {}   # box player_id -> state dict
        self.by_person: dict = {}
        for row in final.itertuples(index=False):
            self.by_person[int(row.person_id)] = {
                "ast_mu": float(row.ast36_mu), "ast_var": float(row.ast36_var),
                "fgm3_mu": float(row.fgm336_mu), "fgm3_var": float(row.fgm336_var),
                "min_mu": float(row.min_mu), "min_var": float(row.min_var),
                "n": int(row.n_games), "last_date": pd.Timestamp(row.last_date),
            }
        self.bridge = bridge

    def _seed(self, box_pid) -> dict:
        person = self.bridge.get(box_pid)
        if person is not None and person in self.by_person:
            return dict(self.by_person[person])
        return {
            "ast_mu": self.pop["ast"][0], "ast_var": self.pop["ast"][1],
            "fgm3_mu": self.pop["fgm3"][0], "fgm3_var": self.pop["fgm3"][1],
            "min_mu": self.pop_min[0], "min_var": self.pop_min[1],
            "n": 0, "last_date": None,
        }

    def _apply_gap(self, st: dict, when: pd.Timestamp) -> None:
        if st["last_date"] is None:
            return
        gap = (when - st["last_date"]).days
        if gap > 0:
            for s, key in (("ast", "ast"), ("fgm3", "fgm3")):
                st[f"{key}_var"] = min(self.pop[s][1],
                                       st[f"{key}_var"] + self.pop[s][1] / 365.0 * gap)
            st["min_var"] = min(self.pop_min[1],
                                st["min_var"] + self.pop_min[1] / 365.0 * gap)

    def _update(self, st: dict, minutes: float, ast: float, fgm3: float,
                when: pd.Timestamp) -> None:
        m = minutes
        if m is None or np.isnan(m) or m <= 0:
            return
        for s, val, key in (("ast", ast, "ast"), ("fgm3", fgm3, "fgm3")):
            r = 36.0 * val / m
            ov = self.a_stat[s] / m
            K = st[f"{key}_var"] / (st[f"{key}_var"] + ov)
            st[f"{key}_mu"] += K * (r - st[f"{key}_mu"])
            st[f"{key}_var"] = (1 - K) * st[f"{key}_var"]
        K = st["min_var"] / (st["min_var"] + self.a_min)
        st["min_mu"] += K * (m - st["min_mu"])
        st["min_var"] = (1 - K) * st["min_var"]
        st["n"] += 1
        st["last_date"] = when

    def roll(self, box: pd.DataFrame) -> None:
        """Process every current-season game in date order."""
        games = box.sort_values(["date", "game_id", "name"])
        for row in games.itertuples(index=False):
            pid = row.player_id
            st = self.state.get(pid)
            if st is None:
                st = self._seed(pid)
                self.state[pid] = st
            when = pd.Timestamp(row.date)
            self._apply_gap(st, when)
            self._update(st, float(row.minutes_f), float(row.assists),
                         float(row.three_points_made), when)

    def state_at(self, box_pid, slate: pd.Timestamp) -> dict:
        st = self.state.get(box_pid)
        if st is None:
            st = self._seed(box_pid)
        st = dict(st)
        self._apply_gap(st, slate)
        return st


# ---------------------------------------------------------------------
# Started-share EWM (stage 3 role), seeded from DUCK-02, continued on
# box starter flags. Pandas ewm(halflife=8, adjust=True) recursion.
# ---------------------------------------------------------------------

class StartedEwm:
    ALPHA = 1 - 0.5 ** (1 / 8.0)

    def __init__(self):
        self.acc: dict = {}  # key -> (num, den)

    def _push(self, key, x: float) -> None:
        num, den = self.acc.get(key, (0.0, 0.0))
        d = 1 - self.ALPHA
        self.acc[key] = (num * d + x, den * d + 1.0)

    def value(self, key):
        if key not in self.acc:
            return None
        num, den = self.acc[key]
        return num / den if den > 0 else None

    def seed_from_duck02(self, bridge: dict) -> None:
        pg = pd.read_parquet(
            DUCK02 / "player_game_repaired.parquet",
            columns=["game_id", "person_id", "started"])
        tg = pd.read_parquet(ENG_TABLES / "team_game.parquet",
                             columns=["game_id", "game_date"])
        dates = tg.drop_duplicates("game_id").set_index("game_id")["game_date"]
        pg["game_date"] = pd.to_datetime(pg["game_id"].map(dates))
        inv = {v: k for k, v in bridge.items() if v is not None}
        pg = pg.sort_values(["person_id", "game_date", "game_id"])
        for row in pg.itertuples(index=False):
            box_pid = inv.get(int(row.person_id))
            if box_pid is not None:
                self._push(box_pid, float(row.started))

    def roll_box(self, box: pd.DataFrame) -> None:
        games = box.sort_values(["date", "game_id", "name"])
        for row in games.itertuples(index=False):
            self._push(row.player_id, float(bool(row.starter)))


# ---------------------------------------------------------------------
# T1 walk-forward (stage 2), reimplemented as a continuable state.
# ---------------------------------------------------------------------

class T1Forward:
    K_SHRINK = 6.0

    def __init__(self, halflife: float):
        self.rho = 0.5 ** (1.0 / halflife) if np.isfinite(halflife) else 1.0
        self.st: dict = {}
        self.lg = {"n": 0, "off": 0.0, "def_": 0.0, "pace": 0.0}
        self.second: dict | None = None

    def _est(self, tid):
        s = self.st.get(tid)
        if s is None or s["W"] <= 0 or self.lg["n"] == 0:
            return None
        W = s["W"]
        rel = W / (W + self.K_SHRINK)
        lg_off = self.lg["off"] / self.lg["n"]
        lg_def = self.lg["def_"] / self.lg["n"]
        lg_pace = self.lg["pace"] / self.lg["n"]
        return {
            "off": lg_off + rel * (s["off"] / W - lg_off),
            "def": lg_def + rel * (s["def_"] / W - lg_def),
            "pace": lg_pace + rel * (s["pace"] / W - lg_pace),
            "vol": float(np.sqrt(max(s["m2"] / W - (s["m1"] / W) ** 2, 25.0))),
            "rel": rel, "last_date": s["last_date"],
        }

    def predict_game(self, home_id, away_id) -> dict:
        """Raw walk-forward prediction (pre-second-stage), stage 2's
        exact formulas. pts_* are NaN when the league has no history."""
        if self.lg["n"] == 0:
            return {"pace_g": np.nan, "pts_h": np.nan, "pts_a": np.nan,
                    "vol_h": np.nan, "vol_a": np.nan, "asof": None}
        lg_off = self.lg["off"] / self.lg["n"]
        lg_def = self.lg["def_"] / self.lg["n"]
        lg_pace = self.lg["pace"] / self.lg["n"]
        eh = self._est(home_id) or {"off": lg_off, "def": lg_def,
                                    "pace": lg_pace, "vol": 13.5, "rel": 0.0,
                                    "last_date": None}
        ea = self._est(away_id) or {"off": lg_off, "def": lg_def,
                                    "pace": lg_pace, "vol": 13.5, "rel": 0.0,
                                    "last_date": None}
        pace_g = 0.5 * (eh["pace"] + ea["pace"])
        raw_h = eh["off"] * ea["def"] / lg_off
        raw_a = ea["off"] * eh["def"] / lg_off
        w_h = np.sqrt(eh["rel"] * ea["rel"])
        ppp_h = lg_off + w_h * (raw_h - lg_off)
        ppp_a = lg_off + w_h * (raw_a - lg_off)
        asof = max([d for d in (eh["last_date"], ea["last_date"])
                    if d is not None], default=None)
        return {"pace_g": pace_g, "pts_h": pace_g * ppp_h,
                "pts_a": pace_g * ppp_a, "vol_h": eh["vol"],
                "vol_a": ea["vol"], "asof": asof}

    def update_game(self, home_id, away_id, h_pts, a_pts, h_poss, a_poss,
                    when) -> None:
        lg = self.lg
        lg["n"] += 2
        lg["off"] += h_pts / h_poss + a_pts / a_poss
        lg["def_"] += a_pts / a_poss + h_pts / h_poss
        lg["pace"] += h_poss + a_poss
        rho = self.rho
        for tid, off_p, def_p, poss, mgn in (
                (home_id, h_pts / h_poss, a_pts / a_poss, h_poss, h_pts - a_pts),
                (away_id, a_pts / a_poss, h_pts / h_poss, a_poss, a_pts - h_pts)):
            s = self.st.setdefault(tid, {"W": 0.0, "off": 0.0, "def_": 0.0,
                                         "pace": 0.0, "m1": 0.0, "m2": 0.0,
                                         "last_date": None})
            s["W"] = s["W"] * rho + 1.0
            s["off"] = s["off"] * rho + off_p
            s["def_"] = s["def_"] * rho + def_p
            s["pace"] = s["pace"] * rho + poss
            s["m1"] = s["m1"] * rho + mgn
            s["m2"] = s["m2"] * rho + mgn * mgn
            s["last_date"] = when

    # -- second stage (stage 2's fit-window fits, verbatim formulas) --

    def fit_second_stage(self, fw: pd.DataFrame) -> None:
        from scipy.stats import norm  # noqa: F401  (kept with apply)
        fw = fw.copy()
        fw["margin_mean_raw"] = fw["pts_h"] - fw["pts_a"]
        hca = float(np.mean((fw["real_h"] - fw["real_a"]) - fw["margin_mean_raw"]))
        fw["margin_mean"] = fw["margin_mean_raw"] + hca
        fw["resid"] = (fw["real_h"] - fw["real_a"]) - fw["margin_mean"]
        sigma_global = float(fw["resid"].std())
        X = np.column_stack([np.ones(len(fw)), np.abs(fw["margin_mean"]),
                             fw["pace_g"], fw["pts_h"] + fw["pts_a"],
                             fw["vol_h"], fw["vol_a"]])
        y = np.log(fw["resid"] ** 2 + 1.0)
        beta, *_ = np.linalg.lstsq(X, y, rcond=None)
        head_resid = y - X @ beta
        smear = float(np.exp(np.var(head_resid) / 2.0))
        ot_fw = fw[fw["n_periods"] >= 5]
        p_2ot = float(np.mean(ot_fw["n_periods"] >= 6)) if len(ot_fw) else 0.15
        from scipy.stats import norm
        base_ot = norm.cdf((0.5 - fw["margin_mean"]) / sigma_global) \
            - norm.cdf((-0.5 - fw["margin_mean"]) / sigma_global)
        c_ot = float(np.mean(fw["n_periods"] >= 5) / np.mean(base_ot))
        Xq = np.column_stack([np.ones(len(fw)), fw["margin_mean"]])
        bq, *_ = np.linalg.lstsq(Xq, fw["q3m"].to_numpy(), rcond=None)
        s_q3 = float(np.std(fw["q3m"].to_numpy() - Xq @ bq))
        self.second = {
            "hca": hca, "sigma_global": sigma_global, "beta": beta,
            "smear": smear, "p_2ot": p_2ot, "c_ot": c_ot, "bq": bq,
            "s_q3": s_q3,
            "base_p_ot": float(np.mean(fw["n_periods"] >= 5)),
            "base_p_blow": float(np.mean(np.abs(fw["q3m"]) >= 18)),
            "lg_pts": float(np.mean(np.concatenate([fw["real_h"], fw["real_a"]]))),
            "lg_pace": float(np.mean(fw["pace_g"])),
        }

    def apply_second_stage(self, pred: dict) -> dict:
        from scipy.stats import norm
        sc = self.second
        assert sc is not None, "fit_second_stage first"
        p = dict(pred)
        nah = p["pts_h"] is None or (isinstance(p["pts_h"], float)
                                     and np.isnan(p["pts_h"]))
        if nah:
            p["pts_h"] = sc["lg_pts"]
            p["pts_a"] = sc["lg_pts"]
            p["pace_g"] = sc["lg_pace"]
            p["vol_h"] = 13.5
            p["vol_a"] = 13.5
        p["margin_mean"] = p["pts_h"] - p["pts_a"] + sc["hca"]
        Xp = np.array([1.0, abs(p["margin_mean"]), p["pace_g"],
                       p["pts_h"] + p["pts_a"], p["vol_h"], p["vol_a"]])
        p["sigma_head"] = float(np.clip(
            np.exp(0.5 * float(Xp @ sc["beta"])) * np.sqrt(sc["smear"]),
            6.0, 20.0))
        p["sigma_global"] = sc["sigma_global"]
        base = norm.cdf((0.5 - p["margin_mean"]) / p["sigma_head"]) \
            - norm.cdf((-0.5 - p["margin_mean"]) / p["sigma_head"])
        p["p_ot"] = float(np.clip(sc["c_ot"] * base, 0.005, 0.30))
        if nah:
            p["p_ot"] = sc["base_p_ot"]
        mean_q3 = sc["bq"][0] + sc["bq"][1] * p["margin_mean"]
        p["p_blowout"] = float((1 - norm.cdf((18 - mean_q3) / sc["s_q3"]))
                               + norm.cdf((-18 - mean_q3) / sc["s_q3"]))
        if nah:
            p["p_blowout"] = sc["base_p_blow"]
        p["w_ot"] = p["p_ot"]
        p["w_blowout"] = p["p_blowout"] * (1 - p["p_ot"])
        p["w_competitive"] = 1 - p["w_ot"] - p["w_blowout"]
        p["ot_regime_total"] = 240.0 + 25.0 * (1.0 + sc["p_2ot"])
        p["p_2ot_given_ot"] = sc["p_2ot"]
        p["no_history"] = bool(nah)
        return p


def run_t1_archive(halflife: float) -> tuple[T1Forward, pd.DataFrame]:
    """Walk the archive (team_game) with the chosen halflife, refit the
    second stage on the fit window, and return the live state plus the
    full prediction frame (for validation against t1_game_priors)."""
    tg = pd.read_parquet(ENG_TABLES / "team_game.parquet")
    tg["game_date"] = pd.to_datetime(tg["game_date"])
    games = (tg.sort_values(["game_date", "game_id"])
             .drop_duplicates("game_id")
             [["game_id", "game_date", "season", "season_type", "in_quarantine"]])
    home = tg[tg["is_home"]].set_index("game_id")
    away = tg[~tg["is_home"]].set_index("game_id")
    G = games.set_index("game_id").copy()
    G["home_id"] = home["team_id"]
    G["away_id"] = away["team_id"]
    G["h_pts"], G["a_pts"] = home["pts"], away["pts"]
    G["h_poss"], G["a_poss"] = home["poss"], away["poss"]
    G["h_q3m"] = home["q3_margin"]
    G["n_periods"] = home["n_periods"]
    G = G.reset_index()

    t1 = T1Forward(halflife)
    raw_rows = []
    for date, day in G.groupby("game_date", sort=True):
        preds = []
        for g in day.itertuples(index=False):
            pred = t1.predict_game(int(g.home_id), int(g.away_id))
            pred.update({"game_id": g.game_id, "game_date": date,
                         "real_h": g.h_pts, "real_a": g.a_pts,
                         "q3m": g.h_q3m, "n_periods": g.n_periods,
                         "home_id": g.home_id, "away_id": g.away_id})
            preds.append(pred)
        raw_rows.extend(preds)
        for g in day.itertuples(index=False):
            t1.update_game(int(g.home_id), int(g.away_id), g.h_pts, g.a_pts,
                           g.h_poss, g.a_poss, date)
    P = pd.DataFrame(raw_rows)
    fw = P[P["game_date"] < FIT_CUTOFF].dropna(subset=["pts_h"]).copy()
    t1.fit_second_stage(fw)
    full = pd.DataFrame([t1.apply_second_stage(
        {k: r[k] for k in ("pace_g", "pts_h", "pts_a", "vol_h", "vol_a", "asof")})
        for r in raw_rows])
    full["game_id"] = [r["game_id"] for r in raw_rows]
    full["home_id"] = [r["home_id"] for r in raw_rows]
    full["away_id"] = [r["away_id"] for r in raw_rows]
    return t1, full


def box_team_games(box: pd.DataFrame) -> pd.DataFrame:
    """2026-27 team games from the box master: points from player sums,
    possessions from the standard box formula (the archive's
    stint-summed possessions do not exist for this season)."""
    box = box.copy()
    box["poss_est"] = (box["field_goals_attempted"]
                       + 0.44 * box["free_throws_attempted"]
                       - box["rebounds_offensive"] + box["turnovers"])
    tg = box.groupby(["game_id", "date", "team_abbr", "is_home"]).agg(
        pts=("points", "sum"), poss=("poss_est", "sum")).reset_index()
    rows = []
    for gid, day in tg.groupby("game_id"):
        if len(day) != 2:
            continue
        h = day[day["is_home"]]
        a = day[~day["is_home"]]
        if len(h) != 1 or len(a) != 1:
            continue
        h, a = h.iloc[0], a.iloc[0]
        rows.append({"game_id": gid, "date": h["date"],
                     "home_abbr": h["team_abbr"], "away_abbr": a["team_abbr"],
                     "h_pts": h["pts"], "a_pts": a["pts"],
                     "h_poss": h["poss"], "a_poss": a["poss"]})
    out = pd.DataFrame(rows)
    out["home_id"] = out["home_abbr"].map(ABBR2ID)
    out["away_id"] = out["away_abbr"].map(ABBR2ID)
    return out.sort_values("date").reset_index(drop=True)


# ---------------------------------------------------------------------
# T2 forward components for one game (stage 3 prediction math).
# ---------------------------------------------------------------------

def t2_pooled_sd() -> float:
    """Stage 3's sd_comp fallback: the pooled SD of (realized minutes -
    priors minutes mean) over fit-window competitive, non-OT rows.
    Recomputed from the banked tables with stage 3's exact row sets."""
    pg = pd.read_parquet(
        DUCK02 / "player_game_repaired.parquet",
        columns=["game_id", "person_id", "team_id", "minutes",
                 "minutes_official"])
    tg = pd.read_parquet(ENG_TABLES / "team_game.parquet",
                         columns=["game_id", "team_id", "game_date",
                                  "q3_margin", "n_periods", "in_quarantine"])
    snap = pd.read_parquet(ENG_TABLES / "priors_v2_snapshots.parquet",
                           columns=["game_id", "person_id", "min_mu"])
    pg["exposure"] = pg["minutes_official"].fillna(pg["minutes"])
    m = pg.merge(tg, on=["game_id", "team_id"], how="inner")
    m = m.merge(snap, on=["game_id", "person_id"], how="inner")
    m["game_date"] = pd.to_datetime(m["game_date"])
    fw = m[(m["game_date"] < FIT_CUTOFF) & (~m["in_quarantine"])
           & (m["min_mu"] >= 3)].copy()
    comp = fw[(fw["q3_margin"].abs() < 18) & (fw["n_periods"] < 5)]
    return float((comp["exposure"] - comp["min_mu"]).std())


def t2_components(roster: list[dict], fitres: dict, t1w: dict,
                  pooled_sd: float | None = None,
                  core_keys: set | None = None) -> list[dict]:
    """roster: [{key, min_mu, role_starter}] for ONE team in one game.
    Returns the same rows with the mixture components attached,
    normalized to the regime totals exactly as stage 3 does.

    core_keys: the subset of roster keys whose raw means define the
    normalization sums. On archive games every roster row is a core
    row (the archive roster is the players who played). For a forward
    slate the core is the team's most recent game's played set;
    extra rows (fringe or returning players) are scored with the
    core's scale factors but do not dilute the rotation's 240
    minutes. core_keys=None means every row is core."""
    rows = [dict(r) for r in roster]
    for r in rows:
        r["delta_blow"] = (fitres["delta_blow_starter"] if r["role_starter"]
                           else fitres["delta_blow_bench"])
        r["delta_ot"] = fitres["delta_ot_closing"]  # placeholder, set below
    # closing five: top-5 min_mu on the team
    order = sorted(range(len(rows)), key=lambda i: -rows[i]["min_mu"])
    closing = set(order[:5])
    for i, r in enumerate(rows):
        r["closing_five"] = i in closing
        r["delta_ot"] = (fitres["delta_ot_closing"] if r["closing_five"]
                         else fitres["delta_ot_other"])
        r["mu_comp_raw"] = r["min_mu"]
        r["mu_blow_raw"] = max(r["min_mu"] + r["delta_blow"], 0.0)
        r["mu_ot_raw"] = max(r["min_mu"] + r["delta_ot"], 0.0)
        band = ("<15" if 0 < r["min_mu"] <= 15 else "15-25" if r["min_mu"] <= 25
                else "25-32" if r["min_mu"] <= 32 else "32+" if r["min_mu"] <= 100
                else None)
        if band is None or band not in fitres["band_sd_comp"]:
            if pooled_sd is None:
                raise SlateNotScorable(
                    "sd_comp fallback needed but pooled_sd not supplied")
            r["sd_comp"] = pooled_sd
        else:
            r["sd_comp"] = fitres["band_sd_comp"][band]
        r["sd_blow"] = r["sd_comp"] * fitres["sd_blow_scale"]
        r["sd_ot"] = r["sd_comp"] * fitres["sd_ot_scale"]
    CAP = 58.0
    core_idx = [i for i, r in enumerate(rows)
                if core_keys is None or r["key"] in core_keys]
    if not core_idx:
        core_idx = list(range(len(rows)))
    for reg, tot in (("comp", 240.0), ("blow", 240.0),
                     ("ot", t1w["ot_regime_total"])):
        raw = np.array([r[f"mu_{reg}_raw"] for r in rows], float)
        s = raw[core_idx].sum()
        scaled = raw * (tot / s) if s > 0 else raw
        scaled = np.clip(scaled, None, CAP)
        s2 = scaled[core_idx].sum()
        scaled = scaled * (tot / s2) if s2 > 0 else scaled
        for r, v in zip(rows, scaled):
            r[f"mu_{reg}"] = float(v) if np.isfinite(v) else 0.0
    for r in rows:
        r["w_competitive"] = t1w["w_competitive"]
        r["w_blowout"] = t1w["w_blowout"]
        r["w_ot"] = t1w["w_ot"]
    return rows


def comps_of(row: dict):
    return [(np.array([row["w_competitive"]]), np.array([row["mu_comp"]]),
             np.array([row["sd_comp"]])),
            (np.array([row["w_blowout"]]), np.array([row["mu_blow"]]),
             np.array([row["sd_blow"]])),
            (np.array([row["w_ot"]]), np.array([row["mu_ot"]]),
             np.array([row["sd_ot"]]))]


# ---------------------------------------------------------------------
# Slate assembly.
# ---------------------------------------------------------------------

def slate_matchups(slate: str) -> dict[str, tuple[str, str]]:
    """{tape_game 'AWY-HOME': (away_abbr, home_abbr)} from the desk's
    banked official injury reports (matchup column, 'AWY@HOME')."""
    out: dict[str, tuple[str, str]] = {}
    day_dir = DESK_INJURY_OFFICIAL / slate
    if not day_dir.is_dir():
        return out
    best: dict[str, tuple[str, str, str]] = {}
    for p in sorted(day_dir.glob("report_*.csv")):
        try:
            df = pd.read_csv(p, usecols=["report_ts_et", "game_date", "matchup"])
        except Exception:
            continue
        df = df[df["game_date"] == slate]
        for m, ts in zip(df["matchup"], df["report_ts_et"]):
            if not isinstance(m, str) or "@" not in m:
                continue
            away, home = m.split("@")
            key = f"{away}-{home}"
            if key not in best or str(ts) > best[key][2]:
                best[key] = (away, home, str(ts))
    return {k: (v[0], v[1]) for k, v in best.items()}


def _season_year_for(slate: str) -> int:
    y, m, _ = (int(x) for x in slate.split("-"))
    return y if m >= 7 else y - 1


def build_slate_rows(slate: str, games: list[str],
                     exclusions: dict | None = None
                     ) -> tuple[list[dict], dict]:
    """Score one slate. Returns (rows, metadata). Raises
    SlateNotScorable when the slate cannot be honestly scored.

    exclusions: {"out": {game: {folded names}}, "doubtful": {...}} from
    the desk injury bank — Out players are not scored at all, Doubtful
    players are scored but dropped from the normalization core."""
    fitted = json.loads((REFIT / "fitted_params.json").read_text())
    metrics = json.loads((REFIT / "metrics.json").read_text())
    t1_metrics = json.loads((ENG_OUTPUTS / "t1_metrics.json").read_text())
    t2_metrics = json.loads((ENG_OUTPUTS / "t2_metrics.json").read_text())
    fitres = t2_metrics["fit"]
    halflife = float(t1_metrics["chosen_halflife"])

    season_year = _season_year_for(slate)
    box = load_box_season(season_year)
    if box.empty:
        raise SlateNotScorable(f"no box-master rows for season_year {season_year}")
    features_through = str(box["date"].max())
    gap_days = (_date.fromisoformat(slate) - _date.fromisoformat(features_through)).days
    meta: dict = {
        "slate": slate,
        "features_through": features_through,
        "feature_gap_days": gap_days,
        "freshness_tolerance_days": FRESHNESS_TOLERANCE_DAYS,
        "blend_weights": dict(BLEND_WEIGHTS),
        "earned_cstar": dict(EARNED_CSTAR),
        "possessions_note": ("2026-27 team possessions for the T1 roll use the "
                             "box formula FGA + 0.44*FTA - OREB + TOV; the "
                             "archive's stint-summed possessions end with "
                             "the DUCK-02 universe (2025-26)."),
    }
    if gap_days > FRESHNESS_TOLERANCE_DAYS:
        raise SlateNotScorable(
            f"freshest usable features end {features_through}, {gap_days} days "
            f"before the {slate} slate (tolerance {FRESHNESS_TOLERANCE_DAYS})")

    # --- identity bridge + priors roll
    profiles = load_box_prior_season_profiles(season_year - 1)
    prior_season_label = f"{season_year - 1}-{str(season_year)[-2:]}"
    bridge, bridge_stats = build_bridge(prior_season_label, profiles)
    meta["bridge"] = bridge_stats
    consts = stage1_constants()
    final = pd.read_parquet(ENG_TABLES / "priors_v2_final.parquet")
    roll = PriorsRoll(consts, final, bridge)
    roll.roll(box)
    slate_ts = pd.Timestamp(slate)

    # --- started EWM (role), seeded from DUCK-02, continued on box flags
    ewm = StartedEwm()
    ewm.seed_from_duck02(bridge)
    ewm.roll_box(box)

    # --- T1: archive walk + second stage, then roll the current season
    t1, _archive = run_t1_archive(halflife)
    tg26 = box_team_games(box)
    for date, day in tg26.groupby("date", sort=True):
        for g in day.itertuples(index=False):
            if pd.isna(g.home_id) or pd.isna(g.away_id):
                continue
            t1.update_game(int(g.home_id), int(g.away_id), float(g.h_pts),
                           float(g.a_pts), float(g.h_poss), float(g.a_poss),
                           pd.Timestamp(date))
    matchups = slate_matchups(slate)
    meta["games_requested"] = list(games)
    meta["games_with_matchup"] = sorted(set(games) & set(matchups))
    meta["games_without_matchup"] = sorted(set(games) - set(matchups))

    # --- rosters: current team per box player; plus not-yet-appeared
    # players whose last DUCK-02 team is the team in question.
    latest_team: dict = {}
    name_by_pid: dict = {}
    for row in box.sort_values("date").itertuples(index=False):
        latest_team[row.player_id] = row.team_abbr
        name_by_pid[row.player_id] = row.name
    # last DUCK-02 team per person (latest game date in the archive)
    last_team_by_person: dict = {}
    tg_dates = pd.read_parquet(ENG_TABLES / "team_game.parquet",
                               columns=["game_id", "game_date"])
    pg2 = pd.read_parquet(
        DUCK02 / "player_game_repaired.parquet",
        columns=["game_id", "person_id", "team_id"])
    dmap = tg_dates.drop_duplicates("game_id").set_index("game_id")["game_date"]
    pg2["game_date"] = pg2["game_id"].map(dmap)
    for row in pg2.sort_values("game_date").itertuples(index=False):
        last_team_by_person[int(row.person_id)] = int(row.team_id)
    inv_bridge = {v: k for k, v in bridge.items() if v is not None}

    # Core rotation per team: players who played (minutes > 0) in the
    # team's most recent banked game. The archive roster for a game
    # is exactly the players who played it (10.7 rows per team-game,
    # priors minutes summing to ~240); a season-union roster runs 20+
    # and the regime normalization would crush the rotation.
    team_dates: dict[str, list[str]] = {}
    for row in box.itertuples(index=False):
        team_dates.setdefault(row.team_abbr, []).append(row.date)
    core_by_team: dict[str, set] = {}
    for abbr, dates in team_dates.items():
        last_date = sorted(set(dates))[-1]
        core_by_team[abbr] = {
            row.player_id for row in box.itertuples(index=False)
            if row.team_abbr == abbr and row.date == last_date
            and float(row.minutes_f) > 0}

    def roster_for(team_abbr: str) -> tuple[list[dict], set]:
        team_id = ABBR2ID.get(team_abbr)
        members: dict = {}
        for pid, abbr in latest_team.items():
            if abbr == team_abbr:
                members[pid] = pid
        if team_id is not None:
            for person, tid in last_team_by_person.items():
                if tid == team_id:
                    box_pid = inv_bridge.get(person)
                    if box_pid is not None and box_pid not in latest_team:
                        members[box_pid] = box_pid
        out = []
        for pid in members:
            st = roll.state_at(pid, slate_ts)
            pre = ewm.value(pid)
            role = (pre >= 0.5) if pre is not None else (st["min_mu"] >= 22.0)
            out.append({"key": pid, "min_mu": st["min_mu"],
                        "role_starter": bool(role), "state": st})
        return out, core_by_team.get(team_abbr, set())

    # --- assists anchor inputs (prior-season rates from DUCK-02)
    pg_ast = pd.read_parquet(
        DUCK02 / "player_game_repaired.parquet",
        columns=["person_id", "season", "ast", "ast_official",
                 "minutes", "minutes_official"])
    pg_ast = pg_ast[pg_ast["season"] == prior_season_label].copy()
    pg_ast["ast"] = pg_ast["ast_official"].fillna(pg_ast["ast"])
    pg_ast["exposure"] = pg_ast["minutes_official"].fillna(pg_ast["minutes"])
    agg = pg_ast.groupby("person_id").agg(ast_sum=("ast", "sum"),
                                          exp_sum=("exposure", "sum"))
    anchor_rate_by_person = {
        int(pid): (36.0 * r.ast_sum / r.exp_sum if r.exp_sum > 0 else np.nan)
        for pid, r in agg.iterrows()}
    season_start = str(box["date"].min())
    early = (_date.fromisoformat(slate)
             - _date.fromisoformat(season_start)).days <= EARLY_SEASON_DAYS
    meta["season_start"] = season_start
    meta["early_season_anchor_window"] = bool(early)
    inseason_games: dict = {}
    for row in box.itertuples(index=False):
        inseason_games[row.player_id] = inseason_games.get(row.player_id, 0) + 1

    # player display names (box master form) per box player_id
    name_of: dict = {}
    for row in box.itertuples(index=False):
        name_of[row.player_id] = row.name

    rows: list[dict] = []
    unscored: dict[str, int] = {}
    pooled_sd = t2_pooled_sd()
    for game in games:
        if game not in matchups:
            unscored["game_without_matchup"] = unscored.get(
                "game_without_matchup", 0) + 1
            continue
        away_abbr, home_abbr = matchups[game]
        preds = {}
        home_id, away_id = ABBR2ID.get(home_abbr), ABBR2ID.get(away_abbr)
        if home_id is None or away_id is None:
            unscored["game_team_unmapped"] = unscored.get(
                "game_team_unmapped", 0) + 1
            continue
        raw = t1.predict_game(home_id, away_id)
        preds = t1.apply_second_stage(raw)
        excl = exclusions or {}
        out_names = excl.get("out", {}).get(game, set())
        doubt_names = excl.get("doubtful", {}).get(game, set())
        for team_abbr in (away_abbr, home_abbr):
            roster, core_keys = roster_for(team_abbr)
            if out_names or doubt_names:
                kept = []
                for r in roster:
                    folded = _fold(name_by_pid.get(r["key"], ""))
                    if folded in out_names:
                        unscored["injury_out_excluded"] = \
                            unscored.get("injury_out_excluded", 0) + 1
                        continue
                    if folded in doubt_names:
                        core_keys.discard(r["key"])
                    kept.append(r)
                roster = kept
            if not roster:
                unscored["empty_roster"] = unscored.get("empty_roster", 0) + 1
                continue
            comp_rows = t2_components(roster, fitres, preds, pooled_sd,
                                      core_keys=core_keys)
            pop_anchor = float(np.mean([r["state"]["ast_mu"] for r in comp_rows]))
            for r in comp_rows:
                st = r["state"]
                comps = comps_of(r)
                pid_box = r["key"]
                person = bridge.get(pid_box)
                for market in ("assists", "threes"):
                    fam = "MOD-AST-v2" if market == "assists" else "MOD-3PM-v2"
                    key = STATE_KEY[market]
                    mu_rate = st[f"{key}_mu"]
                    var_r = st[f"{key}_var"]
                    r_pop = float(metrics[market]["r_pop"])
                    s_hat = float(metrics[market]["s_hat"])
                    rate_used = r_pop + s_hat * (mu_rate - r_pop)
                    alpha = ALPHA_BASE[market]
                    ae = alpha_eff_of(alpha, np.array([rate_used]),
                                      np.array([var_r]), s_hat)
                    anchor_applied = False
                    if market == "assists" and early:
                        anchor = (anchor_rate_by_person.get(person)
                                  if person is not None else None)
                        if anchor is None or not np.isfinite(anchor):
                            anchor = pop_anchor
                        n_in = float(inseason_games.get(pid_box, 0))
                        rate_used = ((n_in * rate_used + ANCHOR_KA * anchor)
                                     / (n_in + ANCHOR_KA))
                        ae = alpha_eff_of(
                            alpha, np.array([rate_used]),
                            np.array([var_r * (n_in / (n_in + ANCHOR_KA)) ** 2]),
                            1.0)
                        anchor_applied = True
                    rows.append({
                        "date": slate, "player": name_of.get(pid_box),
                        "player_key": str(pid_box), "person_id": person,
                        "market": market, "game": game,
                        "team": team_abbr, "_comps": comps,
                        "_rate_used": float(rate_used),
                        "_alpha_eff": float(ae[0]),
                        "_mu": float(mu_mixture(np.array([rate_used]), comps)[0]),
                        "_hinge": fitted[fam]["hinge"],
                        "_anchor_applied": anchor_applied,
                        "features_through": features_through,
                    })
    meta["unscored"] = unscored
    meta["scored_players"] = len({(r["player_key"], r["game"]) for r in rows})
    return rows, meta


def mixture_nodes(row: dict) -> tuple[list[float], list[float]]:
    """The row's count-mixture nodes in the distribution-bank form:
    one NegBin node per (minutes component, Gauss-Hermite node) pair,
    mu_node = rate_used * minutes_node / 36 — the exact expansion
    nb_survival integrates in probabilities_for."""
    rate = row["_rate_used"]
    mus: list[float] = []
    ws: list[float] = []
    for w, mm, ss in row["_comps"]:
        w = float(np.asarray(w).ravel()[0])
        mm = float(np.asarray(mm).ravel()[0])
        ss = float(np.asarray(ss).ravel()[0])
        for x, gw in zip(GH_X, GH_W):
            mins = max(mm + ss * float(x), 0.25)
            mus.append(rate * mins / 36.0)
            ws.append(w * float(gw))
    return mus, ws


def family_calibration(market: str) -> dict:
    """The family's fitted hinge calibration in rung_pricing's bank
    form, read from the refit's fitted params."""
    fitted = json.loads((REFIT / "fitted_params.json").read_text())
    fam = "MOD-AST-v2" if market == "assists" else "MOD-3PM-v2"
    h = fitted[fam]["hinge"]
    return {"type": "hinge", "a": h["a"], "b": h["b"], "c": h["c"]}


def probabilities_for(rows: list[dict], market: str, line: float) -> dict:
    """{player_key: {over: p_cal, under: p_cal, mu: float}} for one
    market + strike, from build_slate_rows output rows."""
    out: dict = {}
    sel = [r for r in rows if r["market"] == market]
    if not sel:
        return out
    rates = np.array([r["_rate_used"] for r in sel])
    alphas = np.array([r["_alpha_eff"] for r in sel])
    # comps are per-row single-player arrays; evaluate row by row
    for i, r in enumerate(sel):
        comps = r["_comps"]
        p_raw = float(p_over_mixture(rates[i:i + 1], comps,
                                     alphas[i:i + 1], np.array([line]))[0])
        h = r["_hinge"]
        p_over = float(hinge_apply(np.array([p_raw]), h["a"], h["b"], h["c"])[0])
        push = 0.0
        if float(line) == int(float(line)):
            push = float(p_push_mixture(rates[i:i + 1], comps,
                                        alphas[i:i + 1], int(float(line)))[0])
        p_under = float(np.clip(1.0 - p_over - push, 0.0, 1.0))
        out[r["player_key"]] = {"over": p_over, "under": p_under,
                                "mu": r["_mu"], "p_raw_over": p_raw,
                                "anchor_applied": r["_anchor_applied"]}
    return out


if __name__ == "__main__":
    import sys
    slate = sys.argv[1] if len(sys.argv) > 1 else "2026-12-02"
    games = sys.argv[2].split(",") if len(sys.argv) > 2 else []
    rows, meta = build_slate_rows(slate, games)
    slim = [{k: v for k, v in r.items() if not k.startswith("_")} for r in rows]
    Path(f"ast3pm_rows_{slate}.json").write_text(json.dumps(
        {"meta": meta, "rows": slim}, indent=1, default=str))
    print(json.dumps(meta, indent=1, default=str))
    print(f"scored player-game rows: {len(rows)}")
