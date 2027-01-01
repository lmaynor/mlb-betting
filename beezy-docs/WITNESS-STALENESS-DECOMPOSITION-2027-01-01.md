# Witness staleness decomposition: why the live runner's odds are stale

Lane: Luc's question, Dec 31, 2026, 9:40 PM CT: "Why are the odds so stale for
the live runner?" Read-only throughout; nothing in the recorder, follower, or
live arm was touched. Measured Jan 1, 2027, ~03:11Z-04:09Z on the surviving
live tape (rolls cut 03:30:24Z and 03:55:21Z plus the live file), the raw
BestBook stream segments 231-232, the follower's own state file, and a
read-only backup snapshot of the live S2 journal (deleted after use).

## Bottom line

The odds are not stale at the source, and they are not stale on the tape.
They go stale inside the runner itself, between the tape file and the
runner's in-memory copy of it.

Tonight, for the legs the restarted arm actually priced or decided, the
freshest quote the tape already held at decision time was a median of
10 seconds old. The quote the runner actually used was a median of 307
seconds old. The difference, a median of about 190 seconds (86% of the
mean age), is our own reader lag: the runner's tape reader carries a
persistent backlog against a tape growing about 1.4 to 1.9 MB per second,
because each poll reads at most 4 MB and the main loop that calls it is
saturated with decision work and synchronous journal writes. The lag was
growing, not shrinking, across the measured hour (median excess 185s in
03:30-03:46Z, 941s in 03:46-03:58Z).

This is not the Dec 29 failure. On Dec 29 the follower ran about 64 minutes
behind the stream; tonight the follower folds stream records in a median
of 0.13 seconds and the books' own stamps arrive at our recorder a median
of about 0.1 seconds old. Every stage upstream of the runner's reader is
effectively instant tonight. The stale stage is the last one, and it is
ours.

## 1. The decomposition (legs priced/decided tonight, post-restart)

Method: for each of 117 journal legs decided between 03:30Z and 03:58Z
whose ticker could be joined to the surviving tape, compare three numbers
at the leg's decision time T: the runner's recorded newest_quote_ts; the
freshest quote_ts the tape itself already held for that ticker among rows
landed by T; and the recorded book_newest_age_sec. Recorded age splits
exactly into tape-visible age (T minus the tape's freshest stamp) plus
reader excess (the tape's freshest stamp minus the runner's stamp).

| Component | Median | Mean | Share of mean age |
|---|---|---|---|
| Recorded newest-quote age (all joined legs, n=117) | 307.0s | 534.0s | 100% |
| Tape-visible age (freshest stamp already on tape) | 10.4s | 79.2s | ~15% |
| Reader excess (fresher quote on tape, runner had not read it) | 191.3s | 454.9s | ~85% |

For direct_2book legs alone (n=68; the core of the Step 2c 193s
population, and this sample's recorded median of 190.7s reproduces that
193s almost exactly): tape-visible age median 3.3s / mean 27.6s (~14%),
reader excess median 147.6s / mean 171.8s (~86%).

Controls against artifacts: in 98.3% of legs a fresher quote was already
on the tape than the one the runner used. Restricting the comparison to
the very book whose quote the runner did use (same-book control, n=80),
that same book had a fresher quote already on the tape by a median of
139.2s (76% of legs over 30s, 51% over 120s), so the gap is not a
consensus-admissibility difference between books. Applied to the Step 2c
193s median population: roughly 85% reader lag, roughly 15% source-side
stamp age, and within that 15%, true pipeline lag is about 0 to 2 seconds
(see section 2), leaving per-line source cadence and stamp semantics as
the remainder.

## 2. Pipeline lag, stage by stage (all measured tonight)

- Book to BestBook to our recorder: the raw stream (segments 231-232,
  03:33-03:53Z, 3.38M price records) stamps each message's arrival
  (recv_t) and each price's book stamp (book_ts). Arrival age of book
  stamps: median 0.08s overall; kalshi 0.12s, polymarket 0.0s, novig
  0.12s (p99 about 8s). Some books' stamps run about 0.3s ahead of our
  clock (small negative medians for px/fc), a clock offset, not lag.
- Follower (raw stream to normalized tape): the follower's own state
  reports fold latency p50 0.134s, p99 1.07s (n=10,044). The tape's
  ingest lag (record time minus quote stamp) confirms it: NBA game-line
  rows median -0.03s, p95 4.1s; book_ts-stamped rows median 0.14s, p95
  1.6s; since-stamped rows median -0.16s, p95 27s.
- Tape to runner: the poll interval is 0.25s, irrelevant as a rate. The
  binding terms are the per-poll read budget (POLL_READ_BUDGET_BYTES =
  4 MB, added Dec 30 as the wedge fix so one poll cannot hold the main
  loop) and the main loop's other work: Step 2b measured synchronous
  journal event writes at 57.3 ms each and about 391 ms of synchronous
  commits per evaluation on this filesystem. Against tape growth of
  1.43 MB/s (03:30-03:55Z segment) to about 1.9 MB/s (03:11-03:30Z
  segment), the reader needs a full-budget poll at least every ~2.8s
  just to hold position; under slate load the loop does not give it
  that, and any restart, rotation, or stall adds a warm-tail re-read
  (320 MB) that drains through the same 4 MB gate. The result is the
  persistent, growing backlog measured in section 1. This is the same
  single-thread saturation Step 2b proved for the intake queues, one
  stage earlier in the same loop.
- Caveat at measurement end: the follower's last poll was 04:02:41Z and
  the tape's last row is 04:02:40Z, still quiet at the 04:09Z check
  (~6 minutes), while the runner process was alive and writing status at
  04:07Z. Not diagnosed here (read-only lane); noted because it is a
  separate, newer silence than anything measured above, and the night's
  guards have restored such stalls unaided.

## 3. Source cadence: how often books actually re-publish

Measured on the same tape window (03:11-03:55Z, 3.27M rows, 1.64M NBA):

- Republication (same market re-emitted on the tape), per (book, line,
  side): medians of 1 to 7 seconds for the books that dominate S2's
  consensus (novig game lines 1.07s, kalshi game lines 2.0s, polymarket
  props 2.0s; slower retail tails: b365 props 15.6s, fdp props 15.3s).
- Stamp-change intervals (successive distinct quote stamps per key):
  median about 3s across classes. Per-key median change interval: game
  lines 14.2s, props 16.4s; only 4.3% of game-line keys and 5.9% of prop
  keys have a median change interval over 300s, and 2.4% / 3.1% over
  600s.
- Price persistence at the source (stream recv_t minus the price's
  "since" stamp, all leagues): median price is 0.11s old on arrival, but
  the tail is the market's shape: p90 123s. By book: kalshi prices arrive
  a median of 1.46s after taking effect, polymarket 29.8s, novig 0.31s.
  Prices on active markets change every few seconds; prices on quiet
  markets persist for minutes because nothing moved them.
- Stamp semantics matter for reading the ages: for books whose tape
  stamp is "since" (the price's effective time), an unchanged price ages
  on the clock even while the book republishes it constantly. The leg's
  newest stamp is the maximum across its books, so it stays young while
  any constituent book updates the line; for the freshest constituent,
  the tape-visible age at decision was a median of 31.2s where the
  newest stamp was a book_ts and 3.3s where it was a since stamp.

Net: for the active NBA markets S2 prices, source cadence is a
seconds-to-tens-of-seconds phenomenon. It explains the tape-visible
~15%, not the ~200-300s the runner experiences.

## 4. The 600s bound interaction

Production's leg-staleness bound (600s, S2_ABSTAIN_STALE_INPUT) binds on
the oldest constituent stamp, and the reader lag inflates every stamp the
runner sees. On the newest stamp (the conservative direction is the
oldest; newest shown because it is what this lane joined exactly): 35.0%
of joined legs recorded a newest age over 600s, but only 4.3% were over
600s on the tape itself; for 30.8% of all joined legs, reader lag alone
carried the newest stamp across the 600s line. For direct_2book legs the
bound essentially never binds on substance (pilot, full Dec 31 slate:
newest over 600s 0.0%, oldest over 600s 0.3%).

Where the bound does reject the freshest price available anywhere is the
lastknown_tape population, by construction: those legs have no current
two-sided market, so the last-known price is the freshest that exists
(pilot: median newest age 509s, 42.4% over 600s, oldest 79.1% over
600s). That is a coverage absence, not a cadence artifact: on live
two-sided markets, cadence alone pushes a leg's freshest stamp past
600s only for the few percent of keys whose median change interval
exceeds 600s (2.4% of game-line keys, 3.1% of prop keys). So: yes, the
bound rejects some legs whose prices are the freshest available anywhere,
but they are overwhelmingly the no-live-market fallback legs, plus,
tonight, a reader-lag artifact population that would not be stale at
all if the runner read its own tape on time.

## 5. What is fixable by us, and what is the market's nature

- Fixable, and it is nearly all of it: the runner's tape-reader backlog
  (~85% of the mean age; median ~150-190s on the priced population,
  growing under load). The levers, in the order the evidence points:
  (a) get tape reading off the decision loop (a dedicated reader thread
  or process feeding state, the same decoupling the funnel fix applied
  to RFQ intake, or the Rust intake path, which reads the stream
  directly and whose Step 4 bars this measurement now also serves);
  (b) revisit the 4 MB per-poll budget jointly with (a), since the
  budget is a stall guard, not a throughput setting: raising it inside
  the same saturated loop trades reader lag back into watchdog stalls.
  Expected recovery if the reader simply kept up: the priced
  population's median newest age falls from ~193s to the tape-visible
  ~3-31s range, and the 600s bound stops firing on reader-made
  staleness (30.8% of tonight's joined legs).
- Not a factor tonight, no fix owed: the follower (fold p50 0.13s) and
  the recorder/stream (book stamps ~0.1s old on arrival). The Dec 29
  follower failure mode was verified absent from the tape path tonight
  (the 04:02Z follower silence in section 2 is a separate, later event,
  flagged undiagnosed).
- The market's nature, not fixable: the remaining ~15%. Prices on quiet
  markets persist for minutes because the books have not moved them
  (polymarket's median price is ~30s old when it reaches us), and
  "since"-stamp ages grow on unchanged prices. No pipeline change makes
  a book change its price sooner; the only lever on this component is
  which books and stamps the consensus admits, which is a pricing
  decision, not a freshness fix.

## Method and limits

Tape window: the surviving stores at measurement time (rolls cut
03:30:24Z and 03:55:21Z plus the live file), spanning 03:11:36Z to
03:55:21Z for the pass over 3,268,082 rows, plus the raw stream segments
231-232 (03:33-03:53Z). The Dec 31 20:00Z-01:00Z tape no longer exists
(rolling retention), so the split measured on tonight's post-restart
priced population (03:30-03:58Z, n=117 joined legs of 183 recorded; the
rest fell outside the surviving tape or carried tickers with no tape
rows) is transferred to the Step 2c 193s population, whose recorded
median this sample reproduces at 190.7s on the direct_2book subset.
A first grid simulation over all tracked keys was discarded: it sampled
dead keys (games ended, lines gone quiet) at random instants and
overstated ages (median ~800s); the per-leg join against the runner's
own decisions is the population-correct measurement and is what this
report stands on. Analysis scripts and the leg-join output are retained
in ~/workspace/beezy/staleness-state/ (the 1.05 GB journal snapshot used
for the join was deleted after use).
