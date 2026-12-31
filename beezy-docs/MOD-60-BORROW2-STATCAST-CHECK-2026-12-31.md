# MOD-60 Borrow 2 ladder + Statcast schema check (Dec 31, 2026)

What this was: the two zero-variant pre-data checks the Dec 31, 2026 Neon design review ordered before any data spend on MOD-60 (MLB pitcher strikeouts), plus the ruling's Q4 grade-JSON tagging. No modeling cycle ran, the 2025 holdout was not touched, no 2025 umpire pull was made, and the Feb 1, 2027 bank wiring was not built (only its standard is locked, in the registry row).

Ruling: `~/workspace/beezy/argon-rulings/RUL-20261231-mod60-design-review.md` (Q2 settling measurement, Q4 housekeeping). Code by agy, diff-reviewed and run by the closure lane: `run_borrow2.py`, `run_statcast_schema_check.py`, `apply_exec_tag.py` in `~/workspace/beezy/mod-60-heavy/`. Outputs: `borrow2_outputs/borrow2_results.json`, `borrow2_outputs/statcast_schema_manifest.json`.

## Borrow 2 verdict: no plumbing defect; Tier 3 is an information ceiling

The model was compared, per rung and pooled, against two strictly causal Poisson baselines built only from prior starter appearances (history = starts on strictly earlier dates; same-date starts never see each other):

- B0: the pitcher's own season-mean-to-date (2024 prior starts; fallback chain 2023 mean, then 2021-2023 mean, then league mean; 3,874 of 4,048 rows used the pitcher's own 2024 starts).
- B1: B0 scaled by a shrunk venue-only factor (prior starts at the game's venue vs league, weight-30 shrinkage). No opponent or lineup term, per the comb's "K1 without opponent" design.

All three constructions (tier-check baseline, leash x K/BF decomposition, decomposition + umpire term) read the same:

- Pooled over the 4,048-row frozen 2024 dev panel, the model beats B0 by dLL -0.0714 / -0.0708 / -0.0708 (day-clustered 95% CI entirely below zero in all three, e.g. [-0.0886, -0.0542]) and beats B1 by the same margin (-0.0731 / -0.0725 / -0.0725). Model mean LL 0.707-0.708 vs B0 0.778.
- On every rung carrying real volume, the model's interval is entirely below zero vs both baselines: 1.5 (n=55), 3.5 (n=761), 4.5 (n=1,328), 5.5 (n=1,087), 6.5 (n=493). Together with the two inconclusive rungs below, no rung at any size shows the model losing to a naive baseline; the worst point estimate anywhere in the n>=30 set still favors the model.
- The strict every-rung test the ruling named is not met at two small tail rungs: 2.5 (n=86; dLL -0.036 to -0.047, CI crosses zero) and 7.5 (n=172; dLL -0.030 to -0.032, CI crosses zero). At both, the point estimate favors the model and the interval is wide purely on sample size. That is a power limit, not a defect signature: a plumbing defect would show the model at or behind the naive baseline on the pooled read or on the high-volume rungs, and it is ahead everywhere.

So the settling read is: plumbing clean in substance. The model's probabilities are far better than a season-mean Poisson (pooled and on 92.5% of rows by rung volume); what it cannot do is beat the de-vigged market (context only, from the same run: model LL 0.707 vs market witness 0.689 on the full panel). Tier 3 stands as an information-beyond-the-line ceiling, exactly the interpretation the comb attached to a B0 pass. The literal all-rungs flag in the results JSON (`plumbing_clean: false`) is recorded as computed; this report states why it does not flag a defect: the two failing rungs are inconclusive (CI spans zero with the point estimate in the model's favor), not lost.

Verification: the script's causal lambdas were spot-checked against an independent brute-force recomputation (12 sampled rows across the season plus 3 venue factors): exact agreement on every lambda, fallback tier, and venue factor. The panel's model LL (0.70723) reproduces the tier check's recorded raw LL (0.707227925) to five decimals. Home-team derivation for the decomp/umpire panels cross-checked against the appearance bank: 0 mismatches.

## Statcast schema verdict: PA-terminal extract; fresh pull required for Rank 1

`statcast_master.parquet` (the copy at `~/workspace/beezy/play-call-work/`; the `p8-screen-cache/masters/` copy is byte-identical, sha256 in the manifest; GCS object `Statcast/statcast_master.parquet` is the same 59,372,538-byte file):

- 1,084,323 rows, 54 columns, 14,376 games, 2021-04-01..2026-09-27, 75.43 rows per game.
- Granularity: 99.99% of plate appearances (grouped by game_pk + at_bat_number) carry exactly one row; max 2 rows per PA (92 PAs). 99.70% of rows carry a non-null `events`, i.e. the row is the PA-terminal pitch.
- Pitch-level attribute columns ARE present (pitch_type, release_speed, release_extension, pfx_x/pfx_z, plate_x/plate_z, zone, balls/strikes, launch_speed/launch_angle), but they describe only that one terminal pitch per PA. There is no `pitch_number` column and no within-PA pitch sequence.

Reconciliation of the record's contradiction: the light phase's "1,084,323 pitches" and "full pitch-level columns verified" are both true about columns and wrong about granularity; the information probe's "one row per PA" is the correct granularity statement. True pitch-level data (every pitch of every PA, pitch_number, true pitches per PA, batter-level PPPA) is not in this bank and cannot be reconstructed from it. Rank 1 of the data queue therefore requires a fresh free Baseball Savant pull (the route the Nov 12, 2026 play-call prototype already proved: 1,428,431 pitches for 2025-2026 pulled from the public CSV endpoint in 2-day chunks). No pull was made in this closure; scheduling it is the parent's call, and any resulting spike is gated by the ruling's four-part spike bar.

## Q4 housekeeping: EXEC_EDGE_SHOPPING_ONLY tagged

The three grade JSONs were re-emitted (additions only; a deep-equality check confirmed every pre-existing value survives; the MOD-61 sections of the shared tier-check file are untouched):

| Construction | Grade JSON | Exec EV/unit | Shopping control/unit | Beats-control/unit |
|---|---|---|---|---|
| Tier-check baseline | calib-diagnostic/tier_check_results.json ("MOD-60 strikeouts") | +0.1287 | +0.1447 | -0.0160 |
| Leash x K/BF GLM | mod-60-heavy/decomp_outputs/decomp_results.json | +0.1267 | +0.1296 | -0.0029 |
| + umpire term | mod-60-heavy/umpire_outputs/umpire_term_results.json | +0.1241 | +0.1299 | -0.0058 |

Each now carries a `framework_tags` block: classification TIER_3, c = 0.00, tags ["EXEC_EDGE_SHOPPING_ONLY"], model_attribution NULL_OR_NEGATIVE, with the ruling cited as the tag source. Zero change to promotion logic, tier, or c.
