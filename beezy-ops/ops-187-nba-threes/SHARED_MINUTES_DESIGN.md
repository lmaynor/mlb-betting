# Shared minutes component — design note (Workstream A2, Dec 11, 2026)

One component, used by MOD-43 (NBA Threes) and MOD-47 (NBA Rebounds+Assists).
Code: `shared_minutes.py` in this directory; each package vendors a copy.

## Diagnosis of the two failures it replaces

**MOD-47 v2 (shared_minutes_v2.py, T2 regime mixture):** dev gate slope 0.550;
model-implied corr(reb, ast) +0.177 vs realized conditional corr +0.241;
implied variance ratio of the RA sum 1.147 vs empirical 0.966. Three defects,
in order of size:
1. **Dependence beyond minutes exists and a minutes-only coupling cannot
   produce it.** On dev, corr(reb, ast) conditional on *realized* minutes is
   still +0.241. Any construction that makes the two counts conditionally
   independent given minutes has implied conditional corr exactly 0, so its
   unconditional corr is capped by what the minutes spread alone generates —
   measured here at +0.177, structurally short of the +0.384 raw dev corr.
   Fix: add a shared per-game rate shock (below) so conditional dependence
   is representable.
2. **The T2 minutes distribution is over-dispersed in the tails and
   under-dispersed in the body.** The regime mixture (competitive / blowout /
   OT) with banked regime means (some corrupt rows carry means up to 240,
   clipped at 53) puts too much mass at the cap and too little at the modal
   28-36 band. That inflates each marginal's variance (diluting the corr the
   shared draw can produce) while inflating the RA-sum variance ratio to
   1.147 against an empirical 0.966 — the signature of marginal over-dispersion
   plus too-weak coupling, exactly the pair observed.
3. **Parametric marginals fit globally, not per player-game.** One (calib, r)
   NB pair per stat for the whole population forces the same dispersion on a
   38-minute starter and a 12-minute reserve; the minutes mixture then has to
   do all the per-row work and cannot.

**MOD-43 (7-node truncated-Normal minutes grid + DNP mass):** repaired-arm dev
slope 0.327, ECE 0.0630. The truncated Normal is symmetric and single-peaked;
real minutes are left-skewed with a blowout/foul-trouble left tail and a hard
starter mode. A symmetric grid understates P(low minutes), so high-line overs
are priced too high exactly where the player does not get run — overconfidence
(slope << 1) concentrated in the volume path both arms share, which is why the
direct-NB fallback showed the same disease (0.332 / 0.0530).

## The component

- **Inputs (pre-game only, per player-game):** the player's own prior-game
  minutes (causal, strictly before the game date), starter indicator history,
  team pace context. No realized minutes, no post-game field is ever read
  (enforced by test: the builder's signature takes only prior rows).
- **Distributional form:** a *discrete empirical minutes distribution* on
  integer minutes 0..48 — the player's own last-20-games minutes histogram,
  shrunk toward the position-and-role (starter/bench) population histogram
  from the same fit window with a Dirichlet-style pseudo-count of 8 games,
  plus an explicit DNP mass from the player's causal DNP rate. No parametric
  shape is imposed, so skew, modes and the blowout tail are carried by the
  data. A **shared game shock** multiplies both/all per-minute rates for the
  game: lognormal with sigma fit per fold (see below), discretized to a
  5-point Gauss-Hermite-style grid; this is what lets conditional-on-minutes
  dependence exist (defect 1).
- **Coupling:** counts are conditionally independent given (minutes, shock).
  Joint PMFs are exact mixtures over the minutes x shock grid: for MOD-47,
  reb and ast NB marginals (per-minute rates x minutes, per-player dispersion
  shrunk to position means) convolved per grid cell and mixed; for MOD-43,
  3PA NB thinned by the shrunk make-rate per grid cell and mixed. No Monte
  Carlo anywhere.
- **Fitting discipline:** every parameter (histogram pseudo-count target,
  per-player/position NB dispersion, shock sigma, any recalibration) is fit
  on prior/dev folds only, inside the caller's time-fold loop; the component
  exposes `fit(rows_before_date)` / `predict(row)` and never sees the
  evaluation fold during fitting. Blend weights, where used, follow the
  grading protocol (dev/OOF only, frozen, provenance-checked).
- **Acceptance diagnostics (reported every evaluation):** model-implied
  corr vs realized raw and minutes-conditional corr; implied vs empirical
  variance ratio of the summed count; dev-OOF slope / ECE / log loss paired
  against the pre-component arm on identical folds. The component is not
  accepted on log loss alone: implied corr must land within 0.05 of the
  realized conditional corr and the variance ratio within [0.95, 1.05],
  the two numbers v2 missed (0.177 vs 0.241; 1.147 vs 0.966).
