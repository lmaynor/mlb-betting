#!/usr/bin/env python3
"""BNK: NBA advanced layer, part 4. Basketball-Reference position estimates.

One league play-by-play page per season (NBA_2024 = 2023-24, NBA_2025 =
2024-25, NBA_2026 = 2025-26) carries every player's position estimates
(share of minutes at PG/SG/SF/PF/C) plus BRef's own on-court and on-off
per-100 numbers, which we keep as an external validation reference for our
stint-derived on/off. Low volume by design: 3 requests total, 8 s apart,
raw HTML banked under raw/ so reruns never re-fetch.

Join to our person_id: within team-season, match BRef full name's surname
(normalized: accents stripped, Jr/Sr/II/III/IV/V suffixes dropped) to our
surname; unique match wins, ties broken by closest minutes and flagged.
BRef team abbreviations differ for a few teams (BRK/PHO/CHO); alias-mapped.

Outputs:
  tables/positions.parquet   person_id x season position estimates
  tables/bref_onoff.parquet  BRef on-court / on-off per 100 (validation ref)
Prints a JSON match-coverage summary to stdout.
"""
import json
import re
import time
import unicodedata
from pathlib import Path

import pandas as pd
import requests

BEEZY = "/home/hatch/workspace/beezy"
OUT = f"{BEEZY}/nba-advanced/tables"
RAW = Path(f"{BEEZY}/nba-advanced/raw")
RAW.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/120 Safari/537.36"}
SEASON_END = {"2023-24": 2024, "2024-25": 2025, "2025-26": 2026}
ALIAS = {"BRK": "BKN", "PHO": "PHX", "CHO": "CHA"}  # bref -> nba tricode


def fetch(season, end_year):
    path = RAW / f"bref_pbp_{end_year}.html"
    if path.exists() and path.stat().st_size > 100_000:
        return path.read_text(encoding="utf-8", errors="ignore")
    url = f"https://www.basketball-reference.com/leagues/NBA_{end_year}_play-by-play.html"
    r = requests.get(url, headers=UA, timeout=60)
    r.raise_for_status()
    # decode explicitly: requests' guessed encoding mojibakes diacritic names
    text = r.content.decode("utf-8")
    path.write_text(text, encoding="utf-8")
    time.sleep(8)
    return r.text


def parse(html):
    html = re.sub(r"<!--|-->", "", html)
    m = re.search(r'id="pbp_stats".*?</table>', html, re.S)
    rows = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", m.group(0), re.S):
        cells = {}
        for stat, val in re.findall(
                r'data-stat="([^"]+)"[^>]*>(.*?)</t[dh]>', tr, re.S):
            cells[stat] = re.sub(r"<[^>]+>", "", val).strip()
        link = re.search(r'href="/players/[a-z]/([a-z0-9]+)\.html"', tr)
        if "name_display" in cells and cells["name_display"]:
            cells["bref_id"] = link.group(1) if link else None
            rows.append(cells)
    df = pd.DataFrame(rows)
    for c in ["mp", "pct_1", "pct_2", "pct_3", "pct_4", "pct_5",
              "plus_minus_on", "plus_minus_net", "games"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df.rename(columns={
        "name_display": "bref_name", "team_name_abbr": "bref_team",
        "pos": "pos_listed", "mp": "bref_mp", "games": "bref_g",
        "pct_1": "pct_pg", "pct_2": "pct_sg", "pct_3": "pct_sf",
        "pct_4": "pct_pf", "pct_5": "pct_c",
        "plus_minus_on": "bref_oncourt_per100",
        "plus_minus_net": "bref_onoff_per100"})


def norm_surname(name):
    name = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode()
    parts = name.replace(".", "").split()
    parts = [p for p in parts if p.lower() not in
             ("jr", "sr", "ii", "iii", "iv", "v")]
    return parts[-1].lower() if parts else ""


frames, onoff_frames = [], []
ours = pd.read_parquet(f"{OUT}/on_off.parquet")
team_map = pd.read_parquet(f"{BEEZY}/live-sniper-signals/nba/data/games.parquet")[
    ["home_team_id", "home_tricode"]].drop_duplicates()
team_map = dict(zip(team_map["home_tricode"], team_map["home_team_id"]))
summary = {}
for season, end_year in SEASON_END.items():
    df = parse(fetch(season, end_year))
    df["season"] = season
    df["surname"] = df["bref_name"].apply(norm_surname)
    df["tricode"] = df["bref_team"].replace(ALIAS)
    onoff_frames.append(df[["season", "bref_id", "bref_name", "tricode",
                            "bref_oncourt_per100", "bref_onoff_per100"]])
    cand = (ours[(ours["season"] == season) & (ours["row_type"] == "team")]
            .copy())
    cand["surname"] = cand["player_name"].apply(norm_surname)
    cand["tricode"] = cand["team_id"].map({v: k for k, v in team_map.items()})
    merged_rows, stats = [], {"unique": 0, "minutes_tiebreak": 0, "unmatched": 0}
    for b in df.itertuples():
        pool = cand[(cand["surname"] == b.surname) & (cand["tricode"] == b.tricode)]
        if len(pool) == 0:
            stats["unmatched"] += 1
            continue
        if len(pool) == 1:
            pick, rule = pool.iloc[0], "unique"
            stats["unique"] += 1
        else:
            pool = pool.assign(d=(pool["minutes_on"] - b.bref_mp).abs())
            pick, rule = pool.sort_values("d").iloc[0], "minutes_tiebreak"
            stats["minutes_tiebreak"] += 1
        merged_rows.append(dict(
            person_id=int(pick["person_id"]), season=season,
            team_id=int(pick["team_id"]), bref_id=b.bref_id,
            bref_name=b.bref_name, pos_listed=b.pos_listed,
            pct_pg=b.pct_pg, pct_sg=b.pct_sg, pct_sf=b.pct_sf,
            pct_pf=b.pct_pf, pct_c=b.pct_c, match_rule=rule))
    frames.append(pd.DataFrame(merged_rows))
    summary[season] = dict(bref_rows=int(len(df)), **stats)

pos = pd.concat(frames)
pcts = pos[["pct_pg", "pct_sg", "pct_sf", "pct_pf", "pct_c"]].fillna(0)
pos["primary_position"] = pcts.idxmax(axis=1).str.replace("pct_", "").str.upper()
pos["guard_share"] = pos["pct_pg"].fillna(0) + pos["pct_sg"].fillna(0)
pos["wing_share"] = pos["pct_sf"].fillna(0) + pos["pct_pf"].fillna(0)
pos["center_share"] = pos["pct_c"].fillna(0)
pos.to_parquet(f"{OUT}/positions.parquet", index=False)
pd.concat(onoff_frames).to_parquet(f"{OUT}/bref_onoff.parquet", index=False)
summary["positions_rows"] = len(pos)
summary["positions_players"] = int(pos["person_id"].nunique())
print(json.dumps(summary, indent=1, default=str))
