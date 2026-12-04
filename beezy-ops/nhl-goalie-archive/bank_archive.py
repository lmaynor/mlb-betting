#!/usr/bin/env python3
"""Bank the jjurgill14/nhl-props goalie board + lineup snapshots.

Our own parser (stdlib csv/json only). Reads data files from the clone;
never executes, imports, or runs any code from the clone.
"""
import csv, json, os, glob, sys

BASE = os.path.expanduser("~/workspace/beezy/nhl-goalie-archive")
SRC = os.path.join(BASE, "repo", "data")
OUT = os.path.join(BASE, "bank")
os.makedirs(OUT, exist_ok=True)

# ---------- 1. Goalie board ----------
board_rows = []
files = sorted(glob.glob(os.path.join(SRC, "goalies", "*.csv")))
for path in files:
    fname = os.path.basename(path)
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            status = (r.get("status") or "").strip()
            board_rows.append({
                "date": r["date"],
                "captured_utc": r["captured_utc"],
                "away": r["away"],
                "home": r["home"],
                "start_utc": r["start_utc"],
                "team": r["team"],
                "side": r["side"],
                "goalie": r["goalie"],
                "dfo_id": r["dfo_id"],
                "status": status,
                "status_norm": status if status else "PROJECTED",
                "news_utc": r.get("news_utc", ""),
                "news": r.get("news", ""),
                "news_source": r.get("source", ""),
                "moneyline": r.get("moneyline", ""),
                "spread": r.get("spread", ""),
                "source_file": fname,
            })

board_fields = ["date", "captured_utc", "away", "home", "start_utc", "team",
                "side", "goalie", "dfo_id", "status", "status_norm",
                "news_utc", "news", "news_source", "moneyline", "spread",
                "source_file"]
with open(os.path.join(OUT, "goalie_board.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=board_fields)
    w.writeheader()
    w.writerows(board_rows)
print(f"goalie_board.csv: {len(board_rows)} rows from {len(files)} files")

# ---------- 2. Lineup snapshots ----------
line_rows, inj_rows, index_rows = [], [], []
snaps = sorted(glob.glob(os.path.join(SRC, "lineups", "*", "*", "*.json")))
for path in snaps:
    rel = os.path.relpath(path, SRC)
    parts = rel.split(os.sep)  # lineups/DATE/TEAM/STAMP.json
    date, team_dir, stamp_file = parts[1], parts[2], parts[3]
    stamp = stamp_file[:-5]  # strip .json
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    cap = d.get("captured_utc", "")
    for ln in d.get("lines", []):
        line_rows.append({
            "date": date, "team": team_dir, "snapshot_stamp": stamp,
            "captured_utc": cap,
            "section": ln.get("section", ""), "unit": ln.get("unit", ""),
            "unit_no": ln.get("unit_no", ""), "slot": ln.get("slot", ""),
            "pos": ln.get("pos", ""), "player": ln.get("player", ""),
            "dfo_id": ln.get("dfo_id", ""), "gtd": ln.get("gtd", ""),
            "injury_status": ln.get("injury_status", ""),
            "source_file": rel,
        })
    for inj in d.get("injuries", []):
        inj_rows.append({
            "date": date, "team": team_dir, "snapshot_stamp": stamp,
            "captured_utc": cap,
            "player": inj.get("player", ""), "dfo_id": inj.get("dfo_id", ""),
            "status": inj.get("status", ""), "gtd": inj.get("gtd", ""),
            "news": inj.get("news", ""),
            "source_file": rel,
        })
    index_rows.append({
        "date": date, "team": team_dir, "snapshot_stamp": stamp,
        "captured_utc": cap, "hash": d.get("hash", ""),
        "n_line_rows": len(d.get("lines", [])),
        "n_injuries": len(d.get("injuries", [])),
        "n_players": len(d.get("players", [])),
        "source_file": rel,
    })

line_fields = ["date", "team", "snapshot_stamp", "captured_utc", "section",
               "unit", "unit_no", "slot", "pos", "player", "dfo_id", "gtd",
               "injury_status", "source_file"]
with open(os.path.join(OUT, "lineup_lines.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=line_fields)
    w.writeheader()
    w.writerows(line_rows)
inj_fields = ["date", "team", "snapshot_stamp", "captured_utc", "player",
              "dfo_id", "status", "gtd", "news", "source_file"]
with open(os.path.join(OUT, "lineup_injuries.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=inj_fields)
    w.writeheader()
    w.writerows(inj_rows)
idx_fields = ["date", "team", "snapshot_stamp", "captured_utc", "hash",
              "n_line_rows", "n_injuries", "n_players", "source_file"]
with open(os.path.join(OUT, "lineup_snapshot_index.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=idx_fields)
    w.writeheader()
    w.writerows(index_rows)
print(f"lineup snapshots: {len(index_rows)} files -> {len(line_rows)} line rows, {len(inj_rows)} injury rows")
