Provenance: Gemini web UI, 'Neon Consult Pack' conversation, model Neon High, thinking level High, 'Beezy.FYI' NotebookLM notebook listed under Notebooks in the sidebar; consult run Dec 28, 2026, 10:24-10:28 CT; pack: beezy-docs/retro/neon-queue/2026-12-27-mod33-neon-pack.md. The model selector stayed on Neon High through the final answer; no drift.

---

Neon Design Review Ruling: MOD-33 (mod-nfl-drive-v2, NFL Drive-Level Game Simulator v2 Refinement)

Date: December 28, 2026

Registry target: MOD-33 (mod-nfl-drive-v2 / MOD-NFL-DRIVE-v2; listed OWED-BOTH on Dec 18, 2026 in FRAMEWORK-BACKFILL-2026-12-18.md; comb landed Dec 27 on beezy-ops/sonnet-comb-mod33 at beezy-docs/research_notes/mod33-comb/REPORT.md, verdict "Pass on adoption. Borrow ideas (two primary, two minor). Nothing found beats what we run."; Neon design review ruled here)

Record scope: Ruled solely on the MOD-33 consult pack (Parts 1-5), beezy-docs/WORKSTREAMS.md lines 576-577 (MOD-32 and MOD-33 rows), mod33-comb/REPORT.md, the preservation branch metadata (origin/preserve/mod33-drive-sim-v2-20261207, commit 0af6d9c5, PR #402), and the contextual git analyses cited in Fact 5 (contest_sportsbook_experiments_2026-11-17.md section 3; nfl_drive_simulator_2026-11-05.md). Because nfl-drive-sim-v2/PREREG-AMENDMENT.md, BUILD-REPORT.md, decision.tsv, nfl-drive-sim/PREREG.md, BUILD-REPORT.md, outputs/kill_ledger_row.json, and RUL-20261203-C are not on git, all lane-level metrics from the registry rows are carried as REGISTRY-ATTESTED / OFF-GIT PENDING COMMIT, incorporating the MOD-32 Neon ruling (2026-12-28-mod32-nfl-drive-sim-v1-NEON-RULING.md) by reference where MOD-33 inherits v1 bars verbatim.

What this ruling unblocks: Closes the owed OWED-NEON half of MOD-33's framework gate (closing OWED-BOTH once both mod33-comb/REPORT.md and this ruling file are cited on line 577), records the final disposition of built v2, overturns "blend met", defines the exact governing bar contract and VM commit prerequisites for the next version (v3), and sets the pre-registered settling test for the play-level two-minute endgame submodel (B2).

Non-authorization notice: Nothing in this ruling authorizes a serving change, wiring, flag flip, deploy, scheduler change, order, adoption of public repo code, external repo contact, loosening/rewording of any bar, ruling on the NFL spread ladder / exact-strike key-number spec / RFQ (ruled Dec 27), ruling on NBA/NHL/MLB lanes, or reopening of MOD-32. MOD-33 remains unserved and unwired.

Question 1: Governing Bars, Kill Lines, Pass-Earn Prongs, and Required VM Excerpts

Ruling: Keep all inherited bars and kill lines strictly unmoved for the next version (v3). Separate them cleanly into Kill Lines (stop-ship floor), the 4 Offline Pass-Earn Prongs (shadow/forward-gate eligibility), the Mandatory Sealed Forward Executable Gate (live serving eligibility), and Non-Gating References. On MOD-33's recorded numbers, v2 breached TWO kill lines (margin RMSE 13.289 > 13.10; OT miss +6.40pp > 2.0pp) and failed ALL 4 of 4 pass-earn prongs once the invalid "blend met" credit is overturned (per MOD-32 Question 4). Kill lines ALWAYS bind on the statistical verdict; "refinement over closure" overrides operational abandonment only, and is now capped at ONE structural rebuild pass (v3 play-level endgame) before automatic closure.

(a) Classification of Statistics: Kill Lines vs. Pass-Earn Prongs vs. References

Kill Lines (statistical stop-ship floor) — Margin RMSE <= 13.10 (kill at 13.10): MOD-33 (v2) 13.289 pooled (13.319 paired 21-24) — BREACHED (exact clause unverified off-git)
Kill Lines — OT rate miss <= 2.0pp: 12.58% vs 6.18% (+6.40pp) — BREACHED
Kill Lines — Total RMSE <= 13.55: 13.475 (unmoved) — UNDER KILL LINE
Kill Lines — Kill 4: alt-rung uplift sanity check: MOD-32: 11/12 not hit; MOD-33: off-git — UNVERIFIED ON v2 (Gaussian benchmark only)
Pass-Earn Prong 1: Accuracy — Margin RMSE <= 12.95; Total RMSE <= 13.40; SD ratio pass: 13.289 / 13.475 / 0.689 (pass) — FAIL
Pass-Earn Prong 2: Shape — exact-3 in [12.6%, 16.6%]; exact-7 within +/-2pp; OT miss <= 2.0pp; drives/game; final-2:00 pts: 12.06% / -1.89pp / +6.40pp / met / low both halves — FAIL
Pass-Earn Prong 3: Calibration — Tier-2 per market (ECE < 0.022, slope [0.80, 1.15], |bias| <= 1.5pp) — FAIL
Pass-Earn Prong 4: Blend — Out-of-fold paired LL uplift 95% LB > 0 vs real de-vigged market prices: v1 ML w* = 0.00; spread/total degenerate ~0.5 baseline; v2 numbers off-git — FAIL / INVALID (overturns "blend met")
Track B (Separate): WP Leg (a) — WP LL <= 0.5100 AND mid-decile wobble <= 3.0pp: LL 0.4884 (PASS); wobble 6.88pp (FAIL) — FAIL (parked until B2; Q6)
Live Serving Gate — Executable-line forward gate (sealed post-freeze, real takeable prices): Never reached — NOT RUN
References & Diagnostics (non-gating) — Kalman 13.27 (margin RMSE); nflverse 0.5000 (WP LL); P3/P2 (3.55); SD ratio (0.689); drives/game; generalized-normal beta 1.60: 13.289 still trails Kalman 13.27; WP beats nflverse 0.5000 — DIAGNOSTIC ONLY

(b) Governing Bar Contract for Next Version (v3)

v3 is graded against the exact unmoved table above: zero kill lines breached, all 4 offline pass-earn prongs cleared on real comparators (with multiplicity control on 2021-2025 for dev gating), followed by one-shot clearance on a sealed post-freeze window (Question 4) before any serving-candidacy claim.

(c) Reconciling Crossed Kill Lines with "Refinement Over Closure"

Record both transparently: Never let "in refinement" erase a breached kill line. MOD-33 must read BELOW BAR / RULING-KILL TRIGGERED (OVERRIDDEN FOR ONE STRUCTURAL REFINEMENT PASS) on both the registry row and kill_ledger_row.json.

Anti-zombie cap on "refinement over closure": The Dec 3 owner posture authorized structural refinement because v1/v2 isolated a genuine architectural ceiling (drive atomicity vs. play-level two-minute endgame). Bind a single-pass stop-rule on v3: if the play-level two-minute submodel (B2) fails its settling bar (Question 2), the NFL drive-simulator lane closes automatically as KILLED / ARCHIVED with no further refinement unless a new owner-signed charter is written.

Exact Verbatim Excerpts Required from the VM (Mandatory Before v3 Preregistration)

Because the governing source documents are absent from git, Iggy must paste (and commit to git under a tracked docs/research path) the exact verbatim sections containing:

1. From RUL-20261203-C and nfl-drive-sim/PREREG.md: the exact definitions and numbering of Hard Bars 1, 2, and 3, the exact 4 Pass-Earn Prongs, and the exact clause wording and logical operator (AND vs. OR) of Kills 1, 2, 3, and 4 (specifically clarifying "kill at 13.10").

2. From nfl-drive-sim/PREREG.md: the SD ratio threshold, final-2:00 points bar, executable-line forward gate bar, and the 6 dated build deviations.

3. From nfl-drive-sim-v2/PREREG-AMENDMENT.md, BUILD-REPORT.md, and decision.tsv: the full 6-item refinement plan, the three Tier-2 calibration criteria and exact v2 spread/ML/total ECE/slope/bias and blend numbers, the exact substantive bin cutoff behind 6.88pp, and the complete row count and contents of decision.tsv.

Question 2: Is the Play-Level Two-Minute Submodel (B2) the Right Next Step, and What Is Its Settling Bar?

Ruling: YES. The play-level two-minute endgame submodel (B2, hierarchical play-level back-off tables fit strictly on prior seasons) is the right sole primary next step (Step 1), ahead of any post-hoc PMF patch (B1, prohibited here per Question 3) or minor strength tweaks (B3/B4). MOD-33 conclusively proved that drive-atomic state variables cannot move the +6.40pp OT miss (strength fix < 0.1pp; Fix 3 response-possession state = 0.08pp).

1. Scope and sequencing of v3:

Step 1 (Primary, mandatory): Implement B2 (hierarchical play-level back-off tables for final 2:00 of each half and overtime: snaps, clock runoff, timeouts, spikes, field-goal range, and late-game 4th-down decisions, built strictly from prior seasons < t per fold with explicit minimum play counts per back-off level). Do NOT bundle B3 (long-window QB ridge), B4 (Q4 garbage-time filter + points-per-drive channel), or B1 (margin reweighting) into Step 1.

Mandatory immediate hygiene: Implement B5 (standard-deviation contract unit test: *_sd is always a true SD; heavy-tailed scale uses sd * sqrt((df - 2) / df)), plus MOD-32 Comb Borrows 3 and 4 (internal-bank conditional OT table by 2:00 game state and half; drive-level MAE/RMSE diagnostics by half) so early-game vs. final-2:00 errors are cleanly separated.

Conditional Step 2 (ONLY if Step 1 passes its settling bar below): Only after B2 clears the 2.0pp OT kill line may B4 (competitive-play Q4 filter / points-per-drive channel) and/or MOD-32 Borrow 1 (causal per-season league scoring re-anchor) be tested as a clean, preregistered follow-on ablation if total RMSE still sits above 13.40 or margin RMSE above 12.95. Defer B3 (low expected value).

2. Pre-registered settling test for B2 (Step 1):

Two-stage evaluation:

a. Standalone replay verification: Replay actual final-2:00 and overtime game states from 2021-2025 using strictly prior-season back-off tables to confirm the submodel reproduces conditional scoring and tie-resolution dynamics in isolation.

b. End-to-end game-engine grade: Embed B2 into the full 20,000-sim/game engine on 2021-2025 (1,359 games, paired against v2 raw on identical games with week-clustered bootstrap and multiplicity-adjusted alpha per Question 4), followed by one-shot verification on the untouched sealed window (Question 4).

Required pass bars (ALL four must clear on 2021-2025 dev gate before advancing to the sealed window):

a. OT rate miss <= 2.0pp end-to-end (closing at least 4.40pp of the +6.40pp miss, bringing simulated OT from 12.58% into [4.18%, 8.18%] against 6.18% actual).

b. Final-2:00 points per half (Q2 and Q4): Eliminates >= 50% of v2's final-2:00 scoring deficit in both halves, with week-clustered paired improvement CI strictly excluding zero.

c. Key-number shape & PMF integrity: P(|margin| = 3) enters [12.6%, 16.6%] (from 12.06%) while exact-7 remains inside +/-2.0pp, AND paired full-integer margin PMF log score does not regress vs. v2 raw.

d. Non-regression on accuracy: margin RMSE does not regress worse than 13.289 and total RMSE moves strictly downward toward 13.40 (no regression worse than 13.475).

Diagnostic only (not a pass bar): Log simulated vs. internal-bank actual OT first-possession win rate (do NOT target the unverified external 59.3% claim, and explicitly exclude any 2025 OT-rule-era claim due to insufficient sample power).

What counts as a NULL / STOP: If end-to-end OT miss remains > 2.0pp, OR final-2:00 points fail to close past noise in either half, OR margin/total RMSE regresses significantly. A null on B2 triggers the Question 1 stop-rule rather than permitting a B1 post-hoc mask.

Question 3: Admissibility of a Post-Hoc Per-Integer Margin Layer (B1)

Ruling: NOT ADMISSIBLE during Step 1 and NEVER admissible to "pass" the structural shape prong. B1 (40-integer observed/expected credibility reweighting) is PROHIBITED as a substitute for B2. It is permitted ONLY as a strictly secondary, post-B2 calibration experiment if B2 first clears the 2.0pp OT kill line and final-2:00 scoring test, leaving at most a narrow residual integer-mass gap. Paired margin PMF log score is a NECESSARY guard against overfitting, but NOT sufficient on its own.

1. Why B1 fails as a shape-prong pass or B2 alternative:

Masks the cause: As the comb itself warns, B1 patches static margin weights after the game ends. It leaves the +6.40pp excess OT rate, missing final-2:00 points, under-dispersed totals, and 6.88pp WP wobble untouched. Credit for "shape passed" requires the generative physics to produce football endings, not an after-the-fact lookup multiplier.

High overfitting risk backed by a prior repo null: In contest_sportsbook_experiments_2026-11-17.md (943 games, 60/40 split, 2 variant choices), even a tightly shrunk 2-integer (3 and 7) adjustment on a line-anchored normal returned a null (+0.0012 LL, 95% CI [-0.0012, +0.0035]). Fitting 40 integer ratios on ~270 games/season carries far worse variance.

2. Conditions if B1 is ever tested after B2 passes (all three guards mandatory):

Guard 1 (Strict causal + parsimonious shrinkage): Fit strictly on prior seasons < t per fold, holding moneyline win probability fixed; restrict free mass adjustments to football key numbers (or enforce heavy empirical-Bayes shrinkage toward 1.0 so non-key integers cannot absorb noise).

Guard 2 (Paired margin PMF log score - necessary, not sufficient): Full-integer out-of-fold margin PMF log score must beat raw B2 with a week-clustered bootstrap 95% LB > 0 (multiplicity-adjusted on 2021-2025).

Guard 3 (Downstream market pricing non-degradation): Spread ECE (post-Platt) and real-price alt-rung log loss (when posted alt prices exist) must NOT worsen. Even if all three guards pass, label B1 transparently as a post-hoc calibration layer, never as a generative shape fix.

Question 4: Holdout Status of 2021-2025, Sealed Window Selection, and Multiplicity Treatment

Ruling: NO. 2021-2025 (1,359 games) is NO LONGER an untouched grade; it is PERMANENTLY SPENT for certification and serves strictly as an unsealed internal development/ablation bench. No sealed holdout or vault currently exists on this lane. v3 may use 2021-2025 ONLY for multiplicity-adjusted dev gating (after committing decision.tsv to establish exact M), and MUST be verified on a strictly untouched sealed window (2026 regular season as an offline one-shot structural check if untouched, plus a strictly post-freeze forward executable window for serving candidacy).

1. Multiplicity accounting and required penalty on 2021-2025:

Known minimum variants already scored on 2021-2025: MOD-32 (1 base build + 6 unread deviations) + MOD-33 (2 kept + 5 reverted = 7 named variants) + unread decision.tsv hillclimb rows + 2020 strength-layer tuning grid. True cumulative count M is unproven on git and is at least M >= 8.

Precondition: Commit nfl-drive-sim-v2/decision.tsv to git before running v3 so exact cumulative M is on record.

Dev-gating multiplicity rule on 2021-2025: Every paired improvement claim (B2 vs. v2 raw, or any conditional Step 2 ablation) must use week-clustered bootstrap clearing a Holm/Bonferroni familywise correction across cumulative M variants (with M_floor >= 10 entering v3, requiring two-sided alpha <= 0.005 / one-sided <= 0.0025, z >= 2.81 on paired gains). Even clearing this bar on 2021-2025 authorizes only unlocking the sealed window, NEVER serving candidacy.

2. Sealed holdout and forward window design (given current date Dec 28, 2026):

Tier A - Untouched 2026 regular season (conditional offline structural check ONLY): Note that docs/analysis/nfl_drive_simulator_2026-11-05.md (nfl/sim) already read 2026 Weeks 1-8 on a separate engine. Provided zero 2026 games were touched in MOD-32/MOD-33 fitting or diagnostics, the completed 2026 regular season (~272 games) may be locked via git-ancestry preregistration (MOD-32 Borrow 5) as a one-shot offline generalization check for v3 (shape, OT rate, RMSE, calibration). Because ~272 games has wide sampling uncertainty on rare events (OT rate SE ~1.5pp) and lacks a pre-registered forward price tape, 2026 can falsify/kill v3 but cannot certify live serving candidacy.

Tier B - Sealed post-freeze forward executable window (MANDATORY for serving candidacy): Strictly untouched post-freeze NFL games (postseason 2026 / 2027 regular season forward bank) with timestamped takeable prices (Track A) and live drive-boundary snapshots (Track B), zero post-hoc parameter or Platt refits, graded once under a git-ancestry-locked preregistration.

Question 5: Per-Market Calibration Prong (Totals Degeneracy & Spread "2 of 3 Criteria")

Ruling: Do NOT excuse or silently drop totals calibration while the lane claims full-game (margin + total) pricing; totals slope 0.074 reflects a genuine lack of predictive totals signal, NOT merely a grading artifact. Either (a) keep totals inside the pass-earn gate and evaluate it properly on real juiced closing prices + multi-rung total shifts (L +/- 3.5, +/- 7), OR (b) formally narrow the lane's serving scope to sides-only (ML / spread) and demote totals to a structural diagnostic. On spread ("2 of 3 criteria"), ECE 0.031 vs 0.022 IS the single missed criterion (out of slope, bias, and ECE), pending commit verification of spread |bias| in BUILD-REPORT.md.

1. Why totals calibration (slope 0.074) cannot be waived:

A conditional over/under probability at the closing total line becomes "near-degenerate" (clustered tightly around a single probability) precisely because the simulator adds almost zero cross-game discrimination relative to the market total (total RMSE 13.475 fails 13.40, v1 total w* = 0.08 against a coin flip, ~2 pts/game under-scoring bias). Calling a market "uncalibratable" is an admission that the model is untradable on main totals.

Binding grading protocol for totals:

Option 1 (Full-game lane, default): Totals remains an active failed prong (disqualified from serving). Grade totals on BOTH: (i) main-line real juiced closing prices (reporting mean total bias in points, total RMSE <= 13.40, and real-price Brier/LL skill vs. closing total), and (ii) multi-rung total calibration across shifted thresholds L_close + {-7, -3.5, 0, +3.5, +7} (where true over/under probabilities span ~0.25 to ~0.75, making logistic slope and ECE well-conditioned tests of total-distribution calibration).

Option 2 (Explicit scope narrowing): If the owner formally scopes v3 to sides-only (ML / spread / alt-spreads) and permanently excludes totals from serving candidacy, totals calibration exits the pass-earn gate while total RMSE <= 13.40 and mean total bias stay active as structural diagnostics (ensuring scoring-level bias does not distort margin key numbers).

2. Spread "2 of 3 criteria" (ECE 0.031 vs 0.022, slope 0.987) and ML (slope 0.829):

The three standard Tier-2 calibration criteria are: (1) ECE < 0.022, (2) slope in [0.80, 1.15] (strict lane band [0.88, 1.12]), and (3) |level bias| <= 1.5pp (strict lane band <= 1.25pp).

Because spread passes slope (0.987) and fails ECE (0.031 > 0.022), "2 of 3 criteria" indicates no calibration criterion was missed besides ECE (meaning spread |level bias| passed). Because BUILD-REPORT.md is off-git, Iggy must confirm the exact numeric spread |bias| (and ML ECE / |bias|) upon committing BUILD-REPORT.md.

ML status: ML slope 0.829 clears [0.80, 1.15] (misses [0.88, 1.12]), its ECE and |bias| are off-git, and real-price ML w* was 0.00 in v1 (with v2 w* off-git). Neither spread nor ML clears Tier-2 calibration or real-price blend.

Question 6: Win-Probability Leg (a) - Governing Wobble Statistic and Pursue vs. Park

Ruling: Govern WP wobble by max |mean(y) - mean(wp)| <= 3.0pp across 10 equal-count mid-range decile bins spanning wp in [0.25, 0.75] (consistent with MOD-32 Question 3; if fixed 0.05-wide bins are also reported, enforce a hard n_bin >= 50 substantive minimum count, increase Monte Carlo draws to >= 10,000 per state, and compute game-clustered SEs). Do NOT downgrade the wobble bar to a pooled or weighted average. PARK WP leg (a) completely until the play-level two-minute endgame submodel (B2) exists and clears the 2.0pp OT kill line.

1. Why equal-count mid-deciles (max <= 3.0pp) is the governing bar:

A pooled or weighted average across bins is just ECE, which allows localized mid-game 6-9pp calibration kinks to cancel out across bins. The 3.0pp mid-decile wobble bar exists specifically to bound worst-case localized mid-game distortion where live trading volume concentrates (wp in [0.25, 0.75]).

Partitioning [0.25, 0.75] into 10 equal-count quantile bins (~570 states/bin across 5,707 states) eliminates the 1-state 25.0pp bin artifact cleanly without arbitrary bin-drop thresholds. If fixed 0.05-wide bins are retained alongside deciles for continuity, define "substantive" strictly as n_bin >= 50 states (reporting sparse bins < 50 in a non-gating footnote).

Under both definitions, MOD-33 (6.88pp worst substantive bin vs. 3.0pp) fails by more than 2x.

2. Why WP leg (a) MUST be parked until B2 lands:

MOD-33 already tested post-hoc WP smoothing (WP isotonic) and proved it makes both log loss (0.4884 -> 0.5023) and wobble (6.88pp -> 7.87pp) strictly worse.

Close late-game states (wp in [0.25, 0.75]) are directly corrupted by the +6.40pp excess OT rate and missing final-2:00 scoring. Spending further effort tuning WP on a drive-atomic engine is wasted work; re-grade leg (a) only after B2 passes Step 1.

Question 7: Scope of This Ruling (v2 Disposition vs. v3 Design) and PR #402 Preservation Branch

Ruling: This ruling covers BOTH (1) the final disposition of built MOD-33 (v2) - BELOW BAR / RULING-KILL TRIGGERED (4 OF 4 PASS-EARN PRONGS FAILED; UNSERVED, UNWIRED; KEPT STRENGTH LAYER & NARROWED PLATT RETAINED SOLELY AS RESEARCH BASELINE FOR v3) - AND (2) the gated design and settling contract for v3 (B2 play-level endgame). Leaving v2 unmerged on the preservation branch (PR #402, "preservation only, not a merge candidate") is ACCEPTABLE while v3 is designed, subject to two pre-v3 hygiene gates.

1. Disposition of built MOD-33 (v2):

Kept as research baseline for v3 only (not for serving): Opponent-adjusted EPA/play + success-rate strength layer (margin RMSE 13.354 -> 13.289 pooled, 13.440 -> 13.319 paired 2021-2024; SD ratio 0.689) and per-fold causal Platt on ML/spread (spread ECE 0.061 -> 0.031, slope 1.415 -> 0.987; ML slope 1.376 -> 0.829).

Permanently closed/reverted from v2 (do not re-open): Fix 3 endgame response-possession state (0.08pp move), locked shift+temperature PMF calibration (exact-3 collapsed 11.94% -> 5.94%), temperature-only calibration, all-market Platt, and WP isotonic smoothing (0.5023 LL / 7.87pp wobble).

2. Acceptability and conditions on PR #402 (origin/preserve/mod33-drive-sim-v2-20261207, commit 0af6d9c5):

Acceptable now: Do NOT merge PR #402 into production main. Uncertified, below-bar research code belongs off main.

Two mandatory hygiene gates BEFORE v3 implementation begins (not blocking MOD-33's OWED-BOTH closure today, blocking v3 launch):

a. Close the off-git audit gap: Commit nfl-drive-sim/PREREG.md, BUILD-REPORT.md, outputs/kill_ledger_row.json, nfl-drive-sim-v2/PREREG-AMENDMENT.md, BUILD-REPORT.md, decision.tsv, and RUL-20261203-C into tracked git documentation paths so v3's preregistration has a verifiable git-ancestry chain (MOD-32 Borrow 5).

b. Clean branch hygiene: Resolve the Dec 26 branch divergence (1 local-only vs. 2 remote-only commits on preserve/mod33-drive-sim-v2-20261207) and fork v3 from a clean commit that strips unrelated files (such as deploy/relaunch_mlb_schedulers.py and incidental CLAUDE.md edits).

Off-Git Blanks & Audit Disclosures

Declared off-git blanks (recorded blank, not estimated): nfl-drive-sim-v2/PREREG-AMENDMENT.md, BUILD-REPORT.md (including the 6-item refinement plan), decision.tsv (true cumulative variant count M), nfl-drive-sim/PREREG.md (exact hard bars 1-3, kills 1-4, 6 dated deviations, SD ratio threshold, executable-line bar), BUILD-REPORT.md, outputs/kill_ledger_row.json, RUL-20261203-C (absent from git; beezy-ops/argon-rulings/RUL-20261203-iteration-designs.md has zero NFL content), per-fold 2021-2025 breakdowns, v2 numeric blend weights/uplifts, v2 ML ECE/|bias| and spread |bias|, final-2:00 numeric gaps per half, and checkpointed parquets.

Cross-row minor deltas flagged for reconciliation upon VM commit: v1 vs v2 raw spread ECE (0.062 vs 0.061), total slope (0.016 vs 0.074 despite row calling totals untouched), exact-3 (12.11% v1 vs 12.06% v2 vs 11.94% shift+temp baseline), SD ratio (0.654 vs 0.689), and OT (12.61% vs 12.58%).

Unchecked code/PR state: grade_v2.py and calibration.py leakage/fold logic beyond headers and post-Dec-7 PR #402 state were not inspected; any v3 build must audit fold leakage before unlocking the sealed window.

Registry Filing Note

File this ruling at beezy-docs/argon-rulings/2026-12-28-mod33-nfl-drive-sim-v2-NEON-RULING.md and update MOD-33 in beezy-docs/WORKSTREAMS.md (line 577):

1. Artifact column: nfl-drive-sim-v2/PREREG-AMENDMENT.md [PENDING GIT COMMIT]; nfl-drive-sim-v2/BUILD-REPORT.md [PENDING GIT COMMIT]; nfl-drive-sim-v2/decision.tsv [PENDING GIT COMMIT]; beezy-docs/research_notes/mod33-comb/REPORT.md; beezy-docs/argon-rulings/2026-12-28-mod33-nfl-drive-sim-v2-NEON-RULING.md (preservation ref: PR #402, origin/preserve/mod33-drive-sim-v2-20261207, commit 0af6d9c5, unmerged).

2. Amended headline status: BELOW BAR / RULING-KILL TRIGGERED ON v2 (Dec 3, 2026; Dec 28, 2026 Neon ruling; unserved, unwired, executable-line leg never reached; PR #402 preservation-only acceptable off main). On 2021-2025 walk-forward (1,359 games; OFF-GIT REGISTRY-ATTESTED, permanently SPENT for certification after >= 8 cumulative variants across MOD-32/MOD-33): breaches 2 kill lines (margin RMSE 13.289 vs 12.95 bar, 13.27 Kalman, 13.10 kill; OT 12.58% vs 6.18% actual, +6.40pp > 2.0pp kill; total RMSE 13.475 vs 13.40 bar, under 13.55 kill; exact-3 12.06% vs [12.6%, 16.6%], exact-7 -1.89pp PASS, SD ratio 0.689 PASS) and FAILS 4 OF 4 PASS-EARN PRONGS (overturns "blend met": v1 real-price ML w* = 0.00, spread/total used degenerate ~0.5 baseline; calibration 0 markets clear Tier-2: spread ECE 0.031 vs 0.022 [only missed criterion, slope 0.987], ML slope 0.829, total slope 0.074 not waived while totals in scope). Kept for v3 baseline only: EPA/success-rate strength layer (paired 21-24 margin RMSE 13.440 -> 13.319) + per-fold causal Platt on ML/spread; reverted variants closed permanently. WP leg (a) FAIL & PARKED until B2 lands (LL 0.4884 PASS <= 0.5100; wobble 6.88pp FAIL vs 3.0pp; future wobble governed by 10 equal-count mid-deciles on [0.25, 0.75] or n_bin >= 50, >= 10k sims, game-clustered SEs). Closure overridden by Dec 3 owner posture for ONE final structural rebuild pass (v3 stop-rule): pre-commit all VM artifacts/decision.tsv + RUL-20261203-C and reconcile PR #402 divergence first; Step 1 = B2 play-level two-minute endgame submodel (+ B5 SD contract; settling bar: OT miss <= 2.0pp, >= 50% final-2:00 gap closed both halves, exact-3 in band, no RMSE/PMF regression, week-clustered Holm/Bonferroni on 2021-2025 -> sealed 2026 offline check + sealed post-freeze forward executable window); B1 post-hoc margin PMF reweighting PROHIBITED during Step 1 and disallowed to pass shape; B3/B4 deferred behind B2. Comb PASS (0 repos adopted).

This closes the OWED-BOTH framework backfill gate for MOD-33.
