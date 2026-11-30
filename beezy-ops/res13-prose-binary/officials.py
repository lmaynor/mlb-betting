"""officials.py: Download and curate official injury reports from GCS for RES-13.

Produces:
- officials.parquet
- officials_stats.json
"""

from __future__ import annotations

import argparse
import csv
import glob
import io
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Optional

import pandas as pd
from google.cloud import storage

from common import norm_name


BUCKET_NAME = "concrete-crow-445205-m4-mlb-data"
PREFIX = "NBA/injuries/official/"


def get_archive_players(data_dir: str = "data") -> set[str]:
    """Get the set of normalized names for the 258 archive players."""
    rotowire_dir = os.path.join(data_dir, "rotowire_parsed")
    archive_norm_names = set()
    for path in glob.glob(os.path.join(rotowire_dir, "*.jsonl")):
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    rec = json.loads(line)
                    name = rec.get("player")
                    if name:
                        archive_norm_names.add(norm_name(name))
    return archive_norm_names


def process_blob(
    blob_name: str,
    bucket_name: str,
    archive_norm_names: set[str],
    storage_client: storage.Client,
) -> list[dict[str, Any]]:
    """Download a single official report CSV, parse, and filter for archive players."""
    try:
        bucket = storage_client.bucket(bucket_name)
        blob = bucket.blob(blob_name)
        content = blob.download_as_text(encoding="utf-8")
    except Exception as e:
        print(f"Error downloading {blob_name}: {e}", file=sys.stderr)
        return []

    reader = csv.DictReader(io.StringIO(content))
    kept_rows: list[dict[str, Any]] = []

    for row in reader:
        player = row.get("player", "")
        if not player:
            continue
        if norm_name(player) in archive_norm_names:
            kept_rows.append(
                {
                    "report_ts_et": row.get("report_ts_et", ""),
                    "game_date": row.get("game_date", ""),
                    "player": player,
                    "team": row.get("team") or row.get("team_code", ""),
                    "status": row.get("status", ""),
                    "reason": row.get("reason", ""),
                }
            )

    return kept_rows


def run_officials(
    output_dir: str = ".",
    data_dir: str = "data",
    refresh: bool = False,
    max_workers: int = 16,
) -> dict[str, Any]:
    parquet_path = os.path.join(output_dir, "officials.parquet")
    stats_path = os.path.join(output_dir, "officials_stats.json")

    if os.path.exists(parquet_path) and not refresh:
        print(f"Cache hit: {parquet_path} exists. Loading cached officials.")
        df = pd.read_parquet(parquet_path)
        if os.path.exists(stats_path):
            with open(stats_path, "r", encoding="utf-8") as f:
                return json.load(f)
        # If stats doesn't exist, compute and write
        statuses = df["status"].value_counts().to_dict()
        stats = {
            "cached": True,
            "rows_kept": len(df),
            "date_range": {
                "min": str(df["game_date"].min()),
                "max": str(df["game_date"].max()),
            },
            "statuses_distribution": statuses,
        }
        with open(stats_path, "w", encoding="utf-8") as f:
            json.dump(stats, f, indent=2)
        return stats

    # Set up credentials if provided in env or default locations
    if "GOOGLE_CLOUD_PROJECT" not in os.environ:
        os.environ["GOOGLE_CLOUD_PROJECT"] = "concrete-crow-445205-m4"
    if "GOOGLE_APPLICATION_CREDENTIALS" in os.environ:
        os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = os.path.expanduser(
            os.environ["GOOGLE_APPLICATION_CREDENTIALS"]
        )
    else:
        default_cred = os.path.expanduser(
            "~/.config/gcloud/legacy_credentials/lmaynor21@gmail.com/adc.json"
        )
        if os.path.exists(default_cred):
            os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = default_cred

    archive_norm_names = get_archive_players(data_dir)
    print(f"Loaded {len(archive_norm_names)} archive player names for filtering.")

    client = storage.Client()
    bucket = client.bucket(BUCKET_NAME)

    print(f"Listing blobs in gs://{BUCKET_NAME}/{PREFIX} ...")
    blobs = client.list_blobs(bucket, prefix=PREFIX)

    csv_blob_names: list[str] = []
    for b in blobs:
        name = b.name
        if "_capture/" in name or name.endswith(".pdf"):
            continue
        if os.path.basename(name).startswith("report_") and name.endswith(".csv"):
            csv_blob_names.append(name)

    print(f"Found {len(csv_blob_names)} report CSV files to download and parse.")

    all_rows: list[dict[str, Any]] = []
    t0 = time.time()
    completed_count = 0
    total_files = len(csv_blob_names)

    # Use ThreadPoolExecutor to download and parse in parallel
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(
                process_blob,
                b_name,
                BUCKET_NAME,
                archive_norm_names,
                client,
            ): b_name
            for b_name in csv_blob_names
        }

        for fut in as_completed(futures):
            res = fut.result()
            if res:
                all_rows.extend(res)
            completed_count += 1
            if completed_count % 1000 == 0 or completed_count == total_files:
                elapsed = time.time() - t0
                rate = completed_count / elapsed if elapsed > 0 else 0
                print(
                    f"Processed {completed_count}/{total_files} files "
                    f"({rate:.1f} files/s) — Kept {len(all_rows)} rows"
                )

    print(f"Finished processing all {total_files} files in {time.time() - t0:.1f}s.")
    df = pd.DataFrame(all_rows)

    # Parse report_ts_et to tz-aware America/New_York
    df["report_ts_et"] = pd.to_datetime(df["report_ts_et"], utc=True).dt.tz_convert(
        "America/New_York"
    )

    # Sort
    df = df.sort_values(["game_date", "player", "report_ts_et"]).reset_index(
        drop=True
    )

    df.to_parquet(parquet_path, index=False)
    print(f"Saved {len(df)} curated rows to {parquet_path}")

    # Compute stats
    statuses = df["status"].value_counts().to_dict()
    stats = {
        "files_read": total_files,
        "rows_kept": len(df),
        "date_range": {
            "min": str(df["game_date"].min()) if not df.empty else None,
            "max": str(df["game_date"].max()) if not df.empty else None,
        },
        "statuses_distribution": statuses,
    }

    with open(stats_path, "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2)
    print(f"Wrote officials stats to {stats_path}: {stats}")

    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Curate official injury reports")
    parser.add_argument("--output-dir", default=".", help="Output directory")
    parser.add_argument("--data-dir", default="data", help="Data directory")
    parser.add_argument("--refresh", action="store_true", help="Force refresh cache")
    parser.add_argument("--workers", type=int, default=16, help="Thread pool workers")
    args = parser.parse_args()

    run_officials(
        output_dir=args.output_dir,
        data_dir=args.data_dir,
        refresh=args.refresh,
        max_workers=args.workers,
    )
