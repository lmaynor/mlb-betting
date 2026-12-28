Provenance: Gemini web UI, 'Neon Consult Pack' conversation, model Neon High, thinking level High, 'Beezy.FYI' NotebookLM notebook listed under Notebooks in the sidebar; consult run Dec 28, 2026, 10:05-10:10 CT; pack: beezy-docs/retro/neon-queue/2026-12-27-mod30-neon-pack.md. The model selector stayed on Neon High through the final answer; no drift. Transcription note: inline code tokens dropped by the page's text extraction were restored in their obvious positions, and wording was verified against targeted text reads for passages truncated in the page extraction.

---

# Neon Design Review Ruling: MOD-30 (mod-nhl-blk-v2, NHL Player Blocked Shots, v2 Refit)

Date: December 28, 2026

Registry target: MOD-30 (mod-nhl-blk-v2 / MOD-NHL-BLK-v2; listed OWED-BOTH on Dec 18 in beezy-docs/FRAMEWORK-BACKFILL-2026-12-18.md; comb landed on origin/beezy-ops/sonnet-comb-mod30, commit 1b0c8267, beezy-docs/research_notes/mod30-comb/REPORT.md, verdict "Pass. Nothing public beats or even matches what we run for this market."; Neon design review ruled here)

Record scope: Ruled solely on the MOD-30 consult pack (Parts 1-5) and the git-verified artifacts cited therein (beezy-ops/mod-nhl-blk-v2/BUILD-REPORT.md, outputs/metrics.json, outputs/fitted_params.json, outputs/kill_ledger_row.json, beezy-ops/argon-rulings/RUL-20261203-iteration-designs.md Section 1.4, beezy-ops/backtest-program/BACKTEST-REPORT.md, beezy-ops/mod04-a0-exchange-panels-2026-11-25.md, and mod30-comb/REPORT.md).

What this ruling unblocks: Closes the owed Neon design review half of the framework gate for MOD-30 (allowing the row to read OK once the comb and ruling file paths are cited), fixes the governing bar set and verdict wording, records holdout/vault status, establishes MOD-30 as the sole NHL blocked-shots lane of record, and defines the exact weight rule, venue conditions, and forward evidence required before any use beyond shadow.

Non-authorization notice: Nothing in this ruling authorizes a serving change, weight change, flag flip, deploy, scheduler change, order, reopening of NHL-13 (v1) PARTIAL, re-run of the build or fleet backtest, ruling on MOD-29 or MOD-31 or MOD-04 beyond Question 6's lane-of-record disposition, external repo owner contact, copying of unlicensed code, or use of MoneyPuck or other commercial-terms sources. MOD-30 remains unserved and unwired at w_model = 0.00 live.

## Question 1: Governing Bar Set, Evaluation Population, PROMOTE Verdict, and Standalone Quote Claim

RUL-20261203 Section 1.4 governs MOD-30's v2 build contract (paired with RUL-20261201-B Market 12 continuity/liquidity gates and the 3-tier ladder for any live promotion). Both populations matter, with different roles: the full skater population (n = 53,617 across the 0.5 / 1.5 / 2.5 count rungs) governs structural count calibration and split transfer, while the market-priced K >= 3 slice (n = 3,439) governs priced readiness and standalone eligibility. MOD-30's unqualified "PROMOTE, every ruling bar passes" does NOT stand as written; amend it to "CONDITIONAL-PROMOTE TO BLEND-ONLY SHADOW (CALIBRATION TRANSFER & WEIGHT WITNESS PASSED ON REUSED HOLDOUT; ROI & VENUE BARS UNMET)". Strike "shipped probabilities are also the standalone quote" outright.

1. Governing bar set of record:
- Build & refit contract (RUL-20261203 Section 1.4, superseding NHL-13 Market 12's looser ECE < 0.028, slope [0.85, 1.15], and c* >= 0.15):
- Split intercept transfer: |cal_intercept| <= 0.08 logits in both splits (+0.0093 on n = 42,882 2025-26; +0.0146 on n = 10,735 2026-27 partial — PASS).
- Split bias & drift: |bias| <= 1.25pp in both splits (+0.20pp / +0.39pp — PASS) and |bias_split2 - bias_split1| <= 1.00pp (0.19pp — PASS).
- Pooled calibration: ECE < 0.022 (0.0048 — PASS) and slope in [0.88, 1.12] (1.041 — PASS; pooled LL 0.4277, bias +0.24pp; by line -0.72pp at 0.5, +0.66pp at 1.5, +0.78pp at 2.5).
- Blend weight: w >= 0.20 with 95% LB > 0 (c* = 0.35, bootstrap mean 0.353, 95% LB on c* = 0.16, P(c* > 0) = 1.000 on n = 3,439 K >= 3 lines — PASS on weight point/positivity, with uplift CI missing per Question 3).
- Executable ROI/log-growth: positive net executable ROI/log-growth subject to venue liquidity check (UNMET — see Question 2).
- Continuity & liquidity gates retained from RUL-20261201-B Market 12: dispersion IQR at 1.5 >= 0.15 (0.252 — PASS), kappa in [0.90, 1.10] (0.954 — PASS), and the Dec 15 Prop Liquidity Recorder gate on Kalshi (UNVERIFIED / VENUE-BLOCKED).
- Tier-2 promotion ladder (RUL-20261201-models-wiring-calibration): Governs any future move beyond shadow into live weight (n >= 2,000 graded lines, slope [0.80, 1.15], level bias <= 1.5pp, w_model in [0.15, 0.40] with paired uplift 95% LB > 0, and 7 verified Kalshi shadow slates achieving mean CLV >= +1.5c).

2. Resolution of the "All Priced Rungs" population ambiguity: RUL-20261203 Section 1.4's heading ("Holdout Verdict Bars (Same Split / Forward Holdout, All Priced Rungs)") is ambiguous, and the build read "All Priced Rungs" as all three market count rungs (0.5 / 1.5 / 2.5) across the full skater population (n = 53,617 skater-games). Binding split of responsibilities: Accept the n = 53,617 population read for count calibration and cross-split intercept transfer (where two-season sample power matters), and apply the K >= 3 slice (n = 3,439) as the binding frame for priced calibration and standalone execution readiness, where MOD-30 FAILS: shipped on K >= 3 priced (n = 3,439): slope 0.471, ECE 0.0442, bias -3.55pp, LL 0.6960 (vs consensus slope 0.731, ECE 0.0322, bias +2.51pp, LL 0.6906; and 0.0009 worse head-on than v1's shipped 0.6951, even though the blend improved from 0.68958 to 0.68860). Note that even consensus reads slope 0.731 and ECE 0.0322 on this slice, reflecting strong book line-selection conditioning on which skaters get K >= 3 block props posted. That explains the low slope mechanically, but does not excuse standalone quoting.

3. Why "shipped probabilities are also the standalone quote" MUST be struck: Removing v1's mis-transferred post-hoc Beta intercepts (+0.09 to +0.15) and using a single locked-intercept temperature (0.984) did eliminate the raw-vs-calibrated divergence (population raw LL 0.4276 vs shipped 0.4277). However, labeling shipped probabilities "the standalone quote" directly contradicts K >= 3 priced performance (slope 0.471, ECE 0.0442, bias -3.55pp, -0.0054 LL behind consensus) and the Dec 3 fleet backtest's standing verdict ("standalone Tier-2 bars fail on the priced slice, which caps the family at blend-only"). Replacement text: "No raw-vs-calibrated split remains (locked intercept = 0, single temperature 0.984), but shipped probabilities are blend-only shadow inputs, not a standalone quote."

4. Sealed holdout / vault check (tied to Question 5): No sealed holdout or vault exists for NHL blocked shots. The >= 2025-10-01 holdout (n = 53,617; n = 3,439 K >= 3) is unsealed and has been read by both NHL-13 (v1) and MOD-30 (v2).

## Question 2: Admissibility of Fair-Odds ROI and Required Real-Price Standard

Ruling: NO. Gross fair-odds ROI (+4.61% per unit, +0.00070 log-growth at 2% fractional staking, n = 3,439, 18.8% overs) is NOT an admissible pass of "positive net executable ROI/log-growth". The ROI bar currently reads UNMET / BENCHMARK-ONLY. MOD-30 MUST be graded at real takeable book/exchange prices net of vig and fees before the ROI bar can read as met.

1. Why fair-odds ROI fails the bar definition: BUILD-REPORT.md Deviation 2 explicitly discloses that the frame carries no book prices, vig, or fees. In thin niche markets, book vig (typically 5% to 9% round-trip) or exchange bid-ask spread plus fees routinely exceeds a +4.61% gross fair-odds benchmark. Under flat staking at consensus fair odds, model-alone ROI and convex-blend ROI are algebraically identical, so +4.61% does not even test the blend. The only real-book-price evidence on git is NHL-13 (v1) in the Dec 3 fleet backtest: K >= 3 best price +0.70% (95% CI [-4.31%, +5.36%]), median book -2.89% ([-7.74%, +1.62%]); full frame best +2.29% ([-2.31%, +6.75%]), median -0.87% ([-5.34%, +3.45%]). Every interval crosses zero and both median-book point estimates are negative. No real-price grade of v2 exists on git.

2. Required price basis and fire rule when real-price grading is run (precondition before any use beyond shadow):
- Target probability graded: The blend probability p_blend(w) (Question 3), NOT raw model-alone.
- Primary price basis: Real timestamped takeable best-available price on the target execution venue(s), with median-book ROI reported as a required sensitivity.
- Fire rule: Pre-register a concrete executable fire rule before running (matching the fleet taker standard: p in [0.15, 0.85] and net_edge >= +0.025 after fees/vig, or strict venue fee-adjusted EV threshold), enforce Comb Borrow 3 (one distinct wager per (event, player, line, side), never double-counting multiple books' quotes), and report game-date-clustered (and player-clustered) 95% CIs on ROI and log-growth.
- Pass condition: Positive net executable ROI and positive fractional-Kelly log-growth on the primary takeable-price basis, with 95% LB > 0 on both.

## Question 3: Weight Rule for Blend-Only Shadow, Blend Space, and Uplift Interval Requirement

Ruling: Retire "~c* weight" (0.35). Set the conservative shadow-logging blend weight at w_shadow = 0.20 (anchored to Section 1.4's 0.20 floor and just above c*'s 0.16 bootstrap 95% LB, cleanly inside Tier 2's [0.15, 0.40] band) in logit space (log-odds), while keeping w_model = 0.00 live. A paired out-of-fold log-loss uplift 95% CI strictly above zero for w_shadow = 0.20 IS REQUIRED before locking any live weight (or claiming Tier-2 blend uplift clearance).

1. Why point c* = 0.35 is NOT the weight rule: c* = 0.35 (bootstrap mean 0.353) is an in-sample optimum fit on the same 3,439 K >= 3 lines reused from v1 (c* = 0.31), where MOD-30 trails consensus head-on by 0.0054 LL (0.6960 vs 0.6906). On v1, the fleet backtest's logit-space blend uplift had a negative 95% lower bound on K >= 3 (+0.00105, LB = -0.00051 at w = 0.30) and only cleared zero on the full frame at w = 0.40 (+0.00252, LB = +0.00046). Point c* over-weights an unverified blend. Ruled shadow weight: Fix w_shadow = 0.20 for shadow logging (with w = 0.16 logged optionally as a lower-bound reference), subject to w_model = 0.00 live.

2. Blend space: Standardize on logit-space (log-odds) pooling (logit(p_blend) = (1 - w) * logit(p_consensus) + w * logit(p_model)), matching the fleet backtest (OPS-39) and cross-family desk standard, while reporting probability-space c* as a parity check. Because MOD-30's git record reports probability-space c* = 0.35 only, logit-space parity must be checked before locking any production weight.

3. Requirement for a paired log-loss uplift interval: REQUIRED. The row's "95% LB 0.16" is a lower bound on the weight c*, NOT an interval on the paired log-loss gain over consensus (0.69063 - 0.68860 = +0.00203 is a point subtraction with no SE on git, whereas MOD-31 reported a paired uplift CI). Before naming any permanent or live weight above 0.00, compute out-of-fold / walk-forward paired LL(p_consensus) - LL(p_blend(w)) at the fixed pre-registered weight w = 0.20 with dual game-date-clustered and player-clustered bootstrap (reporting the wider SE), verifying 95% LB > 0 on both the banked K >= 3 frame (as an offline sanity check) and the untouched forward window (Question 5).

## Question 4: Venue Liquidity Check for an Unlisted Market, Recreational Books, and Utility of Shadow

Ruling: The venue liquidity check applies strictly to an executable exchange venue (Kalshi per Market 12, or Novig / ProphetX if verified live). Recreational books (DraftKings at 88.9% prop-day coverage) are OUT OF SCOPE for the automated exchange desk. Because NO exchange is verified to list NHL blocked shots, MOD-30 is VENUE-BLOCKED / HARD-HELD AT w = 0.00 LIVE indefinitely.

1. What "venue liquidity check" means here: On the Nov 25 exchange panel audit (beezy-ops/mod04-a0-exchange-panels-2026-11-25.md), Kalshi KXNHLBLK returned not_found, Novig posted 0.0% of 6,124 BettingPros prop-days (and no blocked-shots type in its catalog), and ProphetX was unverified with no blocked-shots market seen in the sampled event. An unlisted series automatically fails the venue liquidity gate (not_found / zero depth). Live execution cannot be unblocked unless a fresh live venue probe confirms an active series with spread < 65% of median model edge, plus >= 30 banked executable snapshots with spread <= 4c and depth >= $10.

2. Scope of recreational books: OUT OF SCOPE for the exchange taker/maker desk. DraftKings (88.9% prop-day coverage) may be used as a historical/forward price-panel benchmark (for devigged consensus and real-book ROI verification under Question 2), NOT as an authorized automated execution venue. Targeting recreational books for live wagering or SGP legs would require a separate explicit owner authorization accounting for vig, line limits, and account-limiting risk.

3. Legitimate uses of a blend-only shadow while no exchange qualifies (zero capital, low maintenance):
- Passive forward certification bank: Accrue untouched post-Dec-2026 priced consensus and real-book open/close snapshots so that if an exchange launches NHL blocked shots later, a pre-registered forward record already exists.
- Cross-season drift monitoring: Test whether the locked-intercept + rolling 30-day league ratio + shrunk arena offset (k = 30) maintains |bias| <= 1.25pp and drift <= 1.00pp on an unseen NHL season without Beta recalibration.
- Candidate upstream team-sum signal: Only as an offline research input for MOD-NHL-SV-v1.1 (gated separately per Question 6).
If ongoing shadow desk compute/maintenance costs exceed the value of those three measurement uses while zero exchanges list the market, park MOD-30 in cold archive status rather than keeping active shadow desk overhead running.

## Question 5: Holdout Reuse, Forward Evidence Requirement, and Comb Borrows (Items 1 to 5)

Ruling: The >= 2025-10-01 holdout (n = 53,617 skater-games; n = 3,439 K >= 3 priced lines) is SPENT for certification. MOD-30's PROMOTE stands ONLY as an offline CONDITIONAL SHADOW-ELIGIBLE BUILD; a fresh, untouched post-freeze forward window is MANDATORY before any live weight or full Tier-2 certification. Zero comb borrows block closing MOD-30's framework gate, while Borrows 2, 3, and 4 are mandatory preconditions before any forward promotion or live weight.

1. Why the >= 2025-10-01 holdout is spent (multiplicity & reuse audit): NHL-13 (v1) was graded and diagnosed on >= 2025-10-01 (n = 53,617 population; the exact same 3,439 calendar-2026 K >= 3 priced lines where v1 scored c* = 0.31). RUL-20261203 Section 1.4 was written on Dec 3 after v1's Dec 2 grade was read, prescribing the two fixes (locked intercept = 0 + rolling 30-day league ratio / k = 30 arena offset) and setting bars (ECE < 0.022, c* >= 0.20) with v1's metrics (ECE 0.0160, c* = 0.31) already known. MOD-30 (v2) then graded 1 built architecture (main and ctx coincided at gamma = 0.0, PK multiplier 1.5, alpha 0.15, s 1.0, temperature 0.984; build.log off-git) as a second pass on the identical holdout rows. Moreover, because v1's raw model already transferred (raw intercepts -0.004 / -0.015, raw biases +0.24pp / +0.64pp), most of v2's calibration recovery came from removing v1's mis-transferred Beta intercepts rather than from new signal. Sealed-vault status: No sealed vault exists for NHL blocked shots. Declare >= 2025-10-01 through Dec 3, 2026 permanently spent for certification.

2. Fresh forward window required before ANY use beyond shadow:
- Window: Strictly untouched post-freeze regular-season NHL games (dates strictly after the preregistration commit; remainder of 2026-27 regular season, extending into 2027-28 if sample floors are not met).
- Sample floors & pass conditions:
  - Population transfer check: >= 10,000 untouched skater-games (exp. TOI >= 12), holding |cal_intercept| <= 0.08, |bias| <= 1.25pp, ECE < 0.022, slope in [0.88, 1.12].
  - Priced blend & real-price ROI check: Minimum n >= 1,000 distinct untouched K >= 3 priced lines across >= 30 distinct NHL game-dates (enforcing one distinct wager per (event, player, line, side)), clearing:
    a. Out-of-fold logit-space blend LL uplift over consensus at fixed pre-registered weight w = 0.20 with dual game-date and player clustered 95% LB > 0.
    b. Positive net executable ROI and positive fractional-Kelly log-growth at real takeable prices net of vig/fees (Question 2).
    c. If an exchange lists NHL blocked shots: Tier-2's >= 7 verified exchange shadow slates with mean CLV >= +1.5c plus the Question 4 venue liquidity check.

3. Disposition of the Comb Borrows (Items 1 to 5; 0 new model variants; zero pre-closure blockers on MOD-30):
- Borrow 2 (Pre-register the forward test: direction, sample floor sized conservatively, decision date, clustering unit, and pass condition; state how many variants were tried): MANDATORY PRECONDITION before any forward window opens.
- Borrow 3 (One wager = one distinct (event, player, line, side) bet assertion + distinct-wager n beside ROI): MANDATORY PRECONDITION for any real-price or forward ROI grade.
- Borrow 4 (Overconfidence-on-selected-bets diagnostic: realized-vs-claimed edge-bucket table + disagreement coefficient and interval): MANDATORY PRECONDITION before any live promotion; run on the banked 3,439 K >= 3 rows (when VM parquets are next opened) and the forward window; a downward-sloping ROI-by-edge curve contradicts the promotion reasoning.
- Borrow 5 (Pre/post row-count reconciliation on bank appends + backtest header printing exact rows read): ADOPT AS PROGRAM STANDARD (audit hygiene; relevant given 454 alias-map recoveries and 1,426 unmatched rungs in v1/v2).
- Borrow 1 (Composition-matched placebo on the 3,439 K >= 3 priced lines, game-date-clustered bootstrap): RECOMMENDED OFFLINE DIAGNOSTIC before spending engineering on forward execution; tests whether MOD-30's heavy 81.2% under / 18.8% over fire split is genuine player-selection skill rather than blind-under line-setting bias. Operationally: for each selected wager, draw one unselected rung from the same (event, book, snapshot), match against an unselected skater at the same (event, book, snapshot, line).

## Question 6: Lane of Record (MOD-30 vs. MOD-04 Cluster (a)) and Dual Use in MOD-NHL-SV-v1.1

Ruling: Designate MOD-30 as the SOLE LANE OF RECORD for NHL player blocked shots (shadow-only blend candidate), and retire/archive MOD-04 cluster (a)'s plain-NB blocked-shots head (w = 0.00). Dual use of MOD-30's summed team expected blocks inside MOD-NHL-SV-v1.1 is OUT OF SCOPE of this ruling and requires its own paired ablation inside the goalie-saves lane before any wiring.

1. Lane of record (MOD-30 vs. MOD-04 cluster (a)): Do NOT maintain two competing shadow candidates for an unlisted niche market. MOD-04 cluster (a) (Nov 25, plain NB, serving weight 0.00) trailed the market on 633 joined rows (delta LL -0.0067, z = -0.88), exhibited severe board calibration instability (slope 0.646 full / 1.655 holdout), and banks only ~11 rows/day. MOD-30 (n = 53,617, slope 1.041, ECE 0.0048, causal league-rate and shrunk arena normalizers, c* = 0.35 on 3,439 K >= 3 lines) is cleanly superior on architecture, calibration transfer, and empirical coverage. Action: Mark MOD-30 as the sole NHL blocked-shots lane of record and mark MOD-04 cluster (a)'s blocked-shots head as SUPERSEDED BY MOD-30 (w = 0.00, ARCHIVED). (Raw forward price/outcome banking from MOD-04 may be preserved purely as market data if useful, not as a competing model head.)

2. Dual use feeding MOD-NHL-SV-v1.1 (shot-block suppression factor): OUT OF SCOPE of MOD-30's PROMOTE. Individual skater probability calibration on exp. TOI >= 12 skaters (n = 53,617) does not validate summing skater means into team-level shot-block totals (especially since sub-12-minute skaters are outside MOD-30's graded population and team-level correlation/variance is untested). Any integration of MOD-30 expected blocks into MOD-NHL-SV-v1.1 requires a separate pre-registered paired ablation inside the goalie-saves lane, proving out-of-sample improvement against MOD-NHL-SV-v1.1's own bars before wiring.

## Question 7: Closing the Framework Gate and Canonical Ruling File Path

Ruling: YES. This post-build Neon design review ruling closes the owed Neon half of MOD-30's OWED-BOTH framework gate, and belongs in beezy-docs/argon-rulings/ so check_framework.py credits it cleanly.

Why RUL-20261203 Section 1.4 alone did not close the gate: RUL-20261203 Section 1.4 is a pre-build Argon design ruling. Because MOD-30 landed with a PROMOTE claim containing material post-build tensions (fair-odds-only ROI, K >= 3 priced slope 0.471, unverified uplift CI, "standalone quote" overclaim, unlisted exchange venues, and holdout reuse), a post-build Neon review file is required to close the gate.

Canonical file path: beezy-docs/argon-rulings/2026-12-28-mod30-nhl-blocks-v2-NEON-RULING.md.

Exact registry citations required to close OWED-BOTH: Cite BOTH beezy-docs/research_notes/mod30-comb/REPORT.md (comb half) and beezy-docs/argon-rulings/2026-12-28-mod30-nhl-blocks-v2-NEON-RULING.md (Neon half) explicitly in MOD-30's artifact column alongside mod-nhl-blk-v2/BUILD-REPORT.md, mod-nhl-blk-v2/outputs/kill_ledger_row.json, and beezy-ops/argon-rulings/RUL-20261203-iteration-designs.md.

## Off-Git Blanks & Audit Disclosures

Declared off-git blanks (recorded blank, not estimated): outputs/graded_rows.parquet, outputs/joined_priced_rows.parquet, build.log; paired LL vs consensus with SE on the full 4,186-row matched frame and K >= 3 (n = 3,439); out-of-fold logit-space blend uplift 95% CI; real-book ROI (best and median) with CIs; priced-slice bias sign convention (unverified in the build — -3.55pp v2 / +2.51pp consensus are carried as printed); Dec 15 Prop Liquidity Recorder result for NHL blocked shots; post-Dec-3 shadow, CLV, or slate records for MOD-30; and check_framework.py.

Price-join coverage recorded on file: 5,612 calendar-2026 frame rungs, 4,186 matched (74.6%), 3,439 K >= 3; 454 rows recovered via team-abbreviation alias map (TB/LA/NJ/SJ vs TBL/LAK/NJD/SJS); misses comprise 558 after box-score coverage, 703 no regular game on date, and 165 did not play.

Kill-ledger baseline caveat: kill_ledger_row.json (baseline_LL 0.83060 flat prior vs treatment_LL 0.69599, paired_SE 0.00853, slope 0.146 -> 0.471) benchmarks against the flat prior, not market consensus (0.69063). Do not cite it as a market-beating test.

### Registry Filing Note

File this ruling at beezy-docs/argon-rulings/2026-12-28-mod30-nhl-blocks-v2-NEON-RULING.md and update MOD-30 in beezy-docs/WORKSTREAMS.md:
1. Artifact column: mod-nhl-blk-v2/BUILD-REPORT.md; mod-nhl-blk-v2/outputs/kill_ledger_row.json; beezy-ops/argon-rulings/RUL-20261203-iteration-designs.md; beezy-docs/research_notes/mod30-comb/REPORT.md; beezy-docs/argon-rulings/2026-12-28-mod30-nhl-blocks-v2-NEON-RULING.md.
2. Amended headline status: CONDITIONAL-PROMOTE TO BLEND-ONLY SHADOW (Dec 28, 2026 Neon ruling; SOLE NHL BLOCKED-SHOTS LANE OF RECORD; w_shadow = 0.20 logit-space, w_model = 0.00 live; ROI UNMET / BENCHMARK-ONLY; VENUE-BLOCKED; HOLDOUT SPENT — fresh forward window required).
This closes the OWED-BOTH framework backfill gate for MOD-30.
