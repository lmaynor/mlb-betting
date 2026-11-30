# Fill test price test: are our prices losing winnable flow?

Run Nov 27, 2026 (evening, CT). Read-only. Sources: the quoter host's decision log
(all sessions) and the venue tape in GCS (production folders 2026-11-27 and
2026-11-28, every chunk: 3,388 of 3,388 Nov 27 chunks verified present, Nov 28
complete through the post-outage recovery).

## Verdict

**The test cannot be run on this tape, and the reason is a second recorder
defect, separate from tonight's outage.** The recorder never saw the RFQs we
quoted. Of our 84 quotes, zero appear anywhere in the tape, by id or by
time-and-size fingerprint, and the reverse check also comes back zero: RFQs the
recorder captured during our evening session appear nowhere in the quoter's
log. So this data can neither convict nor clear our prices. "Are we quoting
too low?" is still an open question; it stays open until a tape exists that
covers the same RFQ stream the quoter sees.

What the tape does prove: after the recorder's restart at 14:31:44Z on Nov 27,
its RFQ intake collapsed. Before the restart it recorded about 4,300 RFQs an
hour. After it, for the rest of the day, it recorded only brief bursts a few
minutes at a time, about 1,200 RFQs over 11 hours. Both of our quoting
sessions (17:23Z Nov 27 and 23:48Z Nov 27 to 01:25Z Nov 28) sit entirely inside
that degraded window. The recorder was banking chunks the whole evening; the
chunks just contain almost no RFQs. That is a quieter failure than tonight's
70 minute banking outage, and it would have poisoned any tape-based read of
the fill test, including the 72 hour read, if it had gone unnoticed.

## The numbers

Our quotes (quoter host log, all 4 sessions, event QUOTED):

- 84 quotes, all unique RFQs: 17 in the morning session (from 17:23:25Z
  Nov 27), 67 in the evening session (to 01:25:12Z Nov 28).
- Our NO prices: 63c to 98c. Collateral per quote per the session caps.

Join against the tape (64,120 classified RFQ records and 64,012 followup
records across the two day folders):

- By rfq_id: **0 of 84 found.**
- By fingerprint (venue creation time within 2 seconds AND equal target
  size): **0 of 84.** The nearest tape RFQ to any of our quotes' creation
  times is typically about 10 minutes away (median gap 583 seconds), and the
  gap distribution shows no constant offset, so this is not a clock skew.
- The only two tape records within 12 seconds of a quote's creation are
  plainly different RFQs (different sizes: ours $0.50 vs theirs $25.00;
  ours 136.05 contracts vs theirs $20.00).
- Reverse check: 30 RFQs the recorder captured at 00:10Z Nov 28, squarely
  inside our evening session (about 59,000 quoter evaluations): **0 of 30
  appear anywhere in the quoter's log.**

Requested breakdowns (a) to (d) are therefore not computable. In particular,
the phantom share is not "84 of 84 never executed"; it is "84 of 84 not
observable in this tape." Those are different statements. Nothing here shows
our RFQs did not trade with someone else.

Tape gap accounting, as required: 7 of the 84 quotes fall inside the recorder
outage window (2026-11-28 01:11:52Z to 02:22:05Z) and are ungradeable on that
ground alone; 3 more sit in the 15 minutes before the gap, so an execution of
theirs could have fallen inside it. The other 74 are outside the gap and are
still absent from the tape for the intake reason above.

Context from the recorder's own population (not ours): 4,879 of its 64,012
followed-up RFQs show at least one real trade, about 7.6%, in line with the
venue-wide conversion measured in the root-cause memo (about 7 to 12%). The
recorder's slice executes at a normal rate; it is simply a different slice.

## Price semantics (established, ready to reuse)

The conversion the test would have used is clean, verified on all 27,702 real
trades in the tape:

- Every trade record carries `yes_price_dollars` and `no_price_dollars`,
  and they sum to exactly $1.0000 in every case (0 exceptions). The trade's
  ticker always equals the followup's combo market ticker, so the trades in
  a followup are the executions on that RFQ's own combo market.
- Execution NO price in cents = `no_price_dollars` x 100, directly comparable
  to our `price_cents`. Execution size = `count_fp` contracts; time to
  execution = trade `created_time` minus our quote time.
- Do not grade off the classified RFQ record's `ask_no` / `yes_bid` fields:
  those are the recorder's own quote snapshot at classification time, not the
  execution price (checked on an executed RFQ: snapshot had ask_no empty,
  yes_bid 0.0, while the actual trade printed at NO 68.30c).
- Footnote: 504 followups carry a rate-limit error stub (HTTP 429) instead
  of trades, so their execution status is unknown even inside the recorder's
  population.

## What it takes to answer the question

1. Fix the recorder's RFQ intake so it records the full stream again, not
   bursts. The collapse dates to the Nov 27 14:31:44Z restart; the intake
   pattern (a few minutes of flow, then silence, repeating) looks like a
   connection that drops and briefly recovers, but the mechanism cannot be
   determined from these two datasets and should be diagnosed on the
   recorder host.
2. Rerun this exact join on the next quoting window with a healthy tape.
   The method is built and the semantics are verified; the rerun is minutes
   of work, and the Sunday NFL slate is the natural candidate window if the
   recorder is fixed by then.
3. Until then, treat any tape-based statement about our quotes (fills,
   phantom share, price competitiveness) as unsupported. The quoter's own
   decision log remains the only reliable record of what we quoted.
