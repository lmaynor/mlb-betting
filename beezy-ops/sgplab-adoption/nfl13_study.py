#!/usr/bin/env python3
"""NFL-13 — Rain Alt-Ladder Shape Study (WEATHER-ALT-01).

Implements Phase 0 (P0-a, P0-b, P0-c), G1 (mechanism early-exit gate),
G3 (anchored-construction all-era structural witness), and G2/G4 harnesses
per:
  - ``~/workspace/research_notes/sgplab-sweep/REPORT.md`` (Appendix WEATHER-ALT-01)
  - Neon ruling of Dec 29, 2026
    (``~/workspace/beezy/argon-rulings/2026-12-29-sgplab-adoption-build-set-NEON-RULING.md``, Q1)

Read-only with respect to banked sources. Writes ONLY under ``--out`` (and
``data/stadiums.csv`` when regenerating the committed stadium table).
Zero live pricing, S2, or NFL-07 touches.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import math
import random
import re
import sys
import time
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import common_stats  # noqa: E402

# ---- Frozen constants (Neon ruling Dec 29, 2026 + WEATHER-ALT-01) ----------------------

STUDY_ID = "NFL-13"
SPEC_ID = "WEATHER-ALT-01"
START_DATE = "2021-09-01"
END_DATE = "2026-11-26"
ALT_ERA_START = "2023-09-01"
G4_START_DATE = "2024-01-01"

RAIN_AT_KICKOFF_THRESHOLD_IN = 0.04  # >= 0.04" in 2h pre-kickoff (observed or 1d forecast)
RAIN_DURING_GAME_THRESHOLD_IN = 0.10  # >= 0.10" over game window (G1 lookahead context ONLY)
ALT_OFFSETS: tuple[float, ...] = (4.5, 5.5, 6.5, 7.5)
BAND_LINE_TOL = 0.05

OUTDOOR_ROOFS = frozenset({"outdoors", "open"})
G1_ALPHA = 0.05
G1_MIN_CI_LOW = 0.50
G2_MIN_GAMES = 100
G4_MIN_GAMES = 60
PROB_CLIP_EPS = 1e-6

DEFAULT_N_BOOT = 2000
DEFAULT_SEED = 20261229

USER_AGENT = "Beezy Research (beezy.fyi; research@beezy.fyi)"
OPEN_METEO_ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
OPEN_METEO_PREV_RUNS_URL = "https://previous-runs-api.open-meteo.com/v1/forecast"

ET_TZ = ZoneInfo("America/New_York")

DEFAULT_SCHEDULES_PATH = Path.home() / "workspace/beezy/prelec-spike-data/schedules.parquet"
DEFAULT_BP_READER_DIR = Path.home() / "workspace/beezy/bettingpros-library-v1"
DEFAULT_STADIUMS_PATH = _HERE / "data" / "stadiums.csv"
DEFAULT_BESTBOOK_ROLLS_DIR = Path.home() / "workspace/beezy/live-odds-measurement"
DEFAULT_BESTBOOK_EVAL_DIR = Path.home() / "workspace/beezy/bestbook-eval"
DEFAULT_OUT_DIR = _HERE / "out" / "nfl13"

# Canonical NFL team aliases matching w_c2_witness.py conventions.
_NFL_TEAM_ALIASES = {
    "JAC": "JAC",
    "JAX": "JAC",
    "LAR": "LAR",
    "LA": "LAR",
    "WSH": "WAS",
    "WAS": "WAS",
    "OAK": "LV",
    "SD": "LAC",
    "STL": "LAR",
    "ARZ": "ARI",
    "BLT": "BAL",
    "CLV": "CLE",
    "HST": "HOU",
    "GNB": "GB",
    "KAN": "KC",
    "NWE": "NE",
    "NOR": "NO",
    "SFO": "SF",
    "TAM": "TB",
}

# ---- Stadium coordinate table (city-level / venue precision) ---------------------------

# Keyed by nflverse stadium_id (physical venue). International games where nflverse
# left the home team's stadium_id are corrected via GAME_ID_VENUE_OVERRIDES below.
STADIUM_COORDS_BY_ID: dict[str, dict[str, Any]] = {
    "ATL97": {"canonical_stadium": "Mercedes-Benz Stadium", "city": "Atlanta, GA", "country": "US", "lat": 33.7554, "lon": -84.4008, "notes": "retractable roof"},
    "BAL00": {"canonical_stadium": "M&T Bank Stadium", "city": "Baltimore, MD", "country": "US", "lat": 39.2780, "lon": -76.6227, "notes": ""},
    "BOS00": {"canonical_stadium": "Gillette Stadium", "city": "Foxborough, MA", "country": "US", "lat": 42.0909, "lon": -71.2643, "notes": ""},
    "BUF00": {"canonical_stadium": "Highmark Stadium", "city": "Orchard Park, NY", "country": "US", "lat": 42.7738, "lon": -78.7870, "notes": "formerly New Era Field"},
    "CAR00": {"canonical_stadium": "Bank of America Stadium", "city": "Charlotte, NC", "country": "US", "lat": 35.2258, "lon": -80.8528, "notes": ""},
    "CHI98": {"canonical_stadium": "Soldier Field", "city": "Chicago, IL", "country": "US", "lat": 41.8623, "lon": -87.6167, "notes": ""},
    "CIN00": {"canonical_stadium": "Paycor Stadium", "city": "Cincinnati, OH", "country": "US", "lat": 39.0955, "lon": -84.5161, "notes": "formerly Paul Brown Stadium"},
    "CLE00": {"canonical_stadium": "Huntington Bank Field", "city": "Cleveland, OH", "country": "US", "lat": 41.5061, "lon": -81.6995, "notes": "formerly FirstEnergy Stadium"},
    "DAL00": {"canonical_stadium": "AT&T Stadium", "city": "Arlington, TX", "country": "US", "lat": 32.7473, "lon": -97.0945, "notes": "retractable roof"},
    "DEN00": {"canonical_stadium": "Empower Field at Mile High", "city": "Denver, CO", "country": "US", "lat": 39.7439, "lon": -105.0201, "notes": ""},
    "DUB00": {"canonical_stadium": "Croke Park", "city": "Dublin", "country": "IE", "lat": 53.3607, "lon": -6.2512, "notes": "international site override for 2025_04_MIN_PIT"},
    "FRA00": {"canonical_stadium": "Deutsche Bank Park", "city": "Frankfurt", "country": "DE", "lat": 50.0686, "lon": 8.6454, "notes": "international site; retractable roof"},
    "GER00": {"canonical_stadium": "Allianz Arena", "city": "Munich", "country": "DE", "lat": 48.2188, "lon": 11.6247, "notes": "international site"},
    "GNB00": {"canonical_stadium": "Lambeau Field", "city": "Green Bay, WI", "country": "US", "lat": 44.5013, "lon": -88.0622, "notes": ""},
    "HOU00": {"canonical_stadium": "NRG Stadium", "city": "Houston, TX", "country": "US", "lat": 29.6847, "lon": -95.4107, "notes": "retractable roof"},
    "IND00": {"canonical_stadium": "Lucas Oil Stadium", "city": "Indianapolis, IN", "country": "US", "lat": 39.7601, "lon": -86.1639, "notes": "retractable roof"},
    "JAX00": {"canonical_stadium": "EverBank Stadium", "city": "Jacksonville, FL", "country": "US", "lat": 30.3239, "lon": -81.6373, "notes": "formerly TIAA Bank Stadium"},
    "KAN00": {"canonical_stadium": "GEHA Field at Arrowhead Stadium", "city": "Kansas City, MO", "country": "US", "lat": 39.0489, "lon": -94.4839, "notes": ""},
    "LON00": {"canonical_stadium": "Wembley Stadium", "city": "London", "country": "GB", "lat": 51.5560, "lon": -0.2795, "notes": "international site"},
    "LON02": {"canonical_stadium": "Tottenham Hotspur Stadium", "city": "London", "country": "GB", "lat": 51.6042, "lon": -0.0662, "notes": "international site; formerly Tottenham Stadium"},
    "MAD00": {"canonical_stadium": "Santiago Bernabeu Stadium", "city": "Madrid", "country": "ES", "lat": 40.4530, "lon": -3.6883, "notes": "international site override for 2025_11_WAS_MIA; retractable roof marked outdoors in nflverse"},
    "MEX00": {"canonical_stadium": "Estadio Banorte", "city": "Mexico City", "country": "MX", "lat": 19.3029, "lon": -99.1505, "notes": "international site; renamed from Azteca Stadium"},
    "MIA00": {"canonical_stadium": "Hard Rock Stadium", "city": "Miami Gardens, FL", "country": "US", "lat": 25.9580, "lon": -80.2389, "notes": ""},
    "NAS00": {"canonical_stadium": "Nissan Stadium", "city": "Nashville, TN", "country": "US", "lat": 36.1665, "lon": -86.7713, "notes": ""},
    "NYC01": {"canonical_stadium": "MetLife Stadium", "city": "East Rutherford, NJ", "country": "US", "lat": 40.8128, "lon": -74.0742, "notes": ""},
    "PHI00": {"canonical_stadium": "Lincoln Financial Field", "city": "Philadelphia, PA", "country": "US", "lat": 39.9008, "lon": -75.1675, "notes": ""},
    "PHO00": {"canonical_stadium": "State Farm Stadium", "city": "Glendale, AZ", "country": "US", "lat": 33.5276, "lon": -112.2626, "notes": "retractable roof"},
    "PIT00": {"canonical_stadium": "Acrisure Stadium", "city": "Pittsburgh, PA", "country": "US", "lat": 40.4468, "lon": -80.0158, "notes": "formerly Heinz Field"},
    "RIO00": {"canonical_stadium": "Maracana Stadium", "city": "Rio de Janeiro", "country": "BR", "lat": -22.9121, "lon": -43.2302, "notes": "international site"},
    "SAO00": {"canonical_stadium": "Arena Corinthians", "city": "Sao Paulo", "country": "BR", "lat": -23.5453, "lon": -46.4742, "notes": "international site"},
    "SEA00": {"canonical_stadium": "Lumen Field", "city": "Seattle, WA", "country": "US", "lat": 47.5952, "lon": -122.3316, "notes": ""},
    "SFO01": {"canonical_stadium": "Levi's Stadium", "city": "Santa Clara, CA", "country": "US", "lat": 37.4033, "lon": -121.9694, "notes": ""},
    "TAM00": {"canonical_stadium": "Raymond James Stadium", "city": "Tampa, FL", "country": "US", "lat": 27.9759, "lon": -82.5033, "notes": ""},
    "WAS00": {"canonical_stadium": "Northwest Stadium", "city": "Landover, MD", "country": "US", "lat": 38.9076, "lon": -76.8645, "notes": "formerly FedExField"},
}

# Verified nflverse misattributions (Neutral + 09:30 ET international games where nflverse
# retained the home team's stadium_id/stadium or mismatched stadium_id to stadium name).
GAME_ID_VENUE_OVERRIDES: dict[str, str] = {
    "2025_04_MIN_PIT": "DUB00",  # Croke Park, Dublin (nflverse: PIT00 / Acrisure Stadium)
    "2025_05_MIN_CLE": "LON02",  # Tottenham Hotspur Stadium, London (nflverse: CLE00)
    "2025_06_DEN_NYJ": "LON02",  # Tottenham Hotspur Stadium, London (nflverse: NYC01)
    "2025_07_LA_JAX": "LON00",   # Wembley Stadium, London (nflverse: JAX00)
    "2025_11_WAS_MIA": "MAD00",  # Santiago Bernabeu, Madrid (nflverse: MIA00)
    "2026_05_PHI_JAX": "LON02",  # Tottenham Hotspur Stadium, London (nflverse: JAX00 / Tottenham)
}


# ---- Basic helpers ---------------------------------------------------------------------

def normalize_nfl_team(code: Any) -> str:
    if code is None:
        return ""
    if isinstance(code, float) and math.isnan(code):
        return ""
    c = str(code).strip().upper()
    return _NFL_TEAM_ALIASES.get(c, c)


def _to_finite_float(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    try:
        fv = float(val)
    except (TypeError, ValueError):
        return None
    return fv if math.isfinite(fv) else None


def _to_bool_true_mask(series: pd.Series) -> pd.Series:
    if series.dtype == bool:
        return series.fillna(False)
    lowered = series.astype(str).str.strip().str.lower()
    return lowered.isin({"true", "1", "yes", "t"})


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def two_sided_prop_z_test(k1: int, n1: int, k2: int, n2: int) -> dict[str, Any]:
    """Pooled-variance two-sided two-proportion z-test."""
    if n1 <= 0 or n2 <= 0:
        return {"p1": None, "p2": None, "diff": None, "z": None, "p_value": None}
    p1 = k1 / n1
    p2 = k2 / n2
    diff = p1 - p2
    p_pool = (k1 + k2) / (n1 + n2)
    denom = math.sqrt(max(0.0, p_pool * (1.0 - p_pool) * (1.0 / n1 + 1.0 / n2)))
    if denom == 0.0:
        return {"p1": p1, "p2": p2, "diff": diff, "z": 0.0 if diff == 0.0 else math.copysign(math.inf, diff), "p_value": 1.0 if diff == 0.0 else 0.0}
    z = diff / denom
    p_val = math.erfc(abs(z) / math.sqrt(2.0))
    return {"p1": p1, "p2": p2, "diff": diff, "z": z, "p_value": p_val}


def wilson_ci(k: int, n: int, alpha: float = 0.05) -> tuple[float | None, float | None]:
    """Wilson score two-sided (1 - alpha) confidence interval for a proportion."""
    if n <= 0:
        return (None, None)
    # Inverse standard normal for alpha=0.05 (1.959963984540054) or general fallback.
    if abs(alpha - 0.05) < 1e-12:
        z = 1.959963984540054
    elif abs(alpha - 0.01) < 1e-12:
        z = 2.5758293035489004
    elif abs(alpha - 0.10) < 1e-12:
        z = 1.6448536269514722
    else:
        # Bisection on normal CDF for arbitrary alpha.
        target = 1.0 - alpha / 2.0
        lo, hi = 0.0, 10.0
        for _ in range(80):
            mid = 0.5 * (lo + hi)
            if _norm_cdf(mid) < target:
                lo = mid
            else:
                hi = mid
        z = 0.5 * (lo + hi)
    p = k / n
    z2 = z * z
    denom = 1.0 + z2 / n
    center = (p + z2 / (2.0 * n)) / denom
    half = (z / denom) * math.sqrt((p * (1.0 - p) + z2 / (4.0 * n)) / n)
    return (max(0.0, center - half), min(1.0, center + half))


def stratified_cluster_diff_ci(
    vals_a: Sequence[float],
    clusters_a: Sequence[object],
    vals_b: Sequence[float],
    clusters_b: Sequence[object],
    *,
    n_boot: int = DEFAULT_N_BOOT,
    alpha: float = 0.05,
    seed: int = DEFAULT_SEED,
) -> dict[str, Any]:
    """Cluster-bootstrap 95% CI for mean(A) - mean(B), resampling A and B independently."""
    groups_a: dict[str, list[float]] = defaultdict(list)
    all_a: list[float] = []
    for v, c in zip(vals_a, clusters_a):
        fv = _to_finite_float(v)
        if fv is None:
            continue
        groups_a[str(c)].append(fv)
        all_a.append(fv)

    groups_b: dict[str, list[float]] = defaultdict(list)
    all_b: list[float] = []
    for v, c in zip(vals_b, clusters_b):
        fv = _to_finite_float(v)
        if fv is None:
            continue
        groups_b[str(c)].append(fv)
        all_b.append(fv)

    if not all_a or not all_b:
        return {
            "point": None,
            "ci_low": None,
            "ci_high": None,
            "n_clusters_a": len(groups_a),
            "n_clusters_b": len(groups_b),
            "n_boot": n_boot,
            "alpha": alpha,
            "seed": seed,
            "method": "stratified_cluster_bootstrap_diff",
        }

    point = (sum(all_a) / len(all_a)) - (sum(all_b) / len(all_b))
    ga = [groups_a[k] for k in sorted(groups_a)]
    gb = [groups_b[k] for k in sorted(groups_b)]
    na, nb = len(ga), len(gb)
    rng = random.Random(seed)
    boots: list[float] = []
    for _ in range(n_boot):
        sa: list[float] = []
        for idx in rng.choices(range(na), k=na):
            sa.extend(ga[idx])
        sb: list[float] = []
        for idx in rng.choices(range(nb), k=nb):
            sb.extend(gb[idx])
        boots.append((sum(sa) / len(sa)) - (sum(sb) / len(sb)))

    lo_q = 100.0 * (alpha / 2.0)
    hi_q = 100.0 * (1.0 - alpha / 2.0)
    return {
        "point": point,
        "ci_low": common_stats.percentile(boots, lo_q),
        "ci_high": common_stats.percentile(boots, hi_q),
        "n_clusters_a": na,
        "n_clusters_b": nb,
        "n_boot": n_boot,
        "alpha": alpha,
        "seed": seed,
        "method": "stratified_cluster_bootstrap_diff",
    }


def binary_log_loss(p: float, y: float, eps: float = PROB_CLIP_EPS) -> float:
    pc = min(1.0 - eps, max(eps, float(p)))
    return -(y * math.log(pc) + (1.0 - y) * math.log(1.0 - pc))


def power_devig_two_way(p_a: float, p_b: float) -> tuple[float, float] | None:
    """Solve p_a^k + p_b^k = 1 for k > 0; return (p_a^k, p_b^k)."""
    if not (0.0 < p_a < 1.0 and 0.0 < p_b < 1.0):
        return None
    s = p_a + p_b
    if abs(s - 1.0) < 1e-12:
        return (p_a, p_b)
    # f(k) = p_a^k + p_b^k - 1 is strictly decreasing in k.
    lo, hi = 0.01, 50.0
    if (p_a**lo + p_b**lo) < 1.0 or (p_a**hi + p_b**hi) > 1.0:
        return (p_a / s, p_b / s)
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if (p_a**mid + p_b**mid) > 1.0:
            lo = mid
        else:
            hi = mid
    k = 0.5 * (lo + hi)
    return (p_a**k, p_b**k)


# ---- Time & weather window helpers -----------------------------------------------------

def kickoff_et_to_utc(gameday: str | date, gametime: str) -> datetime:
    """Interpret nflverse ``gameday`` + ``gametime`` in America/New_York and convert to UTC."""
    d_str = gameday.isoformat() if isinstance(gameday, date) else str(gameday).strip()[:10]
    t_str = str(gametime).strip()
    parts = t_str.split(":")
    if len(parts) < 2:
        raise ValueError(f"Invalid gametime format: {gametime!r}")
    hh = int(parts[0])
    mm = int(parts[1])
    ss = int(parts[2]) if len(parts) >= 3 else 0
    yr, mo, dy = (int(x) for x in d_str.split("-"))
    local_dt = datetime(yr, mo, dy, hh, mm, ss, tzinfo=ET_TZ)
    return local_dt.astimezone(timezone.utc)


def _floor_hour_utc(dt: datetime) -> datetime:
    dt_u = dt.astimezone(timezone.utc)
    return dt_u.replace(minute=0, second=0, microsecond=0)


def _ceil_hour_utc(dt: datetime) -> datetime:
    floored = _floor_hour_utc(dt)
    if dt.astimezone(timezone.utc) == floored:
        return floored
    return floored + timedelta(hours=1)


def _normalize_hour_key(ts: str) -> str:
    """Normalize an ISO-8601 UTC timestamp string to ``YYYY-MM-DDTHH:00``."""
    s = str(ts).strip().replace("Z", "")
    if "+" in s:
        s = s.split("+", 1)[0]
    return s[:13] + ":00"


def aggregate_rain_windows(
    hourly_times_utc: Sequence[str],
    hourly_precip_in: Sequence[float | None],
    kickoff_utc: datetime,
    *,
    pre_hours: int = 2,
    game_hours: int = 4,
    kickoff_threshold_in: float = RAIN_AT_KICKOFF_THRESHOLD_IN,
    game_threshold_in: float = RAIN_DURING_GAME_THRESHOLD_IN,
) -> dict[str, Any]:
    """Aggregate Open-Meteo hourly precipitation around kickoff.

    Open-Meteo hourly ``precipitation`` at UTC timestamp ``T`` is the total
    accumulation over the preceding hour ``(T - 1h, T]``.

    - **Pre-kickoff window (no lookahead):** sums the ``pre_hours`` (default 2)
      completed hourly bins ending at or before ``floor_hour(kickoff_utc)``.
      For a ``18:00Z`` kickoff, bins are ``17:00Z`` and ``18:00Z`` (covering
      ``16:00..18:00Z``). For a ``21:25Z`` kickoff, bins are ``20:00Z`` and
      ``21:00Z`` (covering ``19:00..21:00Z``), guaranteeing zero post-kickoff rain.
    - **Game window (G1 lookahead context ONLY):** sums the ``game_hours``
      (default 4) hourly bins starting at ``ceil_hour(kickoff_utc) + 1h``.
      For a ``18:00Z`` kickoff, bins are ``19:00, 20:00, 21:00, 22:00Z``
      (covering ``18:00..22:00Z``).
    """
    if len(hourly_times_utc) != len(hourly_precip_in):
        raise ValueError("hourly_times_utc and hourly_precip_in must have equal length")

    lookup: dict[str, float | None] = {}
    for t_raw, v in zip(hourly_times_utc, hourly_precip_in):
        lookup[_normalize_hour_key(t_raw)] = _to_finite_float(v)

    k_floor = _floor_hour_utc(kickoff_utc)
    k_ceil = _ceil_hour_utc(kickoff_utc)

    pre_bins = [(k_floor - timedelta(hours=h)).strftime("%Y-%m-%dT%H:00") for h in range(pre_hours - 1, -1, -1)]
    game_bins = [(k_ceil + timedelta(hours=h)).strftime("%Y-%m-%dT%H:00") for h in range(1, game_hours + 1)]

    pre_vals = [lookup.get(b) for b in pre_bins]
    game_vals = [lookup.get(b) for b in game_bins]

    if all(v is not None for v in pre_vals):
        precip_pre2h = round(sum(float(v) for v in pre_vals if v is not None), 6)
        rain_at_kickoff = precip_pre2h >= kickoff_threshold_in
    else:
        precip_pre2h = None
        rain_at_kickoff = None

    if all(v is not None for v in game_vals):
        precip_game = round(sum(float(v) for v in game_vals if v is not None), 6)
        rain_during_game = precip_game >= game_threshold_in
    else:
        precip_game = None
        rain_during_game = None

    return {
        "precip_pre2h_in": precip_pre2h,
        "pre_bins_utc": pre_bins,
        "pre_bin_values_in": pre_vals,
        "rain_at_kickoff": rain_at_kickoff,
        "precip_game_in": precip_game,
        "game_bins_utc": game_bins,
        "game_bin_values_in": game_vals,
        "rain_during_game": rain_during_game,
    }


def verify_previous_day1_lead(pre_bins_utc: Sequence[str], kickoff_utc: datetime) -> dict[str, Any]:
    """Verify ``precipitation_previous_day1`` forecast init time is >= 24h before kickoff.

    Under Open-Meteo's Previous Model Runs API semantics, ``*_previous_day1`` at
    valid time ``T`` comes from the model run initialized at ``T - 24h``.
    """
    k_utc = kickoff_utc.astimezone(timezone.utc)
    leads: list[float] = []
    init_times: list[str] = []
    for b in pre_bins_utc:
        vt = datetime.strptime(_normalize_hour_key(b), "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc)
        init_t = vt - timedelta(hours=24)
        init_times.append(init_t.isoformat())
        leads.append((k_utc - init_t).total_seconds() / 3600.0)
    min_lead = min(leads) if leads else None
    return {
        "forecast_init_times_utc": init_times,
        "lead_hours": leads,
        "min_lead_hours": min_lead,
        "verified_ge_24h": bool(min_lead is not None and min_lead >= 24.0),
    }


# ---- Stadium table resolution & CSV generation -----------------------------------------

def resolve_physical_stadium_id(game_id: str, stadium_id: Any, stadium_name: Any = None) -> str:
    gid = str(game_id).strip()
    if gid in GAME_ID_VENUE_OVERRIDES:
        return GAME_ID_VENUE_OVERRIDES[gid]
    sid = str(stadium_id).strip() if stadium_id is not None else ""
    sname = str(stadium_name or "").strip().lower()
    if "tottenham" in sname:
        return "LON02"
    if "wembley" in sname:
        return "LON00"
    if sid not in STADIUM_COORDS_BY_ID:
        raise KeyError(f"Unmapped stadium_id={sid!r} (stadium={stadium_name!r}, game_id={gid!r})")
    return sid


def build_stadiums_csv(
    schedules_path: Path = DEFAULT_SCHEDULES_PATH,
    out_csv: Path = DEFAULT_STADIUMS_PATH,
) -> list[dict[str, Any]]:
    """Generate ``data/stadiums.csv`` from schedules + coordinate table."""
    sched = pd.read_parquet(schedules_path)
    s21 = sched[(sched["season"] >= 2021) & (sched["roof"].isin(OUTDOOR_ROOFS))].copy()
    s21["phys_stadium_id"] = [
        resolve_physical_stadium_id(g, sid, sname)
        for g, sid, sname in zip(s21["game_id"], s21["stadium_id"], s21["stadium"])
    ]

    study_span = s21[s21["gameday"].astype(str) <= END_DATE]
    n_study = study_span.groupby("phys_stadium_id").size().to_dict()
    n_all = s21.groupby("phys_stadium_id").size().to_dict()
    roofs_map = s21.groupby("phys_stadium_id")["roof"].apply(lambda sr: ",".join(sorted(set(sr.astype(str))))).to_dict()
    aliases_map = s21.groupby("phys_stadium_id")["stadium"].apply(lambda sr: " | ".join(sorted(set(sr.astype(str))))).to_dict()

    rows: list[dict[str, Any]] = []
    for sid in sorted(n_all.keys()):
        meta = STADIUM_COORDS_BY_ID[sid]
        rows.append({
            "stadium_id": sid,
            "stadium": meta["canonical_stadium"],
            "nflverse_names": aliases_map.get(sid, ""),
            "city": meta["city"],
            "country": meta["country"],
            "lat": f"{meta['lat']:.4f}",
            "lon": f"{meta['lon']:.4f}",
            "roof_class": roofs_map.get(sid, ""),
            "n_games_2021_2026_study": int(n_study.get(sid, 0)),
            "n_games_2021_2026_all": int(n_all.get(sid, 0)),
            "notes": meta["notes"],
        })

    out_csv = Path(out_csv)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "stadium_id", "stadium", "nflverse_names", "city", "country",
        "lat", "lon", "roof_class", "n_games_2021_2026_study",
        "n_games_2021_2026_all", "notes",
    ]
    with out_csv.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    return rows


def load_stadiums_csv(path: Path = DEFAULT_STADIUMS_PATH) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    with Path(path).open("r", encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            sid = row["stadium_id"].strip()
            out[sid] = {
                **row,
                "lat": float(row["lat"]),
                "lon": float(row["lon"]),
            }
    return out


# ---- Open-Meteo client with disk cache & injectable fetcher ----------------------------

def _default_http_get_json(url: str, params: dict[str, Any], headers: dict[str, str]) -> dict[str, Any]:
    import requests  # local import so offline tests don't need requests at import time

    resp = requests.get(url, params=params, headers=headers, timeout=30)
    resp.raise_for_status()
    return resp.json()


class CachedOpenMeteoClient:
    """Disk-cached Open-Meteo HTTP client. Re-runs are fully offline once cached."""

    def __init__(
        self,
        cache_dir: Path,
        fetch_fn: Callable[[str, dict[str, Any], dict[str, str]], dict[str, Any]] | None = None,
        *,
        sleep_s: float = 0.1,
        max_retries: int = 3,
    ) -> None:
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._fetch_fn = fetch_fn if fetch_fn is not None else _default_http_get_json
        self._sleep_s = sleep_s
        self._max_retries = max_retries
        self.cache_hits = 0
        self.cache_misses = 0
        self.n_requests = 0

    def _cache_path(self, tag: str, lat: float, lon: float, start_date: str, end_date: str) -> Path:
        safe_tag = re.sub(r"[^a-zA-Z0-9_-]", "_", tag)
        return self.cache_dir / f"{safe_tag}_{lat:.4f}_{lon:.4f}_{start_date}_{end_date}.json"

    def _fetch_cached(
        self,
        tag: str,
        url: str,
        params: dict[str, Any],
        lat: float,
        lon: float,
        start_date: str,
        end_date: str,
    ) -> dict[str, Any]:
        cpath = self._cache_path(tag, lat, lon, start_date, end_date)
        if cpath.exists():
            self.cache_hits += 1
            return json.loads(cpath.read_text(encoding="utf-8"))

        self.cache_misses += 1
        headers = {"User-Agent": USER_AGENT}
        last_err: Exception | None = None
        for attempt in range(1, self._max_retries + 1):
            try:
                if self.n_requests > 0 and self._sleep_s > 0:
                    time.sleep(self._sleep_s)
                self.n_requests += 1
                data = self._fetch_fn(url, params, headers)
                cpath.write_text(json.dumps(data), encoding="utf-8")
                return data
            except Exception as exc:  # pragma: no cover - transient HTTP retries
                last_err = exc
                if attempt < self._max_retries:
                    time.sleep(1.5 * attempt)
        raise RuntimeError(f"Open-Meteo fetch failed for {tag} {lat},{lon} {start_date}..{end_date}: {last_err}")

    def fetch_archive_hourly_precip(self, lat: float, lon: float, start_date: str, end_date: str) -> dict[str, Any]:
        params = {
            "latitude": round(lat, 4),
            "longitude": round(lon, 4),
            "start_date": start_date,
            "end_date": end_date,
            "hourly": "precipitation",
            "precipitation_unit": "inch",
            "timezone": "UTC",
        }
        return self._fetch_cached("archive_precip", OPEN_METEO_ARCHIVE_URL, params, lat, lon, start_date, end_date)

    def fetch_previous_runs_precip(self, lat: float, lon: float, start_date: str, end_date: str) -> dict[str, Any]:
        params = {
            "latitude": round(lat, 4),
            "longitude": round(lon, 4),
            "start_date": start_date,
            "end_date": end_date,
            "hourly": "precipitation,precipitation_previous_day1",
            "precipitation_unit": "inch",
            "timezone": "UTC",
        }
        return self._fetch_cached("prevruns_precip_d1", OPEN_METEO_PREV_RUNS_URL, params, lat, lon, start_date, end_date)


# ---- BettingPros loading, closing consensus, and P0-a alt census -----------------------

def load_bp_nfl_totals(start_date: str = START_DATE, end_date: str = END_DATE) -> pd.DataFrame:
    if str(DEFAULT_BP_READER_DIR) not in sys.path:
        sys.path.insert(0, str(DEFAULT_BP_READER_DIR))
    from reader import load as bp_load  # noqa: E402

    return bp_load("nfl/games/total", start_date, end_date)


def _filter_bp_sportsbook_rows(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if "is_open" in out.columns:
        out = out[~_to_bool_true_mask(out["is_open"])]
    if "book_kind" in out.columns:
        bk = out["book_kind"].astype(str).str.strip().str.lower()
        out = out[~bk.isin({"open", "consensus"})]
    if "book" in out.columns:
        bn = out["book"].astype(str).str.strip().str.lower()
        out = out[bn != "consensus"]
    return out


_BP_TS_CANDIDATES = (
    "updated_at",
    "captured_at",
    "snapshot_ts",
    "created_at",
    "ts",
    "timestamp",
    "date",
)


def _pick_bp_ts_col(df: pd.DataFrame) -> tuple[str | None, bool]:
    for col in _BP_TS_CANDIDATES:
        if col in df.columns:
            return (col, col == "date")
    return (None, False)


def _parse_bp_timestamps_utc(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, utc=True, errors="coerce")


def _extract_bp_event_keys(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if "away" in out.columns:
        out["_away_norm"] = out["away"].map(normalize_nfl_team)
    elif "away_team" in out.columns:
        out["_away_norm"] = out["away_team"].map(normalize_nfl_team)
    else:
        out["_away_norm"] = ""

    if "home" in out.columns:
        out["_home_norm"] = out["home"].map(normalize_nfl_team)
    elif "home_team" in out.columns:
        out["_home_norm"] = out["home_team"].map(normalize_nfl_team)
    else:
        out["_home_norm"] = ""

    if "date" in out.columns:
        out["_bp_date"] = out["date"].astype(str).str[:10]
    else:
        out["_bp_date"] = ""

    if "event_id" not in out.columns:
        out["event_id"] = out["_bp_date"] + "_" + out["_away_norm"] + "_" + out["_home_norm"]
    return out


def compute_bp_alt_census(
    bp_df: pd.DataFrame,
    *,
    start_date: str = ALT_ERA_START,
    end_date: str = END_DATE,
    offsets: Sequence[float] = ALT_OFFSETS,
    tol: float = BAND_LINE_TOL,
) -> dict[str, Any]:
    """P0-a: Re-derive the BettingPros ``nfl/games/total`` alt-ladder census."""
    if bp_df.empty:
        return {
            "window": f"{start_date}..{end_date}",
            "n_rows_window": 0,
            "n_events_with_main": 0,
            "n_events_with_non_main_rows": 0,
            "n_events_multi_line_any_book": 0,
            "n_events_any_band_rung": 0,
            "n_events_single_band_offset": 0,
            "n_events_partial_band_2_3": 0,
            "n_events_full_alt_band": 0,
            "artifact_event_ids": [],
        }

    df = _extract_bp_event_keys(bp_df)
    df = df[(df["_bp_date"] >= start_date) & (df["_bp_date"] <= end_date)].copy()
    n_rows_window = int(len(df))
    df = _filter_bp_sportsbook_rows(df)
    df["_line"] = pd.to_numeric(df["line"], errors="coerce")
    df = df[df["_line"].notna()].copy()

    has_is_main = "is_main" in df.columns
    if has_is_main:
        df["_is_main"] = _to_bool_true_mask(df["is_main"])
    else:
        df["_is_main"] = True

    n_events_with_main = 0
    n_events_non_main = 0
    n_events_multi_line_any_book = 0
    n_events_any_band_rung = 0
    n_events_single_band_offset = 0
    n_events_partial_2_3 = 0
    n_events_full_band = 0
    artifact_events: list[dict[str, Any]] = []

    book_col = "book" if "book" in df.columns else None
    for ev_id, grp in df.groupby("event_id", sort=True):
        main_grp = grp[grp["_is_main"]]
        if main_grp.empty:
            continue
        n_events_with_main += 1
        if (~grp["_is_main"]).any():
            n_events_non_main += 1

        if book_col is not None:
            per_book_main = main_grp.groupby(book_col)["_line"].median()
            main_line = float(per_book_main.median())
            multi_book = any(bgrp["_line"].nunique() > 1 for _, bgrp in grp.groupby(book_col))
        else:
            main_line = float(main_grp["_line"].median())
            multi_book = grp["_line"].nunique() > 1

        if multi_book:
            n_events_multi_line_any_book += 1

        distinct_lines = sorted(set(float(x) for x in grp["_line"].tolist()))
        hits = [d for d in offsets if any(abs(ln - (main_line - d)) <= tol for ln in distinct_lines)]
        nh = len(hits)
        if nh >= 1:
            n_events_any_band_rung += 1
            if nh == 1:
                n_events_single_band_offset += 1
                artifact_events.append({
                    "event_id": str(ev_id),
                    "date": str(grp["_bp_date"].iloc[0]),
                    "away": str(grp["_away_norm"].iloc[0]),
                    "home": str(grp["_home_norm"].iloc[0]),
                    "main_line": main_line,
                    "distinct_lines": distinct_lines,
                    "matched_offsets": hits,
                    "reason_excluded_g2": "single band-offset line-move artifact, not an alt ladder",
                })
            elif nh < len(offsets):
                n_events_partial_2_3 += 1
            else:
                n_events_full_band += 1

    return {
        "window": f"{start_date}..{end_date}",
        "has_is_main_col": has_is_main,
        "n_rows_window": n_rows_window,
        "n_rows_after_book_filter": int(len(df)),
        "n_events_with_main": n_events_with_main,
        "n_events_with_non_main_rows": n_events_non_main,
        "n_events_multi_line_any_book": n_events_multi_line_any_book,
        "n_events_any_band_rung": n_events_any_band_rung,
        "n_events_single_band_offset": n_events_single_band_offset,
        "n_events_partial_band_2_3": n_events_partial_2_3,
        "n_events_full_alt_band": n_events_full_band,
        "artifact_event_ids": [a["event_id"] for a in artifact_events],
        "artifact_events_sample": artifact_events[:25],
    }


def extract_bp_closing_main_totals(
    bp_df: pd.DataFrame,
    schedules_df: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Compute closing consensus main total per schedule game from BettingPros.

    Exact closing rule:
      1. Drop opening snapshots (``is_open=True`` or ``book_kind='open'``) and
         ``consensus`` pseudo-book rows.
      2. Keep ``is_main=True`` rows (when the column exists).
      3. Choose the finest available timestamp column in precedence order
         (``updated_at, captured_at, snapshot_ts, created_at, ts, timestamp, date``).
         For sub-day timestamps, retain strictly pre-kickoff snapshots (``ts < kickoff_utc``).
         For date-only fallback (``date``), retain rows on or before ``gameday``.
      4. Within each ``(game_id, book)``, keep the latest surviving timestamp and
         take the median line across rows at that timestamp (e.g., over/under share
         the same main line; count non-trivial ties).
      5. Consensus closing main total = median across books of each book's closing main line.
    """
    sched = schedules_df.copy()
    sched["_away_norm"] = sched["away_team"].map(normalize_nfl_team)
    sched["_home_norm"] = sched["home_team"].map(normalize_nfl_team)
    sched["_gameday_str"] = sched["gameday"].astype(str).str[:10]
    sched["_kickoff_dt"] = pd.to_datetime(sched["kickoff_utc"], utc=True)

    # Index schedule games by (away_norm, home_norm) for exact + ±1 day date matching.
    sched_lookup: dict[tuple[str, str, str], dict[str, Any]] = {}
    sched_by_pair: dict[tuple[str, str], list[tuple[date, dict[str, Any]]]] = defaultdict(list)
    for rec in sched.to_dict(orient="records"):
        gd = date.fromisoformat(rec["_gameday_str"])
        key = (rec["_gameday_str"], rec["_away_norm"], rec["_home_norm"])
        sched_lookup[key] = rec
        sched_by_pair[(rec["_away_norm"], rec["_home_norm"])].append((gd, rec))

    if bp_df.empty:
        return (
            pd.DataFrame(),
            {"ts_col_used": None, "date_only_fallback": None, "n_matched_games": 0},
        )

    df = _filter_bp_sportsbook_rows(_extract_bp_event_keys(bp_df))
    n_non_main_dropped = 0
    if "is_main" in df.columns:
        is_main = _to_bool_true_mask(df["is_main"])
        n_non_main_dropped = int((~is_main).sum())
        df = df[is_main].copy()
    df["_line"] = pd.to_numeric(df["line"], errors="coerce")
    df = df[df["_line"].notna()].copy()

    ts_col, date_only = _pick_bp_ts_col(df)
    if ts_col is not None and not date_only:
        df["_ts_utc"] = _parse_bp_timestamps_utc(df[ts_col])
    else:
        df["_ts_utc"] = pd.NaT

    matched_rows: list[dict[str, Any]] = []
    n_exact_match = 0
    n_plusminus1_match = 0
    n_unmatched_events = 0
    n_post_kickoff_dropped = 0
    n_book_line_ties = 0

    book_col = "book" if "book" in df.columns else None
    for _ev_id, grp in df.groupby("event_id", sort=False):
        bdate_str = str(grp["_bp_date"].iloc[0])
        away = str(grp["_away_norm"].iloc[0])
        home = str(grp["_home_norm"].iloc[0])
        srec = sched_lookup.get((bdate_str, away, home))
        if srec is not None:
            n_exact_match += 1
        else:
            # ±1 day fallback for UTC/ET date drift on primetime games.
            try:
                bd = date.fromisoformat(bdate_str)
            except ValueError:
                n_unmatched_events += 1
                continue
            candidates = [r for d, r in sched_by_pair.get((away, home), []) if abs((d - bd).days) <= 1]
            if len(candidates) == 1:
                srec = candidates[0]
                n_plusminus1_match += 1
            else:
                n_unmatched_events += 1
                continue

        k_utc = srec["_kickoff_dt"]
        g = grp
        if ts_col is not None and not date_only:
            valid_ts = g["_ts_utc"].notna()
            if valid_ts.any():
                pre = g[valid_ts & (g["_ts_utc"] < k_utc)]
                n_post_kickoff_dropped += int((valid_ts & (g["_ts_utc"] >= k_utc)).sum())
                g = pre
        elif ts_col == "date":
            g = g[g["_bp_date"] <= srec["_gameday_str"]]

        if g.empty:
            continue

        book_lines: list[float] = []
        if book_col is not None:
            for _bk, bgrp in g.groupby(book_col, sort=False):
                if ts_col is not None and not date_only and bgrp["_ts_utc"].notna().any():
                    last_ts = bgrp["_ts_utc"].max()
                    snap = bgrp[bgrp["_ts_utc"] == last_ts]
                elif ts_col == "date":
                    last_d = bgrp["_bp_date"].max()
                    snap = bgrp[bgrp["_bp_date"] == last_d]
                else:
                    snap = bgrp
                if snap["_line"].nunique() > 1:
                    n_book_line_ties += 1
                book_lines.append(float(snap["_line"].median()))
        else:
            if ts_col is not None and not date_only and g["_ts_utc"].notna().any():
                last_ts = g["_ts_utc"].max()
                snap = g[g["_ts_utc"] == last_ts]
            else:
                snap = g
            book_lines.append(float(snap["_line"].median()))

        if book_lines:
            matched_rows.append({
                "game_id": srec["game_id"],
                "closing_main_total": float(np.median(book_lines)),
                "n_books": len(book_lines),
                "bp_book_lines_min": float(min(book_lines)),
                "bp_book_lines_max": float(max(book_lines)),
                "bp_event_id": str(_ev_id),
            })

    out_df = pd.DataFrame(matched_rows)
    if not out_df.empty:
        # Guard against rare duplicate BP event IDs mapping to the same schedule game_id.
        out_df = (
            out_df.sort_values(["game_id", "n_books"], ascending=[True, False])
            .drop_duplicates(subset=["game_id"], keep="first")
            .reset_index(drop=True)
        )

    stats = {
        "ts_col_used": ts_col,
        "date_only_fallback": bool(date_only),
        "n_non_main_rows_dropped": n_non_main_dropped,
        "n_events_exact_match": n_exact_match,
        "n_events_plusminus1_match": n_plusminus1_match,
        "n_events_unmatched_to_schedule": n_unmatched_events,
        "n_post_kickoff_rows_dropped": n_post_kickoff_dropped,
        "n_book_line_ties_at_last_ts": n_book_line_ties,
        "n_matched_games": int(len(out_df)),
    }
    return (out_df, stats)


# ---- P0-b: BestBook forward-window NFL total alt-ladder scanner ------------------------

def _estimate_main_line_from_quotes(quotes_by_line: Mapping[float, Mapping[str, list[dict[str, Any]]]]) -> float | None:
    """Pick the main line as the line whose quoted probability is closest to 0.50."""
    best_line: float | None = None
    best_dist = math.inf
    lines_sorted = sorted(quotes_by_line.keys())
    if not lines_sorted:
        return None
    median_line = float(np.median(lines_sorted))
    for ln in lines_sorted:
        sides = quotes_by_line[ln]
        probs = [q["prob"] for qs in sides.values() for q in qs if q.get("prob") is not None]
        if not probs:
            continue
        dist = min(abs(p - 0.5) for p in probs)
        if dist < best_dist - 1e-12 or (abs(dist - best_dist) <= 1e-12 and best_line is not None and abs(ln - median_line) < abs(best_line - median_line)):
            best_dist = dist
            best_line = ln
    return best_line


def _select_evenly_spaced(items: Sequence[Path], k: int) -> list[Path]:
    if k <= 0 or len(items) <= k:
        return list(items)
    if k == 1:
        return [items[len(items) // 2]]
    idxs = [round(i * (len(items) - 1) / (k - 1)) for i in range(k)]
    seen: set[int] = set()
    out: list[Path] = []
    for idx in idxs:
        if idx not in seen:
            seen.add(idx)
            out.append(items[idx])
    return out


def scan_bestbook_nfl_totals(
    rolls_dir: Path = DEFAULT_BESTBOOK_ROLLS_DIR,
    eval_dir: Path = DEFAULT_BESTBOOK_EVAL_DIR,
    *,
    mode: str = "sundays-bounded",
    max_rolls_per_sunday: int = 12,
    max_stream_segs: int = 12,
    offsets: Sequence[float] = ALT_OFFSETS,
    tol: float = BAND_LINE_TOL,
) -> dict[str, Any]:
    """P0-b: Scan December 2026 BestBook rolls & stream segments for NFL alt totals."""
    rolls_dir = Path(rolls_dir)
    eval_dir = Path(eval_dir)

    all_gz_rolls = sorted(rolls_dir.glob("bestbook_books.jsonl.*.jsonl.gz")) if rolls_dir.exists() else []
    live_books = rolls_dir / "bestbook_books.jsonl"
    all_stream_segs = sorted(eval_dir.glob("bestbook_stream_seg*.jsonl.gz")) if eval_dir.exists() else []

    if mode == "full":
        selected_rolls = list(all_gz_rolls)
        selected_segs = list(all_stream_segs)
    else:
        # Include all Dec 6 & Dec 12 rolls (1 each in the bank) + bounded slices of
        # Sunday Dec 20 and Sunday Dec 27 rolls covering every December Sunday slate.
        dec06 = [p for p in all_gz_rolls if ".20261206T" in p.name]
        dec12 = [p for p in all_gz_rolls if ".20261212T" in p.name]
        dec20 = [p for p in all_gz_rolls if ".20261220T" in p.name]
        dec27 = [p for p in all_gz_rolls if ".20261227T" in p.name]
        selected_rolls = (
            dec06
            + dec12
            + _select_evenly_spaced(dec20, max_rolls_per_sunday)
            + _select_evenly_spaced(dec27, max_rolls_per_sunday)
        )
        selected_segs = _select_evenly_spaced(all_stream_segs, max_stream_segs)

    # event -> book -> line -> side ('yes'/'no') -> list of compact quote dicts
    events: dict[str, dict[str, dict[float, dict[str, list[dict[str, Any]]]]]] = defaultdict(
        lambda: defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    )
    files_scanned: list[str] = []
    n_lines_scanned = 0
    n_nfl_total_rows = 0

    def _record_quote(ev: str, book: str, line_val: Any, side: str, prob: Any, dec: Any, ts_str: str | None) -> None:
        nonlocal n_nfl_total_rows
        ln = _to_finite_float(line_val)
        if ln is None:
            return
        s = str(side or "").strip().lower()
        if s not in {"yes", "no"}:
            return
        p = _to_finite_float(prob)
        d = _to_finite_float(dec)
        if d is None and p is not None and p > 0:
            d = round(1.0 / p, 6)
        n_nfl_total_rows += 1
        bucket = events[ev][book][ln][s]
        # Keep only the latest quote per (event, book, line, side) to bound memory.
        rec = {"prob": p, "decimal": d, "ts": ts_str}
        if not bucket:
            bucket.append(rec)
        else:
            prev_ts = bucket[0].get("ts") or ""
            if (ts_str or "") >= prev_ts:
                bucket[0] = rec

    def _scan_books_file(path: Path, is_gz: bool) -> None:
        nonlocal n_lines_scanned
        opener = gzip.open if is_gz else open
        with opener(path, "rb") as fh:
            for raw in fh:
                n_lines_scanned += 1
                if b'"nfl:' in raw and b'"total"' in raw and b'"full"' in raw:
                    try:
                        obj = json.loads(raw)
                    except json.JSONDecodeError:
                        continue
                    ev = str(obj.get("bb_event") or "")
                    if not ev.startswith("nfl:") or obj.get("market") != "total" or obj.get("period") != "full":
                        continue
                    book = str(obj.get("book") or "")
                    _record_quote(ev, book, obj.get("line"), obj.get("side"), obj.get("prob"), obj.get("decimal"), obj.get("ts"))
        files_scanned.append(str(path))

    def _scan_stream_file(path: Path) -> None:
        nonlocal n_lines_scanned
        with gzip.open(path, "rb") as fh:
            for raw in fh:
                n_lines_scanned += 1
                if b'"nfl:' in raw and b'"total"' in raw and b'"full"' in raw:
                    try:
                        obj = json.loads(raw)
                    except json.JSONDecodeError:
                        continue
                    recv_utc = obj.get("recv_utc")
                    for ln_obj in obj.get("msg", {}).get("lines", []):
                        ev = str(ln_obj.get("event") or "")
                        if not ev.startswith("nfl:") or ln_obj.get("type") != "total" or ln_obj.get("period") != "full":
                            continue
                        line_val = ln_obj.get("line")
                        for pr in ln_obj.get("prices", []):
                            _record_quote(
                                ev,
                                str(pr.get("book") or ""),
                                line_val,
                                pr.get("side"),
                                pr.get("prob"),
                                pr.get("decimal"),
                                recv_utc,
                            )
        files_scanned.append(str(path))

    for rp in selected_rolls:
        _scan_books_file(rp, is_gz=True)
    if live_books.exists():
        _scan_books_file(live_books, is_gz=False)
    for sp in selected_segs:
        _scan_stream_file(sp)

    # Summarize per NFL event.
    n_multi_line_events = 0
    n_full_band_any_book = 0
    n_full_band_under_priced = 0
    n_full_band_two_sided = 0
    event_summaries: list[dict[str, Any]] = []

    for ev in sorted(events.keys()):
        books = events[ev]
        multi_books = [b for b, qm in books.items() if len(qm) > 1]
        if multi_books:
            n_multi_line_events += 1

        book_main_lines: dict[str, float] = {}
        for b, qm in books.items():
            ml = _estimate_main_line_from_quotes(qm)
            if ml is not None:
                book_main_lines[b] = ml

        consensus_main = float(np.median(list(book_main_lines.values()))) if book_main_lines else None
        full_band_books: list[str] = []
        full_band_under_books: list[str] = []
        full_band_two_sided_books: list[str] = []

        if consensus_main is not None:
            for b, qm in books.items():
                b_lines = sorted(qm.keys())
                matched_all = True
                matched_under = True
                matched_two_sided = True
                for off in offsets:
                    target = consensus_main - off
                    cands = [ln for ln in b_lines if abs(ln - target) <= tol]
                    if not cands:
                        matched_all = False
                        matched_under = False
                        matched_two_sided = False
                        break
                    best_c = min(cands, key=lambda ln: abs(ln - target))
                    has_no = bool(qm[best_c].get("no"))
                    has_yes = bool(qm[best_c].get("yes"))
                    if not has_no:
                        matched_under = False
                    if not (has_no and has_yes):
                        matched_two_sided = False
                if matched_all:
                    full_band_books.append(b)
                if matched_under:
                    full_band_under_books.append(b)
                if matched_two_sided:
                    full_band_two_sided_books.append(b)

        if full_band_books:
            n_full_band_any_book += 1
        if full_band_under_books:
            n_full_band_under_priced += 1
        if full_band_two_sided_books:
            n_full_band_two_sided += 1

        event_summaries.append({
            "bb_event": ev,
            "n_books": len(books),
            "n_books_multi_line": len(multi_books),
            "consensus_main_line": consensus_main,
            "n_books_full_band": len(full_band_books),
            "n_books_full_band_under": len(full_band_under_books),
            "n_books_full_band_two_sided": len(full_band_two_sided_books),
            "sample_books_full_band": sorted(full_band_books)[:6],
        })

    return {
        "scan_mode": mode,
        "rolls_dir": str(rolls_dir),
        "eval_dir": str(eval_dir),
        "n_rolls_available": len(all_gz_rolls),
        "n_rolls_scanned": len(selected_rolls) + (1 if live_books.exists() else 0),
        "n_stream_segs_available": len(all_stream_segs),
        "n_stream_segs_scanned": len(selected_segs),
        "files_scanned": [Path(f).name for f in files_scanned],
        "n_lines_scanned": n_lines_scanned,
        "n_nfl_total_quote_rows": n_nfl_total_rows,
        "n_nfl_events_total": len(events),
        "n_nfl_events_with_multi_line_book": n_multi_line_events,
        "n_nfl_events_with_all_4_band_rungs": n_full_band_any_book,
        "n_nfl_events_with_all_4_band_rungs_under_priced": n_full_band_under_priced,
        "n_nfl_events_with_all_4_band_rungs_two_sided": n_full_band_two_sided,
        "note": (
            "BestBook forward-window coverage spans Dec 2026 only (no 2023-2025 history). "
            "Main line per book is estimated as the line whose quoted probability is closest to 0.50."
        ),
        "events": event_summaries,
    }


# ---- P0-c: Open-Meteo API verification -------------------------------------------------

def verify_open_meteo(client: CachedOpenMeteoClient) -> dict[str, Any]:
    """P0-c: Verify Archive API (2021 & 2026) and Previous Runs API (2024/2025/2026)."""
    # (i) Archive API sample checks in 2021 and 2026
    archive_samples = [
        {"stadium_id": "NYC01", "lat": 40.8128, "lon": -74.0742, "date": "2021-09-12"},
        {"stadium_id": "GNB00", "lat": 44.5013, "lon": -88.0622, "date": "2021-10-24"},
        {"stadium_id": "NYC01", "lat": 40.8128, "lon": -74.0742, "date": "2026-09-13"},
        {"stadium_id": "SEA00", "lat": 47.5952, "lon": -122.3316, "date": "2026-10-18"},
    ]
    archive_results = []
    for sp in archive_samples:
        payload = client.fetch_archive_hourly_precip(sp["lat"], sp["lon"], sp["date"], sp["date"])
        hourly = payload.get("hourly", {})
        times = hourly.get("time", [])
        vals = hourly.get("precipitation", [])
        non_null = sum(1 for v in vals if _to_finite_float(v) is not None)
        archive_results.append({
            **sp,
            "n_hours": len(times),
            "n_non_null": non_null,
            "unit": payload.get("hourly_units", {}).get("precipitation"),
            "sum_precip_in": round(sum(float(v) for v in vals if _to_finite_float(v) is not None), 4),
            "ok": non_null > 0,
        })

    # (ii) Previous Runs API vs Archive API comparison across 2024, 2025, 2026
    prev_samples = [
        {"stadium_id": "NYC01", "lat": 40.8128, "lon": -74.0742, "date": "2024-09-08"},
        {"stadium_id": "SEA00", "lat": 47.5952, "lon": -122.3316, "date": "2024-11-17"},
        {"stadium_id": "SEA00", "lat": 47.5952, "lon": -122.3316, "date": "2025-10-19"},
        {"stadium_id": "LON02", "lat": 51.6042, "lon": -0.0662, "date": "2026-10-11"},
    ]
    prev_results = []
    for sp in prev_samples:
        arch = client.fetch_archive_hourly_precip(sp["lat"], sp["lon"], sp["date"], sp["date"])
        prun = client.fetch_previous_runs_precip(sp["lat"], sp["lon"], sp["date"], sp["date"])
        a_h = arch.get("hourly", {})
        p_h = prun.get("hourly", {})
        a_map = {_normalize_hour_key(t): _to_finite_float(v) for t, v in zip(a_h.get("time", []), a_h.get("precipitation", []))}
        p_times = p_h.get("time", [])
        p_d1 = p_h.get("precipitation_previous_day1", [])
        p_d0 = p_h.get("precipitation", [])
        d1_non_null = sum(1 for v in p_d1 if _to_finite_float(v) is not None)
        diffs: list[float] = []
        n_differ = 0
        sample_rows: list[dict[str, Any]] = []
        for t, v0, vd1 in zip(p_times, p_d0 or [None] * len(p_times), p_d1):
            tk = _normalize_hour_key(t)
            va = a_map.get(tk)
            f_d1 = _to_finite_float(vd1)
            f_d0 = _to_finite_float(v0)
            if va is not None and f_d1 is not None:
                diff = abs(f_d1 - va)
                diffs.append(diff)
                if diff > 1e-6:
                    n_differ += 1
                    if len(sample_rows) < 3:
                        sample_rows.append({"hour_utc": tk, "archive_obs_in": va, "prev_runs_d0_in": f_d0, "prev_runs_d1_in": f_d1})
        if not sample_rows and p_times:
            tk = _normalize_hour_key(p_times[0])
            sample_rows.append({
                "hour_utc": tk,
                "archive_obs_in": a_map.get(tk),
                "prev_runs_d0_in": _to_finite_float(p_d0[0]) if p_d0 else None,
                "prev_runs_d1_in": _to_finite_float(p_d1[0]) if p_d1 else None,
            })
        prev_results.append({
            **sp,
            "d1_exists": d1_non_null > 0,
            "d1_n_non_null": d1_non_null,
            "n_hours_compared": len(diffs),
            "n_hours_differ_from_archive": n_differ,
            "differs_from_archive": n_differ > 0,
            "max_abs_diff_in": round(max(diffs), 6) if diffs else None,
            "mean_abs_diff_in": round(sum(diffs) / len(diffs), 6) if diffs else None,
            "sample_hours": sample_rows,
        })

    # (iii) Archive start coverage probe for precipitation_previous_day1
    probe_dates = ["2023-12-31", "2024-01-01", "2024-01-02", "2024-01-15", "2024-02-01"]
    coverage_probe = []
    earliest_non_null: str | None = None
    for pd_str in probe_dates:
        prun = client.fetch_previous_runs_precip(40.8128, -74.0742, pd_str, pd_str)
        p_d1 = prun.get("hourly", {}).get("precipitation_previous_day1", [])
        nn = sum(1 for v in p_d1 if _to_finite_float(v) is not None)
        coverage_probe.append({"date": pd_str, "d1_n_non_null": nn, "has_data": nn > 0})
        if nn > 0 and earliest_non_null is None:
            earliest_non_null = pd_str

    return {
        "user_agent": USER_AGENT,
        "archive_api_ok": all(r["ok"] for r in archive_results),
        "archive_samples": archive_results,
        "previous_runs_api_url": OPEN_METEO_PREV_RUNS_URL,
        "previous_runs_d1_exists_all": all(r["d1_exists"] for r in prev_results),
        "previous_runs_d1_differs_from_archive_any": any(r["differs_from_archive"] for r in prev_results),
        "previous_runs_samples": prev_results,
        "previous_runs_d1_coverage_probe": coverage_probe,
        "previous_runs_d1_earliest_non_null_probed": earliest_non_null,
        "cache_stats": {
            "hits": client.cache_hits,
            "misses": client.cache_misses,
            "http_requests": client.n_requests,
        },
    }


# ---- Attach weather to schedule population ---------------------------------------------

def attach_observed_weather(
    games_df: pd.DataFrame,
    stadiums: Mapping[str, Mapping[str, Any]],
    client: CachedOpenMeteoClient,
) -> pd.DataFrame:
    """Attach observed Open-Meteo pre-2h and during-game precipitation per game."""
    out = games_df.copy()
    if out.empty:
        for col in ("precip_pre2h_in", "rain_at_kickoff", "precip_game_in", "rain_during_game"):
            out[col] = pd.Series(dtype="object")
        return out

    # Group date ranges by stadium to issue minimal HTTP requests.
    # Pad start/end by ±1 day to cover UTC midnight crossings around late primetime games.
    series_by_stadium: dict[str, tuple[list[str], list[float | None]]] = {}
    for sid, grp in out.groupby("phys_stadium_id", sort=True):
        meta = stadiums[str(sid)]
        min_d = (date.fromisoformat(str(grp["gameday_str"].min())) - timedelta(days=1)).isoformat()
        max_d = (date.fromisoformat(str(grp["gameday_str"].max())) + timedelta(days=1)).isoformat()
        # Keep max_d <= today-ish? Archive API lags ~2-5 days, caller clamps END_DATE=2026-11-26.
        payload = client.fetch_archive_hourly_precip(float(meta["lat"]), float(meta["lon"]), min_d, max_d)
        h = payload.get("hourly", {})
        series_by_stadium[str(sid)] = (h.get("time", []), h.get("precipitation", []))

    pre_in_col: list[float | None] = []
    rain_ko_col: list[bool | None] = []
    game_in_col: list[float | None] = []
    rain_game_col: list[bool | None] = []

    for sid, k_utc in zip(out["phys_stadium_id"], out["kickoff_utc"]):
        times, precips = series_by_stadium[str(sid)]
        k_dt = pd.Timestamp(k_utc).to_pydatetime()
        agg = aggregate_rain_windows(times, precips, k_dt)
        pre_in_col.append(agg["precip_pre2h_in"])
        rain_ko_col.append(agg["rain_at_kickoff"])
        game_in_col.append(agg["precip_game_in"])
        rain_game_col.append(agg["rain_during_game"])

    out["precip_pre2h_in"] = pre_in_col
    out["rain_at_kickoff"] = rain_ko_col
    out["precip_game_in"] = game_in_col
    out["rain_during_game"] = rain_game_col
    return out


# ---- G1: Mechanism Gate (early exit) ---------------------------------------------------

def evaluate_g1(
    df: pd.DataFrame,
    *,
    alpha: float = G1_ALPHA,
    min_ci_low: float = G1_MIN_CI_LOW,
    n_boot: int = DEFAULT_N_BOOT,
    seed: int = DEFAULT_SEED,
) -> dict[str, Any]:
    """Evaluate G1: main-total under rate in rain-at-kickoff vs dry outdoor games."""
    req_cols = {"game_id", "final_total", "closing_main_total", "rain_at_kickoff"}
    missing = req_cols - set(df.columns)
    if missing:
        raise ValueError(f"G1 input missing columns: {sorted(missing)}")

    work = df.dropna(subset=["final_total", "closing_main_total", "rain_at_kickoff"]).copy()
    work["final_total"] = work["final_total"].astype(float)
    work["closing_main_total"] = work["closing_main_total"].astype(float)
    work["rain_at_kickoff"] = work["rain_at_kickoff"].astype(bool)

    n_total = int(len(work))
    is_push = work["final_total"] == work["closing_main_total"]
    n_pushes = int(is_push.sum())
    decided = work[~is_push].copy()
    decided["y_under"] = (decided["final_total"] < decided["closing_main_total"]).astype(float)

    def _group_stats(sub: pd.DataFrame, boot_seed: int) -> dict[str, Any]:
        n = int(len(sub))
        k = int(sub["y_under"].sum()) if n > 0 else 0
        rate = (k / n) if n > 0 else None
        w_lo, w_hi = wilson_ci(k, n, alpha=alpha)
        boot = common_stats.clustered_bootstrap_ci(
            sub["y_under"].tolist(), sub["game_id"].tolist(), n_boot=n_boot, alpha=alpha, seed=boot_seed
        )
        return {
            "n_decided": n,
            "n_under": k,
            "under_rate": rate,
            "wilson_ci_low": w_lo,
            "wilson_ci_high": w_hi,
            "bootstrap_ci_low": boot["ci_low"],
            "bootstrap_ci_high": boot["ci_high"],
        }

    rain_df = decided[decided["rain_at_kickoff"]]
    dry_df = decided[~decided["rain_at_kickoff"]]
    rain_stats = _group_stats(rain_df, seed)
    dry_stats = _group_stats(dry_df, seed + 1)

    ztest = two_sided_prop_z_test(
        rain_stats["n_under"], rain_stats["n_decided"],
        dry_stats["n_under"], dry_stats["n_decided"],
    )

    p_rain = rain_stats["under_rate"]
    p_dry = dry_stats["under_rate"]
    p_val = ztest["p_value"]
    ci_low = rain_stats["wilson_ci_low"]

    cond_p = bool(p_val is not None and p_val <= alpha)
    cond_dir = bool(p_rain is not None and p_dry is not None and p_rain > p_dry)
    cond_ci = bool(ci_low is not None and ci_low > min_ci_low)
    passed = cond_p and cond_dir and cond_ci

    # Lookahead context ONLY: rain during game (>= 0.10"). Never qualifies G2/G3!
    lookahead_context: dict[str, Any] = {
        "label": "LOOKAHEAD_CONTEXT_ONLY — never qualifies G2, G3, or any pricing proposal",
        "threshold_in": RAIN_DURING_GAME_THRESHOLD_IN,
    }
    if "rain_during_game" in decided.columns:
        ld = decided.dropna(subset=["rain_during_game"]).copy()
        ld["rain_during_game"] = ld["rain_during_game"].astype(bool)
        lr = ld[ld["rain_during_game"]]
        ldry = ld[~ld["rain_during_game"]]
        lookahead_context["rain_during_game"] = _group_stats(lr, seed + 2)
        lookahead_context["dry_during_game"] = _group_stats(ldry, seed + 3)
        lookahead_context["two_prop_test"] = two_sided_prop_z_test(
            lookahead_context["rain_during_game"]["n_under"],
            lookahead_context["rain_during_game"]["n_decided"],
            lookahead_context["dry_during_game"]["n_under"],
            lookahead_context["dry_during_game"]["n_decided"],
        )

    # Descriptive era split (pre-2023 vs 2023+).
    eras: dict[str, Any] = {}
    if "gameday_str" in decided.columns:
        pre = decided[decided["gameday_str"] < ALT_ERA_START]
        post = decided[decided["gameday_str"] >= ALT_ERA_START]
        for label, esub in (("pre_2023", pre), ("2023_plus", post)):
            er = esub[esub["rain_at_kickoff"]]
            ed = esub[~esub["rain_at_kickoff"]]
            eras[label] = {
                "rain_at_kickoff": _group_stats(er, seed + 10),
                "dry_outdoor": _group_stats(ed, seed + 11),
            }

    return {
        "verdict": "PASS" if passed else "LANE_CLOSED_G1_FAIL",
        "passed": passed,
        "criteria": {
            "two_sided_p_le_0_05": cond_p,
            "rain_rate_gt_dry_rate": cond_dir,
            "rain_95_ci_low_gt_0_50": cond_ci,
            "ci_method": "wilson_score_95",
        },
        "n_total_with_close_and_weather": n_total,
        "n_pushes_excluded": n_pushes,
        "n_decided": int(len(decided)),
        "rain_at_kickoff_threshold_in": RAIN_AT_KICKOFF_THRESHOLD_IN,
        "rain_at_kickoff": rain_stats,
        "dry_outdoor": dry_stats,
        "two_prop_z_test": ztest,
        "eras": eras,
        "lookahead_context": lookahead_context,
    }


# ---- G3: Anchored-Construction Gate (all-era structural witness) -----------------------

def compute_anchored_probs(
    residuals: Sequence[float],
    offsets: Sequence[float] = ALT_OFFSETS,
) -> dict[float, dict[str, Any]]:
    """Empirical CDF of residuals ``r = final_total - closing_main_total`` at ``-offset``.

    Continuity convention:
      - Primary ``anchored_p = P(r < -offset)`` (strict ``<``, matching the rung
        win rule ``final_total < rung_line`` where ``rung_line = main - offset``).
      - Mid-continuity diagnostic ``anchored_p_mid = P(r < -offset) + 0.5 * P(r == -offset)``
        reported alongside to expose exact-boundary mass when consensus median main
        is a half-point line.
    """
    arr = np.asarray([float(x) for x in residuals if _to_finite_float(x) is not None], dtype=float)
    n = int(len(arr))
    out: dict[float, dict[str, Any]] = {}
    for d in offsets:
        if n == 0:
            out[float(d)] = {"anchored_p": None, "anchored_p_mid": None, "n_lt": 0, "n_eq": 0, "n_residuals": 0}
            continue
        n_lt = int((arr < -d).sum())
        n_eq = int((arr == -d).sum())
        out[float(d)] = {
            "anchored_p": n_lt / n,
            "anchored_p_mid": (n_lt + 0.5 * n_eq) / n,
            "n_lt": n_lt,
            "n_eq": n_eq,
            "n_residuals": n,
        }
    return out


def grade_rung_under(final_total: float, rung_line: float) -> float | None:
    """Under at rung line L wins iff ``final_total < L``. Exact tie (only possible if
    consensus median closing main is a half-point line) returns ``None`` (push)."""
    if final_total < rung_line:
        return 1.0
    if final_total > rung_line:
        return 0.0
    return None


def evaluate_g3(
    df: pd.DataFrame,
    *,
    offsets: Sequence[float] = ALT_OFFSETS,
    alt_takeable_prices: Mapping[tuple[str, float], float] | None = None,
    g2_result: Mapping[str, Any] | None = None,
    n_boot: int = DEFAULT_N_BOOT,
    seed: int = DEFAULT_SEED,
) -> dict[str, Any]:
    """Evaluate G3 anchored-construction gate across the full G1 outdoor population."""
    work = df.dropna(subset=["final_total", "closing_main_total", "rain_at_kickoff"]).copy()
    work["final_total"] = work["final_total"].astype(float)
    work["closing_main_total"] = work["closing_main_total"].astype(float)
    work["rain_at_kickoff"] = work["rain_at_kickoff"].astype(bool)
    work["residual"] = work["final_total"] - work["closing_main_total"]

    residuals = work["residual"].tolist()
    anc_map = compute_anchored_probs(residuals, offsets=offsets)
    has_alt_prices = bool(alt_takeable_prices)

    per_rung: dict[str, Any] = {}
    pooled_rain_bias: list[float] = []
    pooled_rain_clusters: list[str] = []
    pooled_rain_ll: list[float] = []
    pooled_dry_bias: list[float] = []
    pooled_dry_clusters: list[str] = []
    pooled_dry_ll: list[float] = []
    pooled_rain_y: list[float] = []
    pooled_dry_y: list[float] = []
    pooled_roi_rain: list[float] = []
    pooled_roi_clusters: list[str] = []
    total_pushes = 0

    # Also compute leave-one-out rain bias diagnostic (no in-sample residual optimism).
    res_arr = np.asarray(residuals, dtype=float)
    n_res_all = len(res_arr)

    for idx_off, d in enumerate(offsets):
        d_f = float(d)
        ap = anc_map[d_f]["anchored_p"]
        n_lt_all = anc_map[d_f]["n_lt"]

        r_bias: list[float] = []
        r_clust: list[str] = []
        r_ll: list[float] = []
        r_y: list[float] = []
        r_loo_bias: list[float] = []
        d_bias: list[float] = []
        d_clust: list[str] = []
        d_ll: list[float] = []
        d_y: list[float] = []
        r_roi: list[float] = []
        r_roi_clust: list[str] = []
        n_pushes_rung = 0

        for rec in work.to_dict(orient="records"):
            gid = str(rec["game_id"])
            ft = float(rec["final_total"])
            mt = float(rec["closing_main_total"])
            rung_line = mt - d_f
            y = grade_rung_under(ft, rung_line)
            if y is None:
                n_pushes_rung += 1
                total_pushes += 1
                continue
            bias = float(ap) - y
            ll = binary_log_loss(float(ap), y)
            loo_ap = (n_lt_all - (1 if (ft - mt) < -d_f else 0)) / (n_res_all - 1) if n_res_all > 1 else float(ap)
            if rec["rain_at_kickoff"]:
                r_bias.append(bias)
                r_clust.append(gid)
                r_ll.append(ll)
                r_y.append(y)
                r_loo_bias.append(loo_ap - y)
                pooled_rain_bias.append(bias)
                pooled_rain_clusters.append(gid)
                pooled_rain_ll.append(ll)
                pooled_rain_y.append(y)
                if alt_takeable_prices and (gid, d_f) in alt_takeable_prices:
                    dec_p = float(alt_takeable_prices[(gid, d_f)])
                    # Unit-matched implied ROI%: -100 * (anchored_p - y) * D
                    imp_roi = -100.0 * bias * dec_p
                    r_roi.append(imp_roi)
                    r_roi_clust.append(gid)
                    pooled_roi_rain.append(imp_roi)
                    pooled_roi_clusters.append(gid)
            else:
                d_bias.append(bias)
                d_clust.append(gid)
                d_ll.append(ll)
                d_y.append(y)
                pooled_dry_bias.append(bias)
                pooled_dry_clusters.append(gid)
                pooled_dry_ll.append(ll)
                pooled_dry_y.append(y)

        rain_bias_ci = common_stats.clustered_bootstrap_ci(r_bias, r_clust, n_boot=n_boot, seed=seed + 100 + idx_off)
        dry_bias_ci = common_stats.clustered_bootstrap_ci(d_bias, d_clust, n_boot=n_boot, seed=seed + 200 + idx_off)
        diff_ci = stratified_cluster_diff_ci(r_bias, r_clust, d_bias, d_clust, n_boot=n_boot, seed=seed + 300 + idx_off)
        rain_ll_ci = common_stats.clustered_bootstrap_ci(r_ll, r_clust, n_boot=n_boot, seed=seed + 400 + idx_off)
        dry_ll_ci = common_stats.clustered_bootstrap_ci(d_ll, d_clust, n_boot=n_boot, seed=seed + 500 + idx_off)

        if r_roi:
            roi_block: dict[str, Any] = {
                "status": "COMPUTED_FROM_MARKET_PRICES",
                "n_priced": len(r_roi),
                "mean_implied_roi_pct": common_stats.mean(r_roi),
                "bootstrap_ci": common_stats.clustered_bootstrap_ci(r_roi, r_roi_clust, n_boot=n_boot, seed=seed + 600 + idx_off),
            }
        else:
            roi_block = {
                "status": "NOT_COMPUTABLE_NO_ALT_PRICES",
                "n_priced": 0,
                "mean_implied_roi_pct": None,
            }

        per_rung[f"-{d_f:.1f}"] = {
            "offset": d_f,
            "anchored_p": ap,
            "anchored_p_mid": anc_map[d_f]["anchored_p_mid"],
            "n_residual_eq_neg_offset": anc_map[d_f]["n_eq"],
            "n_pushes_excluded": n_pushes_rung,
            "rain_at_kickoff": {
                "n_graded": len(r_bias),
                "realized_under_rate": common_stats.mean(r_y),
                "mean_bias": rain_bias_ci["point"],
                "mean_bias_pp": rain_bias_ci["point"] * 100.0 if rain_bias_ci["point"] is not None else None,
                "bias_ci_95": [rain_bias_ci["ci_low"], rain_bias_ci["ci_high"]],
                "loo_mean_bias": common_stats.mean(r_loo_bias),
                "mean_log_loss": rain_ll_ci["point"],
                "log_loss_ci_95": [rain_ll_ci["ci_low"], rain_ll_ci["ci_high"]],
            },
            "dry_outdoor": {
                "n_graded": len(d_bias),
                "realized_under_rate": common_stats.mean(d_y),
                "mean_bias": dry_bias_ci["point"],
                "mean_bias_pp": dry_bias_ci["point"] * 100.0 if dry_bias_ci["point"] is not None else None,
                "bias_ci_95": [dry_bias_ci["ci_low"], dry_bias_ci["ci_high"]],
                "mean_log_loss": dry_ll_ci["point"],
                "log_loss_ci_95": [dry_ll_ci["ci_low"], dry_ll_ci["ci_high"]],
            },
            "rain_minus_dry_bias": {
                "diff": diff_ci["point"],
                "diff_pp": diff_ci["point"] * 100.0 if diff_ci["point"] is not None else None,
                "ci_95": [diff_ci["ci_low"], diff_ci["ci_high"]],
            },
            "implied_roi_conversion": roi_block,
        }

    p_rain_bias_ci = common_stats.clustered_bootstrap_ci(pooled_rain_bias, pooled_rain_clusters, n_boot=n_boot, seed=seed + 700)
    p_dry_bias_ci = common_stats.clustered_bootstrap_ci(pooled_dry_bias, pooled_dry_clusters, n_boot=n_boot, seed=seed + 701)
    p_diff_ci = stratified_cluster_diff_ci(pooled_rain_bias, pooled_rain_clusters, pooled_dry_bias, pooled_dry_clusters, n_boot=n_boot, seed=seed + 702)
    p_rain_ll_ci = common_stats.clustered_bootstrap_ci(pooled_rain_ll, pooled_rain_clusters, n_boot=n_boot, seed=seed + 703)
    p_dry_ll_ci = common_stats.clustered_bootstrap_ci(pooled_dry_ll, pooled_dry_clusters, n_boot=n_boot, seed=seed + 704)

    if pooled_roi_rain:
        pooled_roi_block: dict[str, Any] = {
            "status": "COMPUTED_FROM_MARKET_PRICES",
            "n_priced_obs": len(pooled_roi_rain),
            "mean_implied_roi_pct": common_stats.mean(pooled_roi_rain),
            "bootstrap_ci": common_stats.clustered_bootstrap_ci(pooled_roi_rain, pooled_roi_clusters, n_boot=n_boot, seed=seed + 705),
        }
    else:
        pooled_roi_block = {
            "status": "NOT_COMPUTABLE_NO_ALT_PRICES",
            "n_priced_obs": 0,
            "mean_implied_roi_pct": None,
        }

    # Ruling 1(a): "at least half the G2 edge" comparison (NOT_EVALUABLE when G2 is UNDERPOWERED).
    if g2_result is None or g2_result.get("label") in {"UNDERPOWERED", "NOT_RUN_G1_FAIL", None}:
        half_g2_check: dict[str, Any] = {
            "status": "NOT_EVALUABLE",
            "reason": "G2 is UNDERPOWERED or has no takeable-price alt sample",
        }
    elif pooled_roi_block["mean_implied_roi_pct"] is None or g2_result.get("pooled_roi_pct") is None:
        half_g2_check = {
            "status": "NOT_EVALUABLE",
            "reason": "Missing unit-matched takeable-price ROI for G3 or G2",
        }
    else:
        g2_edge = float(g2_result["pooled_roi_pct"])
        g3_edge = float(pooled_roi_block["mean_implied_roi_pct"])
        same_dir = (g2_edge > 0 and g3_edge > 0) or (g2_edge < 0 and g3_edge < 0)
        clears_half = same_dir and abs(g3_edge) >= 0.5 * abs(g2_edge)
        half_g2_check = {
            "status": "EVALUATED",
            "g2_pooled_roi_pct": g2_edge,
            "g3_pooled_implied_roi_pct": g3_edge,
            "same_direction": same_dir,
            "clears_half_g2_edge": clears_half,
        }

    return {
        "status": "RUN",
        "continuity_convention": (
            "Primary anchored_p = P(residual < -offset) matching strict under win rule "
            "(final_total < rung_line). Diagnostic anchored_p_mid = P(r < -d) + 0.5 * P(r == -d) "
            "reported per rung. Bias = anchored_p - y_under_rung (negative bias means the anchored "
            "shape underprices rain unders)."
        ),
        "n_population_games": n_res_all,
        "residual_summary": {
            "mean": float(np.mean(res_arr)) if n_res_all else None,
            "std": float(np.std(res_arr, ddof=1)) if n_res_all > 1 else None,
            "median": float(np.median(res_arr)) if n_res_all else None,
            "p10": common_stats.percentile(residuals, 10.0),
            "p25": common_stats.percentile(residuals, 25.0),
            "p75": common_stats.percentile(residuals, 75.0),
            "p90": common_stats.percentile(residuals, 90.0),
        },
        "total_pushes_excluded": total_pushes,
        "has_alt_prices_for_roi_conversion": has_alt_prices,
        "per_rung": per_rung,
        "pooled": {
            "rain_at_kickoff": {
                "n_obs": p_rain_bias_ci["n_obs"],
                "n_games": p_rain_bias_ci["n_clusters"],
                "realized_under_rate": common_stats.mean(pooled_rain_y),
                "mean_bias": p_rain_bias_ci["point"],
                "mean_bias_pp": p_rain_bias_ci["point"] * 100.0 if p_rain_bias_ci["point"] is not None else None,
                "bias_ci_95": [p_rain_bias_ci["ci_low"], p_rain_bias_ci["ci_high"]],
                "mean_log_loss": p_rain_ll_ci["point"],
                "log_loss_ci_95": [p_rain_ll_ci["ci_low"], p_rain_ll_ci["ci_high"]],
            },
            "dry_outdoor": {
                "n_obs": p_dry_bias_ci["n_obs"],
                "n_games": p_dry_bias_ci["n_clusters"],
                "realized_under_rate": common_stats.mean(pooled_dry_y),
                "mean_bias": p_dry_bias_ci["point"],
                "mean_bias_pp": p_dry_bias_ci["point"] * 100.0 if p_dry_bias_ci["point"] is not None else None,
                "bias_ci_95": [p_dry_bias_ci["ci_low"], p_dry_bias_ci["ci_high"]],
                "mean_log_loss": p_dry_ll_ci["point"],
                "log_loss_ci_95": [p_dry_ll_ci["ci_low"], p_dry_ll_ci["ci_high"]],
            },
            "rain_minus_dry_bias": {
                "diff": p_diff_ci["point"],
                "diff_pp": p_diff_ci["point"] * 100.0 if p_diff_ci["point"] is not None else None,
                "ci_95": [p_diff_ci["ci_low"], p_diff_ci["ci_high"]],
            },
            "implied_roi_conversion": pooled_roi_block,
        },
        "half_g2_edge_comparison": half_g2_check,
        "passive_watch_item_note": (
            "PASSIVE_SHADOW_WATCH_2027"
            if (p_diff_ci["ci_low"] is not None and p_diff_ci["ci_high"] is not None and (p_diff_ci["ci_low"] > 0 or p_diff_ci["ci_high"] < 0))
            else "NO_CLEAN_RAIN_VS_DRY_BIAS_SIGNAL"
        ),
    }


# ---- G2 & G4 Harnesses -----------------------------------------------------------------

def _roi_t_pvalue(values: Sequence[float]) -> float | None:
    """Two-sided normal-approx p-value for H0: mean(values) == 0."""
    xs = [float(v) for v in values if _to_finite_float(v) is not None]
    n = len(xs)
    if n < 2:
        return None
    mu = sum(xs) / n
    var = sum((x - mu) ** 2 for x in xs) / (n - 1)
    if var <= 0.0:
        return 1.0 if mu == 0.0 else 0.0
    se = math.sqrt(var / n)
    z = mu / se
    return math.erfc(abs(z) / math.sqrt(2.0))


def evaluate_alt_roi_gate(
    bets: Sequence[Mapping[str, Any]],
    *,
    gate_name: str,
    min_games: int,
    underpowered_label: str,
    excluded_artifact_events: Sequence[str] = (),
    offsets: Sequence[float] = ALT_OFFSETS,
    n_boot: int = DEFAULT_N_BOOT,
    seed: int = DEFAULT_SEED,
) -> dict[str, Any]:
    """Shared harness for G2 (observed rain) and G4 (1-day-lead forecast rain).

    Each item in ``bets`` expects:
      - ``game_id`` (str)
      - ``offset`` (float in {4.5, 5.5, 6.5, 7.5})
      - ``y_under`` (1.0 / 0.0; pushes excluded or None)
      - ``takeable_decimal`` (float > 1.0)
      - optional ``closing_decimal`` (float > 1.0)
      - optional ``market_p_under_raw`` & ``market_p_over_raw`` (for de-vigged LL witness)
      - optional ``model_p_under`` (anchored or candidate prob for paired LL witness)
      - optional ``forecast_lead_hours`` (for G4 verification)
    """
    excluded_set = set(excluded_artifact_events)
    valid: list[dict[str, Any]] = []
    n_excluded_artifacts = 0
    n_pushes = 0
    n_bad_price = 0
    n_lead_failed = 0

    for b in bets:
        gid = str(b.get("game_id", ""))
        if gid in excluded_set:
            n_excluded_artifacts += 1
            continue
        if gate_name == "G4":
            lh = _to_finite_float(b.get("forecast_lead_hours"))
            if lh is None or lh < 24.0:
                n_lead_failed += 1
                continue
        y = b.get("y_under")
        if y is None:
            n_pushes += 1
            continue
        y_f = float(y)
        dec = _to_finite_float(b.get("takeable_decimal"))
        if dec is None or dec <= 1.0:
            n_bad_price += 1
            continue
        profit = (dec - 1.0) if y_f == 1.0 else -1.0
        cl_dec = _to_finite_float(b.get("closing_decimal"))
        cl_profit = ((cl_dec - 1.0) if y_f == 1.0 else -1.0) if (cl_dec is not None and cl_dec > 1.0) else None
        # Paired de-vigged log-loss gain = LL(market_devig) - LL(model)
        ll_gain = None
        mp_u = _to_finite_float(b.get("market_p_under_raw"))
        mp_o = _to_finite_float(b.get("market_p_over_raw"))
        mod_p = _to_finite_float(b.get("model_p_under"))
        if mp_u is not None and mp_o is not None and mod_p is not None:
            dv = power_devig_two_way(mp_u, mp_o)
            if dv is not None:
                ll_gain = binary_log_loss(dv[0], y_f) - binary_log_loss(mod_p, y_f)
        valid.append({
            "game_id": gid,
            "offset": float(b["offset"]),
            "y_under": y_f,
            "profit": profit,
            "closing_profit": cl_profit,
            "ll_gain": ll_gain,
        })

    # Flat-to-risk per game cluster: each game carries total stake 1.0 split equally across rungs.
    by_game: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in valid:
        by_game[row["game_id"]].append(row)

    n_games = len(by_game)
    game_ids_sorted = sorted(by_game.keys())
    game_rois = [100.0 * (sum(r["profit"] for r in by_game[g]) / len(by_game[g])) for g in game_ids_sorted]
    game_close_rois = [
        100.0 * (sum(r["closing_profit"] for r in by_game[g] if r["closing_profit"] is not None) /
                 sum(1 for r in by_game[g] if r["closing_profit"] is not None))
        for g in game_ids_sorted
        if any(r["closing_profit"] is not None for r in by_game[g])
    ]
    game_ll_gains = [
        sum(r["ll_gain"] for r in by_game[g] if r["ll_gain"] is not None) /
        sum(1 for r in by_game[g] if r["ll_gain"] is not None)
        for g in game_ids_sorted
        if any(r["ll_gain"] is not None for r in by_game[g])
    ]
    game_ll_ids = [g for g in game_ids_sorted if any(r["ll_gain"] is not None for r in by_game[g])]

    pooled_roi_ci = common_stats.clustered_bootstrap_ci(game_rois, game_ids_sorted, n_boot=n_boot, seed=seed + 800)
    close_ids = [g for g in game_ids_sorted if any(r["closing_profit"] is not None for r in by_game[g])]
    closing_roi_ci = common_stats.clustered_bootstrap_ci(game_close_rois, close_ids, n_boot=n_boot, seed=seed + 801)
    ll_gain_ci = common_stats.clustered_bootstrap_ci(game_ll_gains, game_ll_ids, n_boot=n_boot, seed=seed + 802)

    # Per-rung ROI and Holm-Bonferroni (M=4) across the 4 rungs.
    per_rung_raw_p: dict[str, float | None] = {}
    per_rung_summary: dict[str, Any] = {}
    for idx_off, d in enumerate(offsets):
        d_f = float(d)
        r_key = f"-{d_f:.1f}"
        sub = [r for r in valid if abs(r["offset"] - d_f) < 1e-6]
        vals = [100.0 * r["profit"] for r in sub]
        clusts = [r["game_id"] for r in sub]
        ci = common_stats.clustered_bootstrap_ci(vals, clusts, n_boot=n_boot, seed=seed + 810 + idx_off)
        pv = _roi_t_pvalue(vals) if n_games >= min_games else None
        per_rung_raw_p[r_key] = pv
        per_rung_summary[r_key] = {
            "n_games": len(set(clusts)),
            "roi_pct": ci["point"],
            "ci_95": [ci["ci_low"], ci["ci_high"]],
            "p_raw": pv,
        }

    holm = common_stats.holm_bonferroni(per_rung_raw_p, alpha=0.05)
    for r_key, hres in holm.items():
        per_rung_summary[r_key]["holm_m4"] = hres

    if n_games < min_games:
        label = underpowered_label
        status = underpowered_label
    else:
        roi_pass = bool(pooled_roi_ci["ci_low"] is not None and pooled_roi_ci["ci_low"] > 0.0)
        ll_pass = bool(ll_gain_ci["ci_low"] is not None and ll_gain_ci["ci_low"] > 0.0)
        if gate_name == "G2":
            if roi_pass and ll_pass:
                label = "PASS_DUAL_GATE"
                status = "QUALIFIES_FOR_SHADOW_PRICING_PROPOSAL_TO_NEON_LUC_PENDING_G3"
            else:
                label = "FAIL"
                status = "LANE_CLOSED_G2_FAIL"
        else:
            label = "PASS" if roi_pass else "FAIL"
            status = "G4_PASS_PENDING_REVIEW" if roi_pass else "G4_FAIL"

    return {
        "gate": gate_name,
        "label": label,
        "status": status,
        "min_games_floor": min_games,
        "n_graded_games": n_games,
        "n_graded_rung_bets": len(valid),
        "n_excluded_bp_artifact_rows": n_excluded_artifacts,
        "bp_artifact_exclusion_reason": (
            "13 BettingPros single band-offset rows are line-move artifacts, NOT an alt ladder"
            if excluded_artifact_events
            else "none provided"
        ),
        "n_pushes_excluded": n_pushes,
        "n_bad_price_excluded": n_bad_price,
        "n_lead_time_lt_24h_excluded": n_lead_failed,
        "pooled_roi_pct": pooled_roi_ci["point"] if n_games >= min_games else None,
        "pooled_roi_ci_95": [pooled_roi_ci["ci_low"], pooled_roi_ci["ci_high"]] if n_games >= min_games else None,
        "closing_price_witness": {
            "n_games": len(close_ids),
            "closing_roi_pct": closing_roi_ci["point"] if n_games >= min_games else None,
            "closing_roi_ci_95": [closing_roi_ci["ci_low"], closing_roi_ci["ci_high"]] if n_games >= min_games else None,
        },
        "paired_devigged_ll_witness": {
            "status": "COMPUTED" if game_ll_ids else "NOT_COMPUTABLE_NO_TWO_SIDED_ALT_PRICES",
            "n_games": len(game_ll_ids),
            "mean_ll_gain": ll_gain_ci["point"] if n_games >= min_games else None,
            "ll_gain_ci_95": [ll_gain_ci["ci_low"], ll_gain_ci["ci_high"]] if n_games >= min_games else None,
        },
        "per_rung": per_rung_summary,
    }


# ---- Schedule loading & exclusion accounting -------------------------------------------

def load_outdoor_schedule(
    schedules_path: Path = DEFAULT_SCHEDULES_PATH,
    *,
    start_date: str = START_DATE,
    end_date: str = END_DATE,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Load schedules in ``[start_date, end_date]`` and count every exclusion."""
    raw = pd.read_parquet(schedules_path)
    raw["gameday_str"] = raw["gameday"].astype(str).str[:10]
    in_span = raw[(raw["gameday_str"] >= start_date) & (raw["gameday_str"] <= end_date)].copy()

    n_total = int(len(in_span))
    roof_str = in_span["roof"].fillna("").astype(str).str.strip().str.lower()
    n_indoor = int(roof_str.isin({"dome", "closed"}).sum())
    n_missing_roof = int((roof_str == "").sum())
    n_other_roof = int((~roof_str.isin({"outdoors", "open", "dome", "closed", ""})).sum())

    outdoor = in_span[roof_str.isin(OUTDOOR_ROOFS)].copy()
    n_outdoor = int(len(outdoor))

    no_gametime = outdoor["gametime"].isna() | (outdoor["gametime"].astype(str).str.strip() == "")
    n_missing_gametime = int(no_gametime.sum())
    outdoor = outdoor[~no_gametime].copy()

    no_total = outdoor["total"].isna()
    n_missing_final_total = int(no_total.sum())
    outdoor = outdoor[~no_total].copy()

    outdoor["kickoff_utc"] = [
        kickoff_et_to_utc(gd, gt) for gd, gt in zip(outdoor["gameday_str"], outdoor["gametime"])
    ]
    outdoor["phys_stadium_id"] = [
        resolve_physical_stadium_id(gid, sid, sname)
        for gid, sid, sname in zip(outdoor["game_id"], outdoor["stadium_id"], outdoor["stadium"])
    ]
    outdoor["final_total"] = outdoor["total"].astype(float)
    outdoor = outdoor.reset_index(drop=True)

    exclusions = {
        "window": f"{start_date}..{end_date}",
        "n_schedule_rows_in_window": n_total,
        "excluded_indoor_dome_closed": n_indoor,
        "excluded_missing_roof": n_missing_roof,
        "excluded_other_roof": n_other_roof,
        "n_outdoor_open_rows": n_outdoor,
        "excluded_missing_gametime": n_missing_gametime,
        "excluded_missing_final_total": n_missing_final_total,
        "n_outdoor_with_outcome_and_kickoff": int(len(outdoor)),
    }
    return (outdoor, exclusions)


# ---- Orchestration & CLI ---------------------------------------------------------------

def run_study(args: argparse.Namespace) -> dict[str, Any]:
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    cache_dir = Path(args.cache_dir) if args.cache_dir else (out_dir / "weather_cache")
    weather_client = CachedOpenMeteoClient(cache_dir)

    stadiums_path = Path(args.stadiums_path)
    if args.build_stadiums or not stadiums_path.exists():
        build_stadiums_csv(Path(args.schedules_path), stadiums_path)
    stadiums = load_stadiums_csv(stadiums_path)

    # Load BettingPros nfl/games/total (full span 2021-09-01..2026-11-26)
    bp_df = load_bp_nfl_totals(START_DATE, END_DATE)

    # Phase 0
    p0a = compute_bp_alt_census(bp_df, start_date=ALT_ERA_START, end_date=END_DATE)
    p0a_all_era = compute_bp_alt_census(bp_df, start_date=START_DATE, end_date=END_DATE)
    p0b = (
        {"scan_mode": "skipped"}
        if args.skip_p0b
        else scan_bestbook_nfl_totals(
            Path(args.bestbook_rolls_dir),
            Path(args.bestbook_eval_dir),
            mode=args.p0b_mode,
            max_rolls_per_sunday=args.max_rolls_per_sunday,
            max_stream_segs=args.max_stream_segs,
        )
    )
    p0c = verify_open_meteo(weather_client)

    result: dict[str, Any] = {
        "study_id": STUDY_ID,
        "spec_id": SPEC_ID,
        "run_utc": datetime.now(timezone.utc).isoformat(),
        "definitions": {
            "start_date": START_DATE,
            "end_date": END_DATE,
            "alt_era_start": ALT_ERA_START,
            "g4_start_date": G4_START_DATE,
            "rain_at_kickoff_threshold_in": RAIN_AT_KICKOFF_THRESHOLD_IN,
            "rain_during_game_threshold_in_context_only": RAIN_DURING_GAME_THRESHOLD_IN,
            "alt_offsets": list(ALT_OFFSETS),
            "outdoor_roofs": sorted(OUTDOOR_ROOFS),
            "kickoff_tz": "America/New_York -> UTC",
            "weather_window_rule": (
                "Open-Meteo hourly precip at T covers (T-1h, T]. Pre-2h sums the 2 completed "
                "bins ending at or before floor_hour(kickoff_utc). Game window sums 4 bins "
                "starting at ceil_hour(kickoff_utc) + 1h (G1 lookahead context ONLY)."
            ),
            "nfl07_boundary": "UNBOUND — WEATHER-ALT-01 does not alter or extend NFL-07",
        },
        "stadiums_csv": str(stadiums_path),
        "n_stadiums": len(stadiums),
        "phase0": {
            "p0a_bp_alt_census_2023_plus": p0a,
            "p0a_bp_alt_census_2021_plus": p0a_all_era,
            "p0b_bestbook_forward_scan": p0b,
            "p0c_open_meteo_verification": p0c,
        },
    }

    if args.phase0_only:
        result["verdict"] = "PHASE0_ONLY"
        result["g1"] = {"status": "NOT_RUN_PHASE0_ONLY"}
        result["g3"] = {"status": "NOT_RUN_PHASE0_ONLY"}
        result["g2"] = {"status": "NOT_RUN_PHASE0_ONLY"}
        result["g4"] = {"status": "NOT_RUN_PHASE0_ONLY"}
    else:
        outdoor_df, sched_excl = load_outdoor_schedule(Path(args.schedules_path), start_date=START_DATE, end_date=END_DATE)
        bp_closes, bp_join_stats = extract_bp_closing_main_totals(bp_df, outdoor_df)
        merged = outdoor_df.merge(bp_closes, on="game_id", how="inner")
        n_excl_no_bp_close = int(len(outdoor_df) - len(merged))

        merged = attach_observed_weather(merged, stadiums, weather_client)
        n_excl_no_weather = int(merged["rain_at_kickoff"].isna().sum())
        study_df = merged.dropna(subset=["rain_at_kickoff"]).copy()

        result["exclusions"] = {
            **sched_excl,
            "bp_join_stats": bp_join_stats,
            "excluded_no_bp_closing_main_total": n_excl_no_bp_close,
            "excluded_missing_weather": n_excl_no_weather,
            "n_g1_final_population": int(len(study_df)),
        }

        g1 = evaluate_g1(study_df, n_boot=args.n_boot, seed=args.seed)
        result["g1"] = g1

        if not g1["passed"]:
            result["verdict"] = "LANE_CLOSED_G1_FAIL"
            result["g3"] = {"status": "NOT_RUN_G1_FAIL"}
            result["g2"] = {"status": "NOT_RUN_G1_FAIL"}
            result["g4"] = {"status": "NOT_RUN_G1_FAIL"}
        else:
            # G2 / G4 currently have 0 banked graded alt-total games in 2023-2026-11-26
            # (BP has 0 alt ladders; BestBook Dec 2026 forward window is unjoined/post-END_DATE).
            # The 13 BP line-move artifact events are explicitly passed for exclusion tracking.
            artifact_ids = p0a.get("artifact_event_ids", [])
            g2 = evaluate_alt_roi_gate(
                [],
                gate_name="G2",
                min_games=G2_MIN_GAMES,
                underpowered_label="UNDERPOWERED",
                excluded_artifact_events=artifact_ids,
                n_boot=args.n_boot,
                seed=args.seed,
            )
            g4 = evaluate_alt_roi_gate(
                [],
                gate_name="G4",
                min_games=G4_MIN_GAMES,
                underpowered_label="LEAD",
                excluded_artifact_events=artifact_ids,
                n_boot=args.n_boot,
                seed=args.seed + 50,
            )
            p0b_n_band = p0b.get("n_nfl_events_with_all_4_band_rungs_under_priced")
            g2["bestbook_dec2026_forward_events_with_full_band"] = p0b_n_band
            g2["data_note"] = (
                "BettingPros carries 0 NFL alt-total ladders in 2021-2026-11-26 (13 single "
                "band-offset rows excluded as line-move artifacts). BestBook forward tape begins "
                "Dec 2026 (outside END_DATE=2026-11-26 / ungraded future window)."
            )
            g4["data_note"] = (
                "Previous Runs API precipitation_previous_day1 archive starts Jan 2024 (2024+ only); "
                "0 banked graded alt-total games with verified >=24h forecast lead in window."
            )
            g3 = evaluate_g3(
                study_df,
                alt_takeable_prices=None,
                g2_result=g2,
                n_boot=args.n_boot,
                seed=args.seed,
            )
            result["g2"] = g2
            result["g3"] = g3
            result["g4"] = g4
            if g2["label"] == "UNDERPOWERED":
                result["verdict"] = "G1_PASS_G2_UNDERPOWERED_REPORT_G1_G3"
            elif g2["label"] == "PASS_DUAL_GATE" and g3.get("half_g2_edge_comparison", {}).get("clears_half_g2_edge"):
                result["verdict"] = "QUALIFIES_FOR_SHADOW_PRICING_PROPOSAL_TO_NEON_LUC"
            else:
                result["verdict"] = f"G1_PASS_G2_{g2['label']}"

        result["weather_cache_stats"] = {
            "cache_dir": str(cache_dir),
            "hits": weather_client.cache_hits,
            "misses": weather_client.cache_misses,
            "http_requests": weather_client.n_requests,
        }

    out_json = out_dir / "nfl13_result.json"
    out_json.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    return result


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="NFL-13 rain alt-ladder shape study (WEATHER-ALT-01)")
    p.add_argument("--out", default=str(DEFAULT_OUT_DIR), help="Output directory (writes nfl13_result.json & weather_cache/)")
    p.add_argument("--phase0-only", action="store_true", help="Run Phase 0 checks only")
    p.add_argument("--build-stadiums", action="store_true", help="(Re)generate data/stadiums.csv from schedules.parquet")
    p.add_argument("--build-stadiums-only", action="store_true", help="Only generate data/stadiums.csv and exit")
    p.add_argument("--schedules-path", default=str(DEFAULT_SCHEDULES_PATH))
    p.add_argument("--stadiums-path", default=str(DEFAULT_STADIUMS_PATH))
    p.add_argument("--cache-dir", default=None, help="Defaults to <out>/weather_cache")
    p.add_argument("--bestbook-rolls-dir", default=str(DEFAULT_BESTBOOK_ROLLS_DIR))
    p.add_argument("--bestbook-eval-dir", default=str(DEFAULT_BESTBOOK_EVAL_DIR))
    p.add_argument("--p0b-mode", choices=["sundays-bounded", "full"], default="sundays-bounded")
    p.add_argument("--max-rolls-per-sunday", type=int, default=12)
    p.add_argument("--max-stream-segs", type=int, default=12)
    p.add_argument("--skip-p0b", action="store_true")
    p.add_argument("--n-boot", type=int, default=DEFAULT_N_BOOT)
    p.add_argument("--seed", type=int, default=DEFAULT_SEED)
    return p.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    if args.build_stadiums_only:
        rows = build_stadiums_csv(Path(args.schedules_path), Path(args.stadiums_path))
        print(f"Wrote {len(rows)} stadiums to {args.stadiums_path}")
        return 0
    result = run_study(args)
    print(f"NFL-13 verdict={result['verdict']} out={Path(args.out) / 'nfl13_result.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
