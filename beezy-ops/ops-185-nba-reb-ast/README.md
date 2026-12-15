# OPS-185: NBA Rebounds + Assists (Thick Model)

**Slot:** #3 of the thick-model queue  
**Registry:** `OPS-185`  
**Status:** LIGHT PHASE / fit pending / awaiting Neon review

## Primary Construction

Shared-draw joint simulation:

1. Draw minutes, pace, and game script once per player-game from the T2/T1 machinery.
2. Set component lambdas for rebounds (`R`) and assists (`A`) separately from component-specific pregame features.
3. Draw both counts as conditional Negative Binomial given the shared latent draw.
4. Read `RA = R + A` directly off the same draws.

**Paired comparison arm:** direct `RA`-sum fit.

## Pointers

- Design input: `~/workspace/beezy/mod-pra-refinement/JOINT-SCOPING.md`
- Preregistration: `~/workspace/beezy/OPS-185-NBA-REBOUNDS-ASSISTS-2026-12-10.md`
- Agy ruling: `~/workspace/beezy/argon-rulings/RUL-20261210-ops185-nba-reb-ast-agy.md`
