"""Bank the ramirobentes/nba_data supplements as first-class tables.

1. STINTS: lineup_stats 2022-23..2025-26 (reg + playoffs) copied into
   stints/ hive partitions with two added join columns (game_id_int,
   parsed lineup id lists). Original columns preserved verbatim.
   Source repo has NO license file: internal research use only.
2. HOLDOUT: the 2026-27 regular-season tables (pbp, possessions,
   lineup_stats) copied as-is into holdout/ramirobentes/ (their pbp
   is a harmonized cross-feed merge, its own dialect, flagged
   untouched), plus holdout game rows appended to games.parquet
   (finals from its pbp running-score maxima) and a manifest.
"""
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent.parent
RAW = BASE / "raw" / "ramirobentes"
TRI2ID = {v: int(k) for k, v in json.loads(
    (Path(__file__).parent / "team_id_map.json").read_text()).items()}
LABELS = {2023: "2022-23", 2024: "2023-24", 2025: "2024-25", 2026: "2025-26"}


def parse_lineup(s):
    if not isinstance(s, str) or not s.strip():
        return []
    return [int(m.group(1)) for m in
            (re.match(r"\s*(\d+)", part) for part in s.split(",")) if m]


def bank_stints():
    for yr, label in LABELS.items():
        for st, st_label in [("regular", "regular_season"),
                             ("playoffs", "playoffs")]:
            src = RAW / f"lineup_stats_{st}_{yr}.parquet"
            df = pd.read_parquet(src)
            df["game_id_int"] = df["game_id"].astype(np.int64)
            df["lineup_team_ids"] = df["lineup_team"].map(parse_lineup)
            df["lineup_opp_ids"] = df["lineup_opp"].map(parse_lineup)
            out = BASE / "stints" / f"season={label}" / \
                f"season_type={st_label}" / "data.parquet"
            out.parent.mkdir(parents=True, exist_ok=True)
            df.to_parquet(out, index=False)
            print("stints", label, st_label, len(df))


def bank_holdout():
    hdir = BASE / "holdout" / "ramirobentes"
    hdir.mkdir(parents=True, exist_ok=True)
    counts = {}
    for t in ["pbp", "possessions", "lineup_stats"]:
        df = pd.read_parquet(RAW / f"{t}_regular_2027.parquet")
        df.to_parquet(hdir / f"{t}_regular_2027.parquet", index=False)
        counts[t] = int(len(df))
    pbp = pd.read_parquet(RAW / "pbp_regular_2027.parquet")
    poss = pd.read_parquet(RAW / "possessions_regular_2027.parquet")
    rows = []
    for gid, g in pbp.groupby("game_id"):
        home_tri, away_tri = g["team_home"].iloc[0], g["team_away"].iloc[0]
        gp = poss[poss["game_id"] == gid]
        rows.append({
            "game_id": int(gid), "season": "2026-27",
            "season_type": "regular_season", "split": "holdout",
            "game_date": str(g["game_date"].iloc[0])[:10],
            "home_team_id": TRI2ID.get(home_tri, 0),
            "away_team_id": TRI2ID.get(away_tri, 0),
            "home_tricode": home_tri, "away_tricode": away_tri,
            "final_home": int(g["hs"].max()), "final_away": int(g["vs"].max()),
            "n_periods": int(g["period"].max()),
            "home_possessions": int((gp["team_poss"] == home_tri).sum()),
            "away_possessions": int((gp["team_poss"] == away_tri).sum()),
            "final_score_source": "ramirobentes_pbp",
        })
    games = pd.read_parquet(BASE / "games.parquet")
    if (games["season"] == "2026-27").any():
        print("holdout games already in games.parquet; skipping append")
    else:
        new = pd.DataFrame(rows)
        new["game_date"] = pd.to_datetime(new["game_date"])
        games = pd.concat([games, new], ignore_index=True)
        games.to_parquet(BASE / "games.parquet", index=False)
        print(f"appended {len(rows)} holdout games to games.parquet")
    manifest = {
        "source": "ramirobentes/nba_data GitHub Releases (via nbadatar)",
        "retrieved": "2026-11-29",
        "license": "no license file in the data repo; internal research use",
        "dialect_note": ("pbp is a harmonized cross-feed merge (processed "
                         "derivative), NOT raw playbyplayv3; holdout grading "
                         "must treat it as its own dialect"),
        "untouched": True,
        "table_rows": counts,
        "games": int(len(rows)),
        "date_min": min(r["game_date"] for r in rows),
        "date_max": max(r["game_date"] for r in rows),
        "update_cadence": "daily during the season (frozen copy of 2026-11-29)",
    }
    (hdir / "holdout_manifest.json").write_text(json.dumps(manifest, indent=1))
    print(json.dumps(manifest, indent=1))


if __name__ == "__main__":
    bank_stints()
    bank_holdout()
