#!/usr/bin/env python3
"""Build the reconstructed ESPN tape for the LVCLE backfill window.

The measurement poller was dead 00:49Z -> 03:16:26Z, so the recorded
espn_events / espn_scoreboard tapes contain no in-game LVCLE rows
before the relaunch re-print dump (03:16:26.992Z, which belongs to
the live layer). This builder re-derives the rows the poller WOULD
have written, from the same source it consumes (ESPN summary for
gid 401873086), using each play's own ESPN wallclock as the row time:

  - one scoreboard row per play (state "in", post-play score/clock)
  - one status row at kickoff (pre -> in)
  - scoring event rows from summary scoringPlays (poller schema),
    joined to drives plays by id for the wallclock
  - turnover_candidate rows via the poller's own hint rule
    (text/type contains "intercept" or "fumble", not a scoring play)

Window: wallclock < 2026-11-30T03:16:30Z (the seam; live owns after).
Output: lvcle_reconstructed_tape.jsonl (rows carry _src tags for the
runners' Stream dispatch). The fetched summary is saved alongside as
lvcle_espn_summary.json for provenance.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone

import requests

OUTDIR = "/home/hatch/workspace/beezy/live-sniper-signals"
GID = "401873086"
CODE = "LVCLE"
SEAM = 1796008590.0  # 2026-11-30T03:16:30Z
UA_E = {"User-Agent": "Beezy Research (beezy.fyi)"}  # no email: ESPN 403 rule
ESPN = "https://site.api.espn.com/apis/site/v2/sports/football/nfl"


def ep(w):
    if not w:
        return None
    return datetime.fromisoformat(w.replace("Z", "+00:00")).timestamp()


def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat()


def main() -> int:
    r = requests.get(f"{ESPN}/summary", headers=UA_E,
                     params={"event": GID}, timeout=25)
    r.raise_for_status()
    d = r.json()
    with open(f"{OUTDIR}/lvcle_espn_summary.json", "w") as f:
        json.dump(d, f)

    drives = d.get("drives") or {}
    plays = []
    for drv in drives.get("previous") or []:
        plays.extend(drv.get("plays") or [])
    cur = drives.get("current")
    if cur:
        plays.extend(cur.get("plays") or [])
    plays = [p for p in plays if ep(p.get("wallclock")) is not None
             and ep(p["wallclock"]) < SEAM]
    plays.sort(key=lambda p: ep(p["wallclock"]))
    by_id = {p["id"]: p for p in plays if p.get("id")}

    rows = []
    # status transition at the first (kickoff) play
    if plays:
        t0 = ep(plays[0]["wallclock"])
        rows.append({"t": round(t0, 3), "ts": iso(t0), "gid": GID,
                     "code": CODE, "kind": "status", "from": "pre",
                     "to": "in", "detail": "reconstructed",
                     "_src": "ev"})
    # scoreboard row per play (post-play state)
    for p in plays:
        t = ep(p["wallclock"])
        rows.append({"t": round(t, 3), "ts": iso(t), "gid": GID,
                     "code": CODE, "state": "in",
                     "detail": "reconstructed",
                     "qtr": (p.get("period") or {}).get("number"),
                     "clock": (p.get("clock") or {}).get("displayValue"),
                     "hs": str(p.get("homeScore")), "as": str(p.get("awayScore")),
                     "_src": "sb"})
    # scoring events (poller schema, from scoringPlays + wallclock join)
    n_sc = 0
    for sp in d.get("scoringPlays") or []:
        p = by_id.get(sp.get("id"))
        if p is None:
            continue
        t = ep(p["wallclock"])
        rows.append({"t": round(t, 3), "ts": iso(t), "gid": GID,
                     "code": CODE, "kind": "scoring",
                     "play_id": sp.get("id"),
                     "qtr": (sp.get("period") or {}).get("number"),
                     "clock": (sp.get("clock") or {}).get("displayValue"),
                     "type": (sp.get("type") or {}).get("text"),
                     "scoring_type": (sp.get("scoringType") or {}).get("displayName"),
                     "text": sp.get("text"),
                     "hs": sp.get("homeScore"), "as": sp.get("awayScore"),
                     "team": (sp.get("team") or {}).get("abbreviation"),
                     "_src": "ev"})
        n_sc += 1
    # turnover candidates (poller's hint rule, verbatim)
    n_to = 0
    for p in plays:
        txt = p.get("text") or ""
        typ = (p.get("type") or {}).get("text") or ""
        low = (txt + " " + typ).lower()
        if any(h in low for h in ("intercept", "fumble")) \
                and not p.get("scoringPlay"):
            t = ep(p["wallclock"])
            rows.append({"t": round(t, 3), "ts": iso(t), "gid": GID,
                         "code": CODE, "kind": "turnover_candidate",
                         "play_id": p.get("id"),
                         "qtr": (p.get("period") or {}).get("number"),
                         "clock": (p.get("clock") or {}).get("displayValue"),
                         "type": typ, "text": txt, "_src": "ev"})
            n_to += 1
    rows.sort(key=lambda r: r["t"])
    with open(f"{OUTDIR}/lvcle_reconstructed_tape.jsonl", "w") as f:
        for r_ in rows:
            f.write(json.dumps(r_) + "\n")
    print(f"reconstructed tape: {len(rows)} rows "
          f"({sum(1 for r in rows if r['_src'] == 'sb')} sb, "
          f"{n_sc} scoring, {n_to} turnover candidates, "
          f"{sum(1 for r in rows if r.get('kind') == 'status')} status); "
          f"window {iso(rows[0]['t'])} .. {iso(rows[-1]['t'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
