"""Download sportsdataverse (hoopR pipeline) MBB release files for the CBB data layer.

Source: sportsdataverse-data GitHub releases (the files sportsdataverse-py
0.2.0b1's load_mbb_* loaders wrap). Pinned package: sportsdataverse==0.2.0b1.
Files are rebuilt nightly upstream; we hash every file at download time and
record the hash + retrieval timestamp in raw/manifest.json so the bank is
reproducible against exactly these bytes.

Seasons are sportsdataverse ending-year convention: 2022 = 2021-22 season.
"""
import hashlib
import json
import os
import sys
from datetime import datetime, timezone

import requests

UA = {"User-Agent": "Beezy Research (beezy.fyi; research@beezy.fyi)"}
BASE = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download"
DATASETS = {
    "pbp": ("espn_mens_college_basketball_pbp", "play_by_play_{season}.parquet"),
    "player_box": ("espn_mens_college_basketball_player_boxscores", "player_box_{season}.parquet"),
    "team_box": ("espn_mens_college_basketball_team_boxscores", "team_box_{season}.parquet"),
    "schedule": ("espn_mens_college_basketball_schedules", "mbb_schedule_{season}.parquet"),
}
RAW_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "raw")
SEASONS = [2022, 2023, 2024, 2025, 2026, 2027]


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    os.makedirs(RAW_DIR, exist_ok=True)
    manifest_path = os.path.join(RAW_DIR, "manifest.json")
    manifest = {}
    if os.path.exists(manifest_path):
        with open(manifest_path) as f:
            manifest = json.load(f)
    for season in SEASONS:
        for name, (tag, fname_tpl) in DATASETS.items():
            fname = fname_tpl.format(season=season)
            key = f"{name}_{season}"
            dest = os.path.join(RAW_DIR, fname)
            if key in manifest and os.path.exists(dest):
                print(f"SKIP {key} (already banked)", flush=True)
                continue
            url = f"{BASE}/{tag}/{fname}"
            print(f"GET {url}", flush=True)
            with requests.get(url, headers=UA, stream=True, timeout=600) as r:
                if r.status_code == 404:
                    print(f"  404 — not published for season {season}", flush=True)
                    manifest[key] = {"status": "not_published", "url": url,
                                     "checked_utc": datetime.now(timezone.utc).isoformat()}
                    continue
                r.raise_for_status()
                tmp = dest + ".part"
                with open(tmp, "wb") as f:
                    for chunk in r.iter_content(1 << 20):
                        f.write(chunk)
                os.rename(tmp, dest)
            manifest[key] = {
                "status": "ok",
                "url": url,
                "file": fname,
                "bytes": os.path.getsize(dest),
                "sha256": sha256_of(dest),
                "retrieved_utc": datetime.now(timezone.utc).isoformat(),
            }
            print(f"  banked {fname}: {manifest[key]['bytes']} bytes sha256={manifest[key]['sha256'][:12]}", flush=True)
            with open(manifest_path, "w") as f:
                json.dump(manifest, f, indent=1)
    print("DONE", flush=True)


if __name__ == "__main__":
    sys.exit(main())
