"""
OPS-226 S2 game-market midpoint pricing construction (`pricing_construction.py`).

Authority:
    ~/workspace/beezy/argon-rulings/2026-12-27-exact-strike-prot-anchored-ladder-NEON-RULING.md
    Questions 1, 2, 3(c), 4(a), and 6 (Dec 27, 2026), with Luc's go (Dec 28, 2026, 23:42 CT).

De-vig coordinator decision:
    Uses the package's standing per-book proportional de-vig,
    `fair = p_yes / (p_yes + p_no)`, identical to `TapeConsensus.leg_constituents`
    and to the fallback analysis that validated this construction. Note that the
    ruling text says "Power/log de-vig (matching the standing two-way de-vig
    standard)"; that parenthetical is inconsistent with the ruling's own evidence
    base and with this package, both of which use proportional. No power de-vig
    is used anywhere here.

Dec 29, 2026 Astra tightening (Luc-approved, 08:41 CT):
    Single-book midpoint constructions are now shadow-only
    (`midpoint_single_book_shadow`, excluded from `CONSTRUCTED_PRICE_SOURCES`
    so they cannot clear live book-count gating), requiring at least 2 distinct
    books for live constructed legs. The power/log de-vig variant
    (`power_devig_fair`) is now computed strictly as a shadow journal field
    (`devig_power_p`, `devig_abs_diff`) for the settling test while the
    shipped pricing method remains proportional.
"""

from __future__ import annotations

import math
import statistics

from consensus_tape import EXCLUDED_BOOKS, MAX_PAIR_SUM, MIN_PAIR_SUM

# Constants from the Dec 27, 2026 Neon ruling (Q1, Q2, Q3(c), Q6)
CORROBORATION_TOL = 0.015
BRACKET_MAX_PAIR_SUM = 1.085  # per-book overround exclusion for brackets
BRACKET_SYNC_MAX_S = 120.0
NBA_GAP_REJECT = 0.075        # markets "total" and "spread" only
KEY_NUMBER_GAP_FLAG = 0.045   # journal flag only; no pricing effect
PRICE_SOURCE_TAGS = (
    "direct_2book",
    "direct_1book_corroborated",
    "midpoint_bracket",
    "midpoint_single_book_shadow",
    "anchored_dist_prop",
    "prot_adjusted",
    "model_fv_prop",
    "prot_model_fv",
    "lastknown_tape",
    "parlayapi_ref",
)


def power_devig_fair(p_yes: float, p_no: float) -> float:
    """Power/log de-vig fair for one two-sided book (shadow measurement only).

    Solves k >= 1 by bisection so p_yes**k + p_no**k == 1 and returns
    p_yes**k normalized. When the pair carries no overround
    (p_yes + p_no <= 1 + 1e-12) it equals the proportional fair.
    Never used for a shipped price in this build.
    """
    total = p_yes + p_no
    if total <= 1.0 + 1e-12:
        return float(p_yes / total)
    lo = 1.0
    hi = 64.0
    for _ in range(80):
        mid = (lo + hi) * 0.5
        f_mid = (p_yes ** mid) + (p_no ** mid) - 1.0
        if f_mid > 0.0:
            lo = mid
        else:
            hi = mid
    k = (lo + hi) * 0.5
    yk = p_yes ** k
    nk = p_no ** k
    return float(yk / (yk + nk))


def line_consensus(
    books: dict | None,
    *,
    now: float,
    max_age_s: float,
    pair_sum_cap: float,
) -> dict | None:
    """Compute per-line de-vigged consensus from a raw books dict (`book -> side -> _SideRow`).

    Applies the standing inclusion rules matching `TapeConsensus._direct_constituents`
    (with an additional `pair_sum_cap` ceiling) and both-sided freshness bounds
    `0 <= now - ts <= max_age_s`. Returns `None` if no book qualifies or if
    included books disagree on `bb_event`.
    """
    if not books:
        return None
    cap = min(MAX_PAIR_SUM, float(pair_sum_cap))
    now_f = float(now)
    max_age_f = float(max_age_s)

    included: list[dict] = []
    events: set[str] = set()
    for book, sides in books.items():
        if book in EXCLUDED_BOOKS:
            continue
        if not sides:
            continue
        y = sides.get("yes")
        n = sides.get("no")
        if y is None or n is None:
            continue
        if y.removed or n.removed:
            continue
        if y.is_placeholder_cap or n.is_placeholder_cap:
            continue
        y_prob = float(y.prob)
        n_prob = float(n.prob)
        if not (math.isfinite(y_prob) and math.isfinite(n_prob)):
            continue
        if y_prob <= 0.0 or n_prob <= 0.0:
            continue
        if not y.bb_event or not n.bb_event or y.bb_event != n.bb_event:
            continue
        denom = y_prob + n_prob
        if denom < MIN_PAIR_SUM - 1e-12 or denom > cap + 1e-12:
            continue
        events.add(str(y.bb_event))
        # Coordinator decision: proportional de-vig (p_yes / (p_yes + p_no)),
        # matching TapeConsensus.leg_constituents and the ruling's evidence base.
        included.append({
            "book": book,
            "fair": float(y_prob / denom),
            "fair_power": power_devig_fair(y_prob, n_prob),
            "ts_a": float(y.t),
            "ts_b": float(n.t),
            "qts_a": y.quote_ts,
            "qts_b": n.quote_ts,
            "bb_event": str(y.bb_event),
        })

    if not included or len(events) != 1:
        return None

    fresh: list[dict] = []
    for b in included:
        age_a = now_f - b["ts_a"]
        age_b = now_f - b["ts_b"]
        if (
            math.isfinite(age_a)
            and math.isfinite(age_b)
            and 0.0 <= age_a <= max_age_f + 1e-9
            and 0.0 <= age_b <= max_age_f + 1e-9
        ):
            fresh.append(b)

    if not fresh:
        return None

    oldest_qts: float | None = None
    newest_qts: float | None = None
    n_quote_missing = 0
    for b in fresh:
        qa = b["qts_a"]
        qb = b["qts_b"]
        if qa is None or qb is None:
            n_quote_missing += 1
        stamps = [float(s) for s in (qa, qb) if s is not None]
        if stamps:
            lo_b = min(stamps)
            hi_b = max(stamps)
            oldest_qts = lo_b if oldest_qts is None else min(oldest_qts, lo_b)
            newest_qts = hi_b if newest_qts is None else max(newest_qts, hi_b)

    return {
        "p": float(statistics.median(b["fair"] for b in fresh)),
        "p_power": float(statistics.median(b["fair_power"] for b in fresh)),
        "n_books": len(fresh),
        "book_names": frozenset(b["book"] for b in fresh),
        "conservative_ts": float(min(min(b["ts_a"], b["ts_b"]) for b in fresh)),
        "newest_ts": float(max(max(b["ts_a"], b["ts_b"]) for b in fresh)),
        "oldest_quote_ts": oldest_qts,
        "newest_quote_ts": newest_qts,
        "n_quote_missing": n_quote_missing,
        "bb_event": next(iter(events)),
    }


def construct_price(
    *,
    direct_books: dict | None,
    low_books: dict | None,
    high_books: dict | None,
    now: float,
    max_age_s: float,
    market: str,
) -> dict | None:
    """Construct or corroborate a game-market leg price from adjacent brackets.

    Implements Neon ruling Q1, Q2, Q3(c), and Q6. Returns `None` when
    construction is not triggered (`direct_n >= 2`) or when any guard fails.
    """
    now_f = float(now)
    max_age_f = float(max_age_s)

    direct = line_consensus(
        direct_books,
        now=now_f,
        max_age_s=max_age_f,
        pair_sum_cap=MAX_PAIR_SUM,
    )
    direct_n = 0 if direct is None else direct["n_books"]
    if direct_n >= 2:
        return None

    low = line_consensus(
        low_books,
        now=now_f,
        max_age_s=max_age_f,
        pair_sum_cap=BRACKET_MAX_PAIR_SUM,
    )
    high = line_consensus(
        high_books,
        now=now_f,
        max_age_s=max_age_f,
        pair_sum_cap=BRACKET_MAX_PAIR_SUM,
    )
    if low is None or high is None:
        return None
    if low["bb_event"] != high["bb_event"]:
        return None
    if direct is not None and direct["bb_event"] != low["bb_event"]:
        return None

    # Monotonicity (hard fail-closed)
    if not (low["p"] > high["p"]):
        return None

    sync_delta = abs(low["conservative_ts"] - high["conservative_ts"])
    if sync_delta > BRACKET_SYNC_MAX_S:
        return None

    age_constructed = max(now_f - low["conservative_ts"], now_f - high["conservative_ts"])
    if age_constructed > max_age_f + 1e-9:
        return None

    gap = low["p"] - high["p"]
    if market in ("total", "spread") and gap > NBA_GAP_REJECT:
        return None

    midpoint = (low["p"] + high["p"]) / 2.0

    def _combine_quote_stats(lines: tuple[dict, ...]) -> tuple[float | None, float | None, int]:
        old_vals = [float(ln["oldest_quote_ts"]) for ln in lines if ln["oldest_quote_ts"] is not None]
        new_vals = [float(ln["newest_quote_ts"]) for ln in lines if ln["newest_quote_ts"] is not None]
        missing = sum(int(ln["n_quote_missing"]) for ln in lines)
        return (min(old_vals) if old_vals else None, max(new_vals) if new_vals else None, missing)

    detail = {
        "bracket_gap": float(gap),
        "max_bracket_age_sec": float(age_constructed),
        "bracket_sync_delta_sec": float(sync_delta),
        "key_number_flag": bool(gap > KEY_NUMBER_GAP_FLAG),
        "bb_event": str(low["bb_event"]),
        "bracket_low_books": sorted(low["book_names"]),
        "bracket_high_books": sorted(high["book_names"]),
        "bracket_low_p": float(low["p"]),
        "bracket_high_p": float(high["p"]),
    }

    if direct_n == 1:
        assert direct is not None
        if abs(direct["p"] - midpoint) <= CORROBORATION_TOL:
            oldest_qts, newest_qts, n_missing = _combine_quote_stats((low, high, direct))
            p_cons_yes = float(direct["p"])
            devig_power_p = float(direct["p_power"])
            return {
                "p_cons_yes": p_cons_yes,
                "price_source": "direct_1book_corroborated",
                "source_ts": float(direct["conservative_ts"]),
                "n_books": len(direct["book_names"] | low["book_names"] | high["book_names"]),
                **detail,
                "oldest_quote_ts": oldest_qts,
                "newest_quote_ts": newest_qts,
                "n_quote_missing": n_missing,
                "devig_power_p": devig_power_p,
                "devig_abs_diff": abs(p_cons_yes - devig_power_p),
            }
        return None

    distinct = low["book_names"] | high["book_names"]
    tag = "midpoint_bracket" if len(distinct) >= 2 else "midpoint_single_book_shadow"
    oldest_qts, newest_qts, n_missing = _combine_quote_stats((low, high))
    p_cons_yes = float(midpoint)
    devig_power_p = float((low["p_power"] + high["p_power"]) / 2.0)
    return {
        "p_cons_yes": p_cons_yes,
        "price_source": tag,
        "source_ts": float(min(low["conservative_ts"], high["conservative_ts"])),
        "n_books": len(distinct),
        **detail,
        "oldest_quote_ts": oldest_qts,
        "newest_quote_ts": newest_qts,
        "n_quote_missing": n_missing,
        "devig_power_p": devig_power_p,
        "devig_abs_diff": abs(p_cons_yes - devig_power_p),
    }
