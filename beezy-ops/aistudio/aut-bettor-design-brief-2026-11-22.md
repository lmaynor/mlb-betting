# Consult brief — the own-bettor stack is tripping over its own design (Nov 22, 2026)

## The owner's complaint, verbatim in substance

"We keep stepping in our own way with bad design." He wants the design of the
own-account paper bettor stack reviewed as a whole and straightened out — not
another patch. Rule on the target design: what to keep, what to cut, what to
rebuild, and in what order.

## What the stack is

Three work items form one pipeline whose only job is to turn model signals
into paper bets on Kalshi player props, so the owner can see validated paper
results before any live money:

- AUT-09: the bettor logic (gates, Kelly sizing at fraction 0.15 on a $1,000
  virtual bankroll, $100 per-bet cap, 20 bets / $200 daily caps, $50 daily
  loss stop, EV floor 1.5% / cap 10%, price floor 0.25). It consumes FILLED
  rows from the AUT-01 subscriber-autopilot shadow ledger as its signal
  source.
- AUT-10: the paper operation around it — 48 scheduled executions a day, all
  succeeding, producing a per-signal audit ledger and a daily retrospective.
- AUT-11: the mapping table that resolves each signal (player, stat, line,
  game day) to a specific Kalshi market, plus the order-book check that
  decides whether a mapped signal can "fill" on paper.

## The record, Nov 16–21 (all numbers measured)

- 589 signals consumed. 589 passed the bettor's own gates. 0 fills. 0
  settlements. $0 profit or loss. The virtual bankroll has never moved.
- Every failure is mechanical, in two classes: the signal could not be
  matched to a Kalshi market (REJ_UNMAPPED), or it matched and no resting
  order book existed to fill against (REJ_NO_BOOK). On Nov 20 the split was
  36 unmapped / 56 no-book of 92 signals; on Nov 21, unmapped jumped back to
  101 of 116 as the mapping table shrank again.
- The mapping table's size by day: 799 → 1,661 → 581 → 1,357 → 685. A
  diagnosis completed today (attached: the AUT-11 max-coverage design memo)
  found it is rebuilt wholesale roughly once a day from whichever Kalshi prop
  markets are open at that moment; every entry is a dated market that expires
  at tip-off; no prior version is retained. Of 137 unmapped signals on
  Nov 20–21, classified against Kalshi's full-day catalog: 89 (65%) were
  markets Kalshi never offered for that player, 37 (27%) were offered only at
  different lines (Kalshi ladders step by two, one parity per player), 11
  (8%) should have matched — 4 were judged once under the previous day's
  table and never retried (the operation processes each signal exactly once),
  7 came from one entire game missing from that day's snapshot. Name-matching
  failures: zero.
- Kalshi does not offer NHL shots on goal at all (verified live Nov 22
  against the full series list). The stack has been ingesting, gating, and
  failing those signals daily.
- The bettor's signal source refreshes once a morning, so signals are hours
  stale when judged. A prior reviewer proposal would add a 30-minute
  freshness limit before any live switch; applied honestly, it would reject
  nearly every signal the current pipeline delivers.
- The operation's durable state file (state.json) has been persistently
  absent since Nov 16 despite 48 successful executions a day — noted in every
  retrospective, never fixed.
- Separate verified fact about Kalshi itself (Nov 19 probe): combo and prop
  liquidity on Kalshi is request-for-quote driven, not resting-book driven.
  Of 3,000 open multi-leg markets sampled, 62 had any open interest; banked
  traded combo tickers showed empty books. A paper bettor that can only fill
  against a resting book is measuring a market structure that barely exists.
- A fix for the mapping layer alone is already in flight (an open pull
  request implementing the attached memo: append-only knowledge layer,
  same-day catalog judgment, one bounded retry, failure-class logging). It
  recovers at most the 8% should-have-matched class and makes the ceiling
  visible daily. Rule on whether it fits your corrected design or is itself
  an over-built patch on the wrong seam.

## Questions to rule on

1. Decomposition: is the three-piece split (bettor / paper operation /
   mapping table, fed by another system's shadow ledger) the root of the
   self-tripping? Name the seams where the design hurts itself.
2. Signal source: should the bettor keep consuming the AUT-01 shadow's
   FILLED rows, or generate its own signals from the same pricing path at
   decision time? What does the freshness evidence force?
3. Paper fills: given Kalshi liquidity is quote-driven rather than
   resting-book, what should a paper fill mean? Fill against quoted prices,
   against a simulated quote, or keep the resting-book rule and accept that
   the paper operation mostly measures unoffered markets?
4. State: what is the minimal durable state this operation actually needs,
   and why did a design with 48 daily executions ship without it?
5. Scope: which signal families should the stack stop ingesting today
   (starting with NHL shots on goal), and what evidence bar should a family
   clear before it is ingested at all?
6. Target design: give the corrected architecture in one page — components,
   what each owns, what is deleted — plus the build order, sized in effort,
   and the mission test applied to each step. Say plainly what of the
   in-flight mapping fix survives into it.
