# Candidate 2 (same-player) — Nov 13 judgment evidence

Produced Nov 11, 2026. Evidence only: no code or config changed, no pair promoted. The judgment is Nov 13, 2026 and Luc's. All runs are offline on the persisted store in `~/workspace/argon-evidence/`; no exchange calls were made. Governing spec: Argon's Part B re-ruling in `~/workspace/beezy/profitability/argon-resting-seat-consult-VERBATIM-2026-11-11.md`. Run scripts and raw outputs: `~/workspace/argon-evidence/candidate2_run/` (`run1_lay.py` / `run1_lay.json`, `run2_copula.py` / `run2_copula.json`, `run2b_sens.py` / `run2b_sens.json`, `run3_fills.py` / `run3_fills.json`).

## Bottom line

- **NFL rec_yds x receptions: prongs 1 and 4 pass cleanly; prongs 2 and 3 cannot be passed as pre-registered, for test-construction reasons rather than adverse economics.** Prong 3 cannot be run as specified at all — at the ≥4-book filter the store contains zero constructible instances for this pair (NFL rec_yds legs in Population A never carry more than 3 books); on the maximal A sample the pair shows no underpricing signature in any construction (every Δ point estimate ≤ 0; Argon's Δ > +1.5pp kill trigger is nowhere near tripped; Δ(B) passes). Prong 2's per-pair fill slice is 3–7 fills with point estimates (−36.49c / −29.27c) worse than the −21.5c bar, while the pooled population it was written against passes (−13.15c). Promotion on Nov 13 therefore requires two explicit amendments (prong 3's book-depth clause; prong 2 read at population level). Without them the verdict is "not promotable as pre-registered," even though this pair's lay slice (+6.02c [+3.46, +8.26], n=1,504) is the strongest result in the file.
- **NBA points x threes: FAILS prong 1 outright.** Its standalone lay slice on the rebuilt population is −0.08c/contract (needs ≥ +4.0c), and the point estimate trips Argon's restated kill criterion (standalone lay ≤ 0.0c → permanently hard-reject). The calibration prongs are moot for this pair: the four-prong rule requires all four, and prong 1 is not close.
- **All other pairs: hard-reject regardless** (Argon's ruling stands); their lay slices are reported for the record. No NHL same-player combos exist in the rebuilt rejected population at all.

## Population reconciliation (read this before comparing to the +5.92c pooled grade)

The pooled Direction-2 grade (+5.92c lay, −10.05c would-fill) was computed on the pre-restart replay: 88,620 replayed records, 7,386 rejected solely as REJ_SGP_SAME_PLAYER. That run's records were lost with /tmp. The rebuilt replay on the persisted store (Candidate 1 run, Nov 11) produced 42,419 records — the rebuilt harness only records combos with a snapshot book at creation, a settled result, and a traded price strictly inside (0, 1) — so populations are not directly comparable and neither are raw counts. On the rebuilt store, same-player rejections by arm:

| Instrument | REJ_SGP_SAME_PLAYER count |
|---|---|
| MEASURE_CFG (permissive grading instrument) | **3,351** |
| PricerConfig() defaults, harness staleness (pass A) | 1,935 |
| PricerConfig() literal defaults (pass B) | 1,238 |
| Nov 10 audit replay, then-shipped config (42,537 records) | 2,806 |

Run 1 grades the MEASURE population (3,351): under MEASURE (unpriced-leg cap effectively infinite, longshot and ROI gates off) the same-player rule is the operative rejection, which is the faithful rebuilt-store analog of "rejected solely as REJ_SGP_SAME_PLAYER". Sanity anchor: the pooled lay grade on this population is +4.52c maker-net / +4.29c in the repo's stored convention [95% CI 1.70 to 7.54 / 1.46 to 7.30], the same sign and rough size as the lost population's +5.92c, on a smaller and differently-gated population.

Attribution: a combo is counted under every distinct same-player (game, player, stat-pair) in its full leg list (legs parsed with `ev.kalshi_props.parse_prop_ticker`; player identity = ticker player code). 1,857 of the 3,351 combos carry more than one distinct pair, so per-pair counts sum to more than 3,351. Every population combo had at least one attributable pair; zero combos were same-stat-only duplicates; **zero NHL pairs occur** (no population combo contains two NHL props of one player in one game).

## Run 1 — by-pair lay-at-market split (prong 1) and would-fills (prong 2)

Lay P&L per contract, net of the MVE maker fee as Argon's prong specifies: `y − won − 0.035·y·(1−y)`, y = traded yes_price. Pooled mean, day-cluster bootstrap 95% CI (the `grade_candidate1.day_cluster` convention, 4,000 reps). Prong 1 bar: mean ≥ +4.0c AND CI lower bound ≥ −3.0c. Kill line: mean ≤ 0.0c.

| Pair | n combos | Lay, maker-net (c) | 95% CI | Prong 1 |
|---|---|---|---|---|
| **nfl rec_yds x receptions** | 1,504 | **+6.02** | [+3.46, +8.26] | **PASS** |
| **nba points x threes** | 134 | **−0.08** | [−8.02, +5.68] | **FAIL** (also trips the ≤ 0 kill line on the point estimate) |
| nfl pass_tds x pass_yds | 1,714 | +3.45 | [+0.95, +7.38] | (hard-reject regardless) |
| nfl pass_yds x rush_yds | 469 | +7.71 | [+3.73, +9.25] | (hard-reject regardless) |
| nfl rec_yds x rush_yds | 414 | +4.16 | [+2.34, +5.32] | (hard-reject regardless) |
| nfl receptions x rush_yds | 530 | +3.57 | [+0.45, +6.34] | (hard-reject regardless) |
| nfl anytime_td x rush_yds | 710 | +3.99 | [+2.74, +5.41] | (hard-reject regardless) |
| nfl anytime_td x rec_yds | 532 | +3.08 | [+2.32, +4.07] | (hard-reject regardless) |
| nfl anytime_td x receptions | 422 | +3.34 | [+2.10, +4.56] | (hard-reject regardless) |
| nfl pass_tds x rush_yds | 183 | +6.20 | [+3.42, +7.59] | (hard-reject regardless) |
| nba points x rebounds | 124 | +0.24 | [−3.44, +2.93] | (hard-reject regardless) |
| nba assists x points | 100 | −0.95 | [−7.24, +4.05] | (hard-reject regardless) |
| nba rebounds x threes | 59 | +1.26 | [+0.53, +3.69] | (hard-reject regardless) |
| nba assists x rebounds | 45 | +2.54 | [−5.16, +6.75] | (hard-reject regardless) |
| nba assists x threes | 43 | +1.56 | [−2.55, +4.82] | (hard-reject regardless) |

(25 further pairs with n ≤ 99 combos, all hard-reject regardless, are in `run1_lay.json`; the largest are nfl pass_attempts x pass_yds +4.04c n=99 and nfl pass_attempts x pass_tds +3.88c n=75. The two NBA pairs on negative slices with tiny n: points x steals −15.20c n=9, steals x threes −23.56c n=6.)

Note the split's main structural fact: the pooled +5.92c was carried by NFL pairs. Every NBA pair in the population grades between −0.95c and +2.54c; the NBA candidate pair is the weakest of the three NBA pairs with n ≥ 100.

### Prong 2 — would-fill P&L by pair (relaxed pricer)

Method: the population combos were re-priced on the rebuilt snapshot store (same recipe as the Candidate 1 replay) with QUOTE_CFG and a scratch copy of the pricer with the same-player rejection disabled (repo untouched). Variant R = Argon's Nov 13 deployment form (NBA pts x threes at the buffered ρ=0.75, NFL at ρ=0.78, unmeasured pairs fail closed). Variant C = continuity with the pooled grade (table as-is, unmeasured pairs at the 0.30 placeholder the pooled run used). Fills and P&L use `ev.kalshi_rfq_replay.grade` — filled iff the traded price crosses our bid; P&L at our bid net of the repo fee function — the convention behind both the −21.5c baseline and the pooled −10.05c. Bar: strictly better than −21.5c.

Results (fills are few: the conservative stack — leg pads, capped pair buffer, edge stack, ROI floor — puts our bid far from traded prices, so crossings are rare and adversely selected; the pooled pre-restart run had 71 fills on a population twice this size under the older, flatter stack):

| Slice | Variant R (deployment form) | Variant C (continuity) |
|---|---|---|
| Quoted, of 3,351 | 583 (2,057 still rejected: they contain an unmeasured pair, which fails closed) | 2,186 (no same-player rejections; 615 longshot) |
| Pooled fills | 4 fills, −44.26c [−67.57, −36.49] | 28 fills, **−13.15c** [−30.55, +24.62] — passes the bar, matching the pooled −10.05c in sign and size |
| **nfl rec_yds x receptions** | 565 quoted with the pair; **3 fills, −36.49c** (1 day) | 1,047 quoted; **7 fills, −29.27c** [−75.32, +27.60] |
| **nba points x threes** | 19 quoted; **1 fill, −67.57c** | 34 quoted; **1 fill, −67.57c** |
| nfl pass_tds x pass_yds (context) | 8 quoted, 0 fills | 1,034 quoted; 22 fills, −6.43c [−21.26, +35.04] |

**Prong 2 verdicts, stated plainly.** The bar is a point-estimate comparison ("strictly better than −21.5c") written against a pooled cohort that had 71 fills. Split by pair, fill counts collapse to single digits, and on those point estimates neither candidate pair clears the bar: NFL −36.49c (R, n=3) / −29.27c (C, n=7); NBA −67.57c (n=1 in both). The CIs are tens of cents wide and span the bar in variant C, so the per-pair fill slice is close to uninformative statistically — but as pre-registered, it does not pass. The pooled population (variant C) does pass, as it did pre-restart. Whether prong 2 binds per-pair on n=3–7 fills or at the population level it was written against is a judgment call the Nov 13 session has to make explicitly; the evidence for both readings is here.

## Run 2 — Population-A copula calibration control (prong 3) and lift (prong 4)

### The specified control cannot be constructed: n = 0 at ≥4 books for both candidate pairs

Argon's control requires both component props priced pre-commence at n_books ≥ 4, with n ≥ 250 instances per pair in A. Instance counts by book-depth floor (both legs), from `audit_popA.json` (5,919 legs), band 0.03 < p < 0.97, all rung combinations of one player-game:

| Pair | ≥0 (all) | ≥2 | ≥3 | ≥4 (as specified) |
|---|---|---|---|---|
| nfl rec_yds x receptions | 3,625 | 1,012 | 373 | **0** |
| nba points x threes | 1,065 | 586 | 46 | **0** |

The cause is store composition, not sampling: in Population A, NFL receptions legs carry 4–10 books (they price through the NFL sweep store), but NFL rec_yds legs never exceed 3 books (545 legs: 365 at 1 book, 110 at 2, 70 at 3; most are `pooled` adjacent-rung fallbacks) and no NBA prop leg of any stat exceeds 3 books except 5 rebounds legs at 4. Only pairs built entirely from receptions / pass_yds / pass_tds / rush_yds legs can reach ≥4 at all (e.g. receptions x rush_yds: 2,020). **What is missing:** a ≥4-book pre-commence price source for NBA props and NFL receiving yards in the snapshot store. Nothing in the persisted store supplies it; Argon's own escape hatch ("supplemented by archived BettingPros/ParlayAPI pre-commence closes if needed") names data that is not in this store. So prong 3 as pre-registered is **not gradeable** — neither passable nor failable — for either candidate pair. The readings below are the control run at the store's actual depth (no book floor), labelled as an amendment the judgment would have to adopt, not as the specified test.

### Prong 3 readings at maximal A sample (amended construction; ρ = 0.78 NFL, 0.75 NBA)

Δcopula = realized joint − copula prediction on demeaned marginals (pp). Bar as written: |Δ(A)| ≤ 2.0pp with game-clustered 95% CI upper bound ≤ +3.0pp, AND |Δ(B)| ≤ 2.5pp. Argon's formula leaves the demeaning base ambiguous, so both readings are reported: offsets computed on the pair's instance sample ("instance") and offsets over all Population-A legs of the stat ("all-A", the literal reading of ȳ_k(A) − p̄_k(A)).

| | Δ(A) instance | Δ(A) all-A | Δ(B) flow-wide dedup | Δ(B) combo-contained dedup |
|---|---|---|---|---|
| nfl rec_yds x receptions | −0.92 [−5.39, +4.56], n=3,625 | −2.47 [−6.92, +2.96], n=3,625 | −1.94 [−5.52, +2.27], n=11,682 | −0.96 [−6.49, +5.87], n=3,215 |
| nba points x threes | −3.63 [−8.82, +0.38], n=1,065 | −1.45 [−6.71, +2.43], n=1,065 | −0.80 [−7.33, +6.03], n=1,975 | +1.52 [−6.80, +9.79], n=359 |

- **Δ(B) cross-check: PASS for both pairs under both constructions** (all four readings inside ±2.5pp; B samples exceed the n ≥ 150 requirement in both constructions). The exact Item 1c instance set (3,515 pooled) could not be reconstructed — its dedup construction died with the lost run; neither of my two transparent constructions reproduces its per-pair counts (666 for pts x threes), and the conclusion does not depend on which is used.
- **Δ(A), NFL:** the two demeaning readings straddle the point bar (−0.92 passes, −2.47 fails) and the CI-upper bar (+4.56 fails, +2.96 passes). No single reading passes both bars at once. What is consistent across every construction (including a main-rung sensitivity: −2.36 / −1.97pp, n=106) is the sign: Δ ≤ 0 everywhere — on Population A the demeaned copula never underpredicts this pair's joint. Argon's kill trigger for this prong is Δ(A) > +1.5pp; it is not approached by any point estimate.
- **Δ(A), NBA:** instance reading fails the point bar (−3.63), all-A reading passes both bars (−1.45, CI upper +2.43); a main-rung sensitivity is much worse (−6.15 / −7.53pp, n=146, below the 250 sample floor for that construction). Construction-sensitive in both directions; moot given prong 1.
- Raw (undemeaned) A joint errors for reference: NFL −9.59pp, NBA −5.36pp — Population A's marginals for these stats run high (realized below fair), which is exactly the offset the demeaning exists to remove.
- Game-cluster CIs on A are wide because the effective clusters are few (≈41–44 NFL games, ≈88 NBA games in the window) even at n in the thousands. Any Nov 13 amendment should reckon with the fact that the CI-upper bar (≤ +3.0pp) is hard to satisfy on 17 days of games no matter the point estimate.

### Prong 4 — priced lift vs realized lift on Population A (bar: priced ≥ realized − 0.05×)

| Pair | Realized lift | Priced lift (deployment ρ) | Verdict |
|---|---|---|---|
| nfl rec_yds x receptions | 0.859 (main-rung: 1.105) | 1.412 at ρ=0.78 (main-rung: 1.522) | **PASS** both constructions |
| nba points x threes | 1.130 (main-rung: 0.971) | 1.464 at ρ=0.75 (main-rung: 1.517) | **PASS** both constructions |

Caveat: A's realized lifts are far below B's (1.30× NFL, 1.47× NBA) because A's instance mix pairs every rung combination, including deep alternates whose joints behave differently; the main-rung construction (one headline rung pair per player-game) narrows but does not close the gap. The prong passes comfortably under either construction, so the caveat does not change the verdict — but A lift numbers should not be quoted against B's.

## Four-prong scorecard

| Prong | nfl rec_yds x receptions (ρ 0.78) | nba points x threes (ρ 0.75) |
|---|---|---|
| 1. Lay ≥ +4.0c, LB ≥ −3.0c | **PASS** +6.02 [+3.46, +8.26], n=1,504 | **FAIL** −0.08 [−8.02, +5.68], n=134; kill line (≤ 0) tripped |
| 2. Would-fill > −21.5c | **DOES NOT PASS as written** per-pair: −36.49c (R, n=3) / −29.27c (C, n=7); pooled population passes (−13.15c, C, n=28) | **DOES NOT PASS**: −67.57c, n=1 in both variants (uninformative sample, adverse point) |
| 3. Calibration control | **NOT GRADEABLE as specified** (n=0 at ≥4 books); amended readings mixed, sign uniformly ≤ 0, kill trigger (Δ > +1.5pp) not approached; Δ(B) PASS | **NOT GRADEABLE as specified** (n=0 at ≥4 books); amended readings mixed by construction; Δ(B) PASS |
| 4. Lift: priced ≥ realized − 0.05 | **PASS** 1.412 vs 0.859 (main-rung 1.522 vs 1.105) | **PASS** 1.464 vs 1.130 (main-rung 1.517 vs 0.971) |
| Sample requirements | A: met at amended depth (3,625), unmet as specified (0); B: met both constructions | A: met at amended depth (1,065), unmet as specified (0); B: met both constructions |

## What the Nov 13 judgment can decide on this evidence

1. **NBA points x threes: decidable now — kill.** Prong 1 fails by 4 cents against a +4.0c bar on its standalone slice, and Argon's own restated kill criterion (standalone lay ≤ 0.0c → permanently hard-reject) is tripped by the point estimate. No reading of prongs 2–4 can promote a pair that fails prong 1 under the all-four rule. If the judgment wants a mercy rule for the wide CI [−8.02, +5.68] (n=134 combos only — the rebuilt record gating cut the NBA same-player population hard), that is an amendment, and it should be named as one.
2. **NFL rec_yds x receptions: promotable only with two explicit amendments.** (a) Prong 3's ≥4-book clause must be amended to the store's actual depth (or the pair waits for a ≥4-book source that does not exist in the store); on the amended control the pair's Δ readings are mixed on the bars but uniformly non-positive in sign, with the kill trigger untouched and Δ(B) clean. (b) Prong 2 must be read at the population level it was written against (pooled variant C: −13.15c, pass) rather than per-pair (n=3–7, point estimates fail), or the pair fails prong 2 as written. With both amendments adopted on the record, the pair passes everything that can be run. Without them, the honest verdict is "not promotable as pre-registered," with the blockers being test-construction facts (book depth, fill scarcity), not adverse economics: its lay slice is the strongest measured result in the whole Candidate 2 file.
3. **All other pairs: nothing to decide.** Hard-reject stands (Argon). For the record, several NFL non-candidate pairs post strong lay slices (pass_yds x rush_yds +7.71c, pass_tds x rush_yds +6.20c) — that is evidence about the segment, not a promotion path; Argon's rule admits pairs only through this test, and these pairs were never candidates. The two NHL pairs (goals x points, assists x goals) remain permanently killed on mechanical containment; they do not appear in the rebuilt population at all.
4. **Standing flags for whoever amends the test:** (i) any future A control for NBA props or NFL receiving yards needs a book-depth clause the store can satisfy (≥3 is the ceiling, and at ≥3 the NBA pair still only yields 46 instances — a ≥250-instance A test for NBA pairs is not constructible from this store at any depth floor above zero); (ii) per-pair would-fill grading on 17 days of flow yields single-digit fills under the current conservative stack — a fill-based prong needs either population-level reading or a much longer window; (iii) game-cluster CIs on ~41 NFL games make a +3.0pp CI-upper bar very demanding regardless of point estimates.

## Methods and reproducibility

- Lay grading: `candidate1_replay_recs.jsonl` (42,419 records, Candidate 1 replay, Nov 11) filtered to `m_reason == "REJ_SGP_SAME_PLAYER"`; lay P&L recomputed from each record's `yes_price` / `yes_won` with the maker fee 0.035·y·(1−y); day-cluster bootstrap exactly as `candidate1_run/grade_candidate1.py::day_cluster` (4,000 reps, seed 20261111). Script: `candidate2_run/run1_lay.py`.
- Would-fills: snapshot store rebuilt by the Candidate 1 recipe (732 snapshots — identical count to the Candidate 1 build) via the curl storage shim; pricing by a scratch copy of `ev/kalshi_rfq_pricer.py` with the duplicate-player rejection disabled (asserted single-site patch; variants differ only in the pts x threes rho cell and the unmeasured-pair fallback); config QUOTE_CFG verbatim (MC is deterministic, seed fixed in the pricer). Fills/P&L via `ev.kalshi_rfq_replay.grade`. Records: `candidate2_run/run3_fills_recs.jsonl` (6,702 rows). One non-fatal `google.cloud` import error appears in the store log where a sub-store falls back to the shim; the composite store completed at the documented size.
- Copula control: instances per the constructions stated above; copula CDF = `kalshi_sgp_rho.bvn_cdf` (same machinery as the Nov 10 matrix); Δ CIs by game-cluster bootstrap (2,000 reps, seed 20261113). Scripts: `candidate2_run/run2_copula.py`, `run2b_sens.py`.
- No repo code was modified (the relaxed pricers live in `candidate2_run/`), no config changed, nothing was promoted, and no live endpoint was called.

