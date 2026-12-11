# RES-14 — PC fit package: full-run results (Luc's desktop, Nov 18, 2026)

Luc ran the full package on his desktop the night of Nov 18, 2026 and returned
`results.zip`. Verification by the coordinator against the package's
pre-registered reads (package README, written before any full run):

**Run integrity — verified.** Job 2 correctness gate agreement 1.0 on the
27,721-row population (matches the build baseline exactly); Job 1b's grid
reproduces the production cells exactly (board knee 0.08 / tau 0.04 walk-forward
log-loss 0.615705188481085; screen 0.6762119464171413); population counts match
the manifest. Spot recomputations (Job 2 out-of-sample delta, per-date majority
shares from `job1a_wf_by_date.csv`) all reconcile.

## Job 2 — mask Stage-3 thresholds

- Selected combination (in-sample, n_passed_fit 700 ≥ 500 floor): veto_cap
  0.10, knee 0.05, slope 0.25, peer_gap 0.0225, corrob_cap 0.05.
- Out-of-sample (Nov 4–17): selected log-loss 0.44459 vs production 0.45573,
  delta +0.01114 — clears the ≥ 0.002 bar.
- BUT passed volume out-of-sample is 367 vs production's 941 (39%), outside
  the pre-registered within-25% comparability condition. **Verdict: NOT a
  change candidate under the pre-registration.** Production thresholds stand.
- Context, not a selection input: out-of-sample flat-stake ROI was less
  negative for the selected set (−5.5% vs −14.7%); in-sample ROI favored
  production (+8.8% vs +7.3%). The finding is that the production damper is
  more permissive than the data supports; usable as context at the Dec 13
  RES-11 judgment, not as an adopted change.

## Job 1b — winner's-curse shrink (knee, tau)

- Board panel (the production read): argmin (0.16, 0.12), the minimum-shrink
  corner of the grid, walk-forward gain over production (0.08, 0.04) of
  +0.00008 — far under the 0.0005 bar, and on the grid boundary. Screen panel:
  argmin (0.13, 0.12), gain +0.00068, also on the boundary.
- **Verdict: no change.** The board surface is nearly flat (the whole grid
  spans ~0.0007 log-loss), so the shrink parameters are close to irrelevant
  on current data; production (0.08, 0.04) stands, now as a measured-flat
  choice rather than an untested guess. The supplementary claimed-edge
  least-squares fit points the other way (0.0, 0.01, maximal shrink) — a
  methods tension recorded here; the pre-registered primary read governs.

## Job 1a — blend weights

Change-candidate rule: fitted c differs from production by ≥ 0.05 AND pooled
walk-forward gain ≥ 0.0005 AND chosen-better on a majority of test dates.

- **Board panel (production model, Oct 17 – Nov 15, 2026):** only two cells
  clear all three conditions. NHL goals: fitted 0.20 vs board-served 0.03,
  walk-forward gain +0.00058, better on 19 of 25 dates — a nomination to
  raise the board's goals weight; it sits between the board prior (0.03) and
  the multi-season trained value (0.37), so it corroborates the trained
  direction without overriding it. NBA steals: fitted 0.37 vs board-served
  0.00 (pure market), gain +0.00292, better on 12 of 19 dates — a board-model
  signal finding for a non-Tier-1 stat. (NFL receptions/rec_yds cells are
  formally mixed and carry no live consequence; NFL props are closed.)
- **NBA Tier-1 cells on the board panel do NOT qualify:** rebounds fitted
  0.14 = production 0.14; points and threes full-sample fits want less model
  weight (−0.03 vs 0.06 / 0.07) but their walk-forward scores are worse than
  production's. The Nov 10 staleness concern is not confirmed on this panel;
  production NBA weights stand. Caveat per the package: the board panel is
  four weeks of one season.
- **Screen panel (RES-09 screen model, not the production engine):** points
  (fitted 1.20, the grid cap; walk-forward gain +0.0204; better on 70% of
  dates) and rebounds (fitted 0.80 vs 0.14; gain +0.00111; 67%) say the
  screen model is materially underweighted. That is a screen-model finding;
  it does not transfer to production weights.
- **Named NHL sub-read (Tier-2 floor rule): FAILS for both stats.** SOG
  fitted c 0.19 (≥ 0.15) but t = 0.63, far under the required 2.5; saves
  fitted c 0.10, t = 0.57. **The PRD-04 Tier-2 floor stays at 48** into the
  Nov 24 / Dec 16 / Dec 21 reads.

## Bottom line

Under bars fixed before the run, almost nothing qualifies to change — and
that is the measurement: production's NBA weights and the shrink curve
survive contact with the data, the mask fit is disqualified by its own
volume condition, and the Tier-2 floor test fails cleanly. The single live
nomination is the board NHL goals weight (0.03 → 0.20). Adoption of any
fitted value remains Luc's separate decision, after the scheduled Dec
reads, per the package's terms. No production values were changed by this
run.
