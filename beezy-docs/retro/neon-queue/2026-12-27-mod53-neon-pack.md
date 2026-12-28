# Neon consult pack: MOD-53 nfl-first-td-thick (NFL First TD, two-stage bottom-up model), Neon review owed and dev calibration gate failed

Date: Dec 27, 2026. Registry: MOD-53 nfl-first-td-thick (thick-model queue slot #11 per OPS-182; the framework checker lists MOD-53 among the OWED rows in FRAMEWORK-BACKFILL-2026-12-18.md). Related IDs as they appear in the registry: OPS-102 (first-basket-bottom-up-model, the design this transfers), DEC-08 and DEC-09 (first-basket / first-td micro-market banking and its grader; NFL First TD dispositioned ACTIVE), OPS-106 (parlay-gap-capture, coverage matrix), MOD-51 (nfl-attd-wrte-ab, the anytime-TD sibling, same sealed-2026-holdout position), RUL-20261124 (SOTA models), RUL-20261201-models-wiring-calibration (3-tier ladder). Source documents: the MOD-53 registry row (beezy-docs/WORKSTREAMS.md line 599), whose artifact column names MOD-53-NFL-FIRST-TD-2026-12-12.md; the comb at beezy-ops/sonnet-comb-mod53 (beezy-docs/research_notes/mod53-comb/REPORT.md and INVENTORY.md).

Decision this unblocks: the Neon design review the row says is owed ("AWAITING NEON REVIEW, not final"), which is what lets the row move off BUILT + DEV-GRADED. Specifically: whether the dev calibration gate failure is a stop or a repair-and-re-gate, which refinements may be tried on dev before the 2025 holdout opens, and what the row's success criterion is. Nothing is built, served, weighted or opened on the strength of this pack, and nothing places money.

READ FIRST, before submitting:

1. **The build report and the code are not on git. The only on-git record of the MOD-53 build is the registry row.** The row names MOD-53-NFL-FIRST-TD-2026-12-12.md; that file is not in beezy-docs/ or beezy-ops/ on any branch I read. The code (first_td.py, grade.py, vendored grading_protocol.py, test_first_td.py) and outputs sit on the VM at ~/workspace/beezy/mod-53-nfl-first-td/. The row says "BRANCH/PR NOT PUSHED"; I found no branch named for it (the nearest are the OPS-102 first-basket branches and the comb branch). Every build number below is therefore the row's own statement; I could not re-derive any of them, and the per-stage and per-shard numbers are not on git at all.
2. **No Neon ruling file for MOD-53 exists on git.** beezy-docs/retro/WRONG-LIST.md item 11 records the same position for the Dec 12 thick trio (MOD-52, MOD-53, MOD-54): "no Neon review pass has run". This pack is the first request for it.
3. **The row carries several bars and thresholds, not one, and the row does not say which governs.** See "Bars" below: a dev calibration gate, a shard-claim rule, a 5,000-row count floor, and, from a different row (DEC-08), pre-registered bars for NFL First TD at n >= 300. Which governs is Question 1.
4. **The dev blend weight froze at w* = 0.00.** On the row's numbers the blend is therefore the market alone on dev (same degenerate pattern the MOD-03 pack flags for combos: a "beats the market" prong on a w = 0 blend measures the market, not the model). The model's standalone result is clearly worse than the market on dev. The row says "no claim". Nothing in this pack reads that as anything but the row's own finding.
5. **The 2025 holdout is below the frozen row floor.** Sealed 2025 panel is 4,526 rows / 238 games against a frozen 5,000-row floor. The row says a gate-passing run "would still have reported underpowered on rows".
6. **Panel arithmetic the row does not break down (my arithmetic, unproven).** The frozen panel is 22,906 rows / 1,314 games; dev is 472 games and the sealed holdout 238 games, which leaves 604 games the row does not itemize (fit 2021-2022 would be roughly 540 REG games; the raw BettingPros panel runs to 2026-11-26, so some of the 604 may be 2026 games, or the frozen panel may drop some). I did not resolve this. It matters to Question 4.
7. **No contradiction between the row text, the item text and the comb.** The comb report states none found, and I found none on re-reading: the row's coin-toss fold-in and "never Vegas-implied" Stage A are both consistent with the comb. One imprecision: the row's data paragraph says the fit window "is still 2021-2022 because the BP price panel starts Sep 2021", while the second PBP bank carries 2019-2020; that is stated by the row as a deliberate consequence of the price panel, not a conflict.

## Verified state (what was read, from git, Dec 27, 2026)

- The MOD-53 row, read in full from beezy-docs/WORKSTREAMS.md (base branch origin/beezy-ops/sonnet-registry-refresh). It is a single 3.8 KB cell group.
- The comb REPORT.md and INVENTORY.md on origin/beezy-ops/sonnet-comb-mod53.
- On git, adjacent to the row: nfl/data/first_td_outcomes.py (derives one first-TD scorer per game from nflverse PBP; omits no-TD games, never invents; commit c9e4355d); the DEC-08 and DEC-09 rows; the OPS-102 row (the first-basket design MOD-53 transfers); OPS-182 (dispatch, slot #11 NFL First TD); RUL-20261201-models-wiring-calibration.md (3-tier ladder); WRONG-LIST.md item 11.
- Not on git: MOD-53-NFL-FIRST-TD-2026-12-12.md (the build report with the preregistration), first_td.py, grade.py, vendored grading_protocol.py, test_first_td.py, outputs/ (graded parquets, stage metrics), the BettingPros panel bp_nfl_props_first-touchdown-scored.parquet, the PBP banks, the BestBook tape, the ParlayAPI DEC-08 capture, and any Neon review file.

## Fact 1: the row's bars and status, quoted verbatim from the MOD-53 row

Status (verbatim): "BUILT + DEV-GRADED Dec 12, 2026 (thick-model queue slot #11) -- dedicated two-stage bottom-up First TD model (first-basket OPS-102 transfer: Stage A team-scores-first-TD logistic on causal team differentials with our own TD rates, never Vegas-implied; Stage B conditional scorer share from causal player TD production, TDs + 0.5 x Q1 TDs shrunk, plus a causal-coverage OTHER bucket); DEV CALIBRATION GATE FAILED on slope, 2025 HOLDOUT SEALED under the standing grading protocol; AWAITING NEON REVIEW, not final."

Bars, each as the row states it:

- Dev calibration gate (the "frozen" preregistration): "dev gate slope 0.85-1.15 / ECE <=0.02 / CDF green". The row's own result text separately states "calibration slope 1.277 (gate [0.85, 1.15] FAIL), ECE 0.00306 (pass), bias -0.31pp, CDF green".
- Shard claim rule: "shard claim at n>=100 AND >=40 games AND interval >0 with Holm".
- Interval and protocol: "protocol: dev-only frozen blend weights, game-date-clustered intervals".
- Count floor: "B4 count-only note: sealed 2025 panel is 4,526 rows / 238 games, below the frozen 5,000-row floor, so a gate-passing run would still have reported underpowered on rows."
- Frozen windows: "fit 2021-2022, dev 2023-2024, holdout 2025".

From a different row, bars that name the same market (DEC-09 row, which says "NFL First TD dispositioned ACTIVE on this row accrual (interim n=150 unreachable until ~Sep 2027)") and DEC-08 row: "grade at n>=300 priced+settled: Decision 1 beats base rates by >= 0.02 LL, blend beats book-only by >= 0.010 LL, top-choice staking >= +3% ROI; interim read at n=150". These belong to the DEC-08 classifier arm. The MOD-53 row does not cite them. I include them because they are the only other pre-registered bars on git for NFL First TD.

The Kalshi 3-tier ladder (RUL-20261201-models-wiring-calibration; Tier 2: n >= 2,000 graded lines, slope [0.80, 1.15], level bias <= 1.5pp) is cited by other MOD rows. The ruling file does not mention First TD (I searched it), and the MOD-53 row does not cite it. Whether it applies here is Question 1.

## Fact 2: landed evidence, as the row records it (dev numbers are dev; nothing from the holdout exists)

All figures below are from the MOD-53 row. The label for each is dev (2023-2024 walk-forward, fit 2021-2022) unless stated. Nothing here is paper, live or realized trading: it is retro-graded against the BettingPros first-touchdown-scored price panel with realized nflverse PBP outcomes.

- Data (row says "verified by loading"): BettingPros first-touchdown-scored panel bp_nfl_props_first-touchdown-scored.parquet, 436,557 rows, market_id 66, 2021-09-09 to 2026-11-26, 1,591 events, median 33 candidates per event, book_kind book 321,689 rows. Winner-market trap: exactly 1 distinct player_id per event in all 1,591 events; the candidate key is the `side` name string only. nflverse PBP 2021-2026 (2021: 49,922 rows, 270 of 272 REG games with a TD); a second bank carries 2019-2020 (47,260 / 47,705 rows). BestBook tape: 8,670 player_first_td lines in the live segment alone. ParlayAPI DEC-08 capture: "NOT independently loaded in this lane".
- Panel under the frozen rules (book_kind book only, skins deduped, per-book-event proportional de-vig, cross-book median, renormalized): 22,906 candidate rows / 1,314 games.
- Dev grade (2023-2024; n = 8,675 rows / 472 games / 107 dates): model LL 0.17508; market LL 0.16544; uniform base LL 0.18324.
  - Paired gain vs base: +0.00816 [+0.00682, +0.00964] (the row: "real signal over base").
  - Paired gain vs market: -0.00964 [-0.01159, -0.00775] (the row: "clearly worse than market standalone, no claim").
  - Calibration slope 1.277 (gate [0.85, 1.15]: FAIL); ECE 0.00306 (pass); bias -0.31pp; CDF green.
  - Dev-frozen blend weight w* = 0.00.
- Arithmetic from the row's own numbers (mine, not a measurement): market LL is 0.01780 below the uniform base (0.18324 minus 0.16544); the model is 0.00816 below the base. The model closes about 46 percent of the base-to-market gap (0.00816 / 0.01780). The DEC-08 bar "beats base rates by >= 0.02 LL" is larger than the market's own gap to base on this dev panel (0.0178); different panel and arm, so the comparison is only an order-of-magnitude note.
- Stage-A collinearity diagnostic recorded in the row: opponent-concession coefficient +4.31. The row gives no interpretation and no per-stage LL or slope.
- Holdout: "HOLDOUT SEALED by the protocol grader (no 2025 metrics exist)". Sealed 2025 panel 4,526 rows / 238 games.
- Tests: test_first_td.py "3/3 pass" (on the VM).
- Variants tried: the row describes one built model graded once on dev. It does not state a variant count, and the build report that would is not on git. I will not assert a count; the number of dev variants tried is unproven from git. The row names four refinements as the next step (below), none run.
- The row's "Named refinement" list (each would add a dev variant): "Stage-A reparameterization, dev-fit Platt/band recalibration of the share stage re-gated on dev, OTHER-bucket join audit, injury-bank teammate-out reallocation".
- Forward record: none for MOD-53. DEC-09's first grade (Nov 16, 2026; NFL: 12 priced, 2 collision-excluded, 10 settled, 6 LL-graded; "diagnostics only (one game-day cluster, no CIs)") is the DEC-08 arm, not this model. DEC-09's projection for that accrual: NFL interim 150 "not reachable in the 2026 season (~120-125 by the Super Bowl); priced+settled 150 ~Sep 2027, 300 ~Dec 2027".

## Fact 3: comb verdict and borrow list (beezy-ops/sonnet-comb-mod53, REPORT.md, combed Dec 27, 2026)

Verdict as the report states it: "Borrow two ideas, bank one negative result, park one idea; pass on adopting anything." No public repo beats what the row runs, and none grades a first-TD or anytime-TD model against a de-vigged market with a walk-forward. The one repo with real first-TD content (ethanlee1276/App, docs/FIRST_TD_RESEARCH.md) is unlicensed, so ideas only, and its team stage reads spread and total (a market input, incompatible with the row's never-Vegas-implied rule). All its numbers are README claims, unreproduced, on a different panel and years, so not comparable to the row's 0.17508. The comb found no contradictions with the row text. The comb's own caveat: the study script was not read, so leakage handling in that study's player-share test is unverified.

Borrow list (reimplementation only, no code from any unlicensed or proprietary repo):

1. **Volume-weighted Stage B shares.** The one public study (claim) finds a player's share of his team's carries + targets beats his share of his team's TDs for the team's first TD, and a two-thirds volume / one-third TD blend beats both (held-out log loss over 704 team first TDs: TD share 2.369, carries+targets 2.145, blend 2.086; a small per-player floor chosen on training seasons). Settling test: on the row's frozen fit 2021-2022 / dev 2023-2024 split, with holdout untouched, score conditional team-first-TD player log loss over team first TDs, paired against the current Stage B on identical games, game-date-clustered intervals, one variant at a time, blend weight and floor chosen on fit seasons only; keep only if the interval excludes zero, then re-run the dev gate. The comb states this adds to the number of dev variants and must carry the multiple-testing count.
2. **Decomposition identity and OTHER-mass check.** P(player) = P(team first TD) x P(offence scores it) x share, with the offence-scores term about 94.8 percent in the study's claim (defence or return TD 5.2 percent). Settling test: compute the same shares from the row's PBP bank (first TD scored by defence, special teams or a non-skill player) and compare to the mass the OTHER bucket carries. A gap is a calibration error source; it is a data check, not a model change, and the comb notes it could explain part of the 1.277 slope (comb's conjecture; unproven).
3. **Negative result, no weather in Stage B.** The study found rain and wind do not shift which player on the team scores first (pass-catcher share x1.06 +/- 0.11 over 78 rain team-firsts; applying the anytime rain cut worsened log loss 2.071 to 2.085). Banked as a null; settling test only if weather is raised again: one pooled test on the PBP bank over 2021-2024.
4. **Post-toss repricing (parked, not a pre-game borrow).** The row and the study both conclude the coin toss cannot be used pre-game; the study claims the receiving team is the largest single team-stage improvement once known (0.6654 to 0.6550, claim). Settling test is a BestBook tape check of first-TD price movement around kickoff, and it needs an owner decision on whether such a row is wanted. No action proposed.

Also from the comb: anthonygombos7-stack/NFL-TD-Model (proprietary license) and CHZN1/nfl-anytime-td-model (MIT) are anytime-TD, not first-TD; the former feeds on Vegas implied points, the latter reports ROC-AUC and PR-AUC only. Both passed on.

## Questions for Neon

1. **Which bar governs, and does the failed gate stop or repair?** The row's gate is slope [0.85, 1.15] / ECE <= 0.02 / CDF green (dev: slope 1.277 FAIL; ECE 0.00306, bias -0.31pp, CDF green all pass). Other bars on the record: the shard-claim rule (n >= 100 AND >= 40 games AND interval > 0, Holm), the 5,000-row floor, the DEC-08 NFL First TD bars (beat base by >= 0.02 LL, blend beats book-only by >= 0.010 LL, staking >= +3% ROI at n >= 300), and the Kalshi Tier 2 ladder (slope [0.80, 1.15], n >= 2,000), which the ruling does not name for First TD. Which one is the bar for this row, and is the one-prong slope failure on dev (the other prongs pass) a terminal result for this build or a result that permits a repair under the same frozen gate? Evidence needed is in Fact 1 and Fact 2.
2. **What is the success criterion: standalone parity or a positive blend weight?** On dev the model is worse than the market (paired -0.00964 [-0.01159, -0.00775]) and the dev-frozen blend weight is 0.00, so the blend equals the market. It is better than the uniform base (+0.00816 [+0.00682, +0.00964]). Is "beats the market standalone", "earns a positive dev blend weight", or "beats base" the criterion that decides whether further refinement on this build is worth a dev variant? (With w* = 0.00 a "blend beats market" prong cannot discriminate.)
3. **Which refinements may be tried on dev, in what order, and with what multiplicity count?** Candidates on the record: the row's four named refinements (Stage-A reparameterization; dev-fit Platt or band recalibration of the share stage; OTHER-bucket join audit; injury-bank teammate-out reallocation) plus comb Borrow 1 (volume-weighted shares, a dev variant) and comb Borrow 2 (OTHER-mass check, a data check). Stage A shows an opponent-concession coefficient of +4.31; per-stage metrics are not on git, so which stage drives the slope miss is not established by the pack. State how many dev variants are admitted before the holdout may be considered, whether data checks (Borrow 2, the OTHER-bucket join audit) count against the multiplicity budget, and the penalty that applies. The number of variants already tried is not stated on git (the row describes one model graded once); Iggy will supply it from the VM report if Neon needs it.
4. **Does the 2025 holdout stay sealed, and may its row shortfall be cured?** The holdout is sealed (4,526 rows / 238 games) and sits below the frozen 5,000-row floor, a shortfall of 474 rows (about 25 games at the sealed panel's 19 rows per game; my arithmetic). Options on the record: keep the floor and the seal as frozen (the holdout then can only report underpowered even if the gate passes); or add forward 2026 weeks (the raw panel runs to 2026-11-26, but the row does not say how many 2026 rows are in the frozen panel, unproven) as a pooled or second holdout segment. Which, if either, may be done without breaking the seal, and does a refinement that passes the dev gate re-open the holdout once, only once, or not before a forward record exists?
5. **Is a forward record required, and is DEC-09's accrual the route?** The only forward First TD accrual (DEC-09, ACTIVE) projects priced+settled n = 150 around Sep 2027 and n = 300 around Dec 2027 (DEC-09's own projection, a different arm). Must this model earn its claim on a forward window of its own, or is the retro-graded holdout on the BettingPros panel the whole test for this row?
6. **Review scope.** The build report and code are on the VM, not on git; this pack carries the row's numbers only. Can the design review proceed on the row text and Fact 2 here, or does Neon need the build report (preregistration, per-stage metrics, Stage-A collinearity table) first? Iggy can supply either.
7. **Closing the row.** If the answer to Question 1 is that the failed gate is terminal for this build, what does the row read as (for example, final null on dev, holdout never opened), and what is the disposition of the comb's Borrows 1 and 2 and the row's named refinements (not run, or retired)?

## Landed-grade table (filled from the row where its numbers exist on git; blank elsewhere)

| Slice | Source | n rows / games | Model LL | Market LL | Base LL | Paired gain vs base | Paired gain vs market | Slope | ECE | Bias | CDF | w* |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Dev 2023-2024 | MOD-53 row (build report not on git) | 8,675 / 472 (107 dates) | 0.17508 | 0.16544 | 0.18324 | +0.00816 [+0.00682, +0.00964] | -0.00964 [-0.01159, -0.00775] | 1.277 | 0.00306 | -0.31pp | green | 0.00 |
| Holdout 2025 | sealed | 4,526 / 238 | | | | | | | | | | |
| Forward 2026 | none recorded | | | | | | | | | | | |

The dev row's numbers are the row's own. Per-stage (Stage A, Stage B, OTHER bucket) metrics, per-shard counts, and any grade of a refinement variant live on the VM and are not on git; the sub-table below is left blank for that reason.

| Item | Stage A team-first LL / slope | Stage B share LL / slope | OTHER-bucket mass vs PBP defence/ST/non-skill mass | Shard n (rows / games) and Holm-adjusted interval |
|---|---|---|---|---|
| Current model | | | | |
| Borrow 1 variant | | | | |

## What is NOT being asked

- No serving change, weight change, flag change, deploy, price or order. Nothing from this pack is built or opened.
- No opening of the 2025 holdout in this ask beyond what Question 4 puts as a rule question; no grade of 2025 is requested or exists.
- No adoption of any public repo or any code from one; the comb found nothing to adopt and two of the three useful repos carry licenses that forbid reuse.
- No weather term for Stage B (comb Borrow 3 is a banked null, unless Neon says otherwise).
- No post-toss repricing row (comb Borrow 4 is parked; wanting such a row is an owner decision).
- No questions on MOD-51 (anytime TD), MOD-52 or MOD-54, or on the DEC-08 classifier arm beyond Questions 1 and 5.
- No Kalshi taking, RFQ or ladder-pricing question.

## What I did not check

- The MOD-53 build report, code, outputs, preregistration text, per-stage metrics, or the variant count. None is on git. Every build number above is from the registry row and is unverified by me.
- That the model numbers reproduce, that the dev and holdout splits are leak-free, or that the 604 unitemized games in the frozen panel are what I guessed (Verified state item 6).
- Whether the BettingPros panel's 2026 rows are in or out of the frozen panel, and how many.
- Whether the Kalshi 3-tier ladder was ever intended to cover First TD (the ruling does not name it).
- The deployed state of any First TD pricing or the BestBook tape; no GitHub tooling or network was used. The DEC-08/DEC-09 projections are as stated in those rows (written Nov 13 to Nov 18, 2026) and I did not check the 2026 accrual since.
- The comb's claims about public repos; it states every number is the author's claim and none was reproduced, and I did not re-open any repo.
- I changed no file other than this pack and wrote no code.
