"""W-C1: MAK-02 / OPS-134 shadow-pair closure audit tool.

Implements the Neon ruling (2026-12-29) counting rules for OPS-134
(`ev/kalshi_rfq_pricer.py`: `sgp_market_blend`, PR #478 merged 2026-12-13T18:42:00Z).

Canonical definitions
---------------------
- Population: 2-leg prop pairs priced in shadow with the blend on, emitted
  STRICTLY after ``2026-12-13T18:42:00Z``.
- Marker rule: a record counts ONLY if it carries evidence of our pricer's blend
  path:
    (a) the ``sgp_market_blend`` note recorded by ``_price_combo`` containing
        ``rho_derived``, ``rho_market``, and ``rho_blend`` fields, OR
    (b) a daemon ledger row with ``mode == "shadow"`` (``rfq_quotes`` table;
        ``decisions`` rows with ``mode == "rfq_shadow"`` are also accepted from
        our ledger when emitted strictly after the cutoff).
  Venue RFQ tape records (requester fires, dealt combos, GCS
  ``rfq_tape/production_derived/`` Parquet files) are NEVER countable.
- Unit of n: 1 unique ``(game_id, leg1_spec, leg2_spec)`` prop pair (legs sorted
  lexicographically so leg order never duplicates a pair).
- ``leg_spec`` format: ``{market}|{player}|{stat}|{line}|{side}`` (all lowercased
  and canonicalized; numeric ``line`` stripped of trailing zeros, e.g. ``24.5`` or
  ``20``).
- Multi-quote aggregation: last pre-lock quote (primary, ``ts < lock_ts`` when
  lock/commence timestamp is present) with quote-mean as sensitivity (only when
  ``n > 0``).
- Grading: a pair is graded only with valid closing-line witnesses on BOTH legs.
- Overpayment: ``p_quoted - p_fair_witness`` per contract unit (1.0 = 100c).
  Computed under two vig conventions:
    (i)  ``estimated_vig``: proportional devig ``y / (y + n)``; for yes-only legs
         missing No, estimate No from the leg's own two-sided market where
         present, else ``n_est = (1 + DEFAULT_SINGLE_LEG_OVERROUND) - y`` with
         ``DEFAULT_SINGLE_LEG_OVERROUND = 0.045``.
    (ii) ``power_devig``: solve ``y^k + n^k = 1`` and take ``p_yes = y^k``.
  Flags ``convention_risk = True`` if ``|median_est - median_power| > 0.005`` (0.5c).
- Closure tracks (review_date = run_date + 21 days):
    * ``n_graded >= 100`` -> ``FULL_CLOSURE_BAR``:
        median <= 0.5c AND mean <= 0.75c AND p90 <= 2.5c,
        plus pooled mean(y_joint - p_quoted) slate-clustered 95% CI upper >= 0.
    * ``40 <= n_graded < 100`` -> ``PROVISIONAL_LOW_N_AUDIT``:
        tighter bars: median <= 0.25c AND mean <= 0.5c AND p90 <= 2.0c.
    * ``n_graded < 40`` and ``n_unique >= 40`` -> ``PROVISIONAL_LOW_N_AUDIT``
        (``bars_evaluated = False``; awaiting closing-line grading).
    * ``n_unique < 40`` -> ``UNVERIFIED_LOW_FLOW`` (no closure claim of any kind).
- Per-class closure scoping: class = ``{sport}|{pair_family}``. Each class needs
  >= 25 graded pairs to close. Closure never extends to unmeasured classes or
  3+ leg combos.

Dependencies: Python stdlib + pandas/pyarrow (lazy-imported only when reading Parquet).
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sqlite3
import subprocess
import sys
import tempfile
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from statistics import NormalDist
from typing import Any, Iterable, Sequence

try:
    from .common_stats import clustered_bootstrap_ci, mean, percentile
except ImportError:  # pragma: no cover - direct script execution
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from common_stats import clustered_bootstrap_ci, mean, percentile  # type: ignore

# ---- Binding constants (Neon ruling 2026-12-29) ----------------------------------------

REPO_ROOT = Path(__file__).resolve().parents[2]
BLEND_MERGE_CUTOFF_ISO = "2026-12-13T18:42:00Z"
BLEND_MERGE_CUTOFF_EPOCH = datetime.fromisoformat(
    BLEND_MERGE_CUTOFF_ISO.replace("Z", "+00:00")
).timestamp()
LOCAL_MTIME_CUTOFF_EPOCH = datetime(2026, 12, 13, 0, 0, 0, tzinfo=timezone.utc).timestamp()

REVIEW_WINDOW_DAYS = 21
BOOTSTRAP_SEED = 20261229
BOOTSTRAP_REPS = 2000

# Overpayment bars in contract units (0.005 = 0.5c per $1 contract).
FULL_BAR_MEDIAN = 0.005
FULL_BAR_MEAN = 0.0075
FULL_BAR_P90 = 0.025
FULL_MIN_GRADED = 100

PROVISIONAL_BAR_MEDIAN = 0.0025
PROVISIONAL_BAR_MEAN = 0.005
PROVISIONAL_BAR_P90 = 0.020
PROVISIONAL_MIN_N = 40

CLASS_MIN_GRADED = 25
CONVENTION_RISK_THRESHOLD = 0.005  # 0.5c divergence between medians

# Documented proportional-devig default overround for yes-only legs lacking a No price
# and lacking an own-market two-sided quote (~standard -110/-110 ≈ 4.5% total hold).
DEFAULT_SINGLE_LEG_OVERROUND = 0.045

# Source configuration constants (read-only).
DEFAULT_LEDGER_CANDIDATES: tuple[Path, ...] = (
    Path.home() / ".kalshi_exec" / "ledger.sqlite",
    REPO_ROOT / "data" / "ledger.sqlite",
    REPO_ROOT / "data" / "kalshi_rfq" / "ledger.sqlite",
)

DEFAULT_LOCAL_SCAN_ROOTS: tuple[Path, ...] = (
    Path.home() / "workspace" / "beezy",
    REPO_ROOT / "data",
    REPO_ROOT / "data" / "kalshi_rfq",
)

DEFAULT_GCS_DERIVED_PREFIX = (
    "gs://concrete-crow-445205-m4-mlb-data/Kalshi/rfq_tape/production_derived/"
)
DEFAULT_GCS_MIN_DT = "2026-12-14"

LOCAL_SCAN_EXTENSIONS = frozenset({".jsonl", ".json", ".csv"})
_NON_PROP_CLASSES = frozenset({"game_ml", "game_total", "game_spread", "nrfi", "game_line"})
_BLEND_FIELDS = ("rho_derived", "rho_market", "rho_blend")
_NORMAL = NormalDist()

# 16-point Gauss-Legendre nodes/weights on [-1, 1] for deterministic bivariate normal CDF.
_GL16_X: tuple[float, ...] = (
    -0.9894009349916499, -0.9445750230732326, -0.8656312023878318, -0.7554044083550030,
    -0.6178762444026438, -0.4580167776572274, -0.2816035507792589, -0.0950125098376374,
     0.0950125098376374,  0.2816035507792589,  0.4580167776572274,  0.6178762444026438,
     0.7554044083550030,  0.8656312023878318,  0.9445750230732326,  0.9894009349916499,
)
_GL16_W: tuple[float, ...] = (
    0.0271524594117541, 0.0622535239386479, 0.0951585116824928, 0.1246289712555339,
    0.1495959888165767, 0.1691565193950025, 0.1826034150449236, 0.1894506104550685,
    0.1894506104550685, 0.1826034150449236, 0.1691565193950025, 0.1495959888165767,
    0.1246289712555339, 0.0951585116824928, 0.0622535239386479, 0.0271524594117541,
)


# ---- Source specification --------------------------------------------------------------

@dataclass(frozen=True)
class SourceSpec:
    """Declarative source input for :func:`run_audit`.

    ``source_type`` is one of:
      - ``"ledger_sqlite"``: daemon sqlite ledger (read-only). Countable when
        ``mode == "shadow"`` (or ``rfq_shadow`` in ``decisions``).
      - ``"local_dir"``: directory scanned for ``*.jsonl``, ``*.json``, ``*.csv``
        modified after 2026-12-13 (skipping ``.git``).
      - ``"local_file"``: single ``.jsonl`` / ``.json`` / ``.csv`` / ``.parquet`` file.
      - ``"gcs_derived_parquet"``: GCS ``production_derived/`` partitions
        ``dt >= 2026-12-14``. Always ``countable=False`` (venue dealt combos).
      - ``"records"``: in-memory sequence of dicts (for tests / injection).
    """

    source_id: str
    source_type: str
    path_or_uri: str = ""
    countable: bool = True
    filter_mtime_after: float | None = None
    min_dt: str = DEFAULT_GCS_MIN_DT
    records: Sequence[dict[str, Any]] = field(default_factory=tuple)


# ---- Parsing & canonicalization helpers ------------------------------------------------

def _to_float(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    try:
        fv = float(val)
    except (TypeError, ValueError):
        return None
    return fv if math.isfinite(fv) else None


def _parse_json_maybe(val: Any) -> Any:
    if isinstance(val, (dict, list)):
        return val
    if not isinstance(val, str):
        return None
    s = val.strip()
    if not s or s[0] not in "{[":
        return None
    try:
        return json.loads(s)
    except ValueError:
        return None


def parse_timestamp_epoch(val: Any) -> float | None:
    """Parse an epoch float/int or ISO-8601 timestamp string into UTC epoch seconds."""
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        fv = float(val)
        return fv if math.isfinite(fv) else None
    s = str(val).strip()
    if not s:
        return None
    try:
        fv = float(s)
        return fv if math.isfinite(fv) else None
    except ValueError:
        pass
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except ValueError:
        return None


def _format_line(val: Any) -> str:
    fv = _to_float(val)
    if fv is None:
        return ""
    if abs(fv - round(fv)) < 1e-9:
        return str(int(round(fv)))
    return f"{fv:.6f}".rstrip("0").rstrip(".")


def _extract_market_label(leg: dict[str, Any]) -> str:
    mc = str(leg.get("market_class") or leg.get("market") or "").strip().lower()
    if mc:
        return mc
    ticker = str(leg.get("ticker") or leg.get("market_ticker") or "").strip()
    if ticker:
        return ticker.split("-", 1)[0].lower()
    return "unknown"


def _extract_player_label(leg: dict[str, Any]) -> str:
    for key in ("player_norm_canon", "player_norm", "player"):
        val = leg.get(key)
        if val is not None and str(val).strip():
            return " ".join(str(val).strip().lower().split())
    return ""


def _extract_stat_label(leg: dict[str, Any]) -> str:
    for key in ("stat", "stat_type", "prop_type"):
        val = leg.get(key)
        if val is not None and str(val).strip():
            return str(val).strip().lower()
    return ""


def _extract_line_value(leg: dict[str, Any]) -> str:
    for key in ("line", "strike", "threshold"):
        if key in leg and leg.get(key) is not None and str(leg.get(key)).strip() != "":
            formatted = _format_line(leg.get(key))
            if formatted:
                return formatted
    return ""


def _extract_side_label(leg: dict[str, Any]) -> str:
    side = str(leg.get("side") or "").strip().lower()
    if side in ("y", "yes", "over"):
        return "yes" if side in ("y", "yes") else side
    if side in ("n", "no", "under"):
        return "no" if side in ("n", "no") else side
    return side


def canonical_leg_spec(leg: dict[str, Any]) -> str:
    """Canonical prop-leg key: ``{market}|{player}|{stat}|{line}|{side}``.

    Normalized lower-case pipe-delimited fields so quotes for the same prop leg
    deduplicate deterministically regardless of leg ordering or float formatting.
    """
    return "|".join((
        _extract_market_label(leg),
        _extract_player_label(leg),
        _extract_stat_label(leg),
        _extract_line_value(leg),
        _extract_side_label(leg),
    ))


def _extract_legs(record: dict[str, Any]) -> list[dict[str, Any]]:
    for key in ("legs", "legs_json", "mve_selected_legs"):
        raw = record.get(key)
        if isinstance(raw, str):
            raw = _parse_json_maybe(raw)
        if isinstance(raw, list):
            return [x for x in raw if isinstance(x, dict)]
    inputs = _parse_json_maybe(record.get("inputs_json"))
    if isinstance(inputs, dict) and isinstance(inputs.get("legs"), list):
        return [x for x in inputs["legs"] if isinstance(x, dict)]
    return []


def _extract_blend_note(record: dict[str, Any]) -> dict[str, Any] | None:
    """Extract the ``sgp_market_blend`` note dict if present on a record."""
    direct = record.get("sgp_market_blend")
    if isinstance(direct, str):
        direct = _parse_json_maybe(direct)
    if isinstance(direct, dict):
        return direct

    notes = _parse_json_maybe(record.get("notes"))
    if isinstance(notes, dict):
        nb = notes.get("sgp_market_blend")
        if isinstance(nb, str):
            nb = _parse_json_maybe(nb)
        if isinstance(nb, dict):
            return nb

    inputs = _parse_json_maybe(record.get("inputs_json"))
    if isinstance(inputs, dict):
        in_notes = _parse_json_maybe(inputs.get("notes"))
        if isinstance(in_notes, dict):
            nb = in_notes.get("sgp_market_blend")
            if isinstance(nb, str):
                nb = _parse_json_maybe(nb)
            if isinstance(nb, dict):
                return nb
        nb = inputs.get("sgp_market_blend")
        if isinstance(nb, dict):
            return nb
    return None


def _has_blend_rho_fields(obj: Any) -> bool:
    if not isinstance(obj, dict):
        return False
    return all(_to_float(obj.get(k)) is not None for k in _BLEND_FIELDS)


def has_blend_note(record: dict[str, Any]) -> bool:
    """Return True iff ``record`` carries our pricer's ``sgp_market_blend`` note
    with numeric ``rho_derived``, ``rho_market``, and ``rho_blend`` fields."""
    note = _extract_blend_note(record)
    if note is None:
        return False
    if _has_blend_rho_fields(note):
        return True
    pairs = note.get("pairs")
    if isinstance(pairs, list) and any(_has_blend_rho_fields(p) for p in pairs):
        return True
    return False


def _extract_blend_rho(record: dict[str, Any]) -> float | None:
    note = _extract_blend_note(record)
    if note is None:
        return None
    if _has_blend_rho_fields(note):
        return _to_float(note.get("rho_blend"))
    pairs = note.get("pairs")
    if isinstance(pairs, list):
        for p in pairs:
            if _has_blend_rho_fields(p):
                return _to_float(p.get("rho_blend"))
    return None


def detect_marker(record: dict[str, Any], *, from_ledger: bool = False) -> str | None:
    """Return the blend-shadow marker type, or ``None`` if record is not ours.

    Accepted markers:
      - ``"both"``: carries ``sgp_market_blend`` note AND daemon ledger shadow mode.
      - ``"blend_note"``: carries ``sgp_market_blend`` note with ``rho_derived`` /
        ``rho_market`` / ``rho_blend``.
      - ``"ledger_shadow"``: row from a daemon ledger with ``mode == "shadow"``
        (or ``mode == "rfq_shadow"`` in the ledger's ``decisions`` table).
    """
    blend_ok = has_blend_note(record)
    mode_val = str(record.get("mode") or "").strip().lower()
    ledger_ok = from_ledger and mode_val in ("shadow", "rfq_shadow")
    if blend_ok and ledger_ok:
        return "both"
    if blend_ok:
        return "blend_note"
    if ledger_ok:
        return "ledger_shadow"
    return None


def _is_prop_leg(leg: dict[str, Any]) -> bool:
    mc = str(leg.get("market_class") or "").strip().lower()
    if mc in _NON_PROP_CLASSES:
        return False
    if mc == "player_prop":
        return True
    # When market_class is absent, treat as prop if player identity or prop stat exists.
    if _extract_player_label(leg):
        return True
    return bool(_extract_stat_label(leg) and _extract_line_value(leg))


def _extract_game_id(record: dict[str, Any], legs: list[dict[str, Any]]) -> str:
    for key in ("game_id", "game_key"):
        val = record.get(key)
        if val is not None and str(val).strip():
            return str(val).strip()
    leg_games = {
        str(l.get("game_id") or l.get("game_key") or "").strip()
        for l in legs
        if str(l.get("game_id") or l.get("game_key") or "").strip()
    }
    if len(leg_games) == 1:
        return next(iter(leg_games))
    if leg_games:
        return "|".join(sorted(leg_games))
    return "unknown_game"


def _extract_sport(record: dict[str, Any], legs: list[dict[str, Any]]) -> str:
    sp = str(record.get("sport") or "").strip().lower()
    if sp:
        return sp
    for l in legs:
        lsp = str(l.get("sport") or "").strip().lower()
        if lsp:
            return lsp
    game_id = _extract_game_id(record, legs)
    if ":" in game_id:
        return game_id.split(":", 1)[0].strip().lower() or "unknown"
    return "unknown"


def _extract_pair_family(record: dict[str, Any], legs: list[dict[str, Any]]) -> str:
    pf = str(record.get("pair_family") or "").strip().lower()
    if pf:
        return pf
    note = _extract_blend_note(record)
    if note is not None:
        pairs = note.get("pairs")
        if isinstance(pairs, list) and pairs and isinstance(pairs[0], dict):
            pt = str(pairs[0].get("pair_type") or "").strip().lower()
            scope = str(pairs[0].get("scope") or "").strip().lower()
            if pt:
                pt_norm = pt.replace(" x ", "_x_").replace(" ", "_")
                return f"{scope}:{pt_norm}" if scope else pt_norm
    stats = sorted(_extract_stat_label(l) or _extract_market_label(l) for l in legs)
    return "_x_".join(stats)


def _extract_record_ts(record: dict[str, Any]) -> float | None:
    for key in ("ts_epoch", "ts", "emitted_ts", "created_ts", "timestamp"):
        ts = parse_timestamp_epoch(record.get(key))
        if ts is not None:
            return ts
    return None


def _extract_lock_ts(record: dict[str, Any], legs: list[dict[str, Any]]) -> float | None:
    for key in ("lock_ts", "commence_ts", "earliest_commence_ts", "game_start_ts"):
        ts = parse_timestamp_epoch(record.get(key))
        if ts is not None:
            return ts
    leg_locks = []
    for l in legs:
        for key in ("lock_ts", "commence_ts"):
            ts = parse_timestamp_epoch(l.get(key))
            if ts is not None:
                leg_locks.append(ts)
                break
    return min(leg_locks) if leg_locks else None


def _extract_slate_date(record: dict[str, Any], ts: float, game_id: str) -> str:
    for key in ("slate_date", "day_et", "day_utc", "day"):
        val = record.get(key)
        if val is not None and len(str(val).strip()) >= 10:
            return str(val).strip()[:10]
    parts = game_id.split(":")
    if len(parts) >= 2 and len(parts[1]) == 10 and parts[1][4] == "-" and parts[1][7] == "-":
        return parts[1]
    return datetime.fromtimestamp(ts, timezone.utc).date().isoformat()


def _extract_p_quoted(record: dict[str, Any]) -> float | None:
    pq = _to_float(record.get("p_quoted"))
    if pq is not None and 0.0 < pq < 1.0:
        return pq
    # In Kalshi combo lay quotes, yes_bid == 0 and no_bid > 0 -> implied quoted YES = 1 - no_bid.
    no_bid = _to_float(record.get("no_bid"))
    yes_bid = _to_float(record.get("yes_bid")) or 0.0
    if no_bid is not None and 0.0 < no_bid < 1.0 and yes_bid <= 0.0:
        return 1.0 - no_bid
    pt = _to_float(record.get("p_yes_true"))
    if pt is not None and 0.0 < pt < 1.0:
        return pt
    return None


def _extract_y_joint(record: dict[str, Any]) -> float | None:
    for key in ("y_joint", "joint_hit", "yes_won", "settled_yes"):
        val = record.get(key)
        if val is None:
            continue
        if isinstance(val, bool):
            return 1.0 if val else 0.0
        fv = _to_float(val)
        if fv in (0.0, 1.0):
            return fv
    res = str(record.get("result") or "").strip().lower()
    if res == "yes":
        return 1.0
    if res == "no":
        return 0.0
    return None


# ---- Math: devig conventions & bivariate normal copula ---------------------------------

def _power_devig_pair(p_yes_raw: float, p_no_raw: float) -> float:
    """Solve ``p_yes_raw**k + p_no_raw**k = 1`` for ``k > 0`` and return ``p_yes_raw**k``."""
    y = min(max(p_yes_raw, 1e-6), 1.0 - 1e-6)
    n = min(max(p_no_raw, 1e-6), 1.0 - 1e-6)
    if abs((y + n) - 1.0) <= 1e-9:
        return y / (y + n)
    lo, hi = 0.05, 20.0
    # Ensure bracket spans f(k) = y^k + n^k - 1 = 0 (strictly decreasing in k).
    while (y ** lo + n ** lo) < 1.0 and lo > 1e-4:
        lo *= 0.5
    while (y ** hi + n ** hi) > 1.0 and hi < 200.0:
        hi *= 2.0
    for _ in range(70):
        mid = 0.5 * (lo + hi)
        val = (y ** mid) + (n ** mid)
        if val > 1.0:
            lo = mid
        else:
            hi = mid
    k = 0.5 * (lo + hi)
    return min(max(y ** k, 1e-6), 1.0 - 1e-6)


def _leg_closing_probs(
    leg: dict[str, Any],
    default_overround: float = DEFAULT_SINGLE_LEG_OVERROUND,
) -> tuple[float, float] | None:
    """Extract ``(p_est_vig, p_power_devig)`` for a leg's selected side, or ``None``.

    Returns ``None`` when the leg lacks a valid closing-line witness.
    """
    side = _extract_side_label(leg)
    is_no = side in ("no", "under")

    # 1. Explicit two-sided closing prices (YES and NO).
    y_raw = None
    n_raw = None
    for yk in ("close_yes", "closing_yes_price", "yes_close", "close_yes_prob"):
        y_raw = _to_float(leg.get(yk))
        if y_raw is not None:
            break
    for nk in ("close_no", "closing_no_price", "no_close", "close_no_prob"):
        n_raw = _to_float(leg.get(nk))
        if n_raw is not None:
            break

    if y_raw is not None and n_raw is not None:
        if not (0.0 < y_raw < 1.0 and 0.0 < n_raw < 1.0):
            return None
        total = y_raw + n_raw
        if total < 1.0 - 1e-6:
            return None
        p_yes_est = y_raw / total
        p_yes_pow = _power_devig_pair(y_raw, n_raw)
        return (1.0 - p_yes_est if is_no else p_yes_est,
                1.0 - p_yes_pow if is_no else p_yes_pow)

    # 2. Yes-only closing price -> estimate missing No from own two-sided market
    #    where present, else documented proportional-devig default overround.
    if y_raw is not None and 0.0 < y_raw < 1.0 and n_raw is None:
        overround = default_overround
        own_y = _to_float(leg.get("own_market_yes"))
        own_n = _to_float(leg.get("own_market_no"))
        if own_y is not None and own_n is not None and 0.0 < own_y < 1.0 and 0.0 < own_n < 1.0:
            if own_y + own_n >= 1.0 - 1e-6:
                overround = max(0.0, (own_y + own_n) - 1.0)
        else:
            q_bid = _to_float(leg.get("q_kalshi_bid"))
            q_ask = _to_float(leg.get("q_kalshi_ask"))
            if q_bid is not None and q_ask is not None and 0.0 < q_bid < q_ask < 1.0:
                overround = max(0.0, q_ask - q_bid)
        n_est = min(max((1.0 + overround) - y_raw, 1e-6), 1.0 - 1e-6)
        p_yes_est = y_raw / (y_raw + n_est)
        p_yes_pow = _power_devig_pair(y_raw, n_est)
        return (1.0 - p_yes_est if is_no else p_yes_est,
                1.0 - p_yes_pow if is_no else p_yes_pow)

    # 3. Direct already-devigged closing fair probability.
    for key in ("p_close_yes", "closing_p_yes", "p_fair_close_yes"):
        p_yes = _to_float(leg.get(key))
        if p_yes is not None and 0.0 < p_yes < 1.0:
            p_side = 1.0 - p_yes if is_no else p_yes
            return (p_side, p_side)
    for key in ("p_close", "p_fair_close", "p_fair_witness"):
        p_side = _to_float(leg.get(key))
        if p_side is not None and 0.0 < p_side < 1.0:
            return (p_side, p_side)

    return None


def bivariate_normal_cdf(a: float, b: float, rho: float) -> float:
    """Deterministic ``P(Z1 <= a, Z2 <= b)`` for standard normal ``(Z1, Z2)`` with corr ``rho``.

    Uses exact identity ``Phi(a)Phi(b) + int_0^rho phi_2(a, b; r) dr`` via 16-point
    Gauss-Legendre quadrature (pure stdlib ``math``).
    """
    r = max(-0.9999, min(0.9999, rho))
    base = _NORMAL.cdf(a) * _NORMAL.cdf(b)
    if abs(r) < 1e-12:
        return base
    half = 0.5 * r
    two_pi = 2.0 * math.pi
    acc = 0.0
    for x, w in zip(_GL16_X, _GL16_W):
        t = half * (x + 1.0)
        one_m_t2 = max(1e-12, 1.0 - t * t)
        quad = (a * a - 2.0 * t * a * b + b * b) / (2.0 * one_m_t2)
        acc += w * (math.exp(-quad) / (two_pi * math.sqrt(one_m_t2)))
    return min(max(base + half * acc, 0.0), 1.0)


def gaussian_copula_pair_joint(p1: float, p2: float, rho: float) -> float:
    """Joint probability ``P(A and B)`` under a Gaussian copula with correlation ``rho``."""
    c1 = min(max(p1, 1e-6), 1.0 - 1e-6)
    c2 = min(max(p2, 1e-6), 1.0 - 1e-6)
    z1 = _NORMAL.inv_cdf(c1)
    z2 = _NORMAL.inv_cdf(c2)
    joint = bivariate_normal_cdf(z1, z2, rho)
    return min(min(c1, c2), max(max(0.0, c1 + c2 - 1.0), joint))


def _compute_pair_witnesses(
    record: dict[str, Any],
    legs: list[dict[str, Any]],
) -> tuple[bool, float | None, float | None]:
    """Return ``(graded, p_fair_estimated_vig, p_fair_power_devig)``.

    A pair is graded ONLY when both legs carry valid closing-line witnesses.
    """
    if len(legs) != 2:
        return False, None, None
    w1 = _leg_closing_probs(legs[0])
    w2 = _leg_closing_probs(legs[1])
    if w1 is None or w2 is None:
        return False, None, None

    # Allow explicit pair-level witness overrides when BOTH legs have valid witnesses.
    pf_est = _to_float(record.get("p_fair_witness_estimated_vig"))
    if pf_est is None:
        pf_est = _to_float(record.get("p_fair_witness"))
    pf_pow = _to_float(record.get("p_fair_witness_power_devig"))

    rho = _extract_blend_rho(record)
    if rho is None:
        rho = _to_float(record.get("rho_blend"))
    if rho is None:
        rho = 0.0
    # Adjust rho sign by leg directions if both sides are explicitly specified.
    s1 = _extract_side_label(legs[0])
    s2 = _extract_side_label(legs[1])
    d1 = -1 if s1 in ("no", "under") else 1
    d2 = -1 if s2 in ("no", "under") else 1
    rho_signed = max(-0.99, min(0.99, rho * d1 * d2))

    if pf_est is None:
        pf_est = gaussian_copula_pair_joint(w1[0], w2[0], rho_signed)
    if pf_pow is None:
        pf_pow = gaussian_copula_pair_joint(w1[1], w2[1], rho_signed)
    return True, pf_est, pf_pow


# ---- Source scanning (strictly read-only) ----------------------------------------------

def _empty_source_report(spec: SourceSpec) -> dict[str, Any]:
    return {
        "source_id": spec.source_id,
        "source_type": spec.source_type,
        "path_or_uri": spec.path_or_uri,
        "countable": spec.countable,
        "exists": False,
        "files_scanned": 0,
        "rows_scanned": 0,
        "marker_hits": 0,
        "unexpected_marker_hits": 0,
        "excluded_pre_cutoff": 0,
        "excluded_missing_ts": 0,
        "excluded_3plus_legs": 0,
        "excluded_non_prop": 0,
        "countable_emissions": 0,
        "error": None,
    }


_MARKER_BYTES = b"sgp_market_blend"


def _file_contains_marker(path: Path, chunk_size: int = 1 << 20) -> bool:
    """Chunked byte scan for the serialized blend-note key (parent patch, Dec 29, 2026).

    Overlap of len(marker)-1 bytes between chunks makes a boundary-spanning
    occurrence impossible to miss.
    """
    overlap = len(_MARKER_BYTES) - 1
    tail = b""
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(chunk_size)
            if not chunk:
                return False
            buf = tail + chunk
            if _MARKER_BYTES in buf:
                return True
            tail = buf[-overlap:]


def _iter_jsonl_json_csv(path: Path) -> Iterable[dict[str, Any]]:
    ext = path.suffix.lower()
    if ext == ".jsonl":
        with path.open("r", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                s = line.strip()
                if not s:
                    continue
                try:
                    obj = json.loads(s)
                except ValueError:
                    continue
                if isinstance(obj, dict):
                    yield obj
    elif ext == ".json":
        with path.open("r", encoding="utf-8", errors="replace") as fh:
            try:
                obj = json.load(fh)
            except ValueError:
                return
        if isinstance(obj, list):
            for item in obj:
                if isinstance(item, dict):
                    yield item
        elif isinstance(obj, dict):
            if isinstance(obj.get("rows"), list):
                for item in obj["rows"]:
                    if isinstance(item, dict):
                        yield item
            else:
                yield obj
    elif ext == ".csv":
        with path.open("r", encoding="utf-8", errors="replace", newline="") as fh:
            reader = csv.DictReader(fh)
            for row in reader:
                yield dict(row)


def _iter_parquet(path: Path) -> Iterable[dict[str, Any]]:
    import pyarrow.parquet as pq  # lazy import

    table = pq.read_table(path)
    for batch in table.to_batches():
        for row in batch.to_pylist():
            yield row


def _iter_sqlite_ledger(path: Path) -> Iterable[dict[str, Any]]:
    uri = f"file:{path}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    try:
        tables = {
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        if "rfq_quotes" in tables:
            for row in conn.execute("SELECT * FROM rfq_quotes ORDER BY ts_epoch, quote_id"):
                d = dict(row)
                d["_ledger_table"] = "rfq_quotes"
                yield d
        if "decisions" in tables:
            for row in conn.execute("SELECT * FROM decisions ORDER BY id"):
                d = dict(row)
                d["_ledger_table"] = "decisions"
                yield d
    finally:
        conn.close()


def _process_record(
    record: dict[str, Any],
    spec: SourceSpec,
    report: dict[str, Any],
    collected: list[dict[str, Any]],
) -> None:
    report["rows_scanned"] += 1
    from_ledger = spec.source_type == "ledger_sqlite"
    marker = detect_marker(record, from_ledger=from_ledger)
    if marker is None:
        return

    report["marker_hits"] += 1
    if not spec.countable:
        # Venue RFQ tape (e.g. GCS production_derived): NEVER count even on marker hit.
        report["unexpected_marker_hits"] += 1
        return

    ts = _extract_record_ts(record)
    if ts is None:
        report["excluded_missing_ts"] += 1
        return
    if ts <= BLEND_MERGE_CUTOFF_EPOCH:
        report["excluded_pre_cutoff"] += 1
        return

    legs = _extract_legs(record)
    if len(legs) >= 3:
        report["excluded_3plus_legs"] += 1
        return
    if len(legs) != 2:
        report["excluded_non_prop"] += 1
        return
    if not all(_is_prop_leg(l) for l in legs):
        report["excluded_non_prop"] += 1
        return

    game_id = _extract_game_id(record, legs)
    leg_specs = sorted((canonical_leg_spec(legs[0]), canonical_leg_spec(legs[1])))
    pair_key = (game_id, leg_specs[0], leg_specs[1])
    lock_ts = _extract_lock_ts(record, legs)
    sport = _extract_sport(record, legs)
    pair_family = _extract_pair_family(record, legs)
    slate_date = _extract_slate_date(record, ts, game_id)
    p_quoted = _extract_p_quoted(record)
    y_joint = _extract_y_joint(record)
    graded, p_fair_est, p_fair_pow = _compute_pair_witnesses(record, legs)
    quote_id = str(
        record.get("quote_id") or record.get("rfq_id") or record.get("intent_id") or ""
    )

    report["countable_emissions"] += 1
    collected.append({
        "source_id": spec.source_id,
        "marker": marker,
        "pair_key": pair_key,
        "game_id": game_id,
        "leg1_spec": leg_specs[0],
        "leg2_spec": leg_specs[1],
        "sport": sport,
        "pair_family": pair_family,
        "class_key": f"{sport}|{pair_family}",
        "slate_date": slate_date,
        "quote_id": quote_id,
        "ts": ts,
        "lock_ts": lock_ts,
        "p_quoted": p_quoted,
        "y_joint": y_joint,
        "graded": graded and (p_quoted is not None),
        "p_fair_est": p_fair_est,
        "p_fair_pow": p_fair_pow,
    })


def _scan_gcs_derived_parquet(
    spec: SourceSpec,
    report: dict[str, Any],
    collected: list[dict[str, Any]],
) -> None:
    """List partitions ``dt >= spec.min_dt`` and download ``combos.parquet`` /
    ``legs.parquet`` via ``gcloud storage cp`` (never ``gsutil``) into a scratch dir."""
    prefix = spec.path_or_uri.rstrip("/") + "/"
    try:
        ls_proc = subprocess.run(
            ["gcloud", "storage", "ls", prefix],
            check=True,
            capture_output=True,
            text=True,
        )
    except FileNotFoundError:
        report["error"] = "gcloud CLI not found"
        return
    except subprocess.CalledProcessError as exc:
        report["error"] = f"gcloud storage ls failed: {(exc.stderr or str(exc)).strip()[:300]}"
        return

    report["exists"] = True
    partitions = []
    for line in sorted(ls_proc.stdout.splitlines()):
        uri = line.strip()
        if "/dt=" not in uri:
            continue
        dt_part = uri.split("/dt=", 1)[1].rstrip("/").split("/", 1)[0]
        if len(dt_part) == 10 and dt_part >= spec.min_dt:
            partitions.append((dt_part, uri.rstrip("/") + "/"))

    with tempfile.TemporaryDirectory(prefix="w_c1_gcs_") as tmp:
        tmp_path = Path(tmp)
        for dt_part, part_uri in partitions:
            for fname in ("combos.parquet", "legs.parquet"):
                obj_uri = part_uri + fname
                local_dst = tmp_path / f"{dt_part}_{fname}"
                cp_proc = subprocess.run(
                    ["gcloud", "storage", "cp", obj_uri, str(local_dst)],
                    capture_output=True,
                    text=True,
                )
                if cp_proc.returncode != 0 or not local_dst.is_file():
                    continue
                report["files_scanned"] += 1
                try:
                    for row in _iter_parquet(local_dst):
                        _process_record(row, spec, report, collected)
                except Exception as exc:  # noqa: BLE001
                    report["error"] = f"parquet read error on {obj_uri}: {exc!r}"


def _scan_source(spec: SourceSpec, collected: list[dict[str, Any]]) -> dict[str, Any]:
    report = _empty_source_report(spec)

    if spec.source_type == "records":
        report["exists"] = True
        report["files_scanned"] = 1
        for rec in spec.records:
            _process_record(rec, spec, report, collected)
        return report

    if spec.source_type == "gcs_derived_parquet":
        _scan_gcs_derived_parquet(spec, report, collected)
        return report

    path = Path(spec.path_or_uri)
    if not path.exists():
        report["exists"] = False
        return report
    report["exists"] = True

    if spec.source_type == "ledger_sqlite":
        if not path.is_file():
            report["exists"] = False
            return report
        report["files_scanned"] = 1
        try:
            for row in _iter_sqlite_ledger(path):
                _process_record(row, spec, report, collected)
        except Exception as exc:  # noqa: BLE001
            report["error"] = f"sqlite read error: {exc!r}"
        return report

    if spec.source_type == "local_file":
        report["files_scanned"] = 1
        try:
            if path.suffix.lower() == ".parquet":
                for row in _iter_parquet(path):
                    _process_record(row, spec, report, collected)
            elif _file_contains_marker(path):
                report["files_with_marker"] = 1
                for row in _iter_jsonl_json_csv(path):
                    _process_record(row, spec, report, collected)
        except Exception as exc:  # noqa: BLE001
            report["error"] = f"file read error: {exc!r}"
        return report

    if spec.source_type == "local_dir":
        files: list[Path] = []
        for dirpath, dirnames, filenames in os.walk(path):
            dirnames[:] = sorted(d for d in dirnames if d != ".git")
            for fn in sorted(filenames):
                fp = Path(dirpath) / fn
                if fp.suffix.lower() not in LOCAL_SCAN_EXTENSIONS:
                    continue
                if spec.filter_mtime_after is not None:
                    try:
                        if fp.stat().st_mtime <= spec.filter_mtime_after:
                            continue
                    except OSError:
                        continue
                files.append(fp)
        for fp in sorted(files):
            report["files_scanned"] += 1
            try:
                # Byte-level marker pre-filter (parent patch, Dec 29, 2026): a blend
                # emission MUST contain the literal serialized key "sgp_market_blend",
                # so files without it cannot contain a countable record and are not
                # parsed. This keeps a full-tree scan over tens of GB of unrelated
                # bank files tractable; it cannot suppress a true emission.
                if not _file_contains_marker(fp):
                    continue
                report["files_with_marker"] = report.get("files_with_marker", 0) + 1
                for row in _iter_jsonl_json_csv(fp):
                    _process_record(row, spec, report, collected)
            except Exception as exc:  # noqa: BLE001
                report["error"] = f"read error on {fp}: {exc!r}"
        return report

    report["error"] = f"unknown source_type: {spec.source_type!r}"
    return report


def discover_default_sources(*, skip_gcs: bool = False) -> list[SourceSpec]:
    """Build the default read-only source list mandated by the ruling."""
    sources: list[SourceSpec] = []

    seen_ledgers: set[Path] = set()
    for lp in DEFAULT_LEDGER_CANDIDATES:
        resolved = lp.resolve() if lp.exists() else lp
        if resolved in seen_ledgers:
            continue
        seen_ledgers.add(resolved)
        sources.append(
            SourceSpec(
                source_id=f"ledger:{lp}",
                source_type="ledger_sqlite",
                path_or_uri=str(lp),
                countable=True,
            )
        )
    # Also discover any additional ledger.sqlite under the repo's data dirs.
    data_root = REPO_ROOT / "data"
    if data_root.is_dir():
        for lp in sorted(data_root.rglob("ledger.sqlite")):
            resolved = lp.resolve()
            if resolved in seen_ledgers:
                continue
            seen_ledgers.add(resolved)
            sources.append(
                SourceSpec(
                    source_id=f"ledger:{lp}",
                    source_type="ledger_sqlite",
                    path_or_uri=str(lp),
                    countable=True,
                )
            )

    for root in DEFAULT_LOCAL_SCAN_ROOTS:
        mtime_cut = (
            LOCAL_MTIME_CUTOFF_EPOCH
            if root == Path.home() / "workspace" / "beezy"
            else None
        )
        sources.append(
            SourceSpec(
                source_id=f"local:{root}",
                source_type="local_dir",
                path_or_uri=str(root),
                countable=True,
                filter_mtime_after=mtime_cut,
            )
        )

    if not skip_gcs:
        sources.append(
            SourceSpec(
                source_id="gcs:rfq_tape_production_derived",
                source_type="gcs_derived_parquet",
                path_or_uri=DEFAULT_GCS_DERIVED_PREFIX,
                countable=False,  # venue dealt combos: NEVER countable
                min_dt=DEFAULT_GCS_MIN_DT,
            )
        )
    return sources


# ---- Aggregation & bar evaluation ------------------------------------------------------

def _aggregate_pairs(emissions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Deduplicate emissions to unique ``(game_id, leg1_spec, leg2_spec)`` pairs.

    Primary quote per pair = last pre-lock quote (``ts < lock_ts`` when ``lock_ts``
    is known; deterministic tie-breaking by ``quote_id``). Also attaches quote-mean
    sensitivity fields across all pre-lock quotes for the pair.
    """
    grouped: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for e in emissions:
        grouped[e["pair_key"]].append(e)

    pairs: list[dict[str, Any]] = []
    for pair_key in sorted(grouped.keys()):
        rows = grouped[pair_key]
        pre_lock = [r for r in rows if r["lock_ts"] is None or r["ts"] < r["lock_ts"]]
        pool = pre_lock if pre_lock else rows
        # Sort deterministically so last element is the last pre-lock quote.
        pool.sort(key=lambda r: (r["ts"], r["quote_id"], r["source_id"]))
        primary = dict(pool[-1])
        primary["n_quotes"] = len(rows)
        primary["n_pre_lock_quotes"] = len(pre_lock)
        primary["used_pre_lock_filter"] = bool(pre_lock and len(pre_lock) < len(rows))

        # Quote-mean sensitivity across pre-lock quotes.
        p_quotes = [r["p_quoted"] for r in pool if r["p_quoted"] is not None]
        primary["p_quoted_mean"] = mean(p_quotes)
        over_est_list = [
            r["p_quoted"] - r["p_fair_est"]
            for r in pool
            if r["graded"] and r["p_quoted"] is not None and r["p_fair_est"] is not None
        ]
        over_pow_list = [
            r["p_quoted"] - r["p_fair_pow"]
            for r in pool
            if r["graded"] and r["p_quoted"] is not None and r["p_fair_pow"] is not None
        ]
        primary["overpayment_est_mean"] = mean(over_est_list)
        primary["overpayment_pow_mean"] = mean(over_pow_list)
        if primary["graded"] and primary["p_quoted"] is not None:
            primary["overpayment_est"] = primary["p_quoted"] - primary["p_fair_est"]
            primary["overpayment_pow"] = primary["p_quoted"] - primary["p_fair_pow"]
        else:
            primary["overpayment_est"] = None
            primary["overpayment_pow"] = None
        pairs.append(primary)
    return pairs


def _overpayment_summary(values: list[float]) -> dict[str, Any]:
    med = percentile(values, 50.0)
    mn = mean(values)
    p90 = percentile(values, 90.0)
    return {
        "n": len(values),
        "median": round(med, 6) if med is not None else None,
        "mean": round(mn, 6) if mn is not None else None,
        "p90": round(p90, 6) if p90 is not None else None,
        "median_c": round(med * 100.0, 4) if med is not None else None,
        "mean_c": round(mn * 100.0, 4) if mn is not None else None,
        "p90_c": round(p90 * 100.0, 4) if p90 is not None else None,
    }


def _evaluate_bars(
    graded_pairs: list[dict[str, Any]],
    *,
    median_bar: float,
    mean_bar: float,
    p90_bar: float,
    require_hit_rate: bool,
) -> dict[str, Any]:
    est_vals = [p["overpayment_est"] for p in graded_pairs if p["overpayment_est"] is not None]
    pow_vals = [p["overpayment_pow"] for p in graded_pairs if p["overpayment_pow"] is not None]
    est_stats = _overpayment_summary(est_vals)
    pow_stats = _overpayment_summary(pow_vals)

    pass_median = est_stats["median"] is not None and est_stats["median"] <= median_bar + 1e-12
    pass_mean = est_stats["mean"] is not None and est_stats["mean"] <= mean_bar + 1e-12
    pass_p90 = est_stats["p90"] is not None and est_stats["p90"] <= p90_bar + 1e-12
    overpayment_pass = bool(pass_median and pass_mean and pass_p90)

    delta_med = None
    convention_risk = False
    if est_stats["median"] is not None and pow_stats["median"] is not None:
        delta_med = abs(est_stats["median"] - pow_stats["median"])
        convention_risk = delta_med > CONVENTION_RISK_THRESHOLD + 1e-12

    # Realized joint hit-rate check: pooled mean(y_joint - p_quoted), slate-clustered 95% CI.
    hr_vals = []
    hr_clusters = []
    for p in graded_pairs:
        if p["y_joint"] is not None and p["p_quoted"] is not None:
            hr_vals.append(p["y_joint"] - p["p_quoted"])
            hr_clusters.append(p["slate_date"])
    if hr_vals:
        hr_ci = clustered_bootstrap_ci(
            hr_vals, hr_clusters, n_boot=BOOTSTRAP_REPS, alpha=0.05, seed=BOOTSTRAP_SEED
        )
        hr_pass = hr_ci["ci_high"] is not None and hr_ci["ci_high"] >= 0.0 - 1e-12
        hr_status = "PASS" if hr_pass else "FAIL"
    else:
        hr_ci = clustered_bootstrap_ci([], [], n_boot=BOOTSTRAP_REPS, alpha=0.05, seed=BOOTSTRAP_SEED)
        hr_pass = None
        hr_status = "INSUFFICIENT_OUTCOMES"

    # Quote-mean sensitivity (computed across pairs where quote-mean exists).
    est_qmean = [p["overpayment_est_mean"] for p in graded_pairs if p["overpayment_est_mean"] is not None]
    pow_qmean = [p["overpayment_pow_mean"] for p in graded_pairs if p["overpayment_pow_mean"] is not None]

    if require_hit_rate:
        all_pass = bool(overpayment_pass and (hr_pass is True))
    else:
        all_pass = bool(overpayment_pass and (hr_pass is not False))

    return {
        "thresholds": {
            "median": median_bar,
            "mean": mean_bar,
            "p90": p90_bar,
            "median_c": round(median_bar * 100.0, 4),
            "mean_c": round(mean_bar * 100.0, 4),
            "p90_c": round(p90_bar * 100.0, 4),
            "convention_risk_c": round(CONVENTION_RISK_THRESHOLD * 100.0, 4),
        },
        "primary_last_pre_lock": {
            "estimated_vig": est_stats,
            "power_devig": pow_stats,
        },
        "sensitivity_quote_mean": {
            "estimated_vig": _overpayment_summary(est_qmean),
            "power_devig": _overpayment_summary(pow_qmean),
        },
        "vig_convention_sensitivity": {
            "median_divergence": round(delta_med, 6) if delta_med is not None else None,
            "median_divergence_c": round(delta_med * 100.0, 4) if delta_med is not None else None,
            "convention_risk": convention_risk,
            "default_single_leg_overround": DEFAULT_SINGLE_LEG_OVERROUND,
        },
        "overpayment_checks": {
            "median_pass": pass_median,
            "mean_pass": pass_mean,
            "p90_pass": pass_p90,
            "all_pass": overpayment_pass,
        },
        "realized_joint_hit_rate": {
            "status": hr_status,
            "ci_upper_not_below_zero": hr_pass,
            "bootstrap": {
                k: (round(v, 6) if isinstance(v, float) else v)
                for k, v in hr_ci.items()
            },
        },
        "all_bars_pass": all_pass,
    }


def _evaluate_per_class(
    pairs: list[dict[str, Any]],
    *,
    median_bar: float,
    mean_bar: float,
    p90_bar: float,
    require_hit_rate: bool,
) -> dict[str, dict[str, Any]]:
    by_class: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for p in pairs:
        by_class[p["class_key"]].append(p)

    out: dict[str, dict[str, Any]] = {}
    for cls_key in sorted(by_class.keys()):
        cls_pairs = by_class[cls_key]
        cls_graded = [p for p in cls_pairs if p["graded"]]
        entry: dict[str, Any] = {
            "class_key": cls_key,
            "sport": cls_pairs[0]["sport"],
            "pair_family": cls_pairs[0]["pair_family"],
            "n_unique_pairs": len(cls_pairs),
            "n_graded_pairs": len(cls_graded),
            "min_graded_required": CLASS_MIN_GRADED,
            "closure_eligible": len(cls_graded) >= CLASS_MIN_GRADED,
        }
        if len(cls_graded) >= CLASS_MIN_GRADED:
            ev = _evaluate_bars(
                cls_graded,
                median_bar=median_bar,
                mean_bar=mean_bar,
                p90_bar=p90_bar,
                require_hit_rate=require_hit_rate,
            )
            entry["status"] = "PASS" if ev["all_bars_pass"] else "FAIL"
            entry["evaluation"] = ev
        else:
            entry["status"] = "INSUFFICIENT_CLASS_N"
            entry["evaluation"] = None
        out[cls_key] = entry
    return out


# ---- Main audit entry point ------------------------------------------------------------

def run_audit(
    *,
    run_date: date | str | None = None,
    sources: Sequence[SourceSpec] | None = None,
    skip_gcs: bool = False,
) -> dict[str, Any]:
    """Execute the W-C1 audit deterministically and return the result dict."""
    if run_date is None:
        rd = datetime.now(timezone.utc).date()
    elif isinstance(run_date, str):
        rd = date.fromisoformat(run_date)
    else:
        rd = run_date
    review_date = rd + timedelta(days=REVIEW_WINDOW_DAYS)

    src_list = list(sources) if sources is not None else discover_default_sources(skip_gcs=skip_gcs)
    collected: list[dict[str, Any]] = []
    source_reports: list[dict[str, Any]] = []
    warnings: list[str] = []

    for spec in src_list:
        rep = _scan_source(spec, collected)
        source_reports.append(rep)
        if not rep["exists"]:
            warnings.append(f"Source absent: {spec.source_id}")
        if rep["error"]:
            warnings.append(f"Source error ({spec.source_id}): {rep['error']}")
        if rep["unexpected_marker_hits"] > 0:
            warnings.append(
                f"UNEXPECTED blend marker hit(s) in non-countable source {spec.source_id}: "
                f"{rep['unexpected_marker_hits']}"
            )

    pairs = _aggregate_pairs(collected)
    graded_pairs = [p for p in pairs if p["graded"]]
    outcome_graded = [p for p in graded_pairs if p["y_joint"] is not None]
    n_unique = len(pairs)
    n_graded = len(graded_pairs)
    n_excluded_3plus = sum(r["excluded_3plus_legs"] for r in source_reports)
    n_excluded_pre_cutoff = sum(r["excluded_pre_cutoff"] for r in source_reports)

    slates = sorted({p["slate_date"] for p in pairs})
    slate_span = {
        "min": slates[0] if slates else None,
        "max": slates[-1] if slates else None,
        "n_slates": len(slates),
    }

    # Determine track and evaluate bars without ever lowering any threshold.
    if n_graded >= FULL_MIN_GRADED:
        track = "FULL_CLOSURE_BAR"
        bars_evaluated = True
        bar_eval = _evaluate_bars(
            graded_pairs,
            median_bar=FULL_BAR_MEDIAN,
            mean_bar=FULL_BAR_MEAN,
            p90_bar=FULL_BAR_P90,
            require_hit_rate=True,
        )
        closure_claim = "PASS" if bar_eval["all_bars_pass"] else "FAIL"
        if bar_eval["vig_convention_sensitivity"]["convention_risk"]:
            warnings.append(
                "CONVENTION_RISK: estimated-vig and power-devig median overpayments "
                "diverge by more than 0.5c"
            )
        per_class = _evaluate_per_class(
            pairs,
            median_bar=FULL_BAR_MEDIAN,
            mean_bar=FULL_BAR_MEAN,
            p90_bar=FULL_BAR_P90,
            require_hit_rate=True,
        )
    elif n_graded >= PROVISIONAL_MIN_N:
        track = "PROVISIONAL_LOW_N_AUDIT"
        bars_evaluated = True
        bar_eval = _evaluate_bars(
            graded_pairs,
            median_bar=PROVISIONAL_BAR_MEDIAN,
            mean_bar=PROVISIONAL_BAR_MEAN,
            p90_bar=PROVISIONAL_BAR_P90,
            require_hit_rate=False,
        )
        closure_claim = "PROVISIONAL_PASS" if bar_eval["all_bars_pass"] else "PROVISIONAL_FAIL"
        if bar_eval["vig_convention_sensitivity"]["convention_risk"]:
            warnings.append(
                "CONVENTION_RISK: estimated-vig and power-devig median overpayments "
                "diverge by more than 0.5c"
            )
        per_class = _evaluate_per_class(
            pairs,
            median_bar=PROVISIONAL_BAR_MEDIAN,
            mean_bar=PROVISIONAL_BAR_MEAN,
            p90_bar=PROVISIONAL_BAR_P90,
            require_hit_rate=False,
        )
    elif n_unique >= PROVISIONAL_MIN_N:
        track = "PROVISIONAL_LOW_N_AUDIT"
        bars_evaluated = False
        bar_eval = None
        closure_claim = "NONE"
        warnings.append(
            f"PROVISIONAL_LOW_N_AUDIT awaiting grading: n_unique={n_unique}, n_graded={n_graded}"
        )
        per_class = _evaluate_per_class(
            pairs,
            median_bar=PROVISIONAL_BAR_MEDIAN,
            mean_bar=PROVISIONAL_BAR_MEAN,
            p90_bar=PROVISIONAL_BAR_P90,
            require_hit_rate=False,
        )
    else:
        track = "UNVERIFIED_LOW_FLOW"
        bars_evaluated = False
        bar_eval = None
        closure_claim = "NONE"
        per_class = _evaluate_per_class(
            pairs,
            median_bar=FULL_BAR_MEDIAN,
            mean_bar=FULL_BAR_MEAN,
            p90_bar=FULL_BAR_P90,
            require_hit_rate=True,
        )

    return {
        "audit_id": "W-C1",
        "ops_ref": "MAK-02 / OPS-134",
        "ruling_date": "2026-12-29",
        "run_date": rd.isoformat(),
        "review_date": review_date.isoformat(),
        "cutoff_ts_iso": BLEND_MERGE_CUTOFF_ISO,
        "definitions": {
            "leg_spec": "{market}|{player}|{stat}|{line}|{side}",
            "pair_key": "(game_id, sorted(leg1_spec, leg2_spec))",
            "class_key": "{sport}|{pair_family}",
            "marker_rule": (
                "sgp_market_blend note with rho_derived/rho_market/rho_blend "
                "OR daemon ledger row with mode == 'shadow' (rfq_quotes) / 'rfq_shadow' (decisions)"
            ),
            "overpayment": "p_quoted - p_fair_witness (contract units; 0.005 = 0.5c)",
            "aggregation_primary": "last pre-lock quote (ts < lock_ts when lock_ts present)",
            "aggregation_sensitivity": "mean of pre-lock quotes (computed when n > 0)",
            "default_single_leg_overround": DEFAULT_SINGLE_LEG_OVERROUND,
        },
        "sources": source_reports,
        "n_raw_emissions": len(collected),
        "n_unique_pairs": n_unique,
        "n_graded_pairs": n_graded,
        "n_ungraded_pairs": n_unique - n_graded,
        "n_outcome_graded_pairs": len(outcome_graded),
        "n_excluded_pre_cutoff": n_excluded_pre_cutoff,
        "n_excluded_3plus_legs": n_excluded_3plus,
        "slate_date_span": slate_span,
        "track": track,
        "bars_evaluated": bars_evaluated,
        "closure_claim": closure_claim,
        "bar_evaluation": bar_eval,
        "per_class": per_class,
        "scope_guard": {
            "unmeasured_classes_closed": False,
            "three_plus_leg_combos_closed": False,
            "venue_tape_countable": False,
        },
        "warnings": warnings,
    }


def format_summary(result: dict[str, Any]) -> str:
    """Format a plain-text human summary of a W-C1 audit result."""
    lines = [
        f"W-C1 MAK-02/OPS-134 Shadow-Pair Closure Audit",
        f"Run date: {result['run_date']} | Review date: {result['review_date']}",
        f"Cutoff: strictly after {result['cutoff_ts_iso']}",
        f"Track: {result['track']} | Bars evaluated: {result['bars_evaluated']} | Claim: {result['closure_claim']}",
        (
            f"Counts: raw_emissions={result['n_raw_emissions']} "
            f"unique_pairs={result['n_unique_pairs']} "
            f"graded={result['n_graded_pairs']} "
            f"outcomes={result['n_outcome_graded_pairs']} "
            f"excluded_pre_cutoff={result['n_excluded_pre_cutoff']} "
            f"excluded_3plus_legs={result['n_excluded_3plus_legs']}"
        ),
    ]
    span = result["slate_date_span"]
    lines.append(f"Slate span: {span['min']} .. {span['max']} ({span['n_slates']} slates)")

    ev = result.get("bar_evaluation")
    if ev is not None:
        est = ev["primary_last_pre_lock"]["estimated_vig"]
        pw = ev["primary_last_pre_lock"]["power_devig"]
        thr = ev["thresholds"]
        lines.append(
            f"Overpayment (est-vig, last pre-lock): "
            f"median={est['median_c']}c (<= {thr['median_c']}c), "
            f"mean={est['mean_c']}c (<= {thr['mean_c']}c), "
            f"p90={est['p90_c']}c (<= {thr['p90_c']}c)"
        )
        lines.append(
            f"Overpayment (power-devig): median={pw['median_c']}c | "
            f"divergence={ev['vig_convention_sensitivity']['median_divergence_c']}c | "
            f"convention_risk={ev['vig_convention_sensitivity']['convention_risk']}"
        )
        hr = ev["realized_joint_hit_rate"]
        lines.append(
            f"Joint hit-rate check: status={hr['status']} "
            f"mean={hr['bootstrap']['point']} "
            f"ci=[{hr['bootstrap']['ci_low']}, {hr['bootstrap']['ci_high']}]"
        )

    lines.append("Sources:")
    for s in result["sources"]:
        tag = "countable" if s["countable"] else "NON-COUNTABLE"
        status = "ok" if s["exists"] else "absent"
        lines.append(
            f"  - {s['source_id']} [{tag}, {status}]: "
            f"files={s['files_scanned']} rows={s['rows_scanned']} "
            f"marker_hits={s['marker_hits']} countable={s['countable_emissions']}"
        )

    if result["per_class"]:
        lines.append("Per-class scoping (min 25 graded each):")
        for ck, ce in result["per_class"].items():
            lines.append(
                f"  - {ck}: unique={ce['n_unique_pairs']} graded={ce['n_graded_pairs']} "
                f"eligible={ce['closure_eligible']} status={ce['status']}"
            )

    if result["warnings"]:
        lines.append("Warnings:")
        for w in result["warnings"]:
            lines.append(f"  ! {w}")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="W-C1 MAK-02 / OPS-134 shadow-pair closure audit (read-only)."
    )
    ap.add_argument(
        "--run-date",
        default=None,
        help="ISO date YYYY-MM-DD (default: today UTC). Sets review_date = run_date + 21d.",
    )
    ap.add_argument(
        "--out",
        required=True,
        help="Output directory where w_c1_result.json will be written.",
    )
    ap.add_argument(
        "--skip-gcs",
        action="store_true",
        help="Skip scanning GCS production_derived/ Parquet partitions.",
    )
    args = ap.parse_args(argv)

    result = run_audit(run_date=args.run_date, skip_gcs=args.skip_gcs)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "w_c1_result.json"
    out_path.write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(format_summary(result))
    print(f"Wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
