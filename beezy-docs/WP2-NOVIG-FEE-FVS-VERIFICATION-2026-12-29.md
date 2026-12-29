# W-P2: Novig fee and Fair Value Settlement verification for the MAK-01 Jan 1 gate read

Date: Dec 29, 2026. Lane: Predictitrage adoption build set, Priority 1 (Neon ruling
2026-12-29-predictitrage-adoption-build-set-NEON-RULING.md, W-P2). Code and archives:
branch beezy-ops/predictitrage-adoption, beezy-ops/predictitrage-adoption/
(venue_fees.py, wp2_recompute.py, venue-archive/).

## Bottom line

MAK-01's paper numbers survive the audit. The lane's coded Novig maker fee of $0 is
exactly right (Novig charges makers nothing, in its own current documents). No MAK-01
paper fill is a taker fill, so Novig's taker fee never applies. The one real defect the
ruling predicted is confirmed: the 7 archived NBA did-not-play rows were left unsettled
because MAK-01 cannot see Novig's void rules from a box score, but under Novig's actual
rules those rows settle at a Fair Value Price, not at $0 and not as a refund. Revaluing
them moves the archived cohort by at most about $12 in either direction:

- Legacy cohort figure (375 settled of 383 fills): **+$187.47 paper**
- Corrected, FVS midpoint estimate: **+$187.54 paper**
- Corrected, ±5c stress on the estimate: **+$186.43 to +$188.65 paper**
- Corrected, absolute FVS bounds (settlement price anywhere in [0, 1]): **+$176.59 to +$199.63 paper**

The verdict is invariant across the whole range: the cohort stays clearly positive under
every possible Fair Value Price, so the Jan 1 gate read does NOT need to hold for FVS
reconciliation on account of these rows. HOLD_PENDING_FVS_RECONCILIATION is not triggered.
The MAK-01 gate bar is unchanged (this report does not touch it).

## What Novig actually charges and pays (verified against Novig's own documents)

Archived Dec 29, 2026 from support.novig.com (raw HTML in venue-archive/novig/, hashes in
venue-archive/venue-fee-ledger.yaml):

- Maker fee: $0 on every trade type. Taker fee on straights: coefficient x price x
  (1 - price) x contracts, coefficient 0.03 pregame, 0.06 live; same price for API and
  app users; multi-level fills charged once on the volume-weighted average price;
  rounding to the nearest $0.00001 (Fees on Novig, updated Dec 26, 2026).
- Did-not-play / void: the market settles by Fair Value Settlement. The Fair Value Price
  is computed over the 30 minutes before the Reference Time (the earlier of the first
  public scratch report or the trading halt), as a time-weighted blend of de-vigged
  independent market prices and Novig's own book midpoint. YES is paid the Fair Value
  Price, NO is paid 1 minus it. It is a settlement, not an entry-price refund
  (FVS articles, updated Dec 26, 2026).

This matches the Neon ruling's spot-check on every number.

## MAK-01's coded assumptions, audited line by line

Code home: ~/workspace/mlb-betting-mak03 (ev/maker_settlement.py, ev/novig/maker_venue.py),
runner ~/workspace/beezy/novig-offset-ladder/.

| Assumption in code | Novig's published rule | Verdict |
|---|---|---|
| Novig maker fee $0.00 on every fill | Maker $0 across all trade types | CORRECT |
| No Novig taker-fee path exists in the code | Taker fee 0.03 pregame / 0.06 live on VWAP | NO EXPOSURE: the paper venue places post-only resting bids only (place_resting, post-only); fills happen when the market trades through our quote. All 388 settled records in the bank are fee_model novig_maker, window PREGAME, total fees assessed $0.00. There is no fill MAK-01 can produce that is a taker fill. |
| LIVE-window maker credit 0.25 x 0.06 x P x (1-P) x C | Novig documents no maker credit | NOT EXERCISED: MAK-01 is pregame-only; every settled record is PREGAME window, booked credits $0. The credit line is dead code for this cohort. If a live-window maker lane is ever built, the credit must be re-verified at the venue before use. |
| NHL exact-line push settles VOID_PUSH at the fill price ($0 P&L) | Pushes settle at fair market value | SUBSTANTIVELY FINE for a traded-through quote; flagged as an approximation, not measured against a published FMV for any specific row. |
| NBA did-not-play rows: UNRECONCILED, excluded from P&L ("venue void rules unobservable from box score") | DNP settles at the Fair Value Price (FVS) | DEFECT CONFIRMED AND QUANTIFIED BELOW. The abstention was honest (no invented price) but the rows carry real P&L under Novig's rules. |

Kalshi side of the same shared module (for the record): MAK-01's Kalshi combo maker fee
uses coefficient 0.035 (matches the verified combo rate, see the W-P3 section of the build
report) but rounds the fee up to the whole cent; Kalshi's official rule rounds fee plus
position cost to the centicent ($0.0001). The verified implementation is venue_fees.py in
the adoption lane; MAK-01/MAK-03 code is not changed by this lane.

## The 7 NBA DNP rows, exactly

Pinned from the settlement bank (GCS Novig/offset_ladder), not from memory. The archived
cohort is 383 fills: 188 wins, 187 losses, 8 unreconciled, net +$187.47 (the bank
reproduces the archived cohort file exactly). Of the 8 unreconciled, 7 are NBA
did-not-play rows; the 8th is an NHL SOG row with a missing box score (Gavin McKenna,
Dec 5), which is a data gap, not an FVS row.

| Order (first 13) | Player / family | Rung | Side | Fill | Contracts | P&L range under FVS |
|---|---|---|---|---|---|---|
| 01a22919-6884 | Svi Mykhailiuk, nba:threes (Nov 29) | rung_1c | no | 0.435 | 0.43 | [-0.19, +0.24] |
| 01a22e0e-f6b1 | Christian Braun, nba:points (Nov 30) | rung_1c | yes | 0.460 | 2.39 | [-1.10, +1.29] |
| 01a22e21-6fb2 | Christian Braun, nba:points (Nov 30) | rung_1c | yes | 0.460 | 1.32 | [-0.61, +0.71] |
| 01a22e2b-07e1 | Aaron Gordon, nba:points (Nov 30) | rung_1c | yes | 0.465 | 8.70 | [-4.05, +4.65] |
| 01a22e2b-139e | Paul Reed, nba:points (Nov 30) | rung_1c | yes | 0.485 | 2.68 | [-1.30, +1.38] |
| 01a22e68-fe9a | Jaime Jaquez Jr., nba:points (Nov 30) | rung_3c | yes | 0.485 | 4.89 | [-2.37, +2.52] |
| 01a238a2-8a4d | Scottie Barnes, nba:points (Dec 2) | rung_2c | yes | 0.480 | 2.63 | [-1.26, +1.37] |

Published Fair Value Prices for these specific markets: Novig states the final price and
a calculation summary are published on its website, but no public archive of per-market
FVS prices for Nov 29 to Dec 2, 2026 markets is retrievable today (checked Dec 29, 2026).
So the recomputation uses the ruling's fallback: an estimate from our own banked Novig
book midpoint at quote post time, with the prescribed ±5c adverse stress, plus the
absolute [0, 1] bounds. Recompute tool: wp2_recompute.py (tests in the lane cover the fee
re-application, the FVS point settlement, and the bounded path).

- FVS at post-time midpoints (0.4175 / 0.4500 / 0.4525 / 0.4675 / 0.4750 / 0.5075 / 0.4575):
  the 7 rows contribute +$0.08; corrected cohort **+$187.54**.
- Stress -5c on every price: **+$186.43**. Stress +5c: **+$188.65**.
- Absolute bounds: **+$176.59 to +$199.63**.

Per-rung note for the gate read: the 7 rows sit on rung_1c (5), rung_2c (1), rung_3c (1);
the largest single-row swing is ±$4.65. Under Novig's rules these rows are settled (at
FVS), so if the Jan 1 read counts settled rows per rung, these 7 belong in the settled
counts at their FVS values; whether the gate's judging counts them is the gate's own
definition, flagged here and not decided by this lane.

## Non-gating footnote (not part of any verdict)

The sweep cited Novig contract volume down about 24% over 30 days and open interest
around $19.5M. Per the ruling, that context is not verified here against a Novig primary
source and is not cited in any number above. It plays no part in the Jan 1 read.

## Inputs for the Jan 1, 2027 MAK-01 gate read

1. Use +$187.47 as the legacy figure and +$187.54 (stress band +$186.43 to +$188.65,
   absolute bounds +$176.59 to +$199.63) as the FVS-corrected figure. The correction does
   not change any conclusion the legacy figure supports.
2. Fee treatment needs no correction: maker $0 verified; no taker fills exist.
3. The DNP abstention is a known, bounded defect of the paper ledger, not an unknown one:
   worst case it understates or overstates the cohort by about $12.
