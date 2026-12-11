# MOD-03 (e) — NBA combos structural rebuild: build brief

Owner direction: Luc, Dec 1, 2026. Start: **Dec 5, 2026** (pulled up from Dec 22+ in RUL-20261201-models-wiring-calibration Sequence 3).

## Why now is possible
The rebuild's only hard dependency is the Dec 2–4 engine's downstream tables. The rest of the original late-December placement was sequencing. Starting Dec 5 makes the build a consumer of the engine from its first morning instead of a month later.

## What this is, and what it is not
- It is NOT a retry of mod03_joint_v1. That model was gate-killed Nov 25, 2026 (holdout ECE 0.061–0.095 vs a <0.03 bar; slopes ≈0/negative; fitted κ 0.68–0.78 showed served variance ~25–30% too wide, but variance correction alone created no signal). Combos have been market-priced since.
- It IS the ruling's structural rebuild: a new architecture whose inputs and dependence structure did not exist in v1.

## Design (per RUL-20261201, Sequence 3)
1. Condition on the engine's downstream tables, delivered Dec 4 as clean tables: pace, implied team totals, blowout/spread probabilities, team minute priors.
2. Active-lineup usage reallocation matrix: when a player is out or limited, his minutes/usage redistribute across the active lineup explicitly, not by a global shrinkage factor.
3. Combos priced by joint Monte Carlo with shared minutes/pace draws across the legs. Independent addition of leg probabilities is killed.
4. Inputs already banking: MOD-04 (g) copula combos sidecar (daily bank + weekly Σ_role fit) as the correlation cross-check; mod03_joint_v1's fitted κ as the dispersion prior to beat.

## Rules that do not move
- The points/combos ban on model probability for LIVE pricing stands. Output goes to shadow pricing from ~Dec 10, 2026 and earns live weight only through the 3-tier ladder (RUL-20261201): walk-forward calibration, slope/bias bars, shadow CLV.
- Owner amendment recorded Dec 1: the RUL-20261130 stop on modeling unproven prop families until after the Dec 15 gate is lifted for combos only, to permit this build. All other families keep the stop.
- Neon design review pass on the built lane before it is reported final (state-of-the-art directive, Nov 24).

## Schedule
- Dec 2–4: engine build (dependency; unchanged).
- Dec 5–9: rebuild — conditioning layer, usage reallocation matrix, joint Monte Carlo pricer.
- Dec 10 onward: shadow pricing alongside the panel; graded on calibration + CLV, reported in the morning tally.
- Dec 16–20: Sequence 1 dispersion refits land; swap refit marginals in if they beat the build's v1 marginals on the same holdout.

## Success bar for the build itself
Holdout ECE < 0.03 (the bar v1 failed), calibration slope inside [0.80, 1.15], and a blend-uplift test at the ladder's Tier 2 standard before any shadow-to-live conversation. A clean failure is a result: report it, do not tune the bar.
