# NOV-03 Settlement Backfill — Nov 24, 2026

**The study's clean fills also won in real outcomes. Realized paper profit is +$4.78 on the fills that can be settled today, and the calibration check passes: the closing consensus we anchored to was not secretly overconfident on our side.** Two honest caveats: the dollar figure is carried by two outsized partial fills, so the markout estimate (+$0.51) remains the better measure of the edge itself; and three fills from tonight's Edmonton game cannot be settled yet because the box-score master has not refreshed past Nov 22 games.

## Method and sources

- Fill records: read-only copy of the study bank, `gs://concrete-crow-445205-m4-mlb-data/Novig/maker_study/{ET day}/` (1,285 chunks downloaded Nov 24, 2026; the running study was not touched). 31 unique filled orders, all NHL shots on goal, games Nov 14–24 — matching the interim read exactly.
- Outcomes: official NHL box scores already banked in our systems — `gs://concrete-crow-445205-m4-mlb-data/NHL/skater_boxscores_master.csv` (last refresh Nov 24, 2026, 12:31Z), the same master the research lanes grade NHL props against. Each fill matched on player + game date; the SOG column settles the contract (side "yes" = over the line, "no" = under). One name needed diacritic normalization (Jonathan Lekkerimäki). Team and game cross-checked against the study's game keys (e.g., Dylan Larkin's Nov 23 row is game 2026020379, LAK@MTL, 3 SOG — consistent).
- Calibration: Z_cal per RUL-20261124-maker-lane §(e): Z_cal = Σ(settlement_price − consensus_close) / √[Σ consensus_close·(1 − consensus_close)], over settled fills with a usable closing consensus.
- Novig maker fee is 0 and pregame fills earn no Maker Credit, so gross realized P&L = net realized P&L for this backfill.

## Per-fill settlements

| Day | Player | Line | Side | SOG | Result | Fill px | Contracts | Cost | Realized P&L | Close |
|---|---|---|---|---|---|---|---|---|---|---|
| 2026-11-14 | Adrian Kempe | 2.5 | yes | 3 | WON | 0.535 | 0.15 | $0.08 | +$0.07 | 0.5808 |
| 2026-11-14 | Mats Zuccarello | 1.5 | yes | 5 | WON | 0.375 | 4.44 | $1.67 | +$2.78 | 0.4055 |
| 2026-11-14 | Pontus Holmberg | 1.5 | no | 0 | WON | 0.490 | 1.28 | $0.63 | +$0.65 | 0.5203 |
| 2026-11-15 | Roman Josi | 2.5 | yes | 4 | WON | 0.410 | 0.02 | $0.01 | +$0.01 | 0.4721 |
| 2026-11-15 | Roman Josi | 2.5 | yes | 4 | WON | 0.440 | 0.14 | $0.06 | +$0.08 | 0.4721 |
| 2026-11-15 | William Karlsson | 2.5 | no | 4 | LOST | 0.565 | 0.09 | $0.05 | −$0.05 | — |
| 2026-11-16 | MacKenzie Weegar | 1.5 | no | 3 | LOST | 0.365 | 0.11 | $0.04 | −$0.04 | 0.3988 |
| 2026-11-17 | Jack Eichel | 2.5 | no | 1 | WON | 0.375 | 0.16 | $0.06 | +$0.10 | 0.4845 |
| 2026-11-17 | Jack Eichel | 2.5 | no | 1 | WON | 0.380 | 0.14 | $0.05 | +$0.09 | 0.4845 |
| 2026-11-17 | Jimmy Snuggerud | 2.5 | no | 3 | LOST | 0.530 | 0.17 | $0.09 | −$0.09 | 0.5582 |
| 2026-11-17 | Morgan Frost | 1.5 | no | 0 | WON | 0.455 | 0.11 | $0.05 | +$0.06 | 0.5038 |
| 2026-11-17 | Morgan Frost | 1.5 | no | 0 | WON | 0.460 | 0.20 | $0.09 | +$0.11 | 0.5038 |
| 2026-11-18 | Barrett Hayton | 1.5 | no | 2 | LOST | 0.365 | 0.10 | $0.04 | −$0.04 | 0.4248 |
| 2026-11-19 | Brock Boeser | 1.5 | no | 3 | LOST | 0.400 | 0.11 | $0.04 | −$0.04 | 0.4245 |
| 2026-11-19 | Brock Boeser | 1.5 | no | 3 | LOST | 0.405 | 0.02 | $0.01 | −$0.01 | 0.4245 |
| 2026-11-19 | Jack Eichel | 2.5 | no | 2 | WON | 0.420 | 0.21 | $0.09 | +$0.12 | 0.4874 |
| 2026-11-19 | Noah Ostlund | 1.5 | yes | 0 | LOST | 0.405 | 1.49 | $0.60 | −$0.60 | 0.4374 |
| 2026-11-19 | Thomas Chabot | 1.5 | no | 1 | WON | 0.430 | 0.11 | $0.05 | +$0.06 | 0.5185 |
| 2026-11-21 | Jonathan Lekkerimaki | 1.5 | no | 1 | WON | 0.445 | 0.03 | $0.01 | +$0.02 | 0.4920 |
| 2026-11-21 | Jonathan Marchessault | 2.5 | yes | 5 | WON | 0.350 | 0.10 | $0.03 | +$0.07 | 0.3887 |
| 2026-11-23 | Adam Fantilli | 2.5 | yes | 1 | LOST | 0.460 | 0.07 | $0.03 | −$0.03 | 0.4694 |
| 2026-11-23 | Adrian Kempe | 2.5 | no | 3 | LOST | 0.450 | 0.12 | $0.05 | −$0.05 | 0.4997 |
| 2026-11-23 | Claude Giroux | 1.5 | no | 1 | WON | 0.400 | 0.22 | $0.09 | +$0.13 | 0.4821 |
| 2026-11-23 | Dylan Larkin | 2.5 | yes | 3 | WON | 0.500 | 2.75 | $1.38 | +$1.38 | 0.5491 |
| 2026-11-23 | Josh Morrissey | 1.5 | yes | 0 | LOST | 0.565 | 0.21 | $0.12 | −$0.12 | 0.6076 |
| 2026-11-23 | Noah Dobson | 1.5 | no | 1 | WON | 0.415 | 0.09 | $0.04 | +$0.05 | 0.4562 |
| 2026-11-23 | Noah Dobson | 1.5 | no | 1 | WON | 0.410 | 0.07 | $0.03 | +$0.04 | 0.4562 |
| 2026-11-23 | Troy Terry | 1.5 | yes | 2 | WON | 0.560 | 0.11 | $0.06 | +$0.05 | 0.5790 |
| 2026-11-24 | Connor McDavid | 2.5 | no | 4 | LOST | 0.400 | 0.06 | $0.02 | −$0.02 | 0.4607 |
| 2026-11-24 | Evan Bouchard | 2.5 | no | 3 | LOST | 0.480 | 0.03 | $0.01 | −$0.01 | 0.5534 |
| 2026-11-24 | Vasily Podkolzin | 1.5 | no | 2 | LOST | 0.410 | 0.04 | $0.02 | −$0.02 | 0.4686 |

## Totals and the calibration check

- **Settled: 31 of 31 fills** (18 won, 13 lost). Total cost $5.60. (First pass settled 28 from the box-score master; the final three were settled Nov 24 from Luc's reported finals — McDavid 4, Bouchard 3, Podkolzin 2 shots — pending cross-check when the master refreshes.)
- **Realized paper P&L: +$4.73** on $5.60 deployed (+84%). Gross = net (Novig maker fee 0, no pregame credit).
- **Z_cal = +1.26** (n = 30 settled fills with usable closes; Karlsson settled for P&L but excluded here — he has no closing consensus, as specified; the first-pass figure on n = 27 was +1.91 before the three Nov 24 losses entered). The sign is positive: real outcomes ran slightly *better* than the closing consensus implied for our side. That is the opposite of the failure mode this check exists to catch (the freeze trigger is Z_cal < −2.5 on ≥100 fills; the ladder's promotion gate needs Z_cal > −2.0). At n = 30 this is reassurance, not proof.
- **Against the markout:** the interim read's markout-implied value was +$0.51 at the closing consensus. Realized is +$4.73. The gap is outcome variance, not a bigger edge: two fills (Zuccarello +$2.78 on 4.44 contracts, Larkin +$1.38 on 2.75) contribute +$4.16, or 88% of the total; the remaining 29 settled fills net +$0.57. The markout figure stays the honest estimate of the per-contract edge; the settlement figure is what the paper bankroll actually did.

## The three Nov 24 fills — settled from the owner's report

The three Nov 24 fills (McDavid, Bouchard, Podkolzin — all VGK@EDM, Nov 24 evening ET) could not be settled from banked data in the first pass: `skater_boxscores_master.csv` was last refreshed Nov 24, 2026 at 12:31Z, before that game, and contains no Nov 24 games; `games_master.csv` likewise ends at Nov 23 ET. Luc reported the finals the same evening (McDavid 4, Bouchard 3, Podkolzin 2 shots); all three fills were the under ("no") side and all three players went over their lines, so all three LOST (−$0.05 combined). They are settled in the table above on that basis and cross-check automatically once the master refreshes. This is a timing gap, not missing data in principle — and it is exactly the lag the ladder's T+2h / T+24h reconciliation job (§(e) of the ruling) is designed to close.

## Verdict

Did the clean markout survive contact with real outcomes? **Yes.** The fills that looked well-bought against the closing consensus also won at a rate the consensus did not predict against us: 18 of 31 settled fills won, realized P&L is positive (+$4.73), and the calibration statistic points the safe direction (+1.26, where the danger zone is negative). What the backfill does *not* do is enlarge the edge estimate — the profit is concentrated in the two largest partial fills, so the compounding case still rests on the markout math and the volume fix, exactly as the diagnosis said.
