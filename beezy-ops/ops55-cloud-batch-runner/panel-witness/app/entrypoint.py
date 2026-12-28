"""OPS-55 job-panel-witness-materialize.

Converts the tape.v1 JSONL banks (the BestBook normalized witness
tape, staged to GCS as plain JSONL in stamp order) into partitioned
panel_witness.parquet ONCE, sealed in the OPS-55 witness cache
(gs://beezy-cache/witness/panel_witness/<slate_date_et>) -- the
computation Tape Migration #4 spent 67.5 minutes of sliced local
wall re-deriving. Canonicalization is the tape layer's own
TapeReader (mirrored unedited); every row carries a global sequence
number so consumers replay in exact bank order.

Env: TAPE_PREFIX (gs:// prefix of the staged JSONL files).
Outputs the per-slate cache entry keys to
gs://<BUCKET>/Models/ops55/outputs/panel_witness/entries.json.
"""
import gzip
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, "/app")
sys.path.insert(0, "/home/hatch/workspace/beezy/tape-layer")

import pyarrow as pa  # noqa: E402
import pyarrow.parquet as pq  # noqa: E402
from google.cloud import storage  # noqa: E402

import cloud_cache as cc  # noqa: E402
from tape_reader import TapeReader, _ROW_FIELDS  # noqa: E402

BUCKET = os.environ.get("BUCKET", "concrete-crow-445205-m4-mlb-data")
TAPE_SOURCE = "BESTBOOK_NORM_27"

_STR = {"schema_version", "tape_source", "venue", "market_key",
        "venue_market_id", "slate_date_et", "hydration_status"}
_INT = {"event_tip_ts_utc_ms", "source_ts_utc_ms", "observed_ts_utc_ms",
        "poller_heartbeat_ts_utc_ms", "read_as_of_ts_utc_ms",
        "quote_age_ms", "poller_lag_ms", "freshness_ttl_ms"}
_BOOL = {"is_two_sided", "is_fresh"}


def _schema() -> pa.Schema:
    fields = []
    for name in _ROW_FIELDS:
        if name in _STR:
            t = pa.string()
        elif name in _INT:
            t = pa.int64()
        elif name in _BOOL:
            t = pa.bool_()
        else:
            t = pa.float64()
        fields.append(pa.field(name, t))
    fields.append(pa.field("seq", pa.int64(), nullable=False))
    return pa.schema(fields)


def main() -> int:
    log = cc.StateLog(
        f"gs://{BUCKET}/Models/ops55/state/panel-witness/"
        f"latest.jsonl", "panel-witness-materialize")
    log.stamp("start", f"TAPE_PREFIX={os.environ['TAPE_PREFIX']}")
    client = storage.Client()
    prefix_uri = os.environ["TAPE_PREFIX"]
    assert prefix_uri.startswith("gs://")
    bucket_name, _, prefix = prefix_uri[5:].partition("/")
    blobs = sorted(
        (b for b in client.list_blobs(bucket_name, prefix=prefix)
         if not b.name.endswith("/")),
        key=lambda b: b.name)
    if not blobs:
        raise RuntimeError(f"no tape files under {prefix_uri}")
    vintage = hashlib.sha256("\n".join(
        f"{b.name}:{b.size}" for b in blobs).encode()).hexdigest()
    code_hash = cc.code_tree_hash("/app")
    schema = _schema()
    writers: dict = {}
    paths: dict = {}
    counts: dict = {}
    src_max: dict = {}
    seq = 0
    tmp = Path("/tmp/tape"); tmp.mkdir(parents=True, exist_ok=True)
    CHUNK = 100_000

    def flush(chunk):
        by_slate: dict = {}
        for row in chunk:
            by_slate.setdefault(row["slate_date_et"], []).append(row)
        for slate, srows in by_slate.items():
            if slate not in writers:
                p = Path(f"/tmp/panel_{slate}.parquet")
                paths[slate] = p
                writers[slate] = pq.ParquetWriter(str(p), schema)
                counts[slate] = 0
                src_max[slate] = 0
            writers[slate].write_table(
                pa.Table.from_pylist(srows, schema=schema))
            counts[slate] += len(srows)
            vals = [r["source_ts_utc_ms"] for r in srows
                    if r["source_ts_utc_ms"] is not None]
            if vals:
                src_max[slate] = max(src_max[slate], max(vals))

    for bi, blob in enumerate(blobs):
        local = tmp / f"seg{bi:05d}.jsonl"
        if blob.name.endswith(".gz"):
            gz = tmp / f"seg{bi:05d}.jsonl.gz"
            blob.download_to_filename(str(gz))
            with gzip.open(gz, "rb") as fin, open(local, "wb") as fout:
                shutil.copyfileobj(fin, fout, length=1 << 20)
            gz.unlink()
        else:
            blob.download_to_filename(str(local))
        reader = TapeReader()
        reader.add_source(str(local), TAPE_SOURCE)
        chunk = []
        for row in reader.iter_events(tape_source=TAPE_SOURCE):
            row = dict(row)
            row["seq"] = seq
            seq += 1
            chunk.append(row)
            if len(chunk) >= CHUNK:
                flush(chunk)
                chunk = []
        if chunk:
            flush(chunk)
        local.unlink()
        log.stamp("file_done", f"{blob.name}: total rows {seq}")
    for w in writers.values():
        w.close()

    cache = cc.GcsCache()
    entries = {}
    for slate in sorted(writers):
        key = cc.content_key(vintage, code_hash,
                             {"slate_date_et": slate,
                              "tape_source": TAPE_SOURCE})
        entry = cc.CacheEntry("witness", f"panel_witness/{slate}", key)
        cache.write_file(
            entry, str(paths[slate]),
            source_event_ts_max=src_max[slate] / 1000.0,
            target_eval_ts_min=None,
            meta={"input_files": len(blobs),
                  "note": "witness bank: the panel is the ground "
                          "record; anti-leak as_of discipline is "
                          "enforced by consumers at read time, not "
                          "at bank write (RUL-20261204-B)"},
            rows=counts[slate], columns=list(_ROW_FIELDS) + ["seq"])
        entries[slate] = {"key": key, "rows": counts[slate],
                          "entry": entry.prefix}
        log.stamp("sealed", f"{slate}: {counts[slate]} rows key={key}")
    out = storage.Client().bucket(BUCKET).blob(
        "Models/ops55/outputs/panel_witness/entries.json")
    out.upload_from_string(json.dumps(
        {"vintage": vintage, "code_hash": code_hash,
         "total_rows": seq, "entries": entries}, indent=2),
        content_type="application/json")
    log.stamp("end", f"total rows {seq}, slates {sorted(entries)}")
    print(json.dumps(entries, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
