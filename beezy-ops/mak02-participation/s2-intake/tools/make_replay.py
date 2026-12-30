#!/usr/bin/env python3
"""Generate a deterministic 5,000-frame / 14 s replay corpus for s2-intake.

Reads recorded NBA RFQ legs read-only from ~/workspace/beezy/mak02-participation-s2/funnel.sqlite3
and emits NDJSON lines: {"at_ms": <float>, "frame": "<raw ws json text>"}.

Distribution (per AGY-BRIEF-S2-SPEED-STEP2.md):
  - 55% snapshot rfq_created frames with venue age at connect uniform in [20 s, 3600 s]
  - 35% fresh rfq_created frames with venue age at arrival uniform in [0 s, 10 s]
  - 10% rfq_deleted frames targeting earlier generated rfq_ids
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sqlite3
import time
from datetime import datetime, timezone

DEFAULT_DB = os.path.expanduser("~/workspace/beezy/mak02-participation-s2/funnel.sqlite3")


def _fmt_iso_z(epoch_s: float) -> str:
    return datetime.fromtimestamp(epoch_s, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _load_templates(db_path: str, limit: int = 2000) -> list[dict]:
    uri = f"file:{db_path}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    try:
        rows = conn.execute(
            """
            SELECT market_ticker, contracts_raw, target_cost_dollars, target_cost_excludes_fees, legs_json
            FROM funnel_rfqs
            WHERE legs_json IS NOT NULL AND legs_json != ''
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    finally:
        conn.close()

    templates: list[dict] = []
    for market_ticker, contracts_raw, tc, tc_excl, legs_json in rows:
        try:
            legs = json.loads(legs_json)
        except (TypeError, ValueError):
            continue
        if not isinstance(legs, list) or not legs:
            continue
        templates.append({
            "market_ticker": market_ticker or "KXMVECROSSCATEGORY-REPLAY",
            "contracts_raw": contracts_raw,
            "target_cost_dollars": tc,
            "target_cost_excludes_fees": tc_excl,
            "legs": legs,
        })
    if not templates:
        raise RuntimeError(f"no usable legs_json rows found in {db_path}")
    return templates


def generate_replay(
    output_path: str,
    *,
    db_path: str = DEFAULT_DB,
    count: int = 5000,
    duration_ms: float = 14000.0,
    seed: int = 20261230,
    base_ts: float | None = None,
) -> dict:
    rng = random.Random(seed)
    templates = _load_templates(db_path)
    anchor_ts = time.time() if base_ts is None else float(base_ts)

    # Spread frame arrival timestamps evenly with tiny deterministic jitter across [0, duration_ms].
    step_ms = duration_ms / max(1, count)
    n_snapshot = int(round(count * 0.55))
    n_fresh = int(round(count * 0.35))
    n_deleted = count - n_snapshot - n_fresh

    kinds = ["snapshot"] * n_snapshot + ["fresh"] * n_fresh + ["deleted"] * n_deleted
    rng.shuffle(kinds)

    created_ids: list[str] = []
    counts = {"snapshot": 0, "fresh": 0, "deleted": 0}

    parent = os.path.dirname(os.path.abspath(output_path))
    if parent:
        os.makedirs(parent, exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as fh:
        for i, kind in enumerate(kinds):
            at_ms = min(duration_ms, max(0.0, (i + rng.random()) * step_ms))
            # If a deleted frame lands before any id exists, convert to snapshot.
            if kind == "deleted" and not created_ids:
                kind = "snapshot"

            if kind == "deleted":
                target_id = created_ids[rng.randrange(len(created_ids))]
                frame_obj = {"type": "rfq_deleted", "msg": {"id": target_id}}
                counts["deleted"] += 1
            else:
                tpl = templates[i % len(templates)]
                rfq_id = f"replay-{seed}-{i:06d}"
                created_ids.append(rfq_id)
                if kind == "snapshot":
                    venue_age_s = rng.uniform(20.0, 3600.0)
                    created_ts = anchor_ts - venue_age_s
                    counts["snapshot"] += 1
                else:
                    venue_age_s = rng.uniform(0.0, 10.0)
                    created_ts = (anchor_ts + at_ms / 1000.0) - venue_age_s
                    counts["fresh"] += 1

                msg: dict = {
                    "id": rfq_id,
                    "market_ticker": tpl["market_ticker"],
                    "mve_selected_legs": tpl["legs"],
                    "created_ts": _fmt_iso_z(created_ts),
                }
                if tpl["contracts_raw"] is not None:
                    msg["contracts_fp"] = f"{float(tpl['contracts_raw']):.2f}"
                if tpl["target_cost_dollars"] is not None:
                    msg["target_cost_dollars"] = float(tpl["target_cost_dollars"])
                if tpl["target_cost_excludes_fees"] is not None:
                    msg["target_cost_excludes_fees"] = bool(int(tpl["target_cost_excludes_fees"]))
                frame_obj = {"type": "rfq_created", "msg": msg}

            line = {
                "at_ms": round(at_ms, 3),
                "frame": json.dumps(frame_obj, separators=(",", ":")),
            }
            fh.write(json.dumps(line, separators=(",", ":")) + "\n")

    return {"output": output_path, "total": count, "templates_used": len(templates), **counts}


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate deterministic s2-intake replay NDJSON")
    ap.add_argument("output", help="Output NDJSON path")
    ap.add_argument("--db", default=DEFAULT_DB, help="Path to funnel.sqlite3 (opened read-only)")
    ap.add_argument("--count", type=int, default=5000, help="Total frames (default: 5000)")
    ap.add_argument("--duration-ms", type=float, default=14000.0, help="Burst span in ms (default: 14000)")
    ap.add_argument("--seed", type=int, default=20261230, help="Deterministic PRNG seed")
    args = ap.parse_args()

    summary = generate_replay(
        args.output,
        db_path=args.db,
        count=args.count,
        duration_ms=args.duration_ms,
        seed=args.seed,
    )
    print(json.dumps(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
