Provenance: Gemini web UI, 'Neon Consult Pack' conversation, model Neon High, thinking level High, 'Beezy.FYI' NotebookLM notebook attached (listed under Notebooks in the conversation sidebar; no separate attachment chip visible in the input area during this run); consult run Dec 28, 2026, 01:45-01:49 CT; pack: beezy-docs/retro/neon-queue/2026-12-27-mod14-neon-pack.md.

---

# Neon Design Review Ruling: MOD-14 (mod-stl-v1, NBA Steals)

Date: December 28, 2026

Registry target: MOD-14 (mod-stl-v1 / MOD-STL-v1; OWED-BOTH on Dec 18 backfill, comb landed Dec 27 on beezy-ops/sonnet-comb-mod14, Neon half ruled here)

Non-authorization notice: This ruling completes the owed Neon design review for MOD-14 only. Nothing in this ruling authorizes a serving change, weight change, flag flip, deploy, scheduler change, arming of any steals path, new build, re-grade, or order. The ev/daily_projections.py "steals": 0.00 entry and the shadow-only disposition stand untouched until Luc explicitly authorizes action.

## Question 1: Skip or Rule (and Which Artifact MOD-14 Cites)

Ruling: DO NOT SKIP. Close MOD-14 with this real Neon design ruling (disposition: PARTIAL / CLOSED-HISTORICAL-V1, superseded by MOD-28 for refit tracking and MOD-49 for thick-build evaluation), NOT an explicit skip note.

Why an explicit skip note is improper here:

1. Downstream citations: MOD-14's architecture and outputs are cited across the registry (MOD-16 names MOD-STL-v1 as a turnover-context consumer; OPS-39 independently re-graded MOD-14 as BLEND-ONLY; MOD-28 is a direct targeted patch on MOD-14's exact holdout and bar set). Under FRAMEWORK-BACKFILL-2026-12-18.md, cited rows receive the real design review artifact rather than a skip note.
2. Unreviewed successors: Neither MOD-28 (still OWED-BOTH) nor MOD-49 (heavy phase held on the Dec 11 memory gate, no grade) has passed a Neon review. Closing MOD-14 via a skip pointer aimed at two unreviewed rows would leave the steals lineage with zero formal governance.
3. MOD-14-specific design ambiguities: Four issues belong directly to MOD-14's build record and must be settled here: the two incompatible bias definitions (Q2), the BUILD-REPORT.md sign-direction error, the validity of the IQR >= 0.14 dispersion floor after alpha = 0.14 was rejected by 82 fit-LL points (Q4), and the channel-split deviation (Q5).

Reviewed design artifact cited by the MOD-14 row: Cite beezy-ops/mod-stl-v1/BUILD-REPORT.md paired with this ruling (beezy-docs/argon-rulings/2026-12-28-mod14-nba-steals-NEON-RULING.md) and the landed comb (beezy-docs/research_notes/mod14-comb/REPORT.md). This ruling reviews MOD-14 only; MOD-28 and MOD-49 remain separate reviews on their own registry rows.

Required row and report hygiene updates before flipping MOD-14 to OK:

1. Correct the BUILD-REPORT.md bias-direction prose error: Append a dated erratum note stating that -1.65pp mean(p - y) means MOD-14 ran COLD (underpredicting steal overs by 1.65pp, matching the positive logistic recalibration intercept a = +0.0898), retracting the report's prose phrase "overpredicting steal overs".
2. Add explicit lineage cross-pointers on the MOD-14 row: Point to OPS-39 BLEND-ONLY priced regrade (n = 37,386), MOD-28 (Dec 3 refit on extended holdout, pending its own comb and Neon review), MOD-49 (thick steals build, heavy phase held), and note that ev/daily_projections.py carries "steals": 0.00 (nothing live) while the Dec 15 liquidity gate read remains unverified on git.

## Question 2: Which Bar Governs, and How "Bias" Is Measured

Ruling: Retain RUL-20261201-B Market 6 + Amendment 1 as the historical contract under which MOD-14's PARTIAL (3 of 5) verdict stands. Going forward for the steals lineage (MOD-28, MOD-49, and any shadow-to-live promotion), harmonize to the standing Tier-2 ladder (RUL-20261201-models-wiring-calibration) paired with explicit priced-frame (K >= 3) checks and the Market 6 liquidity gate. Define "bias" strictly as mean probability error |mean(p_model) - mean(y)| (in percentage points), NOT the logistic intercept |a|.

1. Historical MOD-14 verdict (stands unchanged): MOD-14 was pre-registered and built under Market 6 + Amendment 1 (ECE < 0.028, slope in [0.85, 1.15], bias < 1.25pp, IQR >= 0.14, blend witness c* >= 0.15, P(c* > 0) >= 0.90, n >= 600). Its PARTIAL (3 of 5) grade stands as the historical record. Notably, MOD-14 fails the bias prong under all three definitions in the record:
   - Build mean bias < 1.25pp: -1.65pp pooled (-1.60pp in 2024-25, -1.70pp in 2025-26) -> FAIL.
   - Market 6 logistic intercept |a| < 0.05: a = +0.0898 pooled (+0.0803 at line 0.5, +0.1029 at line 2.5; only line 1.5 at +0.0354 is inside) -> FAIL.
   - Standing Tier-2 ladder |mean(p) - mean(y)| <= 1.50pp: -1.65pp (misses by 0.15pp) -> FAIL.
   - Priced K >= 3 bias: -3.33pp (-2.90pp across all 37,386 priced rows in OPS-39) -> FAIL.
2. Binding definition of "bias" going forward: Primary metric: |mean(p_model) - mean(y)| (mean probability bias in percentage points). Why |a| < 0.05 is retired as a hard gate: The Market 6 parenthetical (|a| < 0.05 (level bias < 1.25pp at p = 0.50)) holds only when base rate p = 0.50, where dp ~= a * p * (1 - p) = 0.25a. Steals has a pooled base rate of 30.8% (25.2% at line 1.5 and 8.7% at line 2.5). At p = 0.087, a harmless 1.03pp bias produces a = +0.1029, failing |a| < 0.05 by more than 2x despite negligible pricing error. Measuring |mean(p_model) - mean(y)| directly measures expected-value distortion in cents per contract. Keep logistic intercept a (pooled and per line) as a logged diagnostic only.
3. Unified governing bar for any future steals promotion (MOD-28 review, MOD-49, and forward gates):
   - Offline calibration & blend (Tier-2 ladder harmonized, evaluated on BOTH population and K >= 3 priced frames): Minimum sample: n >= 2,000 graded priced lines (K >= 3). Population frame (exp. minutes >= 20): ECE < 0.028, slope in [0.80, 1.15], |mean(p) - mean(y)| <= 1.50pp (retiring Market 6's 1.25pp in favor of the program-wide Tier-2 1.50pp cap for future builds). Priced K >= 3 frame (mandatory because population slope 0.980 hides priced slope 0.717 in MOD-14 and 0.731 in MOD-28): ECE < 0.030, |mean(p) - mean(y)| <= 1.50pp, AND Tier-2 blend uplift into closing consensus with date-clustered bootstrap LB > 0 across every w in [0.15, 0.40] (and c* >= 0.15, P(c* > 0) >= 0.90). Report priced slope explicitly; as long as priced slope sits below 0.80 or standalone LL trails consensus (0.6793 vs 0.6716 in MOD-14; 0.6769 vs 0.6716 in MOD-28), the family is strictly capped at BLEND-ONLY and barred from standalone pricing.
   - Forward shadow & liquidity gates (unchanged and still required before any live weight): >= 7 verified forward shadow slates spanning >= 15 distinct game-days (adopting Comb Borrow 3's day-count floor alongside n), with mean closing CLV >= +1.5c (95% CI LB > 0, reporting both game-day-clustered and player-clustered SEs). Market 6 liquidity gate: Verified read on git/VM showing Kalshi bid-ask plus fee drag sits below 65% of median model edge. Until the Dec 15 liquidity gate read is produced and passes, steals stays at 0.00 live weight.

## Question 3: Holdout Status (2024-10-01), Multiplicity, and Sealing

Ruling: The >= 2024-10-01 holdout (including the 2024-25 and 2025-26 seasons and the 3,987 early 2026-27 rows touched by MOD-28) is PERMANENTLY SPENT / DEVELOPED-ON for the steals family. MOD-14's own blend-witness result survives multiplicity easily, while MOD-28 carries a severe second-look penalty and cannot be certified on the spent window.

1. Status of the >= 2024-10-01 window: Spent for certification: MOD-14 graded >= 2024-10-01 once, exposing two exact failures (-1.65pp cold bias and IQR 0.134). MOD-28 then explicitly designed two repairs around those two observed failures (an in-holdout causal monthly intercept layer and a per-player evidence-weighted shrink (s_max, k, alpha) landing on (0.65, 10, 0.025)) and re-graded the identical holdout rule (extended by 3,987 2026-27 player-games). Because both repairs were outcome-guided after inspecting holdout failures, and because MOD-28's bias pass relies on in-holdout causal adaptation (its static form still fails at -1.39pp), this window is permanently developed-on. Permitted remaining role: Usable strictly as a paired-control development witness, never as an untouched certification holdout. Critical overlap warning for MOD-49: MOD-49's declared frozen holdout (2026-02-01 to 2026-04-13) sits inside the 2025-26 season already graded by MOD-14 and MOD-28. While MOD-49 may use that window once as an offline paired-control comparison against the reproduced incumbent, it cannot be treated as a virgin holdout; certification for any steals model (MOD-28 or MOD-49) still requires untouched post-freeze forward confirmation.
2. Multiplicity assessment on MOD-14's blend witness (c* = 0.26, P = 1.000, n = 17,969): No disqualifying penalty owed on MOD-14. Thresholds were fixed in advance by RUL-20261201-B; MOD-14 ran one pre-set ablation (opponent-TOV, adopted on first test at gamma = 0.76), profiled alpha across 9 values strictly on the fit window, and evaluated 3 probability forms (raw, main calibrated, shipped) on a single holdout look. The blend-witness signal is overwhelmingly strong: P(c* > 0) = 1.000 over 1,000 game-cluster resamples in MOD-14, independently reproduced and parent-verified in OPS-39 (n = 37,386, best w = 0.30, gain +0.00175, 95% CI [+0.00117, +0.00233], z ~= 5.9). Even applying a conservative Bonferroni penalty across M = 6 family tests (z >= 2.64), MOD-14's blend signal clears by more than 2x. For MOD-28 (noted ahead of its review): MOD-28's undisclosed (s_max, k, alpha) grid search plus second-look tuning on the spent holdout limits MOD-28 to DEV-PROVISIONAL status until cleared on untouched forward data.
3. Seal directive: Do not retroactively label 2024-10-01..2025-26 (or MOD-28's 3,987 early 2026-27 rows) as sealed; they are spent. Seal all untouched 2026-27 NBA games after MOD-28's Dec 3 trunk cutoff as the forward certification window for the steals lineage. No tuning or peeking at 2026-27 steals outcomes is permitted until a frozen candidate (MOD-28 or MOD-49) commits its code, full variant ledger, and pre-written keep rule (Comb Borrow 3) before scoring.

## Question 4: Does the Dispersion Floor (IQR >= 0.14) Stand as a Hard Bar?

Ruling: KEEP MOD-14's dispersion audit FAIL (0.134 vs 0.14) on the MOD-14 historical row as graded (with a one-clause design-input footnote), and RETIRE IQR >= 0.14 as a hard pass/kill bar for all future steals builds (MOD-28 review, MOD-49), replacing it with a non-degeneracy floor plus Comb Borrow 2's variance-ratio diagnostic.

Why MOD-14's FAIL stays on the historical row: Pre-registered bars are never relaxed retroactively to turn a PARTIAL into a PASS. MOD-14 missed 0.14 by 0.006 across every variant (0.136 raw, 0.132 main calibrated, 0.134 shipped), and recording that miss honestly is the whole point of pre-registration. Add one parenthetical footnote to the row: (floor derived from Market 6's alpha=0.14 guess, which fit likelihood rejected by 82 LL points in favor of alpha=0.025).

Why IQR >= 0.14 is retired going forward:
1. Invalid underlying premise: Amendment 1 picked 0.14 to block flat priors from faking a 1.07 slope, calibrated against a guessed alpha = 0.14. The fit-window likelihood rejected alpha = 0.14 by 82 log-likelihood points (-57,190.8 at alpha = 0.025 vs -57,273.2 at alpha = 0.14), proving steals counts are near-Poisson (kappa = 1.102) with optimal heavy empirical-Bayes shrinkage (s = 0.500, five folds 0.495 to 0.515).
2. Perverse engineering incentive: On a low-mean (r_pop = 1.10/36), high-noise count stat, enforcing an arbitrary 0.14 IQR floor punishes statistically optimal shrinkage and pushes builders to under-shrink small-sample players to chase a 0.006 cosmetic threshold (exactly the tension highlighted by Comb Borrow 1).
3. Superior anti-flat-prior guards already exist: Beating the flat-prior baseline on paired LL (+0.0248 +/- 0.0015 in MOD-14) and earning a significant positive blend weight into closing consensus (c* = 0.26, P = 1.000; OPS-39 +0.00175) make it mathematically impossible for a flat prior to pass.

Replacement rule for future steals reviews (MOD-28, MOD-49):
1. Anti-collapse sanity floor only: Require paired LL improvement over the flat-prior baseline >= +0.015 AND IQR(p at L = 0.5) >= 0.10.
2. Comb Borrow Routing: Borrow 2 (single-game variance-to-mean ratio on fit window, rotation players >= 15 games and >= 15 mpg): ADOPT AS A ONE-QUERY DIAGNOSTIC before MOD-49's heavy phase to corroborate the near-Poisson (~1.06) regime and alpha = 0.025. Zero model change. Borrow 3 (pre-written keep rule, dual game-day AND player-clustered SEs, >= 15 distinct days at shadow/liquidity witness): ADOPT AS MANDATORY PROCESS for all future steals grades. Borrow 1 (role-tier CRPS shrinkage): DEFER / DO NOT QUEUE on MOD-14 or MOD-28 (expected null after 30 games; cannot fix priced slope or level drift).

## Question 5: The Channel Split (Declared Deviation)

Ruling: ACCEPT the declared deviation as final for MOD-14 (total-rate model; bad-pass / lost-ball channel split deferred). It does NOT keep MOD-14 open.

Basis:
1. The blocker is a verified upstream data-layer gap (12,276 bad-pass + 7,273 lost-ball = 19,549 steals in 2024 PBP, but 0% ID overlap between ESPN PBP athlete/game IDs and DUCK-02 person_id / game_id, and no channel split in priors_v2), disclosed transparently in MOD-14's BUILD-REPORT.md.
2. Even without the channel split, MOD-14 established a real total-rate signal (+0.0248 paired LL over flat prior, leak-safe opponent-TOV context gamma = 0.76 winning at every line, and blend witness c* = 0.26, P = 1.000). MOD-28 likewise kept the total-rate formulation.

Routing of the ESPN-to-NBA name bridge: Defer the channel split and ID crosswalk bridge out of MOD-14 to a future data/feature workstream (or a post-heavy-phase MOD-49 upgrade). Hard sequencing gate: Do not spend engineering cycles building the ESPN-to-NBA steals channel bridge until the steals family first passes the unverified Dec 15 Kalshi liquidity gate (confirming executable spread/fee economics justify deeper steals feature work).

## Registry Filing Note

File this ruling at beezy-docs/argon-rulings/2026-12-28-mod14-nba-steals-NEON-RULING.md, apply the Question 1 hygiene updates to the MOD-14 row in WORKSTREAMS.md (citing beezy-ops/mod-stl-v1/BUILD-REPORT.md, beezy-docs/research_notes/mod14-comb/REPORT.md, this ruling, OPS-39, MOD-28, and MOD-49, plus the Q4 dispersion-floor footnote and BUILD-REPORT.md cold-bias erratum), and close MOD-14 cleanly as PARTIAL / CLOSED-HISTORICAL-V1.
