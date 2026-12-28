"""Runner task: Tape #4 panel comparison through the OPS-55 path.

Replays the materialized panel_witness.parquet entries (acceptance
C) through the same phase fold the golden migration ran
(panel_fair.FairService via the mirrored golden_migration4 harness),
emitting the identical checkpoint snapshot protocol. The output is
compared locally against golden4_out_tape.jsonl at the Stage-1 bar:
strict equality, max abs diff 0.0.
"""
import sys
from pathlib import Path

import pyarrow.parquet as pq

sys.path.insert(0, "/app")
sys.path.insert(0, "/home/hatch/workspace/beezy/panel-fair")
import cloud_cache as cc  # noqa: E402
import entrypoint as ep  # noqa: E402

BUCKET = ep.BUCKET
BASE = Path("/home/hatch/workspace/beezy/panel-fair")


def run(params, log: cc.StateLog) -> dict:
    keys = params["entry_keys"]  # {slate_date_et: cache key}
    cache = cc.GcsCache()
    files = {}
    for slate, key in sorted(keys.items()):
        entry = cc.CacheEntry("witness", f"panel_witness/{slate}", key)
        local = Path(f"/tmp/panel_{slate}.parquet")
        if not cache.download_file(entry, str(local)):
            raise RuntimeError(f"panel_witness entry unsealed: {slate}")
        files[slate] = local
    log.stamp("panel_entries_downloaded", str(sorted(files)))

    import golden_migration4 as golden
    (BASE / "scratch").mkdir(parents=True, exist_ok=True)
    out_jsonl = BASE / "golden4_out_tape.jsonl"
    if out_jsonl.exists():
        out_jsonl.unlink()
    from tape_panel import TapePanelFeed
    fold = golden.Fold("tape", budget_s=10 ** 9)
    feed = TapePanelFeed(service=fold.svc, paths=[])
    # Replay in exact global tape order: each slate partition is
    # seq-ascending (the materializer appended in arrival order), so
    # a k-way merge on seq reproduces the golden fold's row order.
    import heapq

    def rows_of(path):
        pf = pq.ParquetFile(str(path))
        for batch in pf.iter_batches(batch_size=20000):
            yield from batch.to_pylist()

    n = 0
    merged = heapq.merge(*(rows_of(files[s]) for s in sorted(files)),
                         key=lambda r: r["seq"])
    for row in merged:
        fold.emit_due(row["observed_ts_utc_ms"] / 1000.0)
        feed.apply_row(row)
        n += 1
        if n % 1_000_000 == 0:
            log.stamp("fold_progress", f"rows={n}")
    fold.finish_checkpoints()
    fold.done()
    dest = (f"gs://{BUCKET}/Models/ops55/outputs/panel_fold/"
            f"panel_fold_tape.jsonl")
    ep.upload(out_jsonl, dest)
    snaps = sum(1 for _ in open(out_jsonl))
    log.stamp("fold_done", f"rows={n} snapshots={snaps}")
    return {"rows_folded": n, "snapshots": snaps, "output": dest}
