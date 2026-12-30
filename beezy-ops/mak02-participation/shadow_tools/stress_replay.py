#!/usr/bin/env python3
"""OPS-226 S2 pure-speed Step 4: wall-clock burst stress corpus & driver.

Builds a deterministic NDJSON stress corpus for `s2-intake --mode replay`:
  * 3,000-frame connect burst over 14 s: 55% snapshot-stale (venue age 20-3600 s),
    45% fresh (venue age 0-10 s), sampled from recorded funnel legs (read-only,
    same generator pattern as `s2-intake/tools/make_replay.py`).
  * Synthetic live frames at 5/s during seconds 0-20 (100 frames, created_ts =
    injection time, i.e., venue age = 0 s).
  * 30 synthetic `quote_accepted` lifecycle frames, each 50 ms after a chosen
    fresh frame's dispatch window, referencing that frame's real `rfq_id`.

Driver mode warms `core_runtime.py --shadow` against a scratch state dir FIRST
(so loading the BestBook tape does not age out fresh frames), then anchors the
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
BURST_SNAPSHOT_FRAC = 0.55
LIVE_RATE_PER_S = 5.0
LIVE_DURATION_S = 20.0
LIFECYCLE_COUNT = 30
LIFECYCLE_DELAY_MS = 50.0


def _iso_z(epoch_s: float) -> str:
    return datetime.fromtimestamp(epoch_s, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def load_funnel_templates(db_path: str, limit: int = 2000) -> list[dict[str, Any]]:
    """Read recorded NBA RFQ leg templates strictly read-only from `funnel.sqlite3`."""
    uri = f"file:{db_path}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    try:
        rows = conn.execute(
            """
            SELECT market_ticker, contracts_raw, target_cost_dollars,
                   target_cost_excludes_fees, legs_json, game_keys_json,
                   earliest_start_ts
            FROM funnel_rfqs
            WHERE legs_json IS NOT NULL AND legs_json != ''
            LIMIT ?
            """,
            (int(limit),),
        ).fetchall()
    finally:
        conn.close()

    templates: list[dict[str, Any]] = []
    for market_ticker, contracts_raw, tc, tc_excl, legs_json, game_keys_json, earliest_start_ts in rows:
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
        })
    if not templates:
        raise RuntimeError(f"no usable legs_json rows found in {db_path}")
    return templates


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
    snapshot_frac: float = BURST_SNAPSHOT_FRAC,
    live_rate_per_s: float = LIVE_RATE_PER_S,
    live_duration_s: float = LIVE_DURATION_S,
    lifecycle_count: int = LIFECYCLE_COUNT,
    lifecycle_delay_ms: float = LIFECYCLE_DELAY_MS,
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

    rng = random.Random(seed)
    n_snapshot = int(round(burst_count * snapshot_frac))
    n_fresh = burst_count - n_snapshot

    kinds = ["snapshot"] * n_snapshot + ["fresh"] * n_fresh
    rng.shuffle(kinds)

    step_ms = burst_duration_ms / max(1, burst_count)
    events: list[dict[str, Any]] = []
    fresh_candidates: list[dict[str, Any]] = []
    live_rfq_ids: list[str] = []
    snapshot_rfq_ids: list[str] = []

    for i, kind in enumerate(kinds):
        at_ms = min(burst_duration_ms, max(0.0, (i + rng.random()) * step_ms))
        tpl = templates[i % len(templates)]
        rfq_id = f"stress-{seed}-b{i:05d}"
        if kind == "snapshot":
            # Stale connect-snapshot frame: created 20-3600 s before connect anchor.
            venue_age_s = rng.uniform(20.0, 3600.0)
            created_offset_s = -venue_age_s
            snapshot_rfq_ids.append(rfq_id)
        else:
            # Fresh connect-burst frame: venue age 0-10 s at arrival.
            venue_age_s = rng.uniform(0.0, 10.0)
            created_offset_s = (at_ms / 1000.0) - venue_age_s
            fresh_candidates.append({
                "rfq_id": rfq_id,
                "at_ms": round(at_ms, 3),
                "market_ticker": tpl.get("market_ticker") or "KXMVECROSSCATEGORY-STRESS",
            })
        events.append({
            "kind": "rfq_created",
            "cohort": kind,
            "at_ms": round(at_ms, 3),
            "rfq_id": rfq_id,
            "created_offset_s": created_offset_s,
            "template_idx": i % len(templates),
        })

    # Synthetic live frames at 5/s over [0, 20 s): created_ts = injection time.
    n_live = int(round(live_rate_per_s * live_duration_s))
    live_step_ms = 1000.0 / max(1e-9, live_rate_per_s)
    for j in range(n_live):
        at_ms = round(j * live_step_ms, 3)
        rfq_id = f"stress-{seed}-live{j:04d}"
        tpl_idx = (burst_count + j) % len(templates)
        live_rfq_ids.append(rfq_id)
        events.append({
            "kind": "rfq_created",
            "cohort": "live",
            "at_ms": at_ms,
            "rfq_id": rfq_id,
            "created_offset_s": at_ms / 1000.0,
            "template_idx": tpl_idx,
        })

    # 30 synthetic quote_accepted lifecycle frames, each 50 ms after a chosen fresh frame.
    if lifecycle_count > len(fresh_candidates):
        raise ValueError(
            f"cannot emit {lifecycle_count} lifecycle frames from only {len(fresh_candidates)} fresh frames"
        )
    chosen_fresh = sorted(rng.sample(fresh_candidates, lifecycle_count), key=lambda c: c["at_ms"])
    lifecycle_events: list[dict[str, Any]] = []
    for k, target in enumerate(chosen_fresh):
        lc_at_ms = round(target["at_ms"] + lifecycle_delay_ms, 3)
        lc_info = {
            "rfq_id": target["rfq_id"],
            "quote_id": f"vq-{target['rfq_id']}",
            "target_at_ms": target["at_ms"],
            "at_ms": lc_at_ms,
            "market_ticker": target["market_ticker"],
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

    events.sort(key=lambda e: (e["at_ms"], 0 if e["kind"] == "rfq_created" else 1))

    manifest = {
        "seed": seed,
        "burst_count": burst_count,
        "burst_duration_ms": burst_duration_ms,
        "snapshot_count": len(snapshot_rfq_ids),
        "fresh_count": len(fresh_candidates),
        "live_count": len(live_rfq_ids),
        "live_rate_per_s": live_rate_per_s,
        "live_duration_s": live_duration_s,
        "lifecycle_count": len(lifecycle_events),
        "lifecycle_delay_ms": lifecycle_delay_ms,
        "total_frames": len(events),
        "span_ms": max((e["at_ms"] for e in events), default=0.0),
        "live_rfq_ids": live_rfq_ids,
        "fresh_rfq_ids": [c["rfq_id"] for c in fresh_candidates],
        "snapshot_rfq_ids": snapshot_rfq_ids,
        "lifecycle_events": lifecycle_events,
        "templates_used": len(templates),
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
    burst_count: int = BURST_COUNT,
    burst_duration_ms: float = BURST_DURATION_MS,
    snapshot_frac: float = BURST_SNAPSHOT_FRAC,
    live_rate_per_s: float = LIVE_RATE_PER_S,
    live_duration_s: float = LIVE_DURATION_S,
    lifecycle_count: int = LIFECYCLE_COUNT,
    lifecycle_delay_ms: float = LIFECYCLE_DELAY_MS,
    seed: int = 20261230,
    base_ts: float | None = None,
    manifest_out: str | Path | None = None,
) -> dict[str, Any]:
    """Generate and write a complete wall-clock stress corpus NDJSON file."""
    tpls = templates if templates is not None else load_funnel_templates(db_path)
    events, manifest = build_stress_events(
        templates=tpls,
        burst_count=burst_count,
        burst_duration_ms=burst_duration_ms,
        snapshot_frac=snapshot_frac,
        live_rate_per_s=live_rate_per_s,
        live_duration_s=live_duration_s,
        lifecycle_count=lifecycle_count,
        lifecycle_delay_ms=lifecycle_delay_ms,
        seed=seed,
    )
    anchor = time.time() if base_ts is None else float(base_ts)
    write_anchored_corpus(output_path, events, tpls, anchor_ts=anchor)
    manifest["output_path"] = str(Path(output_path).resolve())
    manifest["anchor_ts"] = anchor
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
    burst_count: int = BURST_COUNT,
    burst_duration_ms: float = BURST_DURATION_MS,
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

    templates = load_funnel_templates(funnel_db)
    events, manifest = build_stress_events(
        templates=templates,
        burst_count=burst_count,
        burst_duration_ms=burst_duration_ms,
        live_rate_per_s=live_rate_per_s,
        live_duration_s=live_duration_s,
        lifecycle_count=lifecycle_count,
        lifecycle_delay_ms=lifecycle_delay_ms,
        seed=seed,
    )

    if espn_games_json is None:
        espn_path = out_root / "espn_games.json"
        espn_data = _build_espn_games_from_templates(templates, time.time())
        espn_path.write_text(json.dumps(espn_data, separators=(",", ":")), encoding="utf-8")
        espn_games_json = str(espn_path)

    intake_metrics_path = out_root / "intake_metrics.json"
    replay_path = out_root / "stress_corpus.ndjson"
    manifest_path = out_root / "stress_manifest.json"
    core_summary_path = out_root / "core_summary.json"
    budgets_path = out_root / "stage_budgets.json"
    intake_stderr_path = out_root / "s2-intake.stderr.log"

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
            tape_path=str(Path(tape_path).expanduser().resolve()),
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
        write_anchored_corpus(replay_path, events, templates, anchor_ts=anchor_ts)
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
    p.add_argument("--burst-count", type=int, default=BURST_COUNT)
    p.add_argument("--burst-duration-ms", type=float, default=BURST_DURATION_MS)
    p.add_argument("--live-rate-per-s", type=float, default=LIVE_RATE_PER_S)
    p.add_argument("--live-duration-s", type=float, default=LIVE_DURATION_S)
    p.add_argument("--lifecycle-count", type=int, default=LIFECYCLE_COUNT)
    p.add_argument("--lifecycle-delay-ms", type=float, default=LIFECYCLE_DELAY_MS)
    p.add_argument("--corpus-only", action="store_true", help="Write stress corpus + manifest only")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    out_root = Path(args.out_dir).expanduser().resolve()
    _assert_not_live_dir(out_root)

    if args.corpus_only:
        manifest = build_stress_corpus(
            out_root / "stress_corpus.ndjson",
            db_path=args.funnel_db,
            burst_count=args.burst_count,
            burst_duration_ms=args.burst_duration_ms,
            live_rate_per_s=args.live_rate_per_s,
            live_duration_s=args.live_duration_s,
            lifecycle_count=args.lifecycle_count,
            lifecycle_delay_ms=args.lifecycle_delay_ms,
            seed=args.seed,
            manifest_out=out_root / "stress_manifest.json",
        )
        summary = {k: v for k, v in manifest.items() if not isinstance(v, list)}
        print(json.dumps(summary, sort_keys=True))
        return 0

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
        burst_count=args.burst_count,
        burst_duration_ms=args.burst_duration_ms,
        live_rate_per_s=args.live_rate_per_s,
        live_duration_s=args.live_duration_s,
        lifecycle_count=args.lifecycle_count,
        lifecycle_delay_ms=args.lifecycle_delay_ms,
    )
    print(json.dumps(result, sort_keys=True))
    return 0 if result["all_measured_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
