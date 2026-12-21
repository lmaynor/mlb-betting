#!/usr/bin/env python3
"""Three-slate capture supervisor for the MOD-58 replacement pipeline trial.

For each target date (US Eastern slate date), this supervisor:
  1. discovers the slate from the ESPN scoreboard (plain named UA; ESPN 403s
     any UA containing an email),
  2. merges Fox / CBS game ids from an optional verified mapping file
     capture/fox_ids_<date>.json ({"<espn_event_id>": {"fox_event_id": ...,
     "cbs_game_id": ...}}) -- ids are NEVER guessed; games without a Fox id
     are captured ESPN-reconciliation-only and the gap is logged,
  3. launches capture.py for the slate window (first tip - 30 min through
     last tip + 3.5 h) writing to <outroot>/<date>/,
  4. after the window, runs replay.py when a panel-quotes file exists at
     <outroot>/<date>/quotes.jsonl (the operator drops BestBook panel rows
     for the slate there; replay is skipped and logged otherwise).

CBS note (Dec 20, 2026 finding): the CBS napi endpoints return HTTP 401
under every UA tried, and no public route to CBS numeric game ids was
found. capture.py still polls CBS for any game whose cbs_game_id is
supplied and logs feed_status rows for the failures; the trial's CBS leg
is therefore expected to record unavailability, which is itself a trial
result, reported as such.

Usage: supervisor.py --dates 2026-12-21,2026-12-22,2026-12-23 --outroot DIR
Run detached (setsid nohup). Status lands in <outroot>/supervisor_status.json.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ESPN_SCOREBOARD = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={yyyymmdd}"
UA_ESPN = "bayesratings-models/0.1 Beezy Research"


def fetch_json(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": UA_ESPN})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def discover(date_str: str) -> list[dict]:
    data = fetch_json(ESPN_SCOREBOARD.format(yyyymmdd=date_str.replace("-", "")))
    games = []
    for ev in data.get("events", []):
        comp = ev["competitions"][0]
        teams = {c["homeAway"]: c["team"]["abbreviation"] for c in comp["competitors"]}
        names = {c["homeAway"]: c["team"]["displayName"] for c in comp["competitors"]}
        tip = ev["date"]  # ISO Z
        games.append({
            "game_id": f"nba-{date_str}-{teams['away']}-{teams['home']}",
            "espn_event_id": str(ev["id"]),
            "home_abbr": teams["home"], "away_abbr": teams["away"],
            "home_name": names["home"], "away_name": names["away"],
            "tip_utc": tip,
            "tip_epoch": datetime.fromisoformat(tip.replace("Z", "+00:00")).timestamp(),
        })
    return games


def fox_ids_for_date(date_str: str, games: list[dict]) -> dict:
    """Verified Fox event ids from the Fox scores page boxscore slugs,
    matched to ESPN games by normalized team display names. Returns
    {espn_event_id: fox_event_id}; unmatched games are simply absent."""
    yyyymmdd = date_str.replace("-", "")
    url = f"https://www.foxsports.com/nba/scores?date={date_str}"
    req = urllib.request.Request(url, headers={"User-Agent":
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"})
    try:
        html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")
    except Exception:
        return {}
    mon = datetime.strptime(date_str, "%Y-%m-%d").strftime("%b-%d-%Y").lower()
    slugs = re.findall(r"/nba/([a-z0-9-]+)-vs-([a-z0-9-]+)-" + mon +
                       r"-game-boxscore-(\d+)", html)
    def norm(x):
        return re.sub(r"[^a-z0-9]", "", x.lower())
    by_names = {}
    for g in games:
        by_names[frozenset([norm(g["away_name"]), norm(g["home_name"])])] = g["espn_event_id"]
    out = {}
    for away_slug, home_slug, fox_id in slugs:
        key = frozenset([norm(away_slug), norm(home_slug)])
        if key in by_names:
            out[by_names[key]] = int(fox_id)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dates", required=True)
    ap.add_argument("--outroot", required=True)
    args = ap.parse_args()
    outroot = Path(args.outroot)
    outroot.mkdir(parents=True, exist_ok=True)
    status_path = outroot / "supervisor_status.json"
    status = {"started_at": datetime.now(timezone.utc).isoformat(), "slates": {}}

    def save_status():
        status_path.write_text(json.dumps(status, indent=2))

    for date_str in [d.strip() for d in args.dates.split(",") if d.strip()]:
        slate_dir = outroot / date_str
        slate_dir.mkdir(parents=True, exist_ok=True)
        entry = {"state": "discovering"}
        status["slates"][date_str] = entry
        save_status()
        try:
            games = discover(date_str)
        except Exception as exc:  # discovery failure: log, move to next date
            entry.update(state="discovery_failed", error=repr(exc))
            save_status()
            continue
        idmap = {}
        mapfile = HERE / f"fox_ids_{date_str}.json"
        if mapfile.exists():
            idmap = json.loads(mapfile.read_text())
        for espn_id, fox_id in fox_ids_for_date(date_str, games).items():
            idmap.setdefault(espn_id, {})["fox_event_id"] = fox_id
        for g in games:
            m = idmap.get(g["espn_event_id"], {})
            if "fox_event_id" in m:
                g["fox_event_id"] = m["fox_event_id"]
            if "cbs_game_id" in m:
                g["cbs_game_id"] = m["cbs_game_id"]
        first_tip = min(g["tip_epoch"] for g in games)
        last_tip = max(g["tip_epoch"] for g in games)
        start_at = first_tip - 1800
        until = last_tip + 3.5 * 3600
        cfg = {"games": [{k: v for k, v in g.items() if k not in ("tip_epoch", "home_name", "away_name")} for g in games],
               "until_epoch": until}
        cfg_path = slate_dir / "slate.json"
        cfg_path.write_text(json.dumps(cfg, indent=2))
        entry.update(state="waiting", n_games=len(games),
                     n_with_fox_id=sum(1 for g in games if "fox_event_id" in g),
                     n_with_cbs_id=sum(1 for g in games if "cbs_game_id" in g),
                     start_at=datetime.fromtimestamp(start_at, timezone.utc).isoformat(),
                     until=datetime.fromtimestamp(until, timezone.utc).isoformat())
        save_status()
        while time.time() < start_at:
            time.sleep(60)
        entry["state"] = "capturing"
        save_status()
        log = open(slate_dir / "capture.log", "a")
        proc = subprocess.run(
            [sys.executable, str(HERE / "capture.py"), "--config", str(cfg_path),
             "--outdir", str(slate_dir), "--until", str(until)],
            stdout=log, stderr=subprocess.STDOUT)
        entry.update(state="captured", capture_rc=proc.returncode)
        save_status()
        quotes = slate_dir / "quotes.jsonl"
        espn_pbp = slate_dir / "espn_pbp.jsonl"
        if quotes.exists() and espn_pbp.exists():
            out = slate_dir / "replay_summary.json"
            rc = subprocess.run(
                [sys.executable, str(HERE / "replay.py"),
                 "--ledger", str(slate_dir / "capture_ledger.jsonl"),
                 "--espn", str(espn_pbp), "--quotes", str(quotes),
                 "--config", str(cfg_path), "--out", str(out)],
                capture_output=True, text=True)
            entry.update(replay_rc=rc.returncode, replay_out=str(out))
        else:
            entry["replay"] = "skipped: quotes.jsonl and/or espn_pbp.jsonl not present in slate dir"
        entry["state"] = "done"
        save_status()
    status["finished_at"] = datetime.now(timezone.utc).isoformat()
    save_status()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
