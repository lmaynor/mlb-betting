"""Shared helpers for the Novig singles study (Nov 28, 2026).

Read-only against Novig production data via the repo client
(~/workspace/mlb-betting-modeling/ev/novig/client.py, PUBLIC_ENV: GET /v3/public/* only,
no credentials). Declared agent User-Agent per workspace convention.

Method follows the Kalshi singles study (~/workspace/beezy/kalshi-singles-study/) with
Neon amendments N1-N6 (RUL-20261128-kalshi-singles-review):
  N1 primary metric = synchronized executable edge vs venue BBO + concurrent sharp line.
  N2 two paper books graded separately, pessimistic touch-fill rule.
  N3 settlement/DNP audit + strike-conversion calibration before grading.
  N4 Dec 2 = preliminary checkpoint only.
  N5 hard kill gates (markout < +0.5c kill, < +1.5c presumptive kill).
  N6 polling interval stamped on every snapshot/grade.

Units: all prices are probabilities (0..1). "c" (cents) = probability points x 100,
i.e. percent of contract value, matching the Kalshi study's convention so the two
memos compare directly. A Novig contract pays 1 cent at full value.
"""
from __future__ import annotations

import io
import json
import math
import re
import sys
import unicodedata
from datetime import timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from scipy.optimize import minimize_scalar

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-modeling")
from ev.novig.client import NovigClient, PUBLIC_ENV, snap_price  # noqa: E402,F401
from ev.bettingpros_live import fetch_bp_quotes  # noqa: E402
from mlb_core.odds.utils import american_to_implied_prob, devig_two_way  # noqa: E402
from modeling.build1.library_io import _gcs_bucket  # noqa: E402

USER_AGENT = "Beezy Research (beezy.fyi; research@beezy.fyi)"
STUDY_DIR = Path("/home/hatch/workspace/beezy/novig-singles-study")
OUT_DIR = STUDY_DIR / "outputs"
DATA_DIR = STUDY_DIR / "data" / "forward_capture"

# ------------------------------------------------------------------ systems in scope
# system_id -> (league, novig marketType, bp_sport, bp_label, canonical stat)
SYSTEMS: dict[str, dict] = {
    # NBA close-predictor families (rebounds first)
    "nba/props/rebounds":  dict(league="NBA", mtype="REBOUNDS",               bp_sport="nba", bp_label="reb",     stat="rebounds"),
    "nba/props/points":    dict(league="NBA", mtype="POINTS",                 bp_sport="nba", bp_label="pts",     stat="points"),
    "nba/props/assists":   dict(league="NBA", mtype="ASSISTS",                bp_sport="nba", bp_label="ast",     stat="assists"),
    "nba/props/threes":    dict(league="NBA", mtype="THREE_POINTERS_MADE",    bp_sport="nba", bp_label="threes",  stat="threes"),
    "nba/props/blocks":    dict(league="NBA", mtype="BLOCKS",                 bp_sport="nba", bp_label="blk",     stat="blocks"),
    "nba/props/steals":    dict(league="NBA", mtype="STEALS",                 bp_sport="nba", bp_label="stl",     stat="steals"),
    "nba/props/pra":       dict(league="NBA", mtype="POINTS_REBOUNDS_ASSISTS", bp_sport="nba", bp_label="pra",    stat="pra"),
    "nba/props/pa":        dict(league="NBA", mtype="POINTS_ASSISTS",         bp_sport="nba", bp_label="pa",      stat="pa"),
    "nba/props/pr":        dict(league="NBA", mtype="POINTS_REBOUNDS",        bp_sport="nba", bp_label="pr",      stat="pr"),
    "nba/props/ra":        dict(league="NBA", mtype="REBOUNDS_ASSISTS",       bp_sport="nba", bp_label="ra",      stat="ra"),
    # NHL
    "nhl/props/saves":     dict(league="NHL", mtype="SAVES",                  bp_sport="nhl", bp_label="saves",   stat="saves"),
    "nhl/props/sog":       dict(league="NHL", mtype="SHOTS_ON_GOAL",          bp_sport="nhl", bp_label="sog",     stat="sog"),
    # NFL prop families (served NFL projection board UNAVAILABLE as of Nov 28, 2026)
    "nfl/props/pass_yds":  dict(league="NFL", mtype="PASSING_YARDS",          bp_sport="nfl", bp_label="pass_yds", stat="pass_yds"),
    "nfl/props/pass_cmp":  dict(league="NFL", mtype="PASSING_COMPLETIONS",    bp_sport="nfl", bp_label="pass_cmp", stat="pass_completions"),
    "nfl/props/pass_att":  dict(league="NFL", mtype="PASSING_ATTEMPTS",       bp_sport="nfl", bp_label="pass_att", stat="pass_attempts"),
    "nfl/props/pass_tds":  dict(league="NFL", mtype="PASSING_TOUCHDOWNS",     bp_sport="nfl", bp_label="pass_tds", stat="pass_tds"),
    "nfl/props/pass_int":  dict(league="NFL", mtype="INTERCEPTIONS_THROWN",   bp_sport="nfl", bp_label="pass_int", stat="interceptions"),
    "nfl/props/rec_yds":   dict(league="NFL", mtype="RECEIVING_YARDS",        bp_sport="nfl", bp_label="rec_yds",  stat="rec_yds"),
    "nfl/props/receptions": dict(league="NFL", mtype="RECEPTIONS",            bp_sport="nfl", bp_label="receptions", stat="receptions"),
    "nfl/props/rush_yds":  dict(league="NFL", mtype="RUSHING_YARDS",          bp_sport="nfl", bp_label="rush_yds", stat="rush_yds"),
    "nfl/props/rush_att":  dict(league="NFL", mtype="RUSHING_ATTEMPTS",       bp_sport="nfl", bp_label="rush_att", stat="rush_attempts"),
}

# Protected twins: census only (mirrors the Kalshi study's treatment of *PROT twins).
PROTECTED_TYPES = {
    "NBA": ["POINTS_PROTECTED", "THREE_POINTERS_MADE_PROTECTED", "REBOUNDS_PROTECTED",
            "ASSISTS_PROTECTED", "POINTS_REBOUNDS_PROTECTED", "POINTS_ASSISTS_PROTECTED",
            "REBOUNDS_ASSISTS_PROTECTED", "POINTS_REBOUNDS_ASSISTS_PROTECTED"],
    "NFL": ["PASSING_YARDS_PROTECTED", "PASSING_TOUCHDOWNS_PROTECTED", "RUSHING_YARDS_PROTECTED",
            "RECEIVING_YARDS_PROTECTED", "RECEPTIONS_PROTECTED", "TOUCHDOWNS_PROTECTED"],
}

# ------------------------------------------------------- strike conversion (Kalshi audit)
# Calibrated on Fold 2 in the Kalshi settlement/conversion audit (Nov 28, 2026):
# rebounds r_cal=16.0, assists r_cal=25.0, threes r_cal=12.0, blocks r_cal=10.0,
# steals Poisson; points/pra lone-anchor Normal (known-weak, flagged wherever used).
# Families the Kalshi audit never calibrated (pa/pr/ra, NHL, NFL) use the repo default
# NegBin r=8.0 and are FLAGGED uncalibrated; their grading is exact-strike-primary
# (Novig strikes are .5 lines on a 1-step ladder, so the sharp main line is usually
# itself a listed strike and no conversion is needed).
CONV_PARAMS = {
    "rebounds": {"kind": "count", "r": 16.0, "cv": None, "calibrated": True},
    "threes": {"kind": "count", "r": 12.0, "cv": None, "calibrated": True},
    "assists": {"kind": "count", "r": 25.0, "cv": None, "calibrated": True},
    "blocks": {"kind": "count", "r": 10.0, "cv": None, "calibrated": True},
    "steals": {"kind": "count", "r": 1e6, "cv": None, "calibrated": True},
    "points": {"kind": "normal", "r": None, "cv": 0.33, "calibrated": True},
    "pra": {"kind": "normal", "r": None, "cv": 0.28, "calibrated": True},
}
_DEFAULT_CONV = {"kind": "count", "r": 8.0, "cv": None, "calibrated": False}

_ND = stats.norm()
_CONV_CACHE: dict = {}


def norm_name(s: str) -> str:
    raw = unicodedata.normalize("NFKD", str(s or ""))
    no_marks = "".join(c for c in raw if not unicodedata.combining(c))
    no_marks = re.sub(r"\b([A-Za-z])\.([A-Za-z])\.", r"\1\2", no_marks)
    s_clean = re.sub(r"[^a-z0-9 ]+", " ", no_marks.lower()).strip()
    parts = s_clean.split()
    if parts and parts[-1] in {"jr", "sr", "ii", "iii", "iv"}:
        parts = parts[:-1]
    return " ".join(parts)


def nb_sf(n: int, m: float, r: float) -> float:
    if n <= 0:
        return 1.0
    if r >= 1e5:
        return float(stats.poisson.sf(n - 1, m))
    return float(stats.nbinom.sf(n - 1, r, r / (r + m)))


def reprice_prob(x0: float, p0: float, xt: float, stat: str) -> float:
    """P(over xt) implied by P(over x0) = p0 under the family's conversion distribution.
    x0/xt are .5 lines (Novig/sportsbook style): over L means stat >= floor(L)+1."""
    if abs(x0 - xt) < 1e-6:
        return float(np.clip(p0, 0.01, 0.99))
    cfg = CONV_PARAMS.get(stat, _DEFAULT_CONV)
    if cfg["kind"] == "normal":
        sd = cfg["cv"] * max(x0, 1.0)
        mu = x0 + sd * _ND.ppf(float(np.clip(p0, 0.01, 0.99)))
        return float(np.clip(1.0 - _ND.cdf((xt - mu) / sd), 0.01, 0.99))
    key = (stat, round(x0, 2), round(p0, 4), round(xt, 2))
    if key in _CONV_CACHE:
        return _CONV_CACHE[key]
    r = cfg["r"]
    n0 = int(math.floor(x0)) + 1
    p0c = float(np.clip(p0, 0.01, 0.99))
    lo, hi = 0.05, max(5.0, n0 * 4.0)
    while nb_sf(n0, hi, r) < p0c and hi < 500.0:
        hi *= 2.0
    m = float(minimize_scalar(lambda mv: (nb_sf(n0, mv, r) - p0c) ** 2, bounds=(lo, hi), method="bounded").x)
    nt = int(math.floor(xt)) + 1
    res = float(np.clip(nb_sf(nt, m, r), 0.01, 0.99))
    _CONV_CACHE[key] = res
    return res


# ------------------------------------------------------------------ Novig access
def make_client() -> NovigClient:
    c = NovigClient(PUBLIC_ENV)
    c._s.headers["User-Agent"] = USER_AGENT  # declared agent UA (brief requirement)
    return c


def parse_player(description: str, strike: str | None, mtype: str) -> str:
    """'Jabari Walker 8.5 REBOUNDS' -> 'Jabari Walker'. Falls back to a regex strip."""
    d = str(description or "")
    suffix = f" {strike} {mtype}"
    if strike is not None and d.endswith(suffix):
        return d[: -len(suffix)].strip()
    m = re.match(r"^(.*?)\s+-?\d+(?:\.\d+)?\s+\S.*$", d)
    return m.group(1).strip() if m else d


def touch_from_market(m: dict) -> dict:
    """Top-of-book from the catalog's embedded per-outcome best bid.
    Novig books rest BIDS per outcome; the ask on outcome X is 1 - best bid on the
    complement (same structure as Kalshi; repo Book docstring)."""
    outs = {o.get("name", ""): o for o in (m.get("outcomes") or [])}
    over = next((o for n, o in outs.items() if n.lower().startswith("over")), None)
    under = next((o for n, o in outs.items() if n.lower().startswith("under")), None)

    def bid_of(o):
        b = (o or {}).get("bid") or {}
        try:
            return (float(b["price"]), int(b["qty"])) if b.get("price") is not None else (None, None)
        except (TypeError, ValueError):
            return (None, None)

    def last_of(o):
        try:
            return float(o["last"]) if o and o.get("last") is not None else None
        except (TypeError, ValueError):
            return None

    bo, qo = bid_of(over)
    bu, qu = bid_of(under)
    ask_over = round(1.0 - bu, 4) if bu is not None else None
    ask_under = round(1.0 - bo, 4) if bo is not None else None
    spread = round(ask_over - bo, 4) if (ask_over is not None and bo is not None) else None
    return {
        "over_outcome_id": (over or {}).get("outcomeId"),
        "under_outcome_id": (under or {}).get("outcomeId"),
        "best_bid_over": bo, "bid_qty_over": qo,
        "best_bid_under": bu, "bid_qty_under": qu,
        "best_ask_over": ask_over, "best_ask_under": ask_under,
        "spread": spread,
        "last_over": last_of(over), "last_under": last_of(under),
        "two_sided": bo is not None and bu is not None,
    }


def taker_fee_c(coefficient: float, p: float) -> float:
    """Taker fee per contract in 'c' (percent of contract value): 100 * c * P * (1-P).
    = 1.5c at P=0.50 for the 0.06 game coefficient. Charged only per the market's
    fee.charged phase: WHEN_LIVE markets charge $0 pregame (Novig docs, fees page)."""
    if p is None or p <= 0.0 or p >= 1.0:
        return 0.0
    return 100.0 * float(coefficient) * p * (1.0 - p)


# ------------------------------------------------------------------ sharp consensus
def fetch_sharp_snapshot(dt_et: str) -> dict[tuple[str, str, str], dict]:
    """BettingPros live quotes -> {(bp_sport, stat, player_norm): {...}}.

    p_fair EXCLUDES Novig's own BettingPros quote (grading Novig's book against a
    consensus containing Novig would be circular): ProphetX de-vigged median when
    ProphetX quotes the main line, else the median of all non-Novig books.
    p_fair_incl_novig is banked alongside for comparison. Main line = the line with
    the most quoting books (same convention as the Kalshi study)."""
    from datetime import datetime

    labels: dict[str, list[str]] = {}
    for cfg in SYSTEMS.values():
        labels.setdefault(cfg["bp_sport"], [])
        if cfg["bp_label"] not in labels[cfg["bp_sport"]]:
            labels[cfg["bp_sport"]].append(cfg["bp_label"])

    out: dict[tuple[str, str, str], dict] = {}
    ts_now = datetime.now(timezone.utc).isoformat()
    for sp, mkts in labels.items():
        try:
            qs = fetch_bp_quotes(sp, dt_et, markets=mkts, delay=0.15)
        except Exception:
            qs = []
        grouped: dict[tuple[str, str, float], list[tuple[str, float]]] = {}
        for q in qs:
            if q.over is None or q.under is None or q.alt:
                continue
            stat = q.stat  # already the canonical stat key (LABEL_TO_STAT applied upstream)
            try:
                po = american_to_implied_prob(q.over)
                pu = american_to_implied_prob(q.under)
                fa, _ = devig_two_way(po, pu, method="shin")
                grouped.setdefault((stat, norm_name(q.player), float(q.point)), []).append((q.book, fa))
            except Exception:
                continue
        by_player: dict[tuple[str, str], list[tuple[float, list[tuple[str, float]]]]] = {}
        for (st, pn, ln), bk_list in grouped.items():
            by_player.setdefault((st, pn), []).append((ln, bk_list))
        for (st, pn), cands in by_player.items():
            ln, bk_list = max(cands, key=lambda x: len(x[1]))
            px = [p for bk, p in bk_list if bk == "prophetx"]
            ex_novig = [p for bk, p in bk_list if bk != "novig"]
            incl = [p for _, p in bk_list]
            p_fair = float(np.median(px)) if px else (float(np.median(ex_novig)) if ex_novig else None)
            if p_fair is None:
                continue
            out[(sp, st, pn)] = {
                "sport": sp, "stat": st, "player_norm": pn, "main_line": ln,
                "p_fair": round(p_fair, 5),
                "p_fair_incl_novig": round(float(np.median(incl)), 5),
                "n_books": len(incl), "n_prophetx": len(px),
                "ts_utc": ts_now,
            }
    return out


def fetch_nba_injury_exclusions(dt_et: str) -> tuple[set[str], str | None]:
    """(excluded player_norm set, source blob) from the latest NBA official injury
    report in GCS. Player-level only: Novig markets carry no team code, so the
    Kalshi study's teammate-of-Q/D-team exclusion cannot be applied here (stated
    limitation in the verdict memo)."""
    try:
        b = _gcs_bucket()
        blobs = sorted(x.name for x in b.client.list_blobs(b, prefix=f"NBA/injuries/official/{dt_et}/"))
        if not blobs:
            return set(), None
        latest = blobs[-1]
        df = pd.read_csv(io.BytesIO(b.blob(latest).download_as_bytes()))
        bad = df[df["status"].isin({"Out", "Doubtful", "Questionable"})]
        return {norm_name(p) for p in bad["player"].dropna()}, latest
    except Exception:
        return set(), None


def append_jsonl(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, sort_keys=True) + "\n")
