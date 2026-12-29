# W-P3: Kalshi fee verification and the Jan 20, 2027 S2 dual-line accounting spec

Neon ruling 2026-12-29 (W-P3). Archives: venue-archive/kalshi/ and
venue-archive/venue-fee-ledger.yaml in this directory. Fee engine: venue_fees.py.

## Verified fee lines (against Kalshi's official schedule, effective July 7, 2026,
## and the live series API captured Dec 29, 2026)

- Taker, all series: round_up(M x 0.07 x C x P x (1-P)); at 50c, $1.75 per 100 contracts.
  "Round up" means fee + position cost is rounded up to the centicent ($0.0001).
- Maker, standard series (fee_type quadratic; 18,346 of 18,509 series): $0.
- Maker, listed non-standard series (fee_type quadratic_with_maker_fees; 160 series,
  including KXNBAGAME, KXNBASPREAD, KXNBATOTAL, KXNFLGAME, KXNFLSPREAD, KXNFLTOTAL,
  KXNHLGAME, KXNCAAFGAME and their spread/total kin): 0.0175 x fee_multiplier x
  C x P x (1-P), i.e. 25% of taker, up to $0.4375 per 100 at 50c.
- Maker, combo series (fee_type quadratic_with_combo_maker_fees; exactly 3 series:
  KXMVECROSSCATEGORY, KXMVECROSSCATEGORY-SHARD1, KXMVESPORTSMULTIGAMEEXTENDED):
  0.035 x fee_multiplier x C x P x (1-P), i.e. 50% of taker, up to $0.875 per 100 at 50c.
  On combo RFQs the quoter pays this maker fee. The July 7, 2026 schedule's KXMVE row
  (maker multiplier 2, taker multiplier 1) is the same statement. Exempt per the ruling:
  uncorrelated multi-game NFL combos and Forgive 1 combos; neither is an S2 series.
- No settlement, membership, or ACH deposit/withdrawal fees.

Open item recorded honestly: the ruling mentions combo fee terms effective August 20,
2026. No separate August 20 Kalshi document was located on Dec 29, 2026; the July 7,
2026 schedule already carries the KXMVE multiplier-2 row and the live API fee_type is
the operative per-series source. If Kalshi publishes a superseding schedule, the monthly
capture (below) catches it.

## What S2 and MAK-02 actually trade, mapped

From the live journals (Dec 29, 2026): the S2 journal
(~/workspace/beezy/mak02-participation-s2/journal.sqlite3) holds 602,719 decisions and
15 quotes, all unsent; its funnel holds 170,014 RFQs and the only series is
KXMVECROSSCATEGORY (combo maker fee series, quoter pays, coefficient 0.035). The
OPS-223 control journal holds 0 quotes and 0 executions. S2's frozen code reserves fees
at the full taker coefficient 0.07 (verified in its quotes table: reserved_fee equals
0.07 x C x P x (1-P) rounded up to the centicent on the sampled quotes), exactly 2x the
verified combo maker fee for the only series it trades. No frozen code is changed by
this lane; the correction lands in the Jan 20 accounting (Line B) and in post-freeze
forward wiring.

## Fill-fee receipt reconciliation

There are no Kalshi fills to reconcile: 0 executions in the S2 journal, 0 in the
OPS-223 journal, lifetime. The reconciliation target set is empty, which is itself the
finding; the first real fill's venue-reported fee becomes the first reconciliation case
under the drift canary below.

## Jan 20, 2027 S2 read: dual-line accounting (spec, prepared now)

- Line A (frozen-spec basis): P&L and fee treatment exactly as the frozen S2 spec and
  code define them (fee reserve at the 0.07 taker coefficient), fee-unmeasured flag on.
  Purpose: audit continuity with everything journaled during the live window.
- Line B (verified net-of-fee basis, BINDING for any promotion or scaling decision):
  every quote and fill re-priced with the verified per-series fee from the archived
  table (for KXMVECROSSCATEGORY: maker 0.035 x C x P x (1-P), centicent round-up,
  quoter pays), reconciled to actual venue fill fees where fills exist. At Dec 29,
  2026 state (0 fills, 0 sent quotes), Line B changes no realized number; its effect on
  the 15 unsent intents is a halving of the reserved fee (e.g. the largest intent's
  reserve falls from $0.4998 to $0.2499).
- No strategy advances on gross-of-fee P&L if verified maker fees erase its edge
  (ruling). The Jan 20 bar itself is unchanged.

## Standing verification cadence (implemented as process, per the ruling)

- Monthly capture on the 1st business day: official fee-schedule URL, effective date,
  SHA-256 of the capture, appended to venue-archive/venue-fee-ledger.yaml. Venues:
  Kalshi, Novig, Polymarket US, ProphetX.
- Event-driven re-verification on: (a) any fill whose actual fee differs from the
  modeled fee by more than 0.05c per contract (drift canary); (b) any published
  schedule update; (c) a mandatory re-check within 72 hours before every formal gate
  read or promotion review.
- Forward wiring of the verified fee table into S2/MAK-02 models happens after the
  Jan 17 freeze lifts; venue_fees.py is the implementation the wiring should consume.
