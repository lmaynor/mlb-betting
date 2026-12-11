#!/usr/bin/env python3
"""Bank sportsdataverse-data release files for seasons ending 2019..2021.

The MOD-06 CBB data layer (~/workspace/beezy/cbb/) banked this same source
for 2022..2027 only. The advanced layer needs 2018-19 through 2020-21 as
well, so the identical release files are pulled here (team box, player box,
schedule, play-by-play) and hashed. Idempotent: existing files are hashed
in place, missing files are downloaded.

URLs follow the pinned pattern in ~/workspace/beezy/cbb/raw/manifest.json.
Writes raw_sdv/manifest.json (sha256 + bytes + url per file).
"""
import hashlib
import json
import urllib.request
from pathlib import Path

UA = "Beezy Research (beezy.fyi; research@beezy.fyi)"
OUT = Path(__file__).resolve().parent.parent / "raw_sdv"
BASE = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download"
FILES = {
    "team_box": "espn_mens_college_basketball_team_boxscores/team_box_{y}.parquet",
    "player_box": "espn_mens_college_basketball_player_boxscores/player_box_{y}.parquet",
    "schedule": "espn_mens_college_basketball_schedules/mbb_schedule_{y}.parquet",
    "pbp": "espn_mens_college_basketball_pbp/play_by_play_{y}.parquet",
}
YEARS = [2019, 2020, 2021]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for y in YEARS:
        for kind, pat in FILES.items():
            name = pat.format(y=y).split("/")[-1]
            path = OUT / name
            url = f"{BASE}/{pat.format(y=y)}"
            if not path.exists():
                req = urllib.request.Request(url, headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=600) as r:
                    path.write_bytes(r.read())
            data = path.read_bytes()
            manifest[f"{kind}_{y}"] = {
                "url": url,
                "file": name,
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
            }
            print(name, len(data))
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=1))
    print("wrote", OUT / "manifest.json")


if __name__ == "__main__":
    main()
