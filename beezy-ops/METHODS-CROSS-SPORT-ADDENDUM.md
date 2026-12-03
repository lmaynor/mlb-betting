# METHODS CROSS-SPORT INTEGRATION ADDENDUM — Dec 1, 2026

Owner directive (Luc, Dec 1, 22:24 CT): "Yes and all of these methods integrated across hockey and basketball." This addendum extends METHODS-EXTRACTION-2026-12-01.md: every adopted method is mapped to BOTH sports, with the slot and test for the second sport stated. The base plan's slots, tests, and kill bars are unchanged; this file adds the cross-over slots. Sport-agnostic by construction (no addendum needed, stated once): M1 promotion gate, M6 recency weighting, M7 calibration-must-beat-raw, M13 discipline patterns, M15 logit-space blending — all apply per family in both sports.

## Basketball methods crossing to hockey

- **M2 shrunk walk-forward copula → MOD-NHL-PTS-v1 (Dec 9) and NHL same-game combos.** Same estimation discipline as MOD-03e: per-bucket Gaussian rho (same player / linemates / opponents), MLE shrunk leaf to parent to root, walk-forward pairs only, a bucket prices with correlation only where it beats independence out of sample. Test and kill bar identical in shape to the NBA slot.
- **M8 player state with uncertainty → goalie state and skater state.** A per-goalie sequential state (ability mean + variance, uncertainty growing with layoff length) built as a covariate for the saves build (Dec 3) and read at the Dec 6 gate: does danger-against plus goalie state move the known -7.1pp intercept problem? Skater state feeds MOD-NHL-G-v1.1 covariates in the Dec 5-6 wiring. Test: same Stage-1-style harness comparison, state vs static priors, out-of-time log loss; kill bar: no out-of-sample gain, keep static.
- **M12 game-state features → NHL live win probability.** Hockey's analog of the foul/bonus block: manpower state (power play / penalty kill / empty net), score by time interaction, goalie-pull state. Slotted as the feature spec for the NHL live model's next build (post-Dec 14; the Dec 10-11 canary is NBA). Graded on the late-game slice only, same as M12.
- **M14 layer attribution → NHL game simulations at the Dec 15 goals Track A read.** Frozen pregame sims re-run with actuals swapped layer by layer (goalie start, team volume, shot mix, finishing). Same evidence rule for standing corrections.
- **M17 availability-delta form → NHL scratches and goalie-start uncertainty (Dec 5-6 goals wiring).** Expected unavailable minutes times train-estimated efficiency coefficients; the confirmed-starter case must reduce exactly to the base forecast.

## Hockey methods crossing to basketball

- **M11 rink-bias correction → NBA scorekeeper-bias diagnostic for assists, steals, blocks.** Home crews are known to inflate countable stats unevenly across arenas. Slot: the Dec 7-8 assists refit and the Dec 10-11 steals/blocks builds. Test mirrors M11: per-arena bias spread in graded rows and holdout log loss, before vs after correction; kill bar: spread unchanged, keep a per-arena covariate only, no data surgery.
- **M4 regulation-fit discipline → NBA game lines.** Fit regulation, price overtime as its own component, never let the decider contaminate the regulation fit. ENGINE-01's T1 margin work already separates regimes; the engine build report must answer this as an explicit verification line (regulation-only fit confirmed, OT component separate).
- **M10 walk-forward scoring rule → standing rule for every learned feature generator in both sports.** Any feature for season s produced by a fitted model (xG, spatial priors, danger aggregates) must be scored by a model trained only on earlier seasons. Applies to the NBA T4 spatial prior feeding the Dec 7-8 refits and MOD-03e inputs, exactly as it binds NHL-XG-01 outputs.
- **M9 per-state models → already integrated on the basketball side** as regime-conditional rates (RUL-20261202 Part 2(c)(3): quadrature integrates regime-conditional rate/minutes pairs). No new slot; recorded so the integration is explicit rather than assumed.

## What does not cross

- BulsinkBxG's handedness/glove-side shot features are hockey-specific (no basketball analog with the same mechanism).
- The Lab's xTD yards-to-goal construction is football-specific; its basketball cousin (zone make rates smoothed to family) already exists as T4's design.
- dannylenney's possession-arrow state is a college rule; NBA use is limited to the foul/bonus/FT state block already in M12.
