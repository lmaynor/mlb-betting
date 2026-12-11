# MOD-NHL-SV-v1.1 — Game-Script Mixture Saves Model: Build Report

Built Dec 2, 2026 (pulled forward from Dec 3 on owner order). Build and grade
only; nothing was served, no serving weights were touched. Code in `code/`,
graded artifacts in `out/`.

## Verdict

**The mixture fixes the defect it was prescribed for, and does not beat the
NegBin overall on the archive. It does not clear the Dec 6 historical OOF
gate, because the gate's slope prong fails for the mixture and the incumbent
alike.**

The three headline questions, answered directly:

1. **Mixture vs the current single NegBin, paired log loss.** In the clean
   cell: **the mixture wins decisively in both protocols** (−0.0085 and
   −0.0077 log loss per row; clean-cell bias −9.3 → −6.3pp and −8.2 → −5.1pp).
   It also wins the OT and shootout cells. **Overall on the archive it is a
   statistical tie** (−0.0002 ± 0.0011 strict split; +0.00004 ± 0.0009
   walk-forward): the clean/OT/shootout gains are returned in the hook and
   pulled cells, where the realized script is the one thing a pregame model
   cannot know and the incumbent's single fat distribution is accidentally
   protective. On the forward OPS-20 bank the mixture does edge the NegBin
   (paired log loss −0.0043 ± 0.0039), short of decisive.
2. **Bank biases after the level guard** (349 priced rows, graded on pinned
   box saves, guard fit walk-forward on priced rows only): count bias
   **+0.01 saves** (from −0.46 unguarded); probability bias **−0.63pp**
   (from −5.33pp as served; mixture alone −3.59pp, guard alone on the old
   NegBin −2.62pp).
3. **RUL-20261202 historical OOF bars** (n ≥ 2,000 distinct goalie-starts,
   1 main line per start, bias < 1.25pp, slope in [0.90, 1.15]): the mixture
   **clears the bias prong** (+0.45pp strict split, +0.95pp walk-forward —
   the incumbent fails it at −2.56 / −2.16pp) and **fails the slope prong**
   (0.28 / 0.45 vs [0.90, 1.15]; the incumbent also fails at 0.31 / 0.50).
   The slope failure is not a distribution-shape problem: it measures how
   much signal the underlying mu carries against the market line, and on the
   same rows the devigged consensus itself only slopes 0.79. No wrapper
   around this mu can repair it. **The Dec 6 gate, if run on these bars,
   fails on slope regardless of which of the two models is read.**

An oracle diagnostic bounds the remaining error: with realized-script
weights the same fitted components score log loss 0.658 (vs 0.697 baseline)
and win every cell, hooks by 0.42 per row. The component distributions are
right; pregame script unpredictability is the binding constraint, and the
pregame weights are aggregate-calibrated (predicted mix vs realized mix:
pulled 0.238 vs 0.236, hook 0.055 vs 0.055, OT 0.148 vs 0.158).

## What was built

A five-component game-script mixture wrapped around the existing model mu,
exactly per the root-cause prescription:

- **Components** (NegBin each, mean = mu × s_c, dispersion a_c, MLE on
  labeled goalie-games). Fitted values, strict-split fit (≤ 2025-09-30,
  n = 2,796 goalie-games):

  | Component | s_c | a_c | n | Reading |
  |---|---|---|---|---|
  | clean | 1.039 | 0.019 | 1,418 | full-game saves run ~4% above mu |
  | pulled | 0.963 | 0.016 | 662 | EN pull costs ~4% of saves |
  | hook | 0.501 | 0.238 | 153 | half a game, very wide |
  | ot | 1.071 | 0.024 | 413 | OT-decided adds ~7% |
  | shootout | 1.123 | 0.009 | 150 | full 65 minutes adds ~12% |

  Within-script dispersion (0.009–0.024 for the four full-game scripts) is
  far below the served pooled alpha (0.04–0.05): most of the pooled alpha
  was script variance, which is what the mixture exists to carry.
- **Pregame component probabilities** from trailing rates only: team pull /
  hook / OT / shootout rates over the last 40 team games and the goalie's
  own hook rate over his last 30 starts, hierarchically shrunk toward
  league base rates from the fit window. Playoff games get shootout
  probability 0 (known pregame). No other features; in particular **no
  danger covariates** (per NHL-XG-01 and the prescription) and no shot
  features of any kind, so the tip-in era rule does not bind — play-by-play
  was used only to *label* historical pulls, the audit's own method.
- **Labels** (exclusive, priority hook > shootout > OT > pulled > clean)
  for all 6,234 RES-07 goalie-games: hooks from box TOI (backup played
  ≥ 120s and starter TOI ≤ 3540s), OT/shootout from the games master,
  pulls from PBP empty-net shots in period 3. Label mix over all starts:
  clean 48.7%, pulled 23.5%, OT 15.4%, shootout 7.0%, hook 5.4% — close to
  the audit's priced-row reference mix (52/22/14/7/6). My baseline cell
  biases reproduce the audit's archive cells closely (clean −8.2 vs −7.1,
  shootout −15.3 vs −16.6, hook +41.2 vs +41.6, pulled +9.7 vs +8.1pp on
  the walk-forward window), which validates the labeling against theirs.
- **Level guard** (bank only, per prescription): multiplicative mu factor
  fit walk-forward on prior priced bank rows only, shrunk toward 1 with a
  6-row prior at mu = 24. Factors ranged 0.940–1.056 over the window.
- **Not done, per prescription:** the served alpha was not retuned (the
  baseline keeps every row's own banked alpha; on the bank, mu was
  recovered by inverting the served price at the audit's recovered
  alpha = 0.04, forward reproduction error ~1e-12). Pulls and OT were not
  adjusted in the mean — they enter only as mixture components. The
  mixture's component dispersions are MLE fits of the new distribution
  itself, not a retune of the served alpha as a bias lever.

## Grading — archive replay (RES-07, 5,329 priced rows)

Two strict out-of-time protocols. Baseline is each row's banked p_model
(NegBin(mu, row alpha); reproduction verified exact in exploration).

**Strict split** — fit ≤ 2025-09-30, grade 2,920 priced rows ≥ 2025-10-01:

| | Log loss | Bias | Slope |
|---|---|---|---|
| NegBin (incumbent) | 0.6966 | −2.56pp | 0.305 |
| Mixture | 0.6964 | +0.45pp | 0.278 |

Paired log-loss difference (mixture − incumbent): −0.0002 ± 0.0011
(game-clustered SE). Cell table:

| Cell | n | LL base | LL mix | Δ | Bias base | Bias mix |
|---|---|---|---|---|---|---|
| clean | 1,363 | 0.6995 | 0.6910 | **−0.0085** | −9.3pp | −6.3pp |
| ot | 460 | 0.7085 | 0.6989 | **−0.0096** | −10.9pp | −7.9pp |
| shootout | 246 | 0.7043 | 0.6901 | **−0.0141** | −13.5pp | −10.4pp |
| pulled | 690 | 0.6893 | 0.7042 | +0.0149 | +9.9pp | +12.9pp |
| hook | 161 | 0.6583 | 0.7111 | +0.0528 | +41.4pp | +44.3pp |

**Walk-forward** — monthly refits, 4,442 priced rows graded from 2025-01:
overall log loss 0.6941 vs 0.6941 (paired +0.00004 ± 0.0009); bias −2.16 →
+0.95pp; slope 0.497 → 0.446. Cells repeat the split's pattern (clean
−0.0077, OT −0.0094, shootout −0.0174, pulled +0.0149, hook +0.0539).

Reading: per the kill-ledger standard the audit set — paired log loss by
row plus the cell table — the mixture **has** fixed the named defect (the
clean cell, where the bias lives, improves on both grade and bias, as do
the long-game cells), and it **has not** earned an overall win, because a
pregame model cannot know which specific games end in a hook or a pull,
and on those rows the incumbent's over-wide single distribution loses
less. The residual clean-cell bias (−5 to −6pp) is the level problem the
guard addresses on the priced population; it is not distribution shape.

## Grading — OPS-20 priced bank (349 rows, Nov 2–25 2026)

Graded on **official box saves from the pinned Nov 25-vintage master**
(`modeling-build1-cache/NHL/`). Vintage pinned because it is the latest
master, the one the root-cause audit graded on, and the one carrying the
post-hoc revisions (it disagrees with the Nov 14 snapshot on 868
historical goalie rows, saves only). The paper track's settled actuals
disagree with the pinned box on exactly 50 of 349 rows with 6 grade flips
(reproduced exactly from the audit); all bank grades below use box saves,
per prescription — the discrepancy is reported, not resolved.

| Variant | Prob. bias | Log loss | Brier | Slope |
|---|---|---|---|---|
| As served (NegBin) | −5.33pp | 0.6907 | 0.2487 | 0.98 |
| Mixture | −3.59pp | 0.6864 | 0.2466 | 0.92 |
| Mixture + level guard | **−0.63pp** | 0.6876 | 0.2472 | 0.72 |
| NegBin + level guard | −2.62pp | 0.6896 | 0.2481 | 0.75 |

Count bias: mu − box actual = −0.46 saves; with the guard, +0.01.
Paired log loss vs as-served: mixture −0.0043 ± 0.0039; mixture + guard
−0.0031 ± 0.0073 (game-clustered SEs).

Live-read analogues from RUL-20261202 Part 2(b), computed on this bank for
reference (the formal live read is Dec 6's, on deduplicated live rows):
realized bias of mixture + guard is −0.63pp with cluster SE 3.09pp, so
|bias| ≤ 2 × SE holds and the 95% cluster-bootstrap CI [−6.49, +5.53]pp
covers 0; Brier and log loss both improve on the incumbent (> 0
improvement prong holds). Against the bank's market price, mixture +
guard averages −0.02pp (the ≤ 1.50pp mean-difference bar would hold);
the slope-of-consensus prong is **not evaluable from this bank** — its
p_market column is a near-constant ≈ 0.49 (sd 0.02) at every line,
because books express their view by moving the line, not the price. The
executable-liquidity bar is likewise not gradable from this build's
inputs; it belongs to the Dec 6 live read.

## Gate statement (RUL-20261202, historical OOF)

- n ≥ 2,000 distinct goalie-starts, 1 main line per start: **met**
  (2,920 strict split; 4,442 walk-forward; the replay carries exactly one
  line per start).
- Realized bias < 1.25pp: **mixture passes** (+0.45 / +0.95pp);
  incumbent fails (−2.56 / −2.16pp).
- Slope in [0.90, 1.15]: **both fail** (mixture 0.28 / 0.45; incumbent
  0.31 / 0.50). This prong is a property of the signal in mu against the
  market line, not of the count distribution — the mixture was never
  going to move it, and it does not.
- **Overall: the build does not clear the gate.** What it changes for the
  Dec 6 read: the bias prong flips from fail to pass, the clean cell is
  repaired, and the priced-population level is guarded walk-forward.
  What it does not change: the slope prong, which will fail the gate for
  any model wrapped around the current mu.

## Limitations and open items

- Component weights use trailing rates only. Pulls and hooks depend on
  the in-game script (late score state, a bad night), which trailing
  rates capture only in aggregate; the oracle diagnostic (log loss 0.658
  with realized weights) measures exactly how much room that leaves.
  A pregame margin/spread signal for pull probability is the obvious
  next feature and is outside this prescription.
- Shootout base rate drifted: fit-window 5.4% vs holdout realized 8.4%
  of priced rows; trailing team rates absorb some of this, the frozen
  base rate does not.
- Trailing history for bank rows after Nov 14 uses a TOI-based pull rule
  for Nov 15–25 (validated against PBP labels on the archive: 87.2%
  agreement, rate 30.0% vs 32.6%); pulls in games that reached OT are
  undetectable from box TOI and counted 0 there, understating late-Nov
  pull rates by well under 1pp. Bank results were unchanged to the
  second decimal under an alternative shifts-based extension.
- Playoff games (336 pred rows) sit inside the same components with
  shootout probability zeroed; playoff OT is open-ended, so the OT
  component's fitted scale (regular-season dominated) understates
  playoff game length.
- The bank's mu was inverted from served prices at alpha = 0.04 rather
  than read from banked feature frames (which were not banked — the
  audit's open wiring gap). The inversion is exact, but the served
  frames should still be banked before any future level slip needs a
  decomposition.

## Files

- `code/stage_a_labels.py`, `code/mixture.py`,
  `code/stage_b_grade_archive.py`, `code/stage_c_grade_bank.py`
- `out/goalie_game_labels.parquet` — all 6,234 goalie-games with labels
  and trailing counts
- `out/grades_split.parquet`, `out/grades_wf.parquet` — row-level archive
  grades (p_base, p_mix, cell, outcome)
- `out/cell_table_split.csv`, `out/cell_table_wf.csv`
- `out/archive_results.json`, `out/component_params_split.json`
- `out/bank_grades.parquet`, `out/bank_results.json` — row-level bank
  grades incl. guard factors
- `out/gate_bars.json` — the gate statement in machine-readable form
