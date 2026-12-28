# NFL RFQ census: the Dec 26, 2026 slate vs Neon's bar for NFL scope

Status: INTERIM, Dec 25, 2026, ~10:35 PM CT. The capture is live and
banking; the verdict section lands after the slate's flow has banked
(capture stops Dec 27, 2026, 02:30Z; the census replay runs on the
completed bank). Nothing in this lane quotes, orders, or changes any live
arm; the frozen OPS-223 package is byte-identical throughout (manifest
verify True, hashes recorded in the lane dir).

## The answer in plain words

**Tomorrow's two NFL games are the cheapest possible test of Neon's one
open question on NFL scope, and until tonight nothing on this machine
could have answered it: the live runner throws every NFL request away
unrecorded.** A passive capture is now banking the flow on its own
connection, proven not to disturb either live NBA arm. Whether NFL
clears Neon's bar (at least 25 clean requests per slate) is knowable
tomorrow night, not tonight: the requests that count arrive in the hours
before the two kickoffs, and the census runs on the completed bank.

What is already settled tonight:

- **No usable NFL record existed.** The campaign funnel holds 355,672
  banked requests and every one is NBA (zero NFL, verified by query).
  All that survives of today's NFL flow is a per-minute count of dropped
  non-NBA frames (72.9 million on Dec 25 CT across ALL non-NBA sports;
  the NFL slice is unknowable from that counter). Today's three NFL
  games (Packers at Bears, Bills at Broncos, Rams at Seahawks) are not
  recoverable individually, from any store, at any fidelity. The one
  older NFL-inclusive bank is a Nov 25-26, 2026 RFQ record set in a
  different recorder's format (~56 MB, contains NFL legs); it is a
  different slate in a different schema, useful as background, not as
  this census.
- **The pricing side works.** The BestBook tape already carries both of
  tomorrow's games (nfl:2026-12-26-CIN-IND and nfl:2026-12-26-WAS-MIN,
  hundreds of quote rows each by tonight) on Kalshi tickers the estate's
  own consensus code prices for NBA, so coverage and fair prices for NFL
  baskets are computable with no new pricing machinery.
- **The flow is enormous and mostly churn.** In its first minutes the
  capture saw ~59,000 NFL request frames per minute (creations plus a
  heavy create/delete cycle), of which ~78% were same-game baskets.
  Storage policy was tightened twice in the first ten minutes (details
  below) so the bank stays bounded: verbatim rows for the census
  population, exact per-minute class counters for the bulk, a 2.5 GB
  hard size guard, and a hard stop after the slate.

## 1. The slate

Saturday, Dec 26, 2026, NFL Week 16, both games on NFL Network
(schedule confirmed across multiple listings and against the ESPN
scoreboard feed the capture itself uses):

| Game | Kickoff CT | Venue |
|---|---|---|
| Cincinnati Bengals at Indianapolis Colts | 3:30 PM | Lucas Oil Stadium |
| Washington Commanders at Minnesota Vikings | 7:00 PM | U.S. Bank Stadium |

Slate window: baskets spanning the two games have starts 3.5 hours
apart, inside both the frozen 6-hour span and S1's 14-hour span. Under
S1's wide window the first baskets become timing-eligible at 1:30 AM CT
(840 minutes before the first kickoff); the census population is banked
from 900 minutes out.

## 2. What NFL flow already existed (step 2 findings, precise)

- **Campaign funnel (~/workspace/beezy/mak02-participation/funnel.sqlite3):**
  355,672 retained rows; `legs_json LIKE '%KXNFL%'` = 0; all rows KXNBA.
  Individual NFL RFQs: **do not exist here.** The pre-retention funnel
  population is also gone from disk (its main file and the census lane's
  WAL-paired copy are both absent as of tonight), and it was NBA-scoped
  in any case.
- **Funnel minute counters:** the socket prefilter's per-minute
  non-NBA counts are the only trace of today's NFL flow: 72,939,405
  dropped non-NBA `rfq_created` frames on Dec 25 CT (104,292,454 on
  Dec 25 UTC; 178,072,214 since the prefilter landed Dec 24). That
  counter mixes every non-NBA sport and carries no legs, sizes, or
  prices. It proves volume existed; it cannot be censused.
- **Dec 25 NFL games:** three were played (Green Bay at Chicago 12:00 PM
  CT, Buffalo at Denver 3:30 PM CT, Los Angeles at Seattle 7:15 PM CT).
  Their RFQ flow fell in the dropped counter above. **Not recoverable.**
  The bonus slate the task allowed for does not exist; the Dec 26 slate
  is the evidence.
- **November bank:** ~/workspace/beezy/rfq-interim-read-data-2026-11-25
  and rfq-overnight-data-2026-11-26 hold 29,978 enriched RFQ records
  (EVSweep format) from Nov 25-26, 2026, and NFL-legged records appear
  in 446 of the overnight bank's 448 segment files. Different recorder,
  different schema, different slate (Thanksgiving week). Recorded here
  as the only pre-existing NFL RFQ bank; not used for the verdict.
- **BestBook tape (consensus side):** live and banked rotations carry
  NFL markets (KXNFLGAME, KXNFLTOTAL and other series) with
  `nfl:YYYY-MM-DD-AWAY-HOME` event ids, including both Dec 26 games
  already tonight. This is what makes the coverage half of the census
  possible.

## 3. The capture (live since Dec 25, 10:14 PM CT)

Design (~/workspace/beezy/nfl-rfq-capture/, README there): a separate
process with its OWN Kalshi WebSocket connection (production-readonly
env; it holds no quoting client and cannot place or quote anything),
reusing estate code read-only by import: the wire parser, the funnel
store (identical schema), the credential loader, the stream class.
Records land only in the lane dir. Game identity comes from the Kalshi
event ticker; start times from the ESPN NFL scoreboard, refreshed every
5 minutes (validated live: its table reproduces both kickoffs exactly).

Storage policy, tightened on measured rates (all changeovers logged with
policy versions in the bank's service log):

- v1 (first ~4 min): every NFL RFQ a row. Measured ~40k rows/min,
  ~145 MB/min — the firehose would have eaten ~90 GB over the window.
- v2 (04:18Z): verbatim rows only for cross-game baskets, unresolved
  baskets, and a deterministic 1% audit sample of the rest; the bulk
  goes to per-minute class counters (cross-game x quantity class x
  target-cost), the same protected-rows + counters split the NBA
  funnel's own retention uses.
- v3 (04:25Z, current): slate rows are banked verbatim only within 900
  minutes of the earliest start (a receipt beyond S1's 840-minute
  window fails every timing rule, so earlier flow is population shape =
  counters). The raw side-store was retired at v3; the funnel row is
  the census record, exactly as in the NBA funnel. Current rates under
  v3: ~116 rows in the first 30 s (audit samples), store flat at ~519
  MB (the v1/v2 bank), process RSS ~59 MB, zero queue drops, hard size
  guard at 2.5 GB, hard stop Dec 27, 02:30Z.

Supervision: systemd unit `nfl-rfq-capture` (Restart=on-failure) plus a
guard cron (`nfl-rfq-capture-guard`, every 10 min) that restores the
unit from the lane dir if a VM replacement wipes /etc; the guard no-ops
after the window and the cron job removes itself after Dec 27, 04:00Z.
Tests: 21 unit tests across capture and census helpers, all passing.
One deviation from the usual build pattern, stated plainly: the lane
authored the code directly instead of routing it through agy, because
the pre-kickoff window was the binding constraint; the estate's
substance (tests, isolation, frozen-hash verification, diff discipline
against the funnel's own record builder) was kept.

**Proven harmless to the live arms** (snapshots before install and
after the tap was banking): control arm decisions 35,448 -> 35,470 and
advancing, queue depth 0, same pid, armed; S1 decisions 4 -> 35 and
advancing, queue depth 0, same pid, armed; frozen manifest verify True;
sha256 of the frozen manifest/candidate/engine files identical before
and after.

## 4. Census method and the bar

Neon's bar, verbatim from the ruling: "A banked census showing NFL
1-contract 120+m covered cross-game volume adds >= 25 clean RFQs/slate
with <= 10m consensus staleness."

The census (census.py, tested) mirrors the S2 census method: replay the
BestBook tape through the estate's TapeConsensus as of each banked
RFQ's receipt (receipt order, rows gated on their source timestamps),
price every leg exactly as the live funnel does, then evaluate the
frozen candidate's evaluable rules with the league restriction swapped
to NFL: at least 2 legs, cross-game (BestBook game keys), resolved
quantity exactly 1 for the headline cuts, hypothetical NO price (fair
rounded to the nearest tick, ties down) inside the frozen bands, the fee
bound and per-quote loss checks, same-ET-slate-date and span rules, and
consensus staleness judged on the stalest leg. Three timing cuts are
reported per slate: the frozen window (10-60 min, span <= 6h), S1's wide
window (10-840 min, span <= 14h), and Neon's cut (120-840 min plus the
<= 10-minute staleness rule). Population tables (quantity kinds,
resolved-size buckets, target-cost budget buckets, band distribution,
time-to-start bins, coverage rate) mirror the S2 census's sections.
Replay integrity: the replay reports the tape span it actually covered
and any segment gap it finds, in the verdict section. One measured
operational fact: the tape is far heavier than its old comments claim
(108 rotation segments, 3.5 GB compressed, for the 24 hours before
tonight's bank), so the replay pre-filters to NFL lines in C (zcat |
grep) before parsing; the filter is exact here because the consensus
state for a non-NFL ticker can never price an NFL leg. At the measured
scan rate the full post-window census replay takes roughly an hour;
it runs once, after the window closes.

## 5. Verdict

PENDING. The flow that can satisfy the bar arrives between ~1:30 AM CT
and the 7:00 PM CT kickoff on Dec 26. This section is replaced by the
census result (clean counts per slate under all three cuts, the
population tables, and a plain pass/fail against 25) once the capture
closes at Dec 27, 02:30Z and the replay has run.

Early color only, NOT census results: in the first minutes tonight,
~17 hours before the first kickoff, Dec 26 slate cross-game RFQs were
already arriving at roughly 1,700/minute, and the resolved-quantity
share of NFL flow (about 78% in the opening sample) is far higher than
NBA's ~3%. Both numbers are dominated by churn and say nothing yet
about the clean count; they are recorded here only so the verdict can
be read against them.

## 6. What happens next

1. Capture runs untouched through the slate (guard-cron supervised).
2. After Dec 27, 02:30Z: the census replay runs on the completed bank;
   this file's verdict section is filled in and the OPS-225 registry
   step note is updated with the outcome.
3. Cleanup after the verdict: the guard cron removes itself; the
   systemd unit is disabled and removed; the banked stores stay in the
   lane dir as the census's evidence.
