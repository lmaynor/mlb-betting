#!/usr/bin/env python3
"""Verification for the banked nhl-goalie archive. Stdlib only.
Reads bank/goalie_board.csv + our NHL masters in modeling-build1-cache."""
import csv, json, unicodedata
from datetime import datetime, timezone
from collections import defaultdict

BASE = "/home/hatch/workspace/beezy"
BANK = f"{BASE}/nhl-goalie-archive/bank/goalie_board.csv"
GM = f"{BASE}/modeling-build1-cache/NHL/games_master.csv"
GB = f"{BASE}/modeling-build1-cache/NHL/goalie_boxscores_master.csv"

def pts(s):
    if not s:
        return None
    return datetime.fromisoformat(s.replace("Z", "+00:00"))

def norm(name):
    n = unicodedata.normalize("NFKD", name or "")
    n = "".join(c for c in n if not unicodedata.combining(c))
    return " ".join(n.lower().replace(".", "").split())

board = list(csv.DictReader(open(BANK)))
out = {}

# (a) date coverage from banked rows
dates = sorted(set(r["date"] for r in board))
out["board_rows"] = len(board)
out["board_dates"] = {"n": len(dates), "first": dates[0], "last": dates[-1]}
from datetime import date, timedelta
d0, d1 = date(2026, 9, 30), date(2026, 12, 2)
all_days = {(d0 + timedelta(days=i)).isoformat() for i in range((d1 - d0).days + 1)}
missing = sorted(all_days - set(dates))
out["missing_dates_in_window"] = missing
out["distinct_capture_runs"] = len(set(r["captured_utc"] for r in board))
out["status_counts"] = {}
for r in board:
    out["status_counts"][r["status_norm"]] = out["status_counts"].get(r["status_norm"], 0) + 1

games = list(csv.DictReader(open(GM)))
games_by_date = defaultdict(list)
for g in games:
    games_by_date[g["date"]].append(g)
out["missing_date_schedule"] = {
    d: len(games_by_date.get(d, [])) for d in missing
}

# team-games from board: key (date, away, home, team)
tg = defaultdict(list)
for r in board:
    tg[(r["date"], r["away"], r["home"], r["team"])].append(r)

# (b) join coverage vs schedule, window through Nov 25 (games master end)
win_games = [g for g in games if "2026-09-30" <= g["date"] <= "2026-11-25"
             and g["game_type"] == "2"]
sched_tg = set()
for g in win_games:
    sched_tg.add((g["date"], g["away_abbr"], g["home_abbr"], g["away_abbr"]))
    sched_tg.add((g["date"], g["away_abbr"], g["home_abbr"], g["home_abbr"]))
covered = sched_tg & set(tg.keys())
def reached_confirmed(rows):
    st = pts(rows[0]["start_utc"])
    return any(r["status"] == "Confirmed" and pts(r["captured_utc"]) < st for r in rows)
conf = {k for k in covered if reached_confirmed(tg[k])}
out["join_coverage"] = {
    "schedule_games": len(win_games),
    "schedule_team_games": len(sched_tg),
    "with_goalie_record": len(covered),
    "with_goalie_record_pct": round(100 * len(covered) / len(sched_tg), 2),
    "reached_confirmed_pregame": len(conf),
    "reached_confirmed_pct": round(100 * len(conf) / len(sched_tg), 2),
    "uncovered_team_games": sorted(sched_tg - covered)[:20],
}

# (c) starter match: last pre-game state vs goalie box bank starter
box = list(csv.DictReader(open(GB)))
starters = {}
game_lookup = {(g["game_id"]): g for g in games}
for b in box:
    if b["starter"] == "True":
        g = game_lookup.get(b["game_id"])
        if g:
            key = (g["date"], g["away_abbr"], g["home_abbr"], b["team_abbr"])
            starters[key] = b["name"]
checked, matches, mismatches = 0, 0, []
for key in sorted(covered):
    if key not in starters:
        continue
    rows = tg[key]
    st = pts(rows[0]["start_utc"])
    pre = [r for r in rows if pts(r["captured_utc"]) < st]
    if not pre:
        continue
    last_cap = max(r["captured_utc"] for r in pre)
    last_run = [r for r in pre if r["captured_utc"] == last_cap]
    conf_run = [r for r in last_run if r["status"] == "Confirmed"]
    pick = conf_run[0] if conf_run else last_run[0]
    basis = "Confirmed" if conf_run else f"last stated ({pick['status_norm']})"
    checked += 1
    if norm(pick["goalie"]) == norm(starters[key]):
        matches += 1
    else:
        mismatches.append({
            "date": key[0], "matchup": f"{key[1]}@{key[2]}", "team": key[3],
            "board_pick": pick["goalie"], "basis": basis,
            "actual_starter": starters[key],
        })
out["starter_match"] = {
    "team_games_checked": checked, "matches": matches,
    "match_rate_pct": round(100 * matches / checked, 2) if checked else None,
    "n_mismatches": len(mismatches), "mismatches": mismatches,
}

# (d) first-confirmation lead time, full board window
leads = []
never = 0
for key, rows in tg.items():
    st = pts(rows[0]["start_utc"])
    confs = [pts(r["captured_utc"]) for r in rows
             if r["status"] == "Confirmed" and pts(r["captured_utc"]) < st]
    if confs:
        leads.append((st - min(confs)).total_seconds() / 3600.0)
    else:
        never += 1
leads.sort()
def pct(p):
    return leads[min(len(leads) - 1, int(p * len(leads)))] if leads else None
buckets = {"never_confirmed_pregame": never, "<1h": 0, "1-3h": 0, "3-6h": 0,
           "6-12h": 0, "12-24h": 0, ">24h": 0}
for L in leads:
    if L < 1: buckets["<1h"] += 1
    elif L < 3: buckets["1-3h"] += 1
    elif L < 6: buckets["3-6h"] += 1
    elif L < 12: buckets["6-12h"] += 1
    elif L < 24: buckets["12-24h"] += 1
    else: buckets[">24h"] += 1
out["first_confirmation_lead_hours"] = {
    "team_games_total": len(tg), "confirmed_pregame": len(leads),
    "median": round(leads[len(leads) // 2], 2) if leads else None,
    "p25": round(pct(0.25), 2), "p75": round(pct(0.75), 2),
    "min": round(leads[0], 2) if leads else None,
    "max": round(leads[-1], 2) if leads else None,
    "buckets": buckets,
}

print(json.dumps(out, indent=1))
with open("/home/hatch/workspace/beezy/nhl-goalie-archive/bank/verification.json", "w") as f:
    json.dump(out, f, indent=1)
