# MOD-NHL-SV-MEAN-v2 — Saves Mean v2: Build Report

Built Dec 2, 2026, exactly per RUL-20261202-C Q2. Build and grade only;
nothing served, nothing armed, saves remain frozen. Code in `code/`,
graded artifacts in `outputs/`.

## Verdict

**KILLED under the ruling's own bar: pass all five bars or kill. Mean v2
passes one (the consensus blend gate) and fails four.**

The mean is genuinely better than the incumbent on the archive — it
repairs the scale defect the slope prong caught (against the market line,
the incumbent mean runs at slope 0.749 with intercept +6.2; Mean v2 runs
at 0.928 with intercept +2.4; the line-free count slope improves from
1.113 to 0.945, inside the required band). Archive walk-forward log loss
improves and the calibration slope rises from 0.446 to 0.586. But the
improvement is smaller than the bar demands, it is concentrated in one
season, and on the live bank the new mean is decisively worse than the
incumbent (paired log loss −0.0237 ± 0.0095, probability slope ≈ 0). The
frozen v1.1 mixture on the incumbent mean remains the saves model of
record for the Dec 6 read.

## The five bars (walk-forward archive replay primary, n = 4,442)

| Bar | Requirement | Measured | Result |
|---|---|---|---|
| 1. Mean movement | corr gain ≥ +0.15; RMSE drop ≥ 0.10; R² gain ≥ +0.03 | corr 0.840 → 0.840 (gain 0.000); RMSE 6.890 → 6.886 (drop 0.004); R² gain +0.001 | **FAIL** |
| 2. Paired log loss | archive gain ≥ 0.0050 and ≥ 2.0×SE; bank gain ≥ 0 | archive +0.0024 ± 0.0018 (1.3×SE); bank −0.0237 ± 0.0095 | **FAIL** |
| 3. Slope recovery | WF slope in [0.67, 1.15]; line-free β in [0.85, 1.15] | slope 0.586; β = 0.945 | **FAIL** (slope prong only) |
| 4. Bias preservation | archive \|bias\| ≤ 1.25pp; bank within ±1.50pp, CI covers 0 | archive +1.13pp; bank −3.50pp, CI [−9.39, +2.74] | **FAIL** (bank magnitude) |
| 5. Blend uplift | positive across w ∈ [0.10, 0.25]; w* ≥ 0.15 with gain ≥ 0.0010 and ≥ 1.5×SE | positive at every grid point; w* = 0.35 (grid edge), gain +0.00227 ± 0.0007 (3.2×SE) | **PASS** |

On bar 1, a note the Dec 6 read should carry: the incumbent mean already
correlates 0.84 with the line, so a +0.15 correlation gain demands 0.99 —
near the mathematical ceiling for any pregame mean. The defect the ruling
identified is real but lives in the mean's *scale* (slope 0.749 vs the
line), not its correlation, and on scale Mean v2 does repair it. The bar
as written measures the wrong axis of the defect; it is reported as
written, not rewritten.

## Grading detail

Paired protocols replicate MOD-NHL-SV-v1.1 exactly (strict split fit
≤ 2025-09-30; walk-forward monthly refits from 2025-01; bank on the
pinned Nov 25-vintage box master, settled-vs-box discrepancy reproduced
through the v1.1 bank frame). The v1 arm was re-run through this harness
first and reproduces v1.1's published numbers to 4 decimals (split mix
LL 0.6964, WF mix LL 0.6941, WF bias +0.95pp, WF slope 0.446; bank guard
bias −0.63pp, LL 0.6876) before any v2 number was read.

**Archive, walk-forward (n = 4,442):** LL 0.6941 → 0.6917 (gain +0.0024 ±
0.0018); slope 0.446 → 0.586; bias +0.95 → +1.13pp.

**Archive, strict split (n = 2,920):** LL 0.6964 → 0.6912 (gain +0.0052 ±
0.0021 — this protocol alone clears bar 2's archive terms); slope 0.278
→ 0.611; bias +0.69pp.

**Folds (walk-forward, by season):**

| Fold | n | LL v1 | LL v2 | Gain | Slope v1 → v2 | Bias v2 |
|---|---|---|---|---|---|---|
| 2024-25 | 1,522 | 0.6897 | 0.6926 | −0.0030 ± 0.0032 | 0.731 → 0.539 | +1.80pp |
| 2025-26 | 2,729 | 0.6971 | 0.6913 | +0.0058 ± 0.0022 | 0.180 → 0.591 | +0.34pp |
| 2026-27 | 191 | 0.6873 | 0.6899 | −0.0026 ± 0.0102 | 0.494 → 0.322 | +7.12pp |

The gain is a 2025-26 phenomenon. In 2024-25 the new mean is slightly
worse and its slope degrades; the 2026-27 fold (191 October rows) is
small and noisy with a large positive bias. Fold heterogeneity this size
is itself evidence against promotion.

**Bank (349 rows, Nov 2–25 2026, mixture + walk-forward guard):** bias
−3.50pp (v1: −0.63pp), 95% cluster CI [−9.39, +2.74]pp; paired LL gain
−0.0237 ± 0.0095; probability slope ≈ −0.05 (v1: 0.72); mean
p_model − p_close = −2.89pp. Count level is *not* the bank problem: the
guarded count bias is +0.03 saves (unguarded −0.26, vs v1's −0.46), and
the guard factors stay near 1 (0.91–1.03) because the counts give it
nothing to correct. The failure is ordering: on this priced population
the new mean's deviations from the line carry almost no outcome signal,
where the incumbent's do. That is the priced-population effect the
root-cause audit documented, and a team-volume mean does not survive it.

## What was built

mu_v2 = E[SOG faced] × SV% prior, fed into the *unchanged* five-component
mixture (component machinery refit under the identical protocols, as in
v1.1) and the *unchanged* bank level guard.

- **Expected shots faced (Rank 1):** log-linear ridge over walk-forward
  trailing rates (last 40 team games, shrunk 10 games toward
  league-to-date): opponent SOG/60 and Fenwick/60, own SOG-against/60
  suppression, opponent 5v5 SOG/60 and own 5v5 suppression from the PBP
  extract, a power-play term (opponent PP SOG/game × own PIM propensity)
  and a shorthanded term, a venue rink factor (trailing total SOG at the
  arena vs league, shrunk 20 games), home/away, and a score-state margin
  prior from walk-forward goal rates. Monthly walk-forward refits on a
  trailing 12-month window (the league's shot volume fell 60.6 → 56.5 →
  55.7 total SOG/game across 2023-24 → 2025-26; an expanding fit would
  lag the level), alpha chosen on an inner validation slice inside each
  fit window, Duan smearing on exponentiation. Out-of-sample team-level
  fit: predicted vs realized net SOG against, mean 27.42 vs 27.79,
  RMSE 6.16 on a 6.49 sd.
- **Rest/travel (Rank 2):** own B2B, opponent B2B, own 3-in-4, road-trip
  game ≥ 3 — four binary covariates on team volume only, never on SV%.
- **SV% prior:** career through strictly prior seasons (<s), shrunk with
  a 1,200-shot prior toward the league rate, bounded [0.895, 0.918].
  Rookies price at the league rate.
- **Target hygiene:** team SOG against minus empty-net goals against
  (PBP `empty_net` flag; goalie_id is null on 100% of EN shots, verified).
- **Forbidden and absent:** goalie form state; any market-line input;
  any fitted exposure weight on the 163 bank games.
- **Era check (as tasked):** shot *volume* declines smoothly (~1.5–7%
  per season, no step at the tip-in boundary — that drift was a goal
  probability phenomenon). No era split was imposed; trailing-rate
  features plus trailing-12-month fits track the level. This is a
  documented non-action, with the season table in
  `outputs/feature_diagnostics.json`.

## Defect found and fixed during the build

The PBP extract ends Nov 14, 2026 (100% of games through that date, 0%
after). The first feature build let uncovered games enter PBP trailing
sums as zeros, dragging Fenwick/5v5 rates down for exactly the bank
window. Caught because the bank bias (−6.39pp) was inconsistent with the
bank count level; fixed by computing all PBP-derived rates on covered
games only and carrying them forward (bank bias improved to −3.50pp; the
bank log-loss failure is *not* this defect — it persists at full PBP
coverage on the archive-side rows and is broad-based across rows, not a
tail artifact).

## Dec 6 reading (RUL-20261202-C Q1 three prongs)

Full machine-readable table in `outputs/dec6_reading.json`. Summary for
the candidate (Mean v2) and the incumbent mixture:

- **Prong 1 (bias):** v2 archive +1.13pp (pass), bank −3.50pp with CI
  covering 0 but magnitude beyond ±1.50pp and mean p − p_close −2.89pp
  (**fail**). Incumbent: archive +0.95pp, bank −0.63pp, mean diff −0.02pp
  (pass, as in v1.1).
- **Prong 2a (relative slope):** floor 0.67 per the ruling (0.85 × the
  0.79 consensus slope, which this harness reproduces on the strict-split
  population: 0.791). v2 WF slope 0.586, split 0.611 (**fail**);
  incumbent 0.446 / 0.278 (fail). Caution for Dec 6: on the *pooled WF*
  rows the same consensus slopes 1.222 under this harness (fold
  heterogeneity inflates the pooled logit slope), which would put the
  floor at 1.04. The Dec 6 read must pin one population before applying
  this prong; the verdict is fail under either floor.
- **Prong 2b (line-free count slope):** v2 β = 0.945 (pass); incumbent
  β = 1.113 (pass).
- **Prong 3 (blend gate):** v2 passes (above). The incumbent's blend also
  gains (w* = 0.35, +0.0023 ± 0.0007, in `dec6_reading.json`).
- **Liquidity prong:** not gradable from build inputs (as in v1.1); it
  belongs to the Dec 6 live read.

Net for Dec 6: with Mean v2 killed, the gate reads on the incumbent
mixture as v1.1 left it — bias prong passes, slope prong fails — plus a
now-documented fact: a bottom-up volume mean repairs the incumbent's
scale (line slope 0.75 → 0.93, line-free β 1.11 → 0.95) and improves
archive log loss, but does not reach slope 0.67 and does not transfer to
the priced bank population.

## Shift-data QA (Rank 3, hygiene only)

Deterministic audit, nothing fit: on the 163 bank games, the shifts
pull's starter early-exit rate is 13.5% vs a 26.7% pull-or-hook rate from
the archive labels on the same games; agreement 81.7% on the 180 starters
present in both. The gap is the known yo-yo-pull blind spot (a pulled
goalie who returns leaves no last-shift trace), consistent with stage C
of v1.1. Shift data was used for nothing else. Detail in
`outputs/qa_shifts.json`.

## Files

- `code/build_features.py` — team-game frame, trailing features, SV%
  priors, walk-forward ridge, mu_v2 for all 6,505 goalie-games
- `code/grade.py` — paired archive + bank grading with v1 reproduction
  checks asserted before v2 is read
- `code/finalize.py` — kill bar, Dec 6 reading table, shifts QA, ledger
- `outputs/metrics.json` — full archive/bank/blend results with folds
- `outputs/kill_bar.json`, `outputs/dec6_reading.json`,
  `outputs/kill_ledger_row.json`, `outputs/qa_shifts.json`,
  `outputs/feature_diagnostics.json`
- `outputs/grades_split_paired.parquet`, `outputs/grades_wf_paired.parquet`,
  `outputs/bank_grades_paired.parquet` — row-level paired grades
- `outputs/team_game_features.parquet`, `outputs/mu_v2_goalie_games.parquet`
