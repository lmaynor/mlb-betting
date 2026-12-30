# S2 first sends after the re-arm: where the three quotes closed, and whether we were too slow

Dec 30, 2026. Measurement only; nothing was changed (fixes-only freeze to
Jan 17 stands). Sources: the S2 runner journal and funnel
(~/workspace/beezy/mak02-participation-s2/journal.sqlite3, funnel.sqlite3),
the broker-attributed spend journal (spend_journal.jsonl, same directory),
runner.log counters, and the re-arm report
(~/workspace/beezy/S2-REARM-2026-12-30.md). All times UTC.

## Short answer

The send path is fast and is not the problem: on all three quotes, the time
from our decision to the venue's answer was 0.9 to 1.5 seconds, and the
venue round trip itself was about 90 milliseconds. The time was eaten
before the decision, in the intake queue. When the stream connected at the
arm, the venue delivered the whole open RFQ book in one burst of thousands
of requests inside about 14 seconds; the runner works through that queue
one at a time at roughly 2 per second. The first quote waited 37.9 seconds
in the queue. The other two waited about 6 and 7 minutes. By the time each
send arrived, the venue had already closed the RFQ, and it answered
rfq_closed to all three.

## The three quotes

### Quote 1 — 20:03:04Z, NO at 0.77, target cost $5.00

- RFQ 49c17f84-f4f2-4565-b931-c4b1c20181d9, market
  KXMVECROSSCATEGORY-S2026TMKALOOOYIU65DEC-CU7EWEMK6: a 3-leg cross-game
  NBA combo, all pregame for Dec 30: Boston to win at Chicago, Philadelphia
  to win at Phoenix, and a Knicks spread leg at Utah. The taker's side was
  YES on all legs; we quoted NO at 0.77 (our fair NO 0.7926), $5.00 target
  cost, 6.44 contracts at the bound.
- Received on our websocket at 20:02:25.432Z (part of the connect burst).
- Decision made at 20:03:03.328Z. Queue wait: 37.90 seconds.
- Send left at about 20:03:04.71Z; the venue's 409 came back at
  20:03:04.800Z. Round trip 90 ms. Decision to send: 1.38 seconds.
- RFQ age at send, measured from our receipt: 39.3 seconds. The RFQ's
  venue creation time is not in anything we log; it arrived as part of the
  already-open book, so its true age was 39.3 seconds plus an unknown
  amount.

### Quote 2 — 20:08:41Z, NO at 0.86, target cost $4.50

- RFQ 598f8af3-ed3b-46e6-ab4a-61f174d40933: a 3-leg NBA rebounds-prop
  combo: Derrick White rebounds (Boston at Chicago), Keyonte George
  rebounds (Knicks at Utah), Devin Booker rebounds (Philadelphia at
  Phoenix). We quoted NO at 0.86 (fair NO 0.8777), $4.50 target cost, 5.2
  contracts at the bound.
- Receipt time was not recorded for this RFQ (the funnel's retention
  dropped its row). Decision at 20:08:40.649Z; send left at about
  20:08:41.47Z; 409 back at 20:08:41.562Z. Round trip 89 ms. Decision to
  send: 0.82 seconds.
- Inferred receipt: the queue processed the connect burst strictly in
  receipt order (see the pattern section), and recorded RFQs decided in
  the 20:08 minute were received at 20:02:29-30Z. On that evidence this
  RFQ was received at about 20:02:29-30Z, making its age at send about
  371-372 seconds (about 6.2 minutes), essentially all of it queue wait.
  This is an inference from the queue's proven behavior, not a per-RFQ
  record.

### Quote 3 — 20:09:29Z, NO at 0.74, target cost $4.50

- RFQ f8f80fdc-0602-4c4a-afc9-9ddb6b740790: a 2-leg NBA rebounds-prop
  combo: Keyonte George rebounds (Knicks at Utah) and Devin Booker
  rebounds (Philadelphia at Phoenix). We quoted NO at 0.74 (fair NO
  0.7601), $4.50 target cost, 6.02 contracts at the bound.
- Receipt time not recorded (same retention gap). Decision at
  20:09:27.716Z; send left at about 20:09:29.11Z; 409 back at
  20:09:29.204Z. Round trip 91 ms. Decision to send: 1.40 seconds.
- Inferred receipt about 20:02:30Z (recorded RFQs decided in the 20:09
  minute were received then), making its age at send about 419 seconds
  (about 7.0 minutes), essentially all queue wait. Inference, same basis
  as quote 2.

## Where each one closed: proven vs inferred

Proven, for all three: the RFQ was open when it was delivered to us (it
arrived as an rfq_created frame in the connect burst), and it was already
closed when our send reached the venue (the 409 arrived about 90 ms after
the send left; there is no room in that interval for the send itself to
have raced a closing). The 409 body carries only the code rfq_closed, so
which venue-side ending it was (requester cancelled, filled by another
maker, or expired) cannot be told from anything we received.

Not proven: the venue's exact close moment for any of the three. Nothing
we keep records it. Deletion frames are not journaled per RFQ, and the
funnel's deletion stamp is empty for all three (where a stamp exists at
all, only 2 of the 573 recorded RFQs in the window, it carries our
processing time, not the venue's).

So, per quote: quote 1 closed somewhere inside the 39.3 seconds between
our receipt and our send, or was already within 39 seconds of closing when
it was delivered to us; the data cannot separate those. Quotes 2 and 3
closed somewhere inside the roughly 6.2 and 7.0 minutes between receipt
and send, a window that is almost entirely our own queue.

## The wider pattern in the same window

- One burst, long tail: all 573 funnel-recorded RFQs in the window were
  received within 20:02:25.4-20:02:39.0Z, the 14 seconds after the runner
  started. The recorded set is only the retained fraction; the socket-side
  admission counts for the first minute show about 9,700 admitted frames
  plus 7,932 same-game exclusions, so the true burst was in the thousands.
- Processing rate: the handled counter read 248 RFQs at 20:05:55Z, 497 at
  20:07:56Z, 746 at 20:09:27Z, about 2 per second, strictly in receipt
  order (each minute's first-seen recorded rows carry the next slice of
  receipt times, marching from 20:02:25 to 20:02:39 across 27 minutes).
- Queue wait for the recorded set: minimum 37.9 seconds (quote 1, near the
  head), 25th percentile 757 seconds, median 1,042 seconds (17.4 minutes),
  90th percentile 1,465 seconds, maximum 1,601 seconds. 568 of 573 waited
  over a minute; 541 over 5 minutes; 503 over 10 minutes. The tail of the
  burst was still being seen for the first time at 20:29Z.
- The journal shows 1,318 decisions in the first 16 minutes; exactly 3
  became quotes, and all 3 were rejected rfq_closed.
- The websocket reconnected repeatedly during the window (connection count
  4 to 11 by 20:09Z, 38 by 20:25Z); each reconnect re-delivers the open
  book and refills the queue.
- Not a startup-only pattern: across the journal's earlier runs (Dec
  26-29), all 30 prior S2 quote decisions were made at RFQ ages of 259
  seconds to 18,022 seconds after receipt, and none ever produced a
  venue-confirmed send. The control arm (OPS-223) has never sent a quote
  at all.

## Verdict

- Quote 1: not provable either way on our side alone. Our total was 39.3
  seconds from receipt, 37.9 of it queue. If the RFQ had less than about
  39 seconds of life left when it reached us, it was dead on arrival for
  anyone connecting when we did; if it had minutes left, our queue wait
  is what killed it.
- Quote 2: too slow, at intake. About 6.2 minutes receipt to send, about
  99.8 percent of it queue wait; decision and send together took under a
  second.
- Quote 3: too slow, at intake. About 7.0 minutes receipt to send, about
  99.7 percent of it queue wait.
- Overall: we were too slow where it matters and fast where it does not.
  Pricing, the broker, and the send path together cost about a second;
  the broker round trip was 89-91 ms and tape freshness was 2.1 seconds
  at the arm check, so neither is implicated. The binding delay is the
  connect-burst queue: RFQs reach the send step late in their life as a
  structural pattern, today and in the December history, and three
  rfq_closed rejections in the first 16 minutes are what that pattern
  produces.
