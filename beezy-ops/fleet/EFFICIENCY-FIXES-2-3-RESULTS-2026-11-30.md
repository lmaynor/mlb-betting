# Efficiency fixes 2 and 3 — results (Nov 30, 2026)

Implemented from EFFICIENCY-AUDIT-2026-11-30.md. Fix 1 (screener
change-gated evaluation) NOT implemented — held pending the Dec 2–4
engine build, per sequencing. Props bridge, desk, and order path
untouched.

## Fix 2 — BestBook witness (bestbook_witness.py)
- resolve_tk cached per (line id, side); cache cleared on every
  mapping reload (at most hourly). Unmapped (None) results cached
  too — the common case.
- The audit's "write the tape once" item was implemented as far as
  the both-tapes constraint allows: output contents are unchanged
  (both files still written), but writes are now 1 MB buffered
  instead of line-buffered (one syscall per row per file), flushed
  in write_state BEFORE the position is persisted, so the saved pos
  never runs ahead of the rows on disk. The duplicate bytes to two
  files remain — that is the cost of keeping both tapes.
- Proof: old vs new code over the same banked window (1,601 stream
  records, seg063 + live head, 15:03–15:24Z): both tapes
  BYTE-IDENTICAL (all-leagues 2,200,167 bytes / 4,733 rows; NBA
  1,256,286 bytes / 2,574 rows; 518 rows carried resolved tickers).
- Measured (120 s /proc windows, % of one CPU): 35.1% → 23.5%
  (−11.6 pts, inside the audit's −10 to −17 estimate). RSS flat
  (~342 → ~354 MB; the fix targeted CPU).

## Fix 3 — Kalshi staleness screener (screener.py)
- Design correction to the audit, on banked evidence: a hard 48h
  horizon prune would have changed episode output — 444 of 13,756
  banked episodes have open leads over 48h (all of them; top lead
  186h, NFL pregame a week out). Far-future lines are INSIDE the
  screening horizon and are kept. What was pruned instead, at
  ingestion and in a 60 s sweep, only when the line has no open
  tracker on either side:
  (a) lines that can never screen (non-full periods; leagues/
  markets classify() rejects at every t — 33,251 of 55,470 tracked
  lines, 60%);
  (b) lines whose game is past the live window (start + 4h < t).
- Board snapshot: every 60 s → every 300 s, compact JSON
  separators; mapping persist stays at 60 s. Live-state cadence
  unchanged.
- Proof: old vs new code, same seeded board (30,422 lines from the
  shared cache) + same banked window: evals identical (1,295,376),
  blips identical (673, same by surface), episodes closed identical
  (1,004), and all three episode files BYTE-IDENTICAL (599 NBA
  pregame + 360 NFL pregame + 45 NHL pregame). Tracked lines fell
  31,009 → 13,707 peak in the proof; live board snapshot went
  55,470 lines / 39.07 MB → 20,574 lines / 14.84 MB.
- Measured: RSS ~425 MB → ~338 MB (−87 MB, and structurally lower:
  ~20.6k lines held vs 55.5k). Board write load: 38.8 MB every 60 s
  → 14.9 MB every 300 s (~13x less write volume).
- CPU: the audit's −3 to −6 pt estimate is NOT confirmed. Three
  120 s windows after restart read 75–86% vs a 61.1% pre-restart
  baseline, but the windows are not like-for-like: the baseline was
  a settled at-head process pre-reboot; the new process restarted
  into a 12-minute outage backlog (platform reboot ~15:26Z) and
  holds a small persistent backlog (frontier lag ~75 s, stable),
  so it rarely reaches the idle sleep the old process had. The
  seeded replay showed identical eval counts in comparable time,
  i.e. no per-eval cost change. The screener's CPU is dominated by
  per-second tracker stepping — that is fix 1's territory.

## Restart notes
The ~15:26Z platform reboot killed both old processes mid-task.
The witness supervisor relaunched on its own at 15:32:25Z, already
on the new code (edits landed ~15:26Z), and cycled cleanly (a tape
roll under the new buffering path succeeded at 15:33Z). The
screener supervisor did not relaunch (watchdog attempts at 15:20Z
predated the reboot; its flock was held then), so it was relaunched
via run_screener.sh at 15:35Z; startup sweep pruned the restored
board 55k → 20,258 lines with all 1,264 trackers restored, and it
has banked episodes continuously since, zero tracebacks in either
log. Proof harnesses: ~/proof-work/harness_witness.py,
harness_screener.py, harness_screener2.py (inputs were banked-tape
copies, deleted after the diffs passed).
