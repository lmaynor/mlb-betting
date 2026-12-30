#!/usr/bin/env python3
"""OPS-226 S2 pure-speed Step 4: wall-clock burst stress corpus & driver.

Builds a deterministic NDJSON stress corpus for `s2-intake --mode replay`:
  * 3,000-frame connect burst over 14 s: snapshot frames with `created_ts`
    spread uniformly over the 120 s before the anchor (so most are stale at
    intake and a minority land inside the 15 s bound as Snapshot-tier
    survivors), sampled from recent decided funnel legs (read-only).
  * 500 `rfq_deleted` frames targeting burst `rfq_id`s.
  * Synthetic live frames at 5/s during seconds 0-20 (100 frames, created_ts =
    injection time, i.e., venue age = 0 s) — the measured class.
  * 30 synthetic `quote_accepted` lifecycle frames, each 50 ms after a chosen
    target frame's arrival, referencing that frame's real `rfq_id`.

Driver mode warms `core_runtime.py --shadow` against a scratch state dir FIRST
(so loading the BestBook tape does not age out fresh frames), verifies template
leg resolvability against the warmed `TapeSnapshotService`, then anchors the
corpus `created_ts` timestamps to wall clock and launches the release
`s2-intake --mode replay --external-consumer` binary against a temp socket dir.
(`s2-intake` runs its own in-process fake broker on `<socket_dir>/fake-broker.sock`
in replay mode.) Collects `intake_metrics.json`, `core_stage_metrics.jsonl`,
`core_summary.json`, and runs `stage_budgets`.

NOTE: Does NOT start any live process, never writes to the live S2 state dir.
"""

from __future__ import annotations

import argparse
import asyncio
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import random
import sqlite3
import subprocess
import sys
import tempfile
import time
from typing import Any

_THIS_DIR = Path(__file__).resolve().parent
_PKG_DIR = _THIS_DIR.parent
_REPO_ROOT = _PKG_DIR.parent.parent
if str(_PKG_DIR) not in sys.path:
    sys.path.insert(0, str(_PKG_DIR))
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

DEFAULT_FUNNEL_DB = "/home/hatch/workspace/beezy/mak02-participation-s2/funnel.sqlite3"
DEFAULT_TAPE_PATH = "/home/hatch/workspace/beezy/live-odds-measurement/bestbook_books.jsonl"
DEFAULT_INTAKE_BIN = str(_PKG_DIR / "s2-intake" / "target" / "release" / "s2-intake")
LIVE_S2_STATE_DIR = Path("~/workspace/beezy/mak02-participation-s2").expanduser().resolve()

BURST_COUNT = 3000
BURST_DURATION_MS = 14000.0
SNAPSHOT_WINDOW_S = 120.0
DELETED_COUNT = 500
LIVE_RATE_PER_S = 5.0
LIVE_DURATION_S = 20.0
LIFECYCLE_COUNT = 30
LIFECYCLE_DELAY_MS = 50.0
DEFAULT_TEMPLATE_WINDOW_S = 86400.0
MIN_RESOLVABLE_FRAC = 0.5
MIN_RESOLVED_LEG_SETS = 10
NON_POOL_REASONS = ("STALE_AT_INTAKE", "S2_ABSTAIN_FV_MISSING")
_TEMPLATE_SCAN_STALE_STREAK = 2000


class InsufficientTemplatesError(RuntimeError):
    """Raised when a real stress run lacks enough resolving pool-class templates."""


def _iso_z(epoch_s: float) -> str:
    return datetime.fromtimestamp(epoch_s, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def load_funnel_templates(
    db_path: str,
    limit: int = 2000,
    *,
    template_window_s: float | None = DEFAULT_TEMPLATE_WINDOW_S,
    now_ts: float | None = None,
) -> list[dict[str, Any]]:
    """Read recent decided NBA RFQ leg templates strictly read-only from `funnel.sqlite3`.

    Scans backward by `rowid DESC` so querying a large funnel DB stays bounded
    to the requested `template_window_s` window before `now_ts`.
    """
    uri = f"file:{db_path}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    try:
        cols = {
            str(r[1])
            for r in conn.execute("PRAGMA table_info(funnel_rfqs)").fetchall()
        }
        has_received = "received_ts" in cols
        has_first_seen = "first_seen_ts" in cols
        has_action = "decision_action" in cols
        has_reason = "decision_reason" in cols

        select_parts = [
            "market_ticker",
            "contracts_raw",
            "target_cost_dollars",
            "target_cost_excludes_fees",
            "legs_json",
            "game_keys_json",
            "earliest_start_ts",
            "received_ts" if has_received else "NULL",
            "first_seen_ts" if has_first_seen else "NULL",
            "decision_action" if has_action else "NULL",
            "decision_reason" if has_reason else "NULL",
        ]
        cutoff = None
        if template_window_s is not None and has_received:
            ref_now = time.time() if now_ts is None else float(now_ts)
            cutoff = ref_now - float(template_window_s)

        sql = f"SELECT {', '.join(select_parts)} FROM funnel_rfqs ORDER BY rowid DESC"
        cur = conn.execute(sql)

        templates: list[dict[str, Any]] = []
        stale_streak = 0
        for row in cur:
            (
                market_ticker,
                contracts_raw,
                tc,
                tc_excl,
                legs_json,
                game_keys_json,
                earliest_start_ts,
                received_ts,
                first_seen_ts,
                decision_action,
                decision_reason,
            ) = row
            if cutoff is not None:
                order_ts = received_ts if received_ts is not None else first_seen_ts
                if order_ts is not None and float(order_ts) < cutoff:
                    stale_streak += 1
                    if stale_streak >= _TEMPLATE_SCAN_STALE_STREAK:
                        break
                    continue
                stale_streak = 0
                if received_ts is None or float(received_ts) < cutoff:
                    continue

            if not legs_json:
                continue
            if has_action and decision_action is None:
                continue
            if has_reason and decision_reason in ("STALE_AT_INTAKE", "RFQ_DELETED_EVICTED"):
                continue

            try:
                legs = json.loads(legs_json)
            except (TypeError, ValueError):
                continue
            if not isinstance(legs, list) or not legs:
                continue
            gks: list[str] = []
            if game_keys_json:
                try:
                    parsed_gks = json.loads(game_keys_json)
                    if isinstance(parsed_gks, list):
                        gks = [str(g) for g in parsed_gks if isinstance(g, str)]
                except (TypeError, ValueError):
                    pass
            templates.append({
                "market_ticker": market_ticker or "KXMVECROSSCATEGORY-STRESS",
                "contracts_raw": contracts_raw,
                "target_cost_dollars": tc,
                "target_cost_excludes_fees": tc_excl,
                "legs": legs,
                "game_keys": gks,
                "earliest_start_ts": earliest_start_ts,
                "received_ts": float(received_ts) if received_ts is not None else None,
                "decision_action": str(decision_action) if decision_action is not None else None,
                "decision_reason": str(decision_reason) if decision_reason is not None else None,
            })
            if len(templates) >= int(limit):
                break
    finally:
        conn.close()

    if not templates:
        win_msg = (
            f" within last {template_window_s}s"
            if template_window_s is not None
            else ""
        )
        raise RuntimeError(f"no usable decided legs_json rows found in {db_path}{win_msg}")
    return templates


def _template_leg_set(tpl: dict[str, Any]) -> tuple[str, ...]:
    return tuple(sorted({
        str(leg["market_ticker"])
        for leg in (tpl.get("legs") or [])
        if isinstance(leg, dict) and leg.get("market_ticker")
    }))


def _is_pool_class(tpl: dict[str, Any]) -> bool:
    return tpl.get("decision_reason") not in NON_POOL_REASONS


def _is_quote_class(tpl: dict[str, Any]) -> bool:
    return tpl.get("decision_action") == "QUOTE" and _is_pool_class(tpl)


def _evaluate_resolvability(
    templates: list[dict[str, Any]],
    tape: Any,
) -> tuple[set[tuple[str, ...]], set[tuple[str, ...]], dict[str, bool]]:
    distinct_leg_sets: set[tuple[str, ...]] = set()
    for tpl in templates:
        leg_set = _template_leg_set(tpl)
        if leg_set:
            distinct_leg_sets.add(leg_set)

    ticker_ok: dict[str, bool] = {}
    resolved_sets: set[tuple[str, ...]] = set()
    for leg_set in sorted(distinct_leg_sets):
        all_found = True
        for tk in leg_set:
            ok = ticker_ok.get(tk)
            if ok is None:
                ok = tape.leg(tk) is not None
                ticker_ok[tk] = ok
            if not ok:
                all_found = False
        if all_found:
            resolved_sets.add(leg_set)
    return distinct_leg_sets, resolved_sets, ticker_ok


def check_template_resolvability(
    templates: list[dict[str, Any]],
    tape: Any,
    *,
    tape_path: str | None = None,
    warn_threshold: float = MIN_RESOLVABLE_FRAC,
) -> dict[str, Any]:
    """Check how many distinct template leg-sets fully resolve on a warmed tape service."""
    distinct_leg_sets, resolved_sets, ticker_ok = _evaluate_resolvability(templates, tape)
    resolved_count = len(resolved_sets)
    total_sets = len(distinct_leg_sets)
    resolve_frac = (resolved_count / total_sets) if total_sets > 0 else 0.0
    below_threshold = (total_sets == 0) or (resolve_frac < warn_threshold)
    result = {
        "tape_path": str(Path(tape_path).expanduser().resolve()) if tape_path else None,
        "distinct_leg_sets": total_sets,
        "resolved_leg_sets": resolved_count,
        "resolve_frac": round(resolve_frac, 4),
        "distinct_tickers": len(ticker_ok),
        "resolved_tickers": sum(1 for ok in ticker_ok.values() if ok),
        "warn_threshold": warn_threshold,
        "below_threshold": below_threshold,
    }
    if below_threshold:
        pct = resolve_frac * 100.0
        thresh_pct = warn_threshold * 100.0
        print(
            f"WARNING: template resolvability LOW: {resolved_count}/{total_sets} "
            f"distinct leg-sets ({pct:.1f}%) fully resolve on tape "
            f"{result['tape_path'] or '<unknown>'} (threshold {thresh_pct:.0f}%). "
            "Stress run will likely hit S2_ABSTAIN_FV_MISSING instead of exercising the pool!",
            file=sys.stderr,
            flush=True,
        )
    return result


def filter_and_classify_templates(
    templates: list[dict[str, Any]],
    tape: Any | None = None,
    *,
    resolved_only: bool = True,
    tape_path: str | None = None,
    warn_threshold: float = MIN_RESOLVABLE_FRAC,
    min_resolved_leg_sets: int = MIN_RESOLVED_LEG_SETS,
) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, Any] | None]:
    """Filter templates to resolving leg-sets (when enabled) and compute class counts."""
    templates_loaded = len(templates)
    resolvability: dict[str, Any] | None = None
    leg_sets_resolved: int | None = None

    if tape is not None:
        distinct_leg_sets, resolved_sets, ticker_ok = _evaluate_resolvability(templates, tape)
        leg_sets_resolved = len(resolved_sets)
        total_sets = len(distinct_leg_sets)
        resolve_frac = (leg_sets_resolved / total_sets) if total_sets > 0 else 0.0
        below_threshold = (total_sets == 0) or (resolve_frac < warn_threshold)
        resolvability = {
            "tape_path": str(Path(tape_path).expanduser().resolve()) if tape_path else None,
            "distinct_leg_sets": total_sets,
            "resolved_leg_sets": leg_sets_resolved,
            "resolve_frac": round(resolve_frac, 4),
            "distinct_tickers": len(ticker_ok),
            "resolved_tickers": sum(1 for ok in ticker_ok.values() if ok),
            "warn_threshold": warn_threshold,
            "below_threshold": below_threshold,
        }
        if below_threshold:
            pct = resolve_frac * 100.0
            thresh_pct = warn_threshold * 100.0
            print(
                f"WARNING: template resolvability LOW: {leg_sets_resolved}/{total_sets} "
                f"distinct leg-sets ({pct:.1f}%) fully resolve on tape "
                f"{resolvability['tape_path'] or '<unknown>'} (threshold {thresh_pct:.0f}%). "
                "Stress run will likely hit S2_ABSTAIN_FV_MISSING instead of exercising the pool!",
                file=sys.stderr,
                flush=True,
            )
        kept = (
            [tpl for tpl in templates if _template_leg_set(tpl) in resolved_sets]
            if resolved_only
            else list(templates)
        )
    else:
        kept = list(templates)

    pool_class_count = sum(1 for tpl in kept if _is_pool_class(tpl))
    quote_class_count = sum(1 for tpl in kept if _is_quote_class(tpl))
    insufficient = (
        tape is not None
        and (
            leg_sets_resolved is None
            or leg_sets_resolved < min_resolved_leg_sets
            or pool_class_count == 0
        )
    )
    if insufficient:
        print(
            f"WARNING: insufficient resolving pricing-reached templates: "
            f"templates_loaded={templates_loaded} leg_sets_resolved={leg_sets_resolved} "
            f"(min {min_resolved_leg_sets}) pool_class_count={pool_class_count} "
            f"quote_class_count={quote_class_count}. "
            "Stress run cannot reliably exercise the worker pool!",
            file=sys.stderr,
            flush=True,
        )

    stats = {
        "templates_loaded": templates_loaded,
        "leg_sets_resolved": leg_sets_resolved,
        "pool_class_count": pool_class_count,
        "quote_class_count": quote_class_count,
        "templates_resolved_only": bool(resolved_only and tape is not None),
        "insufficient": insufficient,
    }
    return kept, stats, resolvability


def _build_rfq_msg(
    rfq_id: str,
    tpl: dict[str, Any],
    created_ts: float,
) -> dict[str, Any]:
    msg: dict[str, Any] = {
        "id": rfq_id,
        "market_ticker": tpl.get("market_ticker") or "KXMVECROSSCATEGORY-STRESS",
        "mve_selected_legs": tpl["legs"],
        "created_ts": _iso_z(created_ts),
    }
    if tpl.get("contracts_raw") is not None:
        msg["contracts_fp"] = f"{float(tpl['contracts_raw']):.2f}"
    if tpl.get("target_cost_dollars") is not None:
        msg["target_cost_dollars"] = f"{float(tpl['target_cost_dollars']):.2f}"
    if tpl.get("target_cost_excludes_fees") is not None:
        msg["target_cost_excludes_fees"] = bool(int(tpl["target_cost_excludes_fees"]))
    return msg


def build_stress_events(
    *,
    templates: list[dict[str, Any]],
    burst_count: int = BURST_COUNT,
    burst_duration_ms: float = BURST_DURATION_MS,
    snapshot_window_s: float = SNAPSHOT_WINDOW_S,
    deleted_count: int = DELETED_COUNT,
    live_rate_per_s: float = LIVE_RATE_PER_S,
    live_duration_s: float = LIVE_DURATION_S,
    lifecycle_count: int = LIFECYCLE_COUNT,
    lifecycle_delay_ms: float = LIFECYCLE_DELAY_MS,
    freshness_bound_s: float = 15.0,
    seed: int = 20261230,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Build unanchored stress events (with `created_offset_s` relative to replay start).

    Keeping offsets relative lets the driver warm `core_runtime` first and anchor
    `created_ts` right before spawning `s2-intake`.
    """
    if not templates:
        raise ValueError("templates must be non-empty")
    if burst_count < 0:
        raise ValueError("burst_count must be >= 0")
    if deleted_count < 0:
        raise ValueError("deleted_count must be >= 0")
    if snapshot_window_s <= 0:
        raise ValueError("snapshot_window_s must be > 0")

    pool_indices = [idx for idx, tpl in enumerate(templates) if _is_pool_class(tpl)]
    quote_indices = [idx for idx, tpl in enumerate(templates) if _is_quote_class(tpl)]
    active_indices = pool_indices if pool_indices else list(range(len(templates)))
    active_cursor = 0

    rng = random.Random(seed)
    step_ms = burst_duration_ms / max(1, burst_count)
    events: list[dict[str, Any]] = []
    snapshot_candidates: list[dict[str, Any]] = []
    snapshot_survivors: list[dict[str, Any]] = []
    live_candidates: list[dict[str, Any]] = []
    live_rfq_ids: list[str] = []
    snapshot_rfq_ids: list[str] = []

    # Connect burst: all snapshot frames with created_ts spread over the 120 s before anchor.
    # Burst survivors draw from pool-class templates (falling back to any kept template).
    for i in range(burst_count):
        at_ms = min(burst_duration_ms, max(0.0, (i + rng.random()) * step_ms))
        rfq_id = f"stress-{seed}-b{i:05d}"
        created_offset_s = -rng.uniform(0.0, snapshot_window_s)
        venue_age_at_arrival_s = (at_ms / 1000.0) - created_offset_s
        is_survivor = venue_age_at_arrival_s <= freshness_bound_s
        if is_survivor:
            tpl_idx = active_indices[active_cursor % len(active_indices)]
            active_cursor += 1
        else:
            tpl_idx = i % len(templates)
        tpl = templates[tpl_idx]
        is_pool = _is_pool_class(tpl)
        is_quote = _is_quote_class(tpl)
        cand = {
            "rfq_id": rfq_id,
            "at_ms": round(at_ms, 3),
            "market_ticker": tpl.get("market_ticker") or "KXMVECROSSCATEGORY-STRESS",
            "template_class": "quote" if is_quote else ("pool" if is_pool else "other"),
            "is_pool": is_pool,
            "is_quote": is_quote,
        }
        snapshot_rfq_ids.append(rfq_id)
        snapshot_candidates.append(cand)
        if is_survivor:
            snapshot_survivors.append(cand)
        events.append({
            "kind": "rfq_created",
            "cohort": "snapshot",
            "at_ms": cand["at_ms"],
            "rfq_id": rfq_id,
            "created_offset_s": created_offset_s,
            "template_idx": tpl_idx,
        })

    # Synthetic live frames at 5/s over [0, 20 s): created_ts = injection time (measured class).
    # Built from pool-class templates (falling back to any kept template if pool-class is empty).
    n_live = int(round(live_rate_per_s * live_duration_s))
    live_step_ms = 1000.0 / max(1e-9, live_rate_per_s)
    for j in range(n_live):
        at_ms = round(j * live_step_ms, 3)
        rfq_id = f"stress-{seed}-live{j:04d}"
        tpl_idx = active_indices[active_cursor % len(active_indices)]
        active_cursor += 1
        tpl = templates[tpl_idx]
        is_pool = _is_pool_class(tpl)
        is_quote = _is_quote_class(tpl)
        live_rfq_ids.append(rfq_id)
        live_candidates.append({
            "rfq_id": rfq_id,
            "at_ms": at_ms,
            "market_ticker": tpl.get("market_ticker") or "KXMVECROSSCATEGORY-STRESS",
            "template_class": "quote" if is_quote else ("pool" if is_pool else "other"),
            "is_pool": is_pool,
            "is_quote": is_quote,
        })
        events.append({
            "kind": "rfq_created",
            "cohort": "live",
            "at_ms": at_ms,
            "rfq_id": rfq_id,
            "created_offset_s": at_ms / 1000.0,
            "template_idx": tpl_idx,
        })

    # Lifecycle quote_accepted frames prefer: quote-class dispatched frames, then pool-class
    # dispatched frames, then any dispatched frame, then any remaining snapshot frame.
    # Within each class tier, snapshot survivors precede live frames.
    if lifecycle_count > len(snapshot_candidates) + len(live_candidates):
        raise ValueError(
            f"cannot emit {lifecycle_count} lifecycle frames from only "
            f"{len(snapshot_candidates) + len(live_candidates)} created frames"
        )
    lc_tiers = [
        [c for c in snapshot_survivors if c["is_quote"]],
        [c for c in live_candidates if c["is_quote"]],
        [c for c in snapshot_survivors if c["is_pool"]],
        [c for c in live_candidates if c["is_pool"]],
        snapshot_survivors,
        live_candidates,
        snapshot_candidates,
    ]
    chosen_targets: list[dict[str, Any]] = []
    chosen_target_ids: set[str] = set()
    for tier in lc_tiers:
        if len(chosen_targets) >= lifecycle_count:
            break
        remaining = [c for c in tier if c["rfq_id"] not in chosen_target_ids]
        if not remaining:
            continue
        need = lifecycle_count - len(chosen_targets)
        picked = remaining if len(remaining) <= need else rng.sample(remaining, need)
        chosen_targets.extend(picked)
        chosen_target_ids.update(c["rfq_id"] for c in picked)
    chosen_targets.sort(key=lambda c: c["at_ms"])
    lifecycle_events: list[dict[str, Any]] = []
    for target in chosen_targets:
        lc_at_ms = round(target["at_ms"] + lifecycle_delay_ms, 3)
        lc_info = {
            "rfq_id": target["rfq_id"],
            "quote_id": f"vq-{target['rfq_id']}",
            "target_at_ms": target["at_ms"],
            "at_ms": lc_at_ms,
            "market_ticker": target["market_ticker"],
            "template_class": target["template_class"],
        }
        lifecycle_events.append(lc_info)
        events.append({
            "kind": "quote_accepted",
            "cohort": "lifecycle",
            "at_ms": lc_at_ms,
            "rfq_id": target["rfq_id"],
            "quote_id": lc_info["quote_id"],
            "market_ticker": target["market_ticker"],
        })

    # rfq_deleted frames targeting burst snapshot rfq_ids (avoiding lifecycle targets when possible).
    deleted_events: list[dict[str, Any]] = []
    if deleted_count > 0 and snapshot_candidates:
        non_lc = [c for c in snapshot_candidates if c["rfq_id"] not in chosen_target_ids]
        del_pool = non_lc if len(non_lc) >= deleted_count else snapshot_candidates
        if deleted_count <= len(del_pool):
            chosen_del = rng.sample(del_pool, deleted_count)
        else:
            chosen_del = [del_pool[rng.randrange(len(del_pool))] for _ in range(deleted_count)]
        for target in chosen_del:
            del_at_ms = round(rng.uniform(target["at_ms"], burst_duration_ms), 3)
            del_info = {
                "rfq_id": target["rfq_id"],
                "target_at_ms": target["at_ms"],
                "at_ms": del_at_ms,
            }
            deleted_events.append(del_info)
            events.append({
                "kind": "rfq_deleted",
                "cohort": "deleted",
                "at_ms": del_at_ms,
                "rfq_id": target["rfq_id"],
            })

    kind_order = {"rfq_created": 0, "rfq_deleted": 1, "quote_accepted": 2}
    events.sort(key=lambda e: (e["at_ms"], kind_order.get(e["kind"], 9)))

    manifest = {
        "seed": seed,
        "burst_count": burst_count,
        "burst_duration_ms": burst_duration_ms,
        "snapshot_count": len(snapshot_rfq_ids),
        "snapshot_window_s": snapshot_window_s,
        "snapshot_survivor_count": len(snapshot_survivors),
        "fresh_count": 0,
        "deleted_count": len(deleted_events),
        "live_count": len(live_rfq_ids),
        "live_rate_per_s": live_rate_per_s,
        "live_duration_s": live_duration_s,
        "lifecycle_count": len(lifecycle_events),
        "lifecycle_delay_ms": lifecycle_delay_ms,
        "freshness_bound_s": freshness_bound_s,
        "total_frames": len(events),
        "span_ms": max((e["at_ms"] for e in events), default=0.0),
        "live_rfq_ids": live_rfq_ids,
        "fresh_rfq_ids": [],
        "snapshot_rfq_ids": snapshot_rfq_ids,
        "snapshot_survivor_rfq_ids": [c["rfq_id"] for c in snapshot_survivors],
        "deleted_rfq_ids": [d["rfq_id"] for d in deleted_events],
        "lifecycle_events": lifecycle_events,
        "templates_used": len(templates),
        "templates_loaded": len(templates),
        "pool_class_count": len(pool_indices),
        "quote_class_count": len(quote_indices),
    }
    return events, manifest


def write_anchored_corpus(
    output_path: str | Path,
    events: list[dict[str, Any]],
    templates: list[dict[str, Any]],
    *,
    anchor_ts: float,
) -> Path:
    """Write NDJSON replay file anchored at `anchor_ts`."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as fh:
        for ev in events:
            if ev["kind"] == "quote_accepted":
                frame_obj = {
                    "type": "quote_accepted",
                    "msg": {
                        "id": ev["quote_id"],
                        "quote_id": ev["quote_id"],
                        "rfq_id": ev["rfq_id"],
                        "market_ticker": ev["market_ticker"],
                    },
                }
            elif ev["kind"] == "rfq_deleted":
                frame_obj = {
                    "type": "rfq_deleted",
                    "msg": {
                        "id": ev["rfq_id"],
                    },
                }
            else:
                tpl = templates[int(ev["template_idx"])]
                created_ts = anchor_ts + float(ev["created_offset_s"])
                msg = _build_rfq_msg(ev["rfq_id"], tpl, created_ts)
                frame_obj = {"type": "rfq_created", "msg": msg}
            line = {
                "at_ms": ev["at_ms"],
                "frame": json.dumps(frame_obj, separators=(",", ":")),
            }
            fh.write(json.dumps(line, separators=(",", ":")) + "\n")
    return out


def build_stress_corpus(
    output_path: str | Path,
    *,
    db_path: str = DEFAULT_FUNNEL_DB,
    templates: list[dict[str, Any]] | None = None,
    template_window_s: float | None = DEFAULT_TEMPLATE_WINDOW_S,
    burst_count: int = BURST_COUNT,
    burst_duration_ms: float = BURST_DURATION_MS,
    snapshot_window_s: float = SNAPSHOT_WINDOW_S,
    deleted_count: int = DELETED_COUNT,
    live_rate_per_s: float = LIVE_RATE_PER_S,
    live_duration_s: float = LIVE_DURATION_S,
    lifecycle_count: int = LIFECYCLE_COUNT,
    lifecycle_delay_ms: float = LIFECYCLE_DELAY_MS,
    freshness_bound_s: float = 15.0,
    seed: int = 20261230,
    base_ts: float | None = None,
    tape_path: str | None = None,
    verify_resolvability: bool = False,
    templates_resolved_only: bool | None = None,
    tape: Any | None = None,
    manifest_out: str | Path | None = None,
) -> dict[str, Any]:
    """Generate and write a complete wall-clock stress corpus NDJSON file."""
    loaded_tpls = (
        templates
        if templates is not None
        else load_funnel_templates(db_path, template_window_s=template_window_s)
    )
    resolved_only = bool(verify_resolvability) if templates_resolved_only is None else bool(templates_resolved_only)
    need_tape = verify_resolvability or resolved_only
    resolved_tape_path: str | None = None
    active_tape = tape
    if need_tape and active_tape is None:
        from consensus_tape import TapeSnapshotService

        resolved_tape_path = str(Path(tape_path or DEFAULT_TAPE_PATH).expanduser().resolve())
        active_tape = TapeSnapshotService(resolved_tape_path)
        active_tape.caught_up()
    elif tape_path is not None:
        resolved_tape_path = str(Path(tape_path).expanduser().resolve())

    kept_tpls, tpl_stats, resolvability = filter_and_classify_templates(
        loaded_tpls,
        active_tape if need_tape else None,
        resolved_only=resolved_only,
        tape_path=resolved_tape_path,
    )
    anchor = time.time() if base_ts is None else float(base_ts)
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    if kept_tpls:
        events, manifest = build_stress_events(
            templates=kept_tpls,
            burst_count=burst_count,
            burst_duration_ms=burst_duration_ms,
            snapshot_window_s=snapshot_window_s,
            deleted_count=deleted_count,
            live_rate_per_s=live_rate_per_s,
            live_duration_s=live_duration_s,
            lifecycle_count=lifecycle_count,
            lifecycle_delay_ms=lifecycle_delay_ms,
            freshness_bound_s=freshness_bound_s,
            seed=seed,
        )
        write_anchored_corpus(out, events, kept_tpls, anchor_ts=anchor)
    else:
        out.write_text("", encoding="utf-8")
        manifest = {
            "seed": seed,
            "burst_count": burst_count,
            "burst_duration_ms": burst_duration_ms,
            "snapshot_count": 0,
            "snapshot_window_s": snapshot_window_s,
            "snapshot_survivor_count": 0,
            "fresh_count": 0,
            "deleted_count": 0,
            "live_count": 0,
            "live_rate_per_s": live_rate_per_s,
            "live_duration_s": live_duration_s,
            "lifecycle_count": 0,
            "lifecycle_delay_ms": lifecycle_delay_ms,
            "freshness_bound_s": freshness_bound_s,
            "total_frames": 0,
            "span_ms": 0.0,
            "live_rfq_ids": [],
            "fresh_rfq_ids": [],
            "snapshot_rfq_ids": [],
            "snapshot_survivor_rfq_ids": [],
            "deleted_rfq_ids": [],
            "lifecycle_events": [],
            "templates_used": 0,
        }

    manifest["template_window_s"] = template_window_s
    manifest["templates_loaded"] = tpl_stats["templates_loaded"]
    manifest["leg_sets_resolved"] = tpl_stats["leg_sets_resolved"]
    manifest["pool_class_count"] = tpl_stats["pool_class_count"]
    manifest["quote_class_count"] = tpl_stats["quote_class_count"]
    manifest["templates_resolved_only"] = tpl_stats["templates_resolved_only"]
    manifest["output_path"] = str(out.resolve())
    manifest["anchor_ts"] = anchor
    if resolvability is not None:
        manifest["resolvability"] = resolvability
    if manifest_out is not None:
        mp = Path(manifest_out)
        mp.parent.mkdir(parents=True, exist_ok=True)
        mp.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def _build_espn_games_from_templates(templates: list[dict[str, Any]], now_ts: float) -> dict[str, Any]:
    games: dict[str, Any] = {}
    for tpl in templates:
        earliest = tpl.get("earliest_start_ts")
        start_ts = float(earliest) if isinstance(earliest, (int, float)) else (now_ts + 7200.0)
        for gk in tpl.get("game_keys") or []:
            if not gk or gk in games:
                continue
            home, away = "HOME", "AWAY"
            parts = gk.split(":")
            if len(parts) == 3 and "@" in parts[2]:
                away, home = parts[2].split("@", 1)
            games[gk] = {
                "game_key": gk,
                "event_id": f"evt-{len(games)}",
                "start_ts": start_ts,
                "state": "pre",
                "detail": "STATUS_SCHEDULED",
                "home_abbr": home,
                "away_abbr": away,
            }
    return {"games": games}


def _assert_not_live_dir(path: Path) -> None:
    resolved = path.expanduser().resolve()
    if resolved == LIVE_S2_STATE_DIR or LIVE_S2_STATE_DIR in resolved.parents:
        raise ValueError(f"refusing to write stress output inside live S2 state dir: {resolved}")


def run_stress(
    *,
    out_dir: str | Path,
    funnel_db: str = DEFAULT_FUNNEL_DB,
    tape_path: str = DEFAULT_TAPE_PATH,
    intake_bin: str = DEFAULT_INTAKE_BIN,
    espn_games_json: str | None = None,
    freshness_bound_s: float = 15.0,
    drain_timeout_s: float = 180.0,
    pool_size: int | None = None,
    serial: bool = False,
    seed: int = 20261230,
    template_window_s: float = DEFAULT_TEMPLATE_WINDOW_S,
    templates_resolved_only: bool = True,
    burst_count: int = BURST_COUNT,
    burst_duration_ms: float = BURST_DURATION_MS,
    snapshot_window_s: float = SNAPSHOT_WINDOW_S,
    deleted_count: int = DELETED_COUNT,
    live_rate_per_s: float = LIVE_RATE_PER_S,
    live_duration_s: float = LIVE_DURATION_S,
    lifecycle_count: int = LIFECYCLE_COUNT,
    lifecycle_delay_ms: float = LIFECYCLE_DELAY_MS,
) -> dict[str, Any]:
    """Warm core_runtime, anchor stress corpus, run s2-intake + core_runtime, compute budgets."""
    import core_runtime
    from shadow_tools import stage_budgets

    out_root = Path(out_dir).expanduser().resolve()
    _assert_not_live_dir(out_root)
    state_dir = out_root / "state"
    out_root.mkdir(parents=True, exist_ok=True)
    state_dir.mkdir(parents=True, exist_ok=True)

    loaded_templates = load_funnel_templates(funnel_db, template_window_s=template_window_s)
    manifest_path = out_root / "stress_manifest.json"
    replay_path = out_root / "stress_corpus.ndjson"
    intake_metrics_path = out_root / "intake_metrics.json"
    core_summary_path = out_root / "core_summary.json"
    budgets_path = out_root / "stage_budgets.json"
    intake_stderr_path = out_root / "s2-intake.stderr.log"

    # Warm a TapeSnapshotService, filter/classify templates, and enforce the build-time gate
    # BEFORE constructing/starting core_runtime worker pool or s2-intake.
    from consensus_tape import TapeSnapshotService

    resolved_tape_path = str(Path(tape_path).expanduser().resolve())
    check_tape = TapeSnapshotService(resolved_tape_path)
    check_tape.caught_up()
    kept_templates, tpl_stats, resolvability = filter_and_classify_templates(
        loaded_templates,
        check_tape,
        resolved_only=templates_resolved_only,
        tape_path=resolved_tape_path,
    )
    del check_tape
    if tpl_stats["insufficient"] or not kept_templates:
        fail_manifest = {
            "seed": seed,
            "template_window_s": template_window_s,
            "templates_loaded": tpl_stats["templates_loaded"],
            "leg_sets_resolved": tpl_stats["leg_sets_resolved"],
            "pool_class_count": tpl_stats["pool_class_count"],
            "quote_class_count": tpl_stats["quote_class_count"],
            "templates_resolved_only": tpl_stats["templates_resolved_only"],
            "templates_used": len(kept_templates),
            "resolvability": resolvability,
            "insufficient_templates": True,
        }
        manifest_path.write_text(json.dumps(fail_manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        raise InsufficientTemplatesError(
            f"stress build aborted before starting any process: "
            f"templates_loaded={tpl_stats['templates_loaded']} "
            f"leg_sets_resolved={tpl_stats['leg_sets_resolved']} "
            f"(min {MIN_RESOLVED_LEG_SETS}) "
            f"pool_class_count={tpl_stats['pool_class_count']} "
            f"quote_class_count={tpl_stats['quote_class_count']}"
        )

    events, manifest = build_stress_events(
        templates=kept_templates,
        burst_count=burst_count,
        burst_duration_ms=burst_duration_ms,
        snapshot_window_s=snapshot_window_s,
        deleted_count=deleted_count,
        live_rate_per_s=live_rate_per_s,
        live_duration_s=live_duration_s,
        lifecycle_count=lifecycle_count,
        lifecycle_delay_ms=lifecycle_delay_ms,
        freshness_bound_s=freshness_bound_s,
        seed=seed,
    )
    manifest["template_window_s"] = template_window_s
    manifest["templates_loaded"] = tpl_stats["templates_loaded"]
    manifest["leg_sets_resolved"] = tpl_stats["leg_sets_resolved"]
    manifest["pool_class_count"] = tpl_stats["pool_class_count"]
    manifest["quote_class_count"] = tpl_stats["quote_class_count"]
    manifest["templates_resolved_only"] = tpl_stats["templates_resolved_only"]
    if resolvability is not None:
        manifest["resolvability"] = resolvability

    if espn_games_json is None:
        espn_path = out_root / "espn_games.json"
        espn_data = _build_espn_games_from_templates(kept_templates, time.time())
        espn_path.write_text(json.dumps(espn_data, separators=(",", ":")), encoding="utf-8")
        espn_games_json = str(espn_path)

    with tempfile.TemporaryDirectory(prefix="s2-stress-sock-") as sock_tmp:
        sock_dir = Path(sock_tmp)

        os.environ["S2_INTAKE_MODE"] = "rust_uds"
        os.environ.setdefault("OMP_NUM_THREADS", "1")
        os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
        os.environ.setdefault("MKL_NUM_THREADS", "1")

        espn_fn = core_runtime._load_espn_games_snapshot(espn_games_json, time.time)
        runtime = core_runtime.S2CoreRuntime(
            socket_dir=str(sock_dir),
            state_dir=str(state_dir),
            tape_path=resolved_tape_path,
            shadow=True,
            pool_size=pool_size,
            serial=bool(serial),
            espn_state=espn_fn,
            clock=time.time,
            connect_timeout_s=30.0,
            replay_mode=False,
            reconnect=False,
            start_tape_poller=False,
        )

        # Warm core_runtime (tape load + recovery + worker pool fork) BEFORE anchoring timestamps.
        runtime._build_state()
        runtime._build_state = lambda: None  # type: ignore[method-assign]

        anchor_ts = time.time()
        write_anchored_corpus(replay_path, events, kept_templates, anchor_ts=anchor_ts)
        manifest["output_path"] = str(replay_path)
        manifest["anchor_ts"] = anchor_ts
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")

        intake_cmd = [
            intake_bin,
            "--mode", "replay",
            "--replay-file", str(replay_path),
            "--metrics-out", str(intake_metrics_path),
            "--socket-dir", str(sock_dir),
            "--freshness-bound-s", str(freshness_bound_s),
            "--external-consumer",
            "--drain-timeout-s", str(drain_timeout_s),
        ]
        with intake_stderr_path.open("w", encoding="utf-8") as err_fh:
            intake_proc = subprocess.Popen(
                intake_cmd,
                stdout=subprocess.PIPE,
                stderr=err_fh,
                text=True,
            )
            try:
                core_summary = asyncio.run(runtime.run())
                in_out, _ = intake_proc.communicate(timeout=max(60.0, drain_timeout_s))
                if intake_proc.returncode != 0:
                    err_text = intake_stderr_path.read_text(encoding="utf-8")
                    raise RuntimeError(
                        f"s2-intake replay failed (rc={intake_proc.returncode}):\n{err_text}\n{in_out}"
                    )
            finally:
                if intake_proc.poll() is None:
                    intake_proc.terminate()
                    intake_proc.wait(timeout=10)

    core_summary_path.write_text(json.dumps(core_summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    intake_metrics = json.loads(intake_metrics_path.read_text(encoding="utf-8"))
    core_metrics_path = state_dir / core_runtime.METRICS_FILENAME
    core_rows = stage_budgets.load_core_metrics(core_metrics_path)
    report = stage_budgets.compute_budgets(
        intake_metrics=intake_metrics,
        core_rows=core_rows,
        stress_manifest=manifest,
    )
    budgets_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(stage_budgets.format_table(report))
    return {
        "out_dir": str(out_root),
        "intake_metrics_path": str(intake_metrics_path),
        "core_metrics_path": str(core_metrics_path),
        "core_summary_path": str(core_summary_path),
        "manifest_path": str(manifest_path),
        "budgets_path": str(budgets_path),
        "all_measured_pass": report["all_measured_pass"],
    }


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="OPS-226 S2 Step 4 wall-clock stress replay builder & driver")
    p.add_argument("--out-dir", required=True, help="Scratch output directory (must not be live S2 dir)")
    p.add_argument("--funnel-db", default=DEFAULT_FUNNEL_DB, help="Source funnel.sqlite3 (opened read-only)")
    p.add_argument("--tape", default=DEFAULT_TAPE_PATH, help="BestBook tape JSONL path")
    p.add_argument("--intake-bin", default=DEFAULT_INTAKE_BIN, help="Path to s2-intake release binary")
    p.add_argument("--espn-games-json", default=None, help="Optional ESPN games snapshot JSON")
    p.add_argument("--freshness-bound-s", type=float, default=15.0)
    p.add_argument("--drain-timeout-s", type=float, default=180.0)
    p.add_argument("--pool-size", type=int, default=None)
    p.add_argument("--serial", action="store_true")
    p.add_argument("--seed", type=int, default=20261230)
    p.add_argument(
        "--template-window-s",
        type=float,
        default=DEFAULT_TEMPLATE_WINDOW_S,
        help="Draw leg templates from decided RFQs with received_ts within this window before now (default: 86400)",
    )
    p.add_argument(
        "--templates-resolved-only",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Keep only leg-sets whose every leg ticker resolves on the live tape (default: on)",
    )
    p.add_argument("--burst-count", type=int, default=BURST_COUNT)
    p.add_argument("--burst-duration-ms", type=float, default=BURST_DURATION_MS)
    p.add_argument("--snapshot-window-s", type=float, default=SNAPSHOT_WINDOW_S)
    p.add_argument("--deleted-count", type=int, default=DELETED_COUNT)
    p.add_argument("--live-rate-per-s", type=float, default=LIVE_RATE_PER_S)
    p.add_argument("--live-duration-s", type=float, default=LIVE_DURATION_S)
    p.add_argument("--lifecycle-count", type=int, default=LIFECYCLE_COUNT)
    p.add_argument("--lifecycle-delay-ms", type=float, default=LIFECYCLE_DELAY_MS)
    p.add_argument("--corpus-only", action="store_true", help="Write stress corpus + manifest only")
    p.add_argument(
        "--skip-resolvability",
        action="store_true",
        help="Skip TapeSnapshotService resolvability check in --corpus-only mode",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    out_root = Path(args.out_dir).expanduser().resolve()
    _assert_not_live_dir(out_root)

    if args.corpus_only:
        verify = not args.skip_resolvability
        manifest = build_stress_corpus(
            out_root / "stress_corpus.ndjson",
            db_path=args.funnel_db,
            template_window_s=args.template_window_s,
            burst_count=args.burst_count,
            burst_duration_ms=args.burst_duration_ms,
            snapshot_window_s=args.snapshot_window_s,
            deleted_count=args.deleted_count,
            live_rate_per_s=args.live_rate_per_s,
            live_duration_s=args.live_duration_s,
            lifecycle_count=args.lifecycle_count,
            lifecycle_delay_ms=args.lifecycle_delay_ms,
            freshness_bound_s=args.freshness_bound_s,
            seed=args.seed,
            tape_path=args.tape,
            verify_resolvability=verify,
            templates_resolved_only=(args.templates_resolved_only and verify),
            manifest_out=out_root / "stress_manifest.json",
        )
        summary = {k: v for k, v in manifest.items() if not isinstance(v, list)}
        print(json.dumps(summary, sort_keys=True))
        return 0

    try:
        result = run_stress(
            out_dir=out_root,
            funnel_db=args.funnel_db,
            tape_path=args.tape,
            intake_bin=args.intake_bin,
            espn_games_json=args.espn_games_json,
            freshness_bound_s=args.freshness_bound_s,
            drain_timeout_s=args.drain_timeout_s,
            pool_size=args.pool_size,
            serial=args.serial,
            seed=args.seed,
            template_window_s=args.template_window_s,
            templates_resolved_only=args.templates_resolved_only,
            burst_count=args.burst_count,
            burst_duration_ms=args.burst_duration_ms,
            snapshot_window_s=args.snapshot_window_s,
            deleted_count=args.deleted_count,
            live_rate_per_s=args.live_rate_per_s,
            live_duration_s=args.live_duration_s,
            lifecycle_count=args.lifecycle_count,
            lifecycle_delay_ms=args.lifecycle_delay_ms,
        )
    except InsufficientTemplatesError as exc:
        print(f"ERROR: {exc}", file=sys.stderr, flush=True)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0 if result["all_measured_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
