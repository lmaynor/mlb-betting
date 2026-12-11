#!/usr/bin/env python3
"""Raw-Tape Sentinel — independent guard for the tape_reader layer.

RUL-20261202-D section 4B failure mode 1 (shared-fate blindness): if
tape_reader has a semantic bug, every consumer agrees while wrong.
This sentinel is the independent check. It shares ZERO code with the
layer: it does not import tape_reader or price_verdicts (it invokes
the reader's CLI via subprocess, which is execution, not import), and
it re-derives everything from the raw JSONL files with its own parsing.

Checks (run-once per invocation; the parent schedules it):
1. Distinct-market counts: sentinel's own count per tape vs the
   reader's TapeSliceHeader distinct_market_key_count, tolerance ±2%.
2. slate_date_et spot-check: for sampled Kalshi NBA event tickers, the
   date embedded in the ticker must equal the game date in the
   matching BestBook event id (bb_event "nba:YYYY-MM-DD-AAA-BBB") —
   BestBook's normalized event dating is the independent schedule
   source here. A systematic ET/UTC shift in either source breaks
   this equality.

Any mismatch prints a line beginning TAPE_LAYER_DIVERGENCE and the
process exits 1. Clean run prints OK lines and exits 0.
"""

import argparse
import json
import re
import subprocess
import sys

TOL = 0.02
KDATE = re.compile(r"-(\d{2})([A-Z]{3})(\d{2})[A-Z]")
MON = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
       "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}


def scan_bestbook(path):
    """Own parse: distinct (event, market, period, subject, line) keys,
    plus {(away, home): date} for NBA events from bb_event itself."""
    keys = set()
    nba_dates = {}
    with open(path, "rb") as f:
        for line in f:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            bl = r.get("bb_line")
            if not bl:
                continue
            parts = bl.split("/")
            if len(parts) >= 5:
                keys.add((parts[0], parts[1], parts[2], parts[3], parts[4]))
            ev = r.get("bb_event") or ""
            seg = ev.split(":")
            if len(seg) == 2 and seg[0] == "nba":
                bits = seg[1].split("-")
                if len(bits) == 5:
                    nba_dates[(bits[3], bits[4])] = "-".join(bits[:3])
    return keys, nba_dates


def scan_kalshi(path, sample_n):
    """Own parse: distinct tickers + the most recent distinct NBA
    events as (teams, ticker-date, ticker) spot-check samples. The
    tape is append-ordered by time, so the last events seen are the
    freshest — sampling the head of a long-lived file would only
    reach dates the other tape no longer covers."""
    tks = set()
    events = {}
    with open(path, "rb") as f:
        for line in f:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            tk = r.get("tk")
            if not tk:
                continue
            tks.add(tk)
            if tk.startswith("KXNBA"):
                m = KDATE.search(tk)
                if m and m.group(2) in MON:
                    date = "20%s-%02d-%s" % (m.group(1), MON[m.group(2)], m.group(3))
                    # Prop tickers carry extra suffix segments; the
                    # row's own ev field is the event identity.
                    ev = r.get("ev") or tk.rsplit("-", 1)[0]
                    teams = ev[-6:]
                    events[(teams[:3], teams[3:])] = (date, tk)
    samples = [(teams, d, tk)
               for teams, (d, tk) in list(events.items())[-sample_n:]]
    return tks, samples


def reader_count(reader_cli, path, source):
    out = subprocess.run(
        [sys.executable, reader_cli, "count", "--path", path,
         "--source", source],
        capture_output=True, text=True, timeout=3600)
    if out.returncode != 0:
        raise RuntimeError("reader CLI failed: %s" % out.stderr.strip()[:400])
    return json.loads(out.stdout.strip().splitlines()[-1])


def main():
    ap = argparse.ArgumentParser(prog="raw_tape_sentinel")
    ap.add_argument("--bestbook", required=True)
    ap.add_argument("--kalshi", required=True)
    ap.add_argument("--reader-cli", default="tape_reader.py")
    ap.add_argument("--sample", type=int, default=25)
    args = ap.parse_args()

    bad = 0
    bb_keys, nba_dates = scan_bestbook(args.bestbook)
    k_tks, samples = scan_kalshi(args.kalshi, args.sample)

    for label, path, source, mine in (
        ("bestbook", args.bestbook, "BESTBOOK_NORM_27", len(bb_keys)),
        ("kalshi", args.kalshi, "KALSHI_BOOKS", len(k_tks)),
    ):
        hdr = reader_count(args.reader_cli, path, source)
        theirs = hdr["distinct_market_key_count"]
        denom = max(mine, theirs, 1)
        if abs(mine - theirs) / denom > TOL:
            print("TAPE_LAYER_DIVERGENCE count %s: sentinel=%d reader=%d "
                  "(>%.0f%% apart)" % (label, mine, theirs, TOL * 100))
            bad = 1
        else:
            print("OK count %s: sentinel=%d reader=%d" % (label, mine, theirs))

    # Same teams can play twice in a tape window (rematches days
    # apart). The failure this check exists to catch — a UTC-vs-ET
    # date-boundary shift — shows up as the SAME game dated exactly
    # one day apart across sources. So: equal dates = agree; exactly
    # one day apart = divergence; further apart = a different game,
    # skipped.
    from datetime import date as _date

    def _parse(s):
        y, m, d = s.split("-")
        return _date(int(y), int(m), int(d))

    checked = 0
    for teams, kdate, tk in samples:
        bdate = nba_dates.get(teams) or nba_dates.get((teams[1], teams[0]))
        if bdate is None:
            continue
        diff = abs((_parse(bdate) - _parse(kdate)).days)
        if diff > 1:
            continue
        checked += 1
        if diff == 1:
            print("TAPE_LAYER_DIVERGENCE slate_date %s: kalshi ticker "
                  "date=%s bestbook event date=%s (one-day shift)"
                  % (tk, kdate, bdate))
            bad = 1
    print("OK slate_date spot-check: %d sampled NBA events agree" % checked
          if not bad else "slate_date spot-check ran on %d events" % checked)
    return bad


if __name__ == "__main__":
    sys.exit(main())
