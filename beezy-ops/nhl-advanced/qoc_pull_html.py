#!/usr/bin/env python3
"""HTML TOI-report fallback for shiftcharts feed-gap games (QoC/QoT lane).

For every game in a season whose shiftcharts JSON is empty (total=0) or
missing, fetch the official NHL HTML TOI reports (home + visitor) and the
game boxscore (for the name -> player_id roster), parse shifts with the
nhl-shifts parser, resolve ids, and write qoc_shifts_html_<season>.parquet
with columns game_id, player_id, team_abbr, period, start_sec, end_sec.
Usage: python3 qoc_pull_html.py <season_start_year>
"""
import json
import os
import sys
import time
import unicodedata

import pandas as pd
import requests

sys.path.insert(0, os.path.expanduser("~/workspace/beezy/nhl-shifts"))
from parse_html import parse_file  # noqa: E402

UA = {"User-Agent": "Beezy Research (beezy.fyi; research@beezy.fyi)"}
BASE = os.path.expanduser("~/workspace/beezy/nhl-advanced")
FOLDER = {2023: "20232024", 2024: "20242025", 2025: "20252026"}


def norm(name):
    s = str(name)
    if "Ã" in s:  # shiftcharts JSON stores some names mojibake-encoded
        try:
            s = s.encode("latin-1").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return " ".join(s.lower().replace(".", "").replace("'", "").split())


def season_name_map(start):
    """player_id -> 'First Last' from the season's own shiftcharts JSON bank
    (boxscore names are short forms like 'Z. Benson'; HTML reports and the
    shiftcharts JSON both carry full names)."""
    import glob as g

    out = {}
    for path in g.glob(os.path.join(BASE, "raw_shifts", str(start), "*.json")):
        with open(path) as f:
            d = json.load(f)
        for r in d.get("data", []):
            out[int(r["playerId"])] = f"{r['firstName']} {r['lastName']}"
    # supplement: fringe players whose only games sit inside the feed-gap
    # block never appear in the JSON bank; MoneyPuck season files name them
    for kind in ("skaters", "goalies"):
        p = os.path.join(BASE, "raw", f"mp_{kind}_{start}.csv")
        if os.path.exists(p):
            mp = pd.read_csv(p, usecols=["playerId", "name"])
            for r in mp.itertuples():
                out.setdefault(int(r.playerId), r.name)
    return out


def main(start):
    name_by_id = season_name_map(start)
    log = pd.read_csv(os.path.join(BASE, f"qoc_pull_log_{start}.csv"))
    empties = log[log["total"] == 0]["game_id"].astype(int).tolist()
    missing = []
    for n in range(1, 1313):
        gid = int(f"{start}02{n:04d}")
        if not os.path.exists(os.path.join(BASE, "raw_shifts", str(start), f"{gid}.json")):
            missing.append(gid)
    targets = sorted(set(empties) | set(missing))
    print(f"season {start}: {len(targets)} fallback games")
    rawdir = os.path.join(BASE, "raw_html", str(start))
    os.makedirs(rawdir, exist_ok=True)
    s = requests.Session()
    s.headers.update(UA)
    all_rows = []
    unresolved = []
    for gid in targets:
        num = str(gid)[4:]
        try:
            bs = s.get(f"https://api-web.nhle.com/v1/gamecenter/{gid}/boxscore",
                       timeout=30).json()
            home = bs["homeTeam"]["abbrev"]
            away = bs["awayTeam"]["abbrev"]
            # roster: player_id -> team abbr (from boxscore); names resolved
            # against the season JSON bank's full names, exact first, then
            # last-name + first-initial within this game's roster.
            roster_team = {}
            for side in ("homeTeam", "awayTeam"):
                for group in bs["playerByGameStats"][side].values():
                    for p in group:
                        roster_team[int(p["playerId"])] = bs[side]["abbrev"]
            roster = {}
            for pid in roster_team:
                if pid in name_by_id:
                    roster[norm(name_by_id[pid])] = (pid, roster_team[pid])

            def resolve(full_name):
                key = norm(full_name)
                if key in roster:
                    return roster[key]
                parts = key.split()
                if len(parts) >= 2:
                    last, fi = parts[-1], parts[0][0]
                    cands = [
                        v
                        for k, v in roster.items()
                        if k.split()[-1] == last and k.split()[0][0] == fi
                    ]
                    if len(cands) == 1:
                        return cands[0]
                return None
        except Exception as e:  # noqa: BLE001
            print(f"{gid}: boxscore failed {type(e).__name__}")
            continue
        time.sleep(0.35)
        for t, team in (("TH", home), ("TV", away)):
            path = os.path.join(rawdir, f"{t}{num}.HTM")
            if not os.path.exists(path):
                try:
                    r = s.get(
                        f"https://www.nhl.com/scores/htmlreports/{FOLDER[start]}/{t}{num}.HTM",
                        timeout=30,
                    )
                    if r.status_code == 200:
                        with open(path, "wb") as f:
                            f.write(r.content)
                    else:
                        print(f"{gid} {t}: http {r.status_code}")
                        continue
                except Exception as e:  # noqa: BLE001
                    print(f"{gid} {t}: {type(e).__name__}")
                    continue
                time.sleep(0.35)
            for row in parse_file(path, gid):
                got = resolve(row["player_name"])
                if got:
                    pid, abbr = got
                    all_rows.append(
                        {
                            "game_id": gid,
                            "player_id": pid,
                            "team_abbr": abbr,
                            "period": row["period"],
                            "start_sec": row["start_sec"],
                            "end_sec": row["end_sec"],
                        }
                    )
                else:
                    unresolved.append((gid, row["player_name"]))
    df = pd.DataFrame(all_rows)
    out = os.path.join(BASE, f"qoc_shifts_html_{start}.parquet")
    df.to_parquet(out, index=False)
    print(f"wrote {out}: {len(df)} rows, {df['game_id'].nunique() if len(df) else 0} games")
    if unresolved:
        print("unresolved names:", len(unresolved), unresolved[:10])


if __name__ == "__main__":
    main(int(sys.argv[1]))
