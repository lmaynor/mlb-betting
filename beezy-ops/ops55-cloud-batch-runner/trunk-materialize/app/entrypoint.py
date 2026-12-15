"""OPS-55 job-trunk-materialize (v1: republish verified builders).

Wraps the existing verified trunk builders by republishing their
current outputs -- the OPS-50-staged GCS inputs, produced by the
frozen engine-build stage0-4 code and the NHL SOG refresh -- into
the OPS-55 content-addressed Layer 1 under
gs://beezy-cache/fundamental/trunks/<table>, with full keying
(vintage = sha256 of the builder output bytes, code hash, config)
and a causality stamp (newest source event predates the serve
boundary, the day after the newest game in the table).

Tables: NBA player_game trunk (T1-T4 reconciled box), team_game,
t1_game_priors, t2_minutes_mixture, priors_v2_snapshots, the
bi-temporal NBA injury state bank (official reports, known_as_of
carried per row), and every parquet staged under the NHL SOG inputs
prefix (T5 games master and companions). A full in-cloud rebuild
from the raw banks is the named follow-on, not part of v1.
"""
import csv
import hashlib
import io
import json
import os
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, "/app")

import pandas as pd  # noqa: E402
import pyarrow.parquet as pq  # noqa: E402
from google.cloud import storage  # noqa: E402

import cloud_cache as cc  # noqa: E402

BUCKET = os.environ.get("BUCKET", "concrete-crow-445205-m4-mlb-data")
NBA_TABLES = [
    ("player_game", "Models/nba-pra/inputs/trunk/player_game_repaired.parquet"),
    ("team_game", "Models/nba-pra/inputs/tables/team_game.parquet"),
    ("t1_game_priors", "Models/nba-pra/inputs/tables/t1_game_priors.parquet"),
    ("t2_minutes_mixture", "Models/nba-pra/inputs/tables/t2_minutes_mixture.parquet"),
    ("priors_v2_snapshots", "Models/nba-pra/inputs/tables/priors_v2_snapshots.parquet"),
]
DATE_COLS = ["gameday", "game_date", "date", "slate_date", "gameDate",
             "snapshot_date", "as_of_date", "season"]


def _sha_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _stamps(df: pd.DataFrame):
    for col in DATE_COLS:
        if col in df.columns:
            vals = pd.to_datetime(df[col], errors="coerce").dropna()
            if len(vals):
                mx = vals.max()
                src = mx.normalize().timestamp()
                return src, src + 86400.0, col
    return None, None, None


def main() -> int:
    log = cc.StateLog(
        f"gs://{BUCKET}/Models/ops55/state/trunk-materialize/"
        f"latest.jsonl", "trunk-materialize")
    log.stamp("start", "republish OPS-50 staged trunk outputs")
    client = storage.Client()
    bucket = client.bucket(BUCKET)
    cache = cc.GcsCache()
    code_hash = cc.code_tree_hash("/app")
    entries = {}
    tmp = Path("/tmp/trunks"); tmp.mkdir(parents=True, exist_ok=True)

    def publish(name, local: Path, df: pd.DataFrame, note: str):
        vintage = _sha_bytes(local.read_bytes())
        key = cc.content_key(vintage, code_hash,
                             {"table": name, "builder": note})
        entry = cc.CacheEntry("fundamental", f"trunks/{name}", key)
        src, tgt, col = _stamps(df)
        cache.write(entry, df, source_event_ts_max=src,
                    target_eval_ts_min=tgt,
                    meta={"builder": note, "date_col": col})
        entries[name] = {"key": key, "rows": int(len(df)),
                         "entry": entry.prefix, "date_col": col}
        log.stamp("sealed", f"{name}: {len(df)} rows key={key}")

    for name, blob_name in NBA_TABLES:
        local = tmp / f"{name}.parquet"
        bucket.blob(blob_name).download_to_filename(str(local))
        publish(name, local, pd.read_parquet(local),
                "engine-build stage0-4 (OPS-50 staged)")

    # NHL tables: every parquet staged under the SOG inputs prefix.
    for blob in client.list_blobs(BUCKET, prefix="Models/nhl-sog/inputs/"):
        if not blob.name.endswith(".parquet"):
            continue
        name = "nhl_" + Path(blob.name).stem
        local = tmp / f"{name}.parquet"
        blob.download_to_filename(str(local))
        publish(name, local, pd.read_parquet(local),
                "nhl-sog refresh_sog_inputs (OPS-50 staged)")

    # Bi-temporal injury state from the official report bank.
    rows = []
    et = ZoneInfo("America/New_York")
    for blob in client.list_blobs(
            BUCKET, prefix="Models/nba-pra/inputs/injury-official/"):
        if blob.name.endswith("/"):
            continue
        parts = blob.name.split("/")
        date = next((p for p in parts if len(p) == 10 and p[4] == "-"),
                    None)
        raw = blob.download_as_bytes()
        if blob.name.endswith(".csv"):
            text = raw.decode("utf-8", errors="replace")
            for rec in csv.DictReader(io.StringIO(text)):
                rec = {k: v for k, v in rec.items() if k}
                rec["report_date"] = date
                rec["source_file"] = parts[-1]
                rows.append(rec)
        elif blob.name.endswith(".json"):
            try:
                doc = json.loads(raw)
            except ValueError:
                continue
            recs = doc if isinstance(doc, list) else [doc]
            for rec in recs:
                if isinstance(rec, dict):
                    rec = dict(rec)
                    rec["report_date"] = date
                    rec["source_file"] = parts[-1]
                    rows.append(rec)
    if rows:
        df = pd.DataFrame(rows).astype(str)
        key = cc.content_key(_sha_bytes(json.dumps(
            sorted(r.get("source_file", "") for r in rows)).encode()),
            code_hash, {"table": "injury_state"})
        entry = cc.CacheEntry("fundamental", "trunks/injury_state", key)
        cache.write(entry, df, meta={
            "note": "bi-temporal state bank: each row carries its "
                    "report_date/source_file; consumers filter "
                    "as_of at read time"})
        entries["injury_state"] = {"key": key, "rows": int(len(df)),
                                   "entry": entry.prefix}
        log.stamp("sealed", f"injury_state: {len(df)} rows key={key}")
    else:
        log.stamp("injury_state_empty",
                  "no parseable reports in staged injury-official/")

    out = bucket.blob("Models/ops55/outputs/trunk_materialize/entries.json")
    out.upload_from_string(json.dumps(
        {"code_hash": code_hash, "entries": entries}, indent=2),
        content_type="application/json")
    log.stamp("end", f"tables: {sorted(entries)}")
    print(json.dumps(entries, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
