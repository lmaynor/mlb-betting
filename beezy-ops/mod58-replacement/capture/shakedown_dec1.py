#!/usr/bin/env python3
"""Shakedown adapter: rebuild a replayable ledger from the Dec 1, 2026
feed-shootout archive (~/workspace/research_notes/pbp-candidates-shootout-2026-12-01/data).

This is NOT the three-slate trial. It exercises replay.py end to end on the
only Fox+CBS+ESPN capture that exists on disk (2 NBA games, 221 ESPN scoring
plays) so the machinery carries one real measurement before the trial slates
are captured.

Disclosed measurement limits:
- Fox receipts are exact first-appearance times from first_seen.jsonl.
- CBS receipts are derived from the payload-change log (cbs_raw.jsonl), whose
  bodies were truncated at 20,000 chars by the Dec 1 poller. Plays are
  chronological, so the visible prefix can only hide a state, never invent
  one: a CBS first receipt derived here is an UPPER bound on the true first
  receipt, and any readiness computed from it is a LOWER bound.
- ESPN wallclock is the occurrence time (the shootout's own convention).

Outputs (in --outdir): ledger.jsonl (fox+cbs rows in capture.py's schema),
espn_events.jsonl (replay.py's event schema), and a copy-ready quotes file is
left to the caller (panel_raw rows for the two games).
"""
import argparse, json, re, sys
from datetime import datetime, timezone
from pathlib import Path

GAME_MAP = {  # shootout label -> (espn game_id, bb_event)
    "nba_cle": ("401910068", "nba:2026-12-01-IND-CLE"),
    "nba_phi": ("401910069", "nba:2026-12-01-MEM-PHI"),
}

SCORE_PAIR = re.compile(r'"home_score":"(\d+)","away_score":"(\d+)"')


def iso_to_epoch(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--archive", default="/home/hatch/workspace/research_notes/pbp-candidates-shootout-2026-12-01/data")
    ap.add_argument("--outdir", required=True)
    args = ap.parse_args()
    arc = Path(args.archive)
    out = Path(args.outdir)
    out.mkdir(parents=True, exist_ok=True)

    ledger = []
    seq = 0

    # Fox: exact first-appearance rows.
    for line in open(arc / "first_seen.jsonl"):
        r = json.loads(line)
        if r.get("feed") != "fox_data" or r.get("game") not in GAME_MAP:
            continue
        gid, _ = GAME_MAP[r["game"]]
        away, home = r["state"]
        seq += 1
        ledger.append({
            "source": "fox", "game_id": gid, "received_at": float(r["ts"]),
            "ingest_seq": seq, "kind": "observation",
            "normalized_state": {"away_score": int(away), "home_score": int(home), "period": None},
        })

    # CBS: per payload-change row, emit one ledger row per state first visible
    # in that payload's (possibly truncated) chronological prefix.
    seen = {gid: set() for gid, _ in GAME_MAP.values()}
    for line in open(arc / "cbs_raw.jsonl"):
        r = json.loads(line)
        if r.get("feed") != "cbs_plays" or r.get("game") not in GAME_MAP:
            continue
        gid, _ = GAME_MAP[r["game"]]
        states = [(int(a), int(h)) for h, a in SCORE_PAIR.findall(r["body"])]
        for away, home in states:
            if (away, home) in seen[gid] or (away + home) == 0:
                continue
            seen[gid].add((away, home))
            seq += 1
            ledger.append({
                "source": "cbs", "game_id": gid, "received_at": float(r["ts"]),
                "ingest_seq": seq, "kind": "observation",
                "normalized_state": {"away_score": away, "home_score": home, "period": None},
            })

    ledger.sort(key=lambda r: (r["received_at"], r["ingest_seq"]))
    with open(out / "ledger.jsonl", "w") as f:
        for r in ledger:
            f.write(json.dumps(r) + "\n")

    # ESPN scoring events (occurrence = wallclock).
    events = []
    for line in open(arc / "espn_plays.jsonl"):
        r = json.loads(line)
        if r.get("game") not in GAME_MAP:
            continue
        gid, bb = GAME_MAP[r["game"]]
        away, home = r["state"]
        events.append({
            "game_id": gid, "bb_event": bb, "play_id": r.get("play_id"),
            "wallclock": r.get("wallclock"), "period": r.get("period"),
            "clock": r.get("clock"), "home_score": int(home), "away_score": int(away),
            "scoringPlay": True,
        })
    events.sort(key=lambda e: iso_to_epoch(e["wallclock"]))
    with open(out / "espn_events.jsonl", "w") as f:
        for e in events:
            f.write(json.dumps(e) + "\n")

    print(json.dumps({
        "ledger_rows": len(ledger),
        "fox_rows": sum(1 for r in ledger if r["source"] == "fox"),
        "cbs_rows": sum(1 for r in ledger if r["source"] == "cbs"),
        "espn_scoring_events": len(events),
    }, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
