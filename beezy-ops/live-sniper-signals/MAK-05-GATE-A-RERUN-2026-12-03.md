# MAK-05 Gate A re-run against Fox/CBS timestamps — Dec 3, 2026

## Verdict in one line

The re-run cannot be executed. No Fox/CBS timestamps exist for any
November 29 NFL event in any of our banks, so there is nothing to re-run
the Gate A arithmetic on. The November 29 FAILED verdict stands unchanged
— not because it was re-tested, but because the re-test has no input.

## What was checked

Inventory script (re-runnable): `gate_a_rerun_inventory.py` in this
folder. All checks read-only; no fleet process touched, no orders.

1. **The Nov 29 measurement tape** (`~/workspace/beezy/live-odds-measurement`,
   305 files). Zero files named for Fox, CBS, or Bifrost. Zero content
   matches for `foxsports` / `bifrost` / `cbssports` across the tape's
   text files, including a full recursive grep over the whole directory
   (rotated BestBook segments included). The tape holds ESPN events
   (`espn_events.jsonl`, 463 lines), Kalshi snapshots/books/market meta,
   an ESPN scoreboard file, and ParlayAPI captures — ESPN + Kalshi only.
   (One earlier bare-`fox` hit turned out to be De'Aaron Fox in a Dec 3
   BestBook NBA prop line, not Fox Sports; the vendor-pattern search is
   the correct test and it is clean.)
2. **The Dec 1 PBP shootout** (`~/workspace/research_notes/pbp-candidates-shootout-2026-12-01/`).
   Its first-seen log covers eight games only: four CBB, two NBA, two NHL
   — no NFL entry, no NFL file in the data directory. Its Fox/CBS
   captures are all Dec 1 NBA/NHL/CBB. The shootout never polled an NFL
   game on either source.
3. **The BAL@HOU timeline** (`live-odds-balhou-timeline-2026-11-29.md` and
   its `.json`, plus the ParlayAPI crosscheck JSON). Its builder
   (`game_timeline.py`) reads only the measurement tape (ESPN + Kalshi),
   and the memo artifact itself was grep-checked clean for
   `foxsports` / `bifrost` / `cbssports` (zero hits in all three files).
   Its header states the fact directly: "All times CT are our ESPN
   feed's print times (15s poll)."
4. **GCS**: a bucket listing was attempted and failed at the egress proxy
   (403, storage.googleapis.com unreachable from this VM at the time), so
   the GCS check is inconclusive on its own. It is not load-bearing: no
   registry row, memo, or index anywhere references a banked Fox/CBS NFL
   capture, and no lane ever ran one — the capture history below is the
   evidence, not the failed listing.

## Why the timestamps do not exist

The Nov 29 capture was built before Fox/CBS were on our map: it polled
ESPN (15s) and Kalshi (10s) only. Fox/CBS work began with the Dec 1
shootout, which measured NBA, CBB, and NHL. Nobody has ever polled Fox
Bifrost or CBS scoring plays for an NFL game from this stack. Two
consequences worth stating plainly:

- **Fox's NFL speed is unmeasured.** The NBA number (12.5s median,
  99% ahead of ESPN) does not transfer by itself: the same shootout
  measured Fox NHL at 36.0s on four goals — not fast. The Bifrost route
  is generic (`/bifrost/v1/{sport}/event/{id}/data`), so an `nfl` variant
  is plausible, but its event IDs, payload shape, and publication lag
  for NFL are all untested.
- **First-seen times are only observable live.** nflverse gives game
  clock, not wall-clock publication times, and neither Fox nor CBS
  publishes a historical first-seen log. The Nov 29 window cannot be
  reconstructed after the fact from any archive we hold. The Kalshi side
  of the arithmetic (the repricing clock) *is* banked; the missing leg
  is only the Fox/CBS print times for the 118 gradeable events.

## What the re-run would have tested (and why it could have mattered)

Gate A scores four kills on the measurement tape (RUL-20261129, Q4).
Nov 29 baseline, from `gate_a_full_2026-11-29.json` (118 gradeable of
119 major events; 413 raw events, 129 poller-restart duplicates dropped):

| Kill | Bar | Nov 29 (ESPN T_feed) | Fired? |
|---|---|---|---|
| (a) Latency wall | median lag < 3.0s, OR stale share at T+3.5s < 15% | median lag 8.8s; stale share 2.8% | YES (second half) |
| (b) Suspension wall | ≥80% suspended/wide at print | 0.0% | no |
| (c) Volume floor | <10 stale survivors at T+2.5s | 2 survivors | YES |
| (d) Depth mirage | median depth <$25, OR gross slate EV <$50 | $60,012 / $3,498.89 | no |

Moving T_feed earlier — which is what a faster feed does — moves the
two fired kills in the direction of passing: at a fixed tau after an
earlier print, the market has had less time to reprice, so more events
should still be stale at T+3.5s (bar: ≥15%, we measured 2.8%) and more
survivors should remain at T+2.5s (bar: ≥10, we measured 2). That is the
whole reason the re-run was ordered.

But the size of that move is unknowable from the bank, and the memo
should not pretend otherwise. The market's own repricing clock is the
unknown: the 8.8s median lag is consistent with both "makers reprice
fast and ESPN is late" (in which case even a Fox print lands after the
reprice and the stale share stays low) and "makers reprice slowly and
ESPN is roughly on time" (in which case a ~25s-earlier Fox print would
put most events still stale at T+3.5s). The 8.8s is also an upper bound
quantised to the 10s Kalshi / 15s ESPN poll grids, not a true repricing
time. The same missing input also blocks re-testing the injury section
(14 stale survivors at 2.5s, assessed Nov 29 as ESPN summary-refresh
artifacts rather than real repricings).

## What measurement would be needed

A live capture on the next NFL window — **Sunday Dec 6, 12:00–18:00 CT**
— polling Fox Bifrost (NFL route, unprobed) and CBS scoring plays at
~4s cadence alongside Kalshi moneyline snapshots at 10s, over the full
slate, then re-running `gate_a.py` with T_feed swapped from the ESPN
print time to the Fox/CBS first-seen time for each of the slate's major
events. Effort is roughly one day of work: a morning to probe the NFL
routes and build the capture, six hours of live capture on Sunday, and
the re-run itself, which is minutes (the scorer already exists and takes
an events file). Per the Dec 3 boundary, nothing of that capture was
built here; this is the specification for a decision, not a build.

Calendar note for the owner: Dec 6 is the first of the five remaining
regular-season Sundays. Ordering the measurement after Sunday noon CT
pushes it to Dec 13, which the ruling had reserved as the second shadow
slate — a Dec 6 measurement would consume the first shadow slate, since
the lane cannot both measure and shadow on the same Sunday.

## What this means for the 17:00 CT decision

The live-sniper side of the combo/RFQ re-entry question has **no new
evidence**. The operative fact remains the Nov 29 FAILED verdict: the
sniper lane stays stopped, no detector or shadow machinery is built,
and no reopening question is live on this evidence. If the owner wants
the question reopened, the next step is a Dec 6 live capture as
specified above — it cannot be answered from anything already banked.
