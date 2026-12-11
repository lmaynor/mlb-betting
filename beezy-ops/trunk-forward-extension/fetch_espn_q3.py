#!/usr/bin/env python3
"""Fetch ESPN scoreboards for the 2026-27 extension window and extract
per-game quarter splits (Q3 cumulative points), period counts and finals.

ESPN is a sanctioned free route (site.api.espn.com). Standing rule from
AGENTS.md: the ESPN API 403s on any User-Agent containing an email
address; use a plain named UA with no "@".

Output: work/espn_q3.parquet with one row per game:
  game_date (ET), home_abbr, away_abbr (ESPN forms), q3_home, q3_away,
  n_periods, final_home, final_away
Raw JSONs are kept in work/espn/ for audit. Rerunnable: cached files are
reused unless --force is passed.
"""
import argparse
import json
import time
import urllib.request
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
RAW = HERE / "work" / "espn"
UA = "beezy-research/1.0 (beezy.fyi)"  # plain named UA, no email (ESPN rule)


def fetch(date_str: str, force: bool = False) -> dict:
    RAW.mkdir(parents=True, exist_ok=True)
    f = RAW / f"scoreboard_{date_str}.json"
    if f.exists() and not force:
        return json.loads(f.read_text())
    url = ("https://site.api.espn.com/apis/site/v2/sports/basketball/nba/"
           f"scoreboard?dates={date_str}&limit=100")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    f.write_text(json.dumps(data))
    return data


def extract(data: dict, date_str: str) -> list[dict]:
    rows = []
    for ev in data.get("events", []):
        comp = (ev.get("competitions") or [{}])[0]
        cs = comp.get("competitors", [])
        if len(cs) != 2:
            continue
        by_side = {}
        for c in cs:
            ls = [float(x.get("value") or 0) for x in c.get("linescores", [])]
            by_side[c["homeAway"]] = {
                "abbr": c["team"]["abbreviation"],
                "linescores": ls,
                "final": float(c.get("score") or 0),
            }
        h, a = by_side.get("home"), by_side.get("away")
        if h is None or a is None:
            continue
        rows.append({
            "game_date": date_str,
            "home_abbr": h["abbr"], "away_abbr": a["abbr"],
            "q3_home": sum(h["linescores"][:3]) if len(h["linescores"]) >= 3 else None,
            "q3_away": sum(a["linescores"][:3]) if len(a["linescores"]) >= 3 else None,
            "n_periods": max(len(h["linescores"]), len(a["linescores"])),
            "final_home": h["final"], "final_away": a["final"],
            "espn_event_id": ev.get("id"),
        })
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2026-10-20")
    ap.add_argument("--end", default="2026-12-01")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    dates = pd.date_range(args.start, args.end, freq="D")
    all_rows = []
    for d in dates:
        ds = d.strftime("%Y%m%d")
        data = fetch(ds, force=args.force)
        rows = extract(data, d.strftime("%Y-%m-%d"))
        all_rows.extend(rows)
        print(ds, len(rows), "games")
        time.sleep(0.3)
    df = pd.DataFrame(all_rows)
    out = HERE / "work" / "espn_q3.parquet"
    df.to_parquet(out, index=False)
    print("wrote", out, len(df), "rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
