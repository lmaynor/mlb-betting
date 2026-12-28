Provenance: Gemini web UI, 'Neon Consult Pack' conversation, model Neon High, thinking level High, 'Beezy.FYI' NotebookLM notebook listed under Notebooks in the sidebar; consult run Dec 28, 2026, 10:11-10:17 CT; pack: beezy-docs/retro/neon-queue/2026-12-27-mod31-neon-pack.md. The model selector stayed on Neon High through the final answer; no drift. Fidelity note: in the Question 6 borrow table as extracted from the page, the Borrow 8 row's question text was truncated at 'largest p_model - p_consensus' and its disposition cell was not rendered; the ruling's Question 6 preamble characterizes Borrow 8 as the highest-priority offline diagnostic, and the saved text reproduces the table as extracted with that truncation flagged in place.

---

Neon Design Review Ruling: MOD-31 (mod-nhl-pts-v2, NHL Skater Assists Split and Points Refit)

Date: December 28, 2026

Registry target: MOD-31 (mod-nhl-pts-v2 / MOD-NHL-PTS-v2; listed OWED-BOTH in beezy-docs/FRAMEWORK-BACKFILL-2026-12-18.md; comb landed Dec 27 on beezy-ops/sonnet-comb-mod31 at beezy-docs/research_notes/mod31-comb/REPORT.md, verdict "PASS on adoption, nothing found beats what we run. Eight small borrows (reimplementation only; ideas and checks, no code)..."; Neon half ruled here)

Record scope: Ruled solely on the MOD-31 consult pack (Parts 1-5) and the git-verified artifacts cited therein (beezy-ops/argon-rulings/RUL-20261203-iteration-designs.md Section 1.3, beezy-ops/mod-nhl-pts-v2/BUILD-REPORT.md, outputs/metrics.json, outputs/kill_ledger_row.json, outputs/fitted_params.json, code/build.py c-grid, beezy-ops/mod-nhl-pts-v1/BUILD-REPORT.md, ev/daily_projections.py, mod31-comb/REPORT.md, and registry rows for NHL-12, MOD-38, and MOD-42).

Non-authorization notice: This ruling closes the owed Neon design review half of MOD-31's framework gate. Nothing in this ruling authorizes a serving change, weight change, flag flip, deploy, scheduler change, order, re-grade, re-run, new build, reopening of the v1 copula, ruling on MOD-42's design, ruling on MOD-29 or MOD-30, or external repo contact. The assists split remains shadow-only, depth-gated, and unwired (w_model = 0.00 live); the points refit remains killed.

Question 1: Does the Assists Promotion Satisfy RUL-20261203 Section 1.3's Condition?

Ruling: NO. The ruling's immediate PROMOTE condition ("subject only to executable venue/fee liquidity check (spread <= 4c, depth >= $10)") is UNMET because the depth leg failed certification. Reclassify the assists split from an unqualified PROMOTE to CONDITIONAL-PROMOTE / SHADOW-ONLY BLEND CANDIDATE (STATISTICAL BLEND PASS; DEPTH-BLOCKED AT w_model = 0.00 LIVE) (functionally equivalent to a liquidity-held KEEP-PARTIAL / Tier-1 execution hold).

1. Audit of the Nov 28 Kalshi KXNHLAST liquidity read (442 active markets, 13 events, 2026-11-28T23:26Z):

Spread leg (<= 4c): 94.1% two-sided, median spread 3.0c (p25 2.0c, p75 4.0c) - PASS on the sampled slate.

Depth leg (>= $10) and unit mismatch: Median market volume 0 and median open interest 0 (total volume 78,838.7 concentrated in a thin tail of active contracts); of 8 books sampled, 4 were two-sided, with touch samples of bid [3, 1, 2, 1] and ask [0.26, 2, 0.23, 2] contracts, and median within-3c depth of 14.5 bid / 5.13 ask contracts.

Why the unit mismatch cannot rescue the depth leg: The report left depth in contracts without converting to dollars via resting prices. However, because Kalshi binary contracts trade strictly below $1.00, 5.13 median within-3c ask contracts is strictly less than $5.13 at every possible contract price, and touch ask depth (0.23 to 2 contracts) is strictly under $2.00. Even without the missing sample prices, the ask side mathematically fails the $10 floor.

2. Is "depth >= $10" a typical-market condition, a per-fire condition, or both?

BOTH.

At the family gate level, a typical-market liquidity floor is required before promoting a market into live desk operations; running an active desk slot against a venue where median volume is 0 and median open interest is 0 fails the ruling's market-level check.

At execution time, a per-fire depth guard (contracts * takeable_price >= $10 within the allowed slippage limit on the firing side) is mandatory on every individual order so illiquid player markets are skipped.

Substituting a runtime per-game depth guard does not satisfy the family-level PROMOTE condition while typical-market depth remains uncertified.

3. Is a single-night census of 13 events (Nov 28) sufficient to speak to the typical case?

NO. A single-night census with only 4 two-sided sampled orderbooks is enough to block live certification (when median volume/OI are 0 and all sampled asks fall far below $10), but it is NOT enough to certify typical-market depth.

Certification standard going forward: Any future attempt to clear the liquidity leg must log dollar-notional depth (contracts * price) across >= 30 banked executable pregame snapshots (spanning multiple slates at actual decision-time pregame liquidity, consistent with RUL-20261203 Section 3's executable wall probe), verifying both spread <= 4c and takeable depth >= $10 alongside Kalshi bid-ask + fee drag < 65% of median model edge.

Question 2: Governing Bar Set, Evaluation Slice, and Binding ECE Threshold

Ruling: RUL-20261203 Section 1.3 governs (ECE < 0.022, |bias| <= 1.25pp, slope in [0.88, 1.12]), superseding v1's looser ECE < 0.025. Both slices must be reported side by side without collapsing them: the population frame (n = 193,182 pooled) governs structural count calibration (PASS), while the priced panel (n = 43,346) governs priced calibration and standalone eligibility, where assists FAILS slope (0.7397) and is permanently capped at BLEND-ONLY.

1. Frame-by-frame adjudication for assists:

Population frame (n = 96,591 per line; 193,182 pooled across lines 0.5 and 1.5):

Line 0.5: LL 0.5358, slope 0.935, ECE 0.0068, bias +0.46pp.

Line 1.5: LL 0.1661, slope 0.975, ECE 0.0020, bias +0.20pp.

Pooled: LL 0.3510, slope 0.982, ECE 0.0034, bias +0.33pp - PASS on all three RUL-20261203 Section 1.3 bars.

Priced panel (n = 43,346, devigged median-book pair panel):

Model alone: LL 0.62978, slope 0.7397 (FAIL against both Section 1.3 [0.88, 1.12] and Tier 2 [0.80, 1.15]), ECE 0.02184 (PASS < 0.022 by a razor-thin 0.00016 margin), bias -0.80pp (PASS <= 1.25pp).

Consensus: LL 0.62368, slope 1.0467, ECE 0.01363, bias +1.35pp.

Blend at c* = 0.22: LL 0.62325, paired uplift +0.00043 LL/line (SE 0.00016, 95% CI [+0.00011, +0.00074], p_first_better = 0.001, P(c* > 0) = 1.000).

2. Why both slices matter and why assists still qualifies as a blend-only candidate (unlike points):

The v1 report's own warning ("Anyone quoting the population slope for priced use would be overstating the model") applies directly here: priced-panel slope 0.7397 and a 0.00610 standalone LL deficit vs. consensus (0.62978 vs 0.62368) disqualify standalone execution.

Unlike points (which failed both priced slope and blend weight at c* = 0.04, proving information-bound), assists earns statistically positive incremental information inside the consensus blend (c* = 0.22, +0.00043 LL, 95% LB +0.00011 > 0).

Missing check required before live weight: For a blend-only component, the operationally binding priced calibration check is the post-blend probability p_blend(w) on the priced panel (slope in [0.88, 1.12], ECE < 0.022, |bias| <= 1.25pp). Because p_blend(0.22) slope/ECE/bias are not reported on git, verify them explicitly on the banked panel and on the fresh forward window before any live promotion.

3. Binding ECE threshold: ECE < 0.022 per RUL-20261203 Section 1.3 (and Section 3 fleet doctrine) is the governing bar of record, superseding v1's < 0.025.

Question 3: Status of "Tier-2 Blend Component at ~c* Weight" and Reconciliation of 0.22 vs. 0.06 / 0.34

Ruling: Tier 2 is NOT reached on offline holdout numbers alone. Strike "Assists promoted to a Tier-2 blend component at ~c* weight" and replace it with TIER-2 BLEND CANDIDATE IN SHADOW (OFFLINE BLEND PASS AT c* = 0.22; DEPTH-BLOCKED & TRACK A FORWARD GATE UNMET; w_model = 0.00 LIVE). MOD-31's 0.22 does NOT replace, inherit from, or authorize ev/daily_projections.py's 0.06 or 0.34 weights; a serving-table provenance audit is required before any wiring of MOD-31.

1. Why Tier 2 is not yet reached:

Under RUL-20261201-models-wiring-calibration, Tier 2 requires clearing both the offline walk-forward bars (n >= 2,000 graded lines: met at 43,346; w_model in [0.15, 0.40] with out-of-sample bootstrap 95% LB > 0: met offline at c* = 0.22 on the 43,346-line panel, though c* was fit on that same panel) AND the Track A Forward Gate (7 verified shadow slates on Kalshi achieving mean CLV >= +1.5c), plus RUL-20261203 Section 1.3's executable liquidity check (spread <= 4c, depth >= $10).

On git, MOD-31 assists has zero verified shadow slates, zero forward CLV, and an uncertified depth leg. Offline numbers qualify it only as a Tier-2 shadow candidate, never as a live Tier-2 component.

2. Reconciling the three numbers in circulation (0.22, 0.06, 0.34) and the Dec 28 shadow cohort:

0.22 (MOD-31 / NHL-12 assists count surface): Unwired (w_model = 0.00 live). Its candidate shadow blend weight (if later wired under a separate authorization) is w_shadow = 0.20 to 0.22 (aligned with its 0.213 bootstrap mean and 0.22 grid optimum, inside Tier 2's [0.15, 0.35] gating window).

0.06 (BLEND_C_BY_SPORT_STAT, board engine) and 0.34 (BLEND_C_TRAINED, MOD-02 gate-held) in ev/daily_projections.py, plus MOD-04 shadow assists: These belong to separate serving/shadow pipelines and must NOT be conflated with MOD-31. In particular, 0.34 is NOT authorized for MOD-31, and the "2026-12-28 or n=150" shadow cohort's forward results (control-adjusted ROI >= +2.0%, mean CLV >= +1.5%) may NOT be credited to MOD-31 unless a serving-table audit verifies that MOD-31's exact probability surface generated those shadow fires.

Required pre-wiring check: Before MOD-31 is ever wired into shadow or production, audit ev/daily_projections.py and the deployed desk to establish a single NHL assists lane of record so MOD-31, MOD-04, and MOD-02 trained rows cannot collide or cross-credit forward gates.

Question 4: Finality of the Points Kill, Relationship to MOD-38 and MOD-42, and What Counts as New Evidence

Ruling: YES, the MOD-31 points KILL is FINAL for the MOD-31 (NHL-12 / MOD-31 thin + MOD-38 derived) points lineage and closes on MOD-31 immediately without waiting for MOD-42. MOD-42 (nhl-points-thick) is governed and reviewed strictly on its own row. Amend MOD-31's stale "no further iteration proposed" text to cite MOD-38 (REVERTED) and MOD-42 (ungraded thick challenger, reviewed separately).

1. Why the MOD-31 points kill is final:

MOD-31 directly tested RUL-20261203 Section 1.3's hypothesis that the points failure lived in the goals marginal leg. The goals leg improved materially on its own (c* = 0.28 -> 0.36, P = 1.000, priced slope 0.921, ECE 0.0070, bias -0.67pp), and population points calibration improved across every metric (LL 0.32498, slope 0.995, ECE 0.0021, bias -0.02pp).

Despite that, the priced points panel (n = 40,890) remained completely dead: c* = 0.04 (below RUL-20261203's 0.10 kill line), P(c* > 0) = 0.76, paired uplift +0.00001 (95% CI [-0.00005, +0.00007]), 0 executable fires at 2.5c, and priced bias worsened from -0.98pp to -2.05pp.

Subsequent MOD-38 derivations on the exact same 40,890-line panel confirmed the ceiling: both independence convolution (c* = 0.02) and compound thinning (c* = 0.02, uplift CI [-0.0000247, +0.0000353]) failed and were REVERTED.

Four distinct constructions on the thin/derived feature set have failed to clear even w = 0.05. The thin/derived points line of work is closed.

2. Separation from MOD-42 (without ruling on MOD-42's design):

MOD-42 (nhl-points-thick) failed its Dec 11 grade on a player-ID crosswalk error (0 overlap) and has produced no graded numbers. MOD-31's kill verdict does not depend on MOD-42 and must not be held open waiting for it.

Standalone goals leg note: Although the rebuilt goals leg inside MOD-31 logged c* = 0.36 (P = 1.000) on the anytime-goal panel (n = 45,445), it has no uplift CI, no executable ROI check, and no liquidity check here; it is NOT promoted by MOD-31 and would require its own dedicated workstream and untouched holdout if ever pursued.

3. What counts as genuinely new evidence (rather than a re-run on the spent 40,890-line panel) for any separate future points challenger:

a. Structurally new, leak-safe orthogonal inputs absent from MOD-31 / MOD-38 (such as banked per-game line combinations / linemate quality, shift-level deployment, verified per-game PP1/PP2 TOI, and PBP A1/A2 primary/secondary assist splits) rather than another marginal tuning or convolution of box-score rates.

b. A strictly untouched post-freeze holdout / forward panel (never the spent Oct 2024+ 40,890-line panel already read four times).

c. Clearing RUL-20261203 Section 1.3's full points PROMOTE bar (w >= 0.15, paired blend LL uplift 95% LB > 0, ECE < 0.022, |bias| <= 1.25pp, slope in [0.88, 1.12], and positive net executable ROI/log-growth at real takeable lines) on that fresh panel.

Question 5: Multiplicity, Sealed Holdout Status, and Comb Borrow 1 (Look-Numbered Schedule)

Ruling: The Oct 2024+ holdout (n = 96,591; 43,346 assists lines; 40,890 points lines) is UNSEALED and PERMANENTLY SPENT for certification across both assists and points. Any forward assists promotion MUST start on a brand-new, sealed post-freeze forward window with a fixed pre-registered blend weight (w = 0.20 or 0.22), governed by Comb Borrow 1's look-numbered tail schedule starting at Look 1 (k = 1) on that fresh window.

1. Multiplicity assessment of MOD-31 assists on the Oct 2024+ holdout:

Because MOD-31 reproduced NHL-12's assists model identically to the fourth decimal without altering a feature or parameter, the v2 run is a reproducibility verification, not a second model variant (1 assists architecture across 2 runs).

However, three genuine multiplicity/optimism sources remain in the offline assists grade:

a. Market-selection multiplicity: Selecting assists for promotion out of the multi-stat points / assists / goals family after reading v1's holdout results.

b. In-sample weight optimization: Choosing c* = 0.22 over a 51-point grid (0.02 step) and evaluating the paired uplift (+0.00043, SE 0.00016, 95% CI [+0.00011, +0.00074], implied z ~ 2.69) on the same 43,346-line panel.

c. Coarse bootstrap resolution (B = 300, minimum non-zero tail resolution 1/300): Acceptable for initial screening, but any forward or pre-promotion audit must use B >= 1,000 with dual game-date and player clustering (reporting the wider SE).

At z ~ 2.69, the offline assists blend signal is credible enough to justify shadow-candidate status, but not clean enough to skip a fresh out-of-sample forward confirmation.

2. Sealed holdout status:

No sealed vault exists on NHL-12 or MOD-31. Declare the Oct 2024+ holdout (n = 96,591, 43,346 assists lines, 40,890 points lines) PERMANENTLY SPENT for certification.

Fresh forward window required: Start a new, strictly untouched post-freeze forward window (dates strictly after preregistration) for all assists promotion grading, fixing w in advance (no grid re-optimization on the forward set).

3. Comb Borrow 1 (look-numbered tail schedule tail_k = BASE_TAIL / (k * (k + 1))):

ADOPT for the fresh forward assists shadow gate, starting at k = 1 on the untouched forward window.

Look-count accounting (preventing double-counting or silent peeking):

Do NOT replay the spent 43,346-line offline panel as "Look 1" of the forward schedule. Log the Oct 2024+ offline holdout separately as spent historical discovery (1 assists architecture, 1 51-point c* grid selection, 2 identical runs).

On the fresh forward window, lock the exact one-sided alpha budget before the first read (specifically: total one-sided alpha budget alpha_total = 0.025 matching a 95% two-sided lower bound > 0, with Look k requiring one-sided p <= 0.025 / (k * (k + 1)) — i.e., 0.0125 at Look 1, 0.00417 at Look 2, 0.00208 at Look 3 — summing across all looks to <= 0.025 one-sided). Every read of the forward panel increments k by 1 whether or not a promotion decision is executed.

Question 6: Disposition of Comb Borrows (Items 1 to 8) for Open Assists Questions

Ruling: Zero comb borrows block closing MOD-31's framework gate today (0 model changes authorized on MOD-31). Four borrows directly address open questions on the assists lane and are registered as protocol/diagnostic next steps (Borrow 1 on the forward protocol; Borrow 8 highest-priority offline diagnostic; Borrows 7 and 6 secondary offline diagnostics). Borrow 2 is deferred behind data banking and forward shadow proof, and Borrows 3, 4, and 5 are out of scope for assists because points is killed.

Borrow table (as rendered by Gemini; see the provenance header's fidelity note):
- 1. Look-numbered tail schedule (slackworks) — Prevents sequential-peeking inflation across repeated forward shadow reads — ADOPT IN FORWARD PROTOCOL (fresh post-freeze window starting at k = 1; Question 5).
- 8. Edge-size bucket check on blend panel (nicrocc6) — Directly tests whether 0.7397 priced slope causes negative uplift in the largest p_model - p_consensus [disposition cell not fully rendered in Gemini's table; the ruling's preamble calls Borrow 8 the highest-priority offline diagnostic].
- 7. Naive baselines next to mu_A (last-season rate, last-20 rate, position mean with same exposure) — Tests whether mu_A's c* = 0.22 weight reflects genuine player-rate skill or primarily exposure/TOI — RECOMMENDED OFFLINE DIAGNOSTIC on existing 96,591-row holdout (consistent with program-wide dual-baseline ledger hygiene).
- 6. Randomized PIT & 50/80/90% interval coverage — Checks whether assists dispersion (alpha = 0.04) is mis-specified beyond lines 0.5 and 1.5 — OPTIONAL LOW-COST DIAGNOSTIC on existing 96,591-row holdout.
- 2. On-ice primary/secondary (A1/A2) assist-share challenger (slackworks) — Potential future structural upgrade to mu_A — DEFER / PARK. Requires multi-season leak-safe line combos, shifts (only 163 Nov 2026 games per MOD-42), per-game PP TOI, and PBP A1/A2 splits; do not build a challenger while MOD-31 assists is depth-blocked and ungraded in forward shadow.
- 3. Always-goal / never-goal shot category audit (hockey_hacks) — None on assists (goals leg of killed points family) — OUT OF SCOPE FOR ASSISTS / PARKED (carry over only if an anytime-goal or MOD-42 shot model is ever built).
- 4. Same-second stoppage / previous-event leak guard (hockey_hacks, chrischoi7) — None on assists (conditional on rebound/rush shot features) — OUT OF SCOPE FOR ASSISTS / PARKED (conditional hygiene rule for future shot/goals models only).
- 5. Recording-drift OLS step audit (slackworks, hockey_hacks) — None on assists (on-target shot vs. unblocked-attempt goal rate drift) — OUT OF SCOPE FOR ASSISTS / PARKED (carry over only to future goals/points-thick work).

Question 7: Row Hygiene Corrections and Canonical Ruling File Path

Ruling: YES, fix all three row-hygiene defects in beezy-docs/WORKSTREAMS.md in the same commit that cites this ruling, and file this ruling in beezy-docs/argon-rulings/ so check_framework.py credits both halves of OWED-BOTH.

1. Mandatory row-hygiene fixes (without re-running build.py):

Fix the mislabeled v1 points slope: Change "slope 0.531 (v1) to 0.756" to "priced-panel points model slope 0.706 (v1) to 0.756 (v2) [0.531 was the flat position-prior baseline slope]".

Document the kill_ledger_row.json baseline mismatch: Record explicitly on the row that v2's kill_ledger_row.json pairs baseline_LL = 0.67112 (market consensus) with slope_before = 0.531 (flat position-prior baseline), whereas v1's ledger used baseline_LL = 0.70189 (flat prior), so the two ledger rows are not directly comparable across versions.

Add missing cross-pointers: Point explicitly to MOD-38 (REVERTED, c* = 0.02 on the identical 40,890-line panel), MOD-42 (separate thick points challenger, Dec 11 crosswalk-failed / ungraded), ev/daily_projections.py / MOD-04 (serving-table provenance audit owed before wiring), and beezy-docs/research_notes/mod31-comb/REPORT.md.

2. Canonical ruling file path for check_framework.py:

Path: beezy-docs/argon-rulings/2026-12-28-mod31-nhl-points-assists-v2-NEON-RULING.md.

Cite BOTH beezy-docs/research_notes/mod31-comb/REPORT.md and beezy-docs/argon-rulings/2026-12-28-mod31-nhl-points-assists-v2-NEON-RULING.md explicitly in MOD-31's artifact column alongside mod-nhl-pts-v2/BUILD-REPORT.md, mod-nhl-pts-v2/outputs/kill_ledger_row.json, and beezy-ops/argon-rulings/RUL-20261203-iteration-designs.md.

Off-Git Blanks & Audit Disclosures

Declared off-git blanks (recorded blank, not estimated): outputs/graded_rows.parquet (96,591 holdout rows), outputs/run.log, the raw Nov 28 Kalshi KXNHLAST census tape (including contract prices needed to convert contract counts to dollars), raw points and assists price panels, v1 kill-ledger JSON, MOD-38 and MOD-42 artifacts, BNK-18 / BNK-21 / NHL-11 shifts banks, deployed serving state of ev/daily_projections.py (0.06 / 0.34 / "2026-12-28 or n=150" shadow cohort), post-blend priced-panel calibration metrics for p_blend(0.22), and all forward assists shadow slates, CLV, executable fires, per-game dollar depth, and realized P&L.

First-run process note logged: The corrected run fixed a first-run game-ID digit bug (league xGA/game 1.51 -> 3.13); Part A (assists) reproduced identically across both runs.

Registry Filing Note

File this ruling at beezy-docs/argon-rulings/2026-12-28-mod31-nhl-points-assists-v2-NEON-RULING.md and update MOD-31 in beezy-docs/WORKSTREAMS.md:

1. Artifact column: mod-nhl-pts-v2/BUILD-REPORT.md; mod-nhl-pts-v2/outputs/kill_ledger_row.json; beezy-ops/argon-rulings/RUL-20261203-iteration-designs.md; beezy-docs/research_notes/mod31-comb/REPORT.md; beezy-docs/argon-rulings/2026-12-28-mod31-nhl-points-assists-v2-NEON-RULING.md

2. Amended headline status: BUILT + GRADED Dec 3, 2026 (RUL-20261203 Section 1.3; Dec 28, 2026 Neon ruling; Oct 2024+ holdout n = 96,591 permanently SPENT). (a) ASSISTS SPLIT: CONDITIONAL-PROMOTE / TIER-2 BLEND CANDIDATE IN SHADOW (STATISTICAL BLEND PASS; DEPTH-BLOCKED & TRACK A FORWARD GATE UNMET; w_model = 0.00 live; nothing served or wired). Population PASS (ECE 0.0034 < 0.022, slope 0.982 in [0.88, 1.12], bias +0.33pp <= 1.25pp); priced panel (n = 43,346) STANDALONE SLOPE FAIL (0.7397, ECE 0.02184, bias -0.80pp, LL 0.62978 vs consensus 0.62368; permanently BLEND-ONLY); blend witness c* = 0.22 (P = 1.000, B = 300, uplift +0.00043 [+0.00011, +0.00074]). Liquidity gate UNMET (Nov 28 KXNHLAST 13-event census: spread PASS 3.0c med / 4.0c p75 <= 4c; depth FAIL/NOT CERTIFIED: med vol 0, med OI 0, med within-3c ask 5.13 contracts < $10 at any binary price). Live weight blocked until: (1) serving-table provenance audit vs ev/daily_projections.py (0.06/0.34) and MOD-04, (2) >= 30 pregame executable snapshots verifying dollar depth >= $10 and spread <= 4c, (3) post-blend priced calibration + Comb Borrow 8 edge-bucket check, and (4) >= 7 verified Kalshi shadow slates with mean CLV >= +1.5c on a fresh sealed post-freeze window at fixed w = 0.20-0.22 under Comb Borrow 1 look-numbered schedule (k = 1 fresh). (b) POINTS REFIT: FINAL KILL for thin/derived lineage (c* = 0.04 < 0.10, uplift CI [-0.00005, +0.00007], 0 fires; priced points model slope 0.706 v1 -> 0.756 v2 [0.531 was flat prior; kill_ledger_row.json mixes consensus baseline_LL 0.67112 with flat-prior slope_before 0.531]; standalone goals leg c* = 0.36 not promoted here). Superseded/confirmed by MOD-38 (REVERTED c* = 0.02); MOD-42 thick points challenger (ungraded, crosswalk-failed) reviewed separately. Comb PASS (0 model changes; Borrow 1 forward protocol, Borrow 8 offline check).

This closes the OWED-BOTH framework backfill gate for MOD-31.
