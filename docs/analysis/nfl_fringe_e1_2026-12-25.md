# NFL fringe E1 walk-forward (MOD-04 cluster e): result, 2026-12-25

Status: RESEARCH, UNVALIDATED. Nothing here is served, wired or deployed. No edge is claimed. Run locally on 2026-12-24/25 from
`scripts/mod04e_walkforward.py` (unchanged) on `origin/main` at `6cf8819d`. Raw output: `nfl_fringe_e1_2026-12-25_results.json`.

## Verdict

**The MOD-04e game-script model does not beat the BettingPros market on any gradeable family.** Seven of eight families were graded, and every
one fails the preregistered gate by a wide margin. The eighth, anytime TD, was NOT graded (zero rows) because of a data-format gap in the harness,
not because of anything about the model. By the cluster (e) kill rule, total walk-forward failure means NFL fringe is accepted as LEVEL-ONLY
(c = 0.00) and NFL model building stops; see "What this does and does not settle" for why I would not treat that as final yet.

## Setup (as preregistered, nothing changed)

- Harness: `scripts/mod04e_walkforward.py --seasons 2024,2025`; 36 scored weekly folds. For each scored week: train on seasons S-3..S-1 plus the
  weeks of season S before it, score that week untouched.
- Market: BettingPros consensus per (date, player, market) from `Odds/bettingpros_nfl/<market>/` (GCS, read-only). Pushes are removed for
  over/under families. Benchmark: the repo XGBoost model (`nfl/models/props.py`) on the same folds where a spec exists.
- Gate (from the cluster (e) preregistration in `beezy-ops/model-operationalization-log-2026-11-24.md`): a family passes only with a walk-forward
  log-loss beat over the market of at least +0.0050, raw slope in [0.75, 1.33] and ECE <= 0.035. Live forward evidence (>= 200 cleanly matched rows per
  family) is a further, separate requirement that is not met.
- Execution note: the first 2025 run crashed on a Google Cloud Storage read timeout after five families. The remaining three (`pass_completions`,
  `interceptions`, `rush_yds`) were rerun alone with `--families` on the same feature cache, and all row checkpoints were merged. The harness
  stores each fold's rows as it goes, so the split does not change any family's result.

## Results (market log-loss minus model log-loss: positive means the model beats the market)

| Family | n | Model LL | Market LL | XGBoost LL | Market minus model | Slope (gate 0.75-1.33) | ECE (gate <= 0.035) |
|---|---|---|---|---|---|---|---|
| receptions | 6,572 | 0.7359 | 0.6805 | 0.7043 | -0.0554 | 0.194 | 0.106 |
| rec_yds | 6,949 | 0.7549 | 0.6931 | 0.7172 | -0.0618 | 0.067 | 0.117 |
| rush_attempts | 2,772 | 0.7811 | 0.6881 | 0.7405 | -0.0930 | 0.129 | 0.129 |
| anytime_td | 0 | not graded | not graded | not graded | not graded | not graded | not graded |
| pass_attempts | 1,064 | 0.7674 | 0.6927 | 0.8984 | -0.0747 | 0.226 | 0.160 |
| pass_completions | 1,063 | 0.7800 | 0.6911 | 0.8769 | -0.0889 | 0.193 | 0.176 |
| interceptions | 1,073 | 1.8632 | 0.6840 | n/a | -1.1792 | 1.473 | 0.460 |
| rush_yds | 3,360 | 0.7571 | 0.6830 | 0.7682 | -0.0741 | 0.178 | 0.126 |

The paired z-statistics for model minus market (positive = model worse) run from 4.9 to 20.1, so these gaps are not noise. The XGBoost
benchmark is also worse than the market on every family it covers (it is closer than the game-script model on receptions, rec_yds and rush_attempts,
and further away on pass attempts, pass completions and rush_yds).

## Reading the numbers

- Both models are worse than a coin flip on lines priced near 50/50 (log-loss above ln 2 = 0.693), and the market sits at 0.68 to 0.69. Slopes of
  0.07 to 0.23 mean the model's probabilities carry little of the outcome signal at the market line; they are far too extreme. This pattern is
  what an uncalibrated count model with no market information looks like against an efficient consensus. It is consistent with a model that does
  not know the line, but I did not isolate the cause, so treat "overconfident and uninformative at the line" as a description, not a diagnosis.
- **Interceptions is degenerate** (log-loss 1.86, slope 1.47, ECE 0.46, no XGBoost spec). That is worse than any plausible model and should be
  looked at as a possible fit or pricing problem for this family before reading anything into it.
- **Anytime TD was not graded.** For the BettingPros `touchdown-scored` market the `side` column holds the player's name rather than
  over/under or yes/no (confirmed on three day files in 2025-12). `consensus_from_bp` keeps only rows whose side is over/yes/under/no, so every row
  is dropped and the family scores 0 rows in all 36 folds (log line: `family anytime_td: loading ...`, then no rows). The data also appears to
  carry only the "yes" price (line 1), so a de-vigged two-sided probability cannot be built from it without assuming a hold. I did not invent one.
  Anytime TD was one of the two families named as promotion candidates, so this gap matters.

## What this does and does not settle

- Settles: on 2024 and 2025 walk-forward data, the game-script model as built is not competitive with the BettingPros consensus on seven families,
  and the shipped default blend weight c = 0.00 for NFL fringe is the right default. Nothing here supports any NFL fringe serving change.
- Does not settle: (a) anytime TD, which needs a harness change to read the yes-only market (and an explicit, preregistered treatment of the hold)
  before it can be graded; (b) whether the very low slopes reflect a modeling gap or a probability-construction problem in `mdl.p_over` at the
  line, because no earlier E1 completed to compare against (the Nov 25 runs produced no verdict); (c) the interceptions anomaly.
- Not claimed: no forward evidence, no CLV, no ROI. The cluster (e) kill rule would stop NFL model building on this result. That is the owner's
  decision to make after (a) to (c) are looked at; I have not changed any threshold, family list or gate.

## Variants and multiple testing

One model, eight families, the gate fixed in advance, no thresholds chosen after seeing results, no variants tried. Because every graded family
fails, no multiple-testing correction is needed to reach the verdict.

## Reproduce

```bash
export MLB_GCS_BUCKET=concrete-crow-445205-m4-mlb-data
A="--progress --feat-cache <dir>/feat_cache --cache-dir <dir>/bp_cache"
python scripts/mod04e_walkforward.py --seasons 2024 $A --out wf2024.json --rows-out rows2024.jsonl
python scripts/mod04e_walkforward.py --seasons 2025 --families receptions,rec_yds,rush_attempts,anytime_td,pass_attempts $A --out wf2025.json --rows-out rows2025.jsonl
python scripts/mod04e_walkforward.py --seasons 2025 --families pass_completions,interceptions,rush_yds $A --out wf2025b.json --rows-out rows2025b.jsonl
python scripts/mod04e_walkforward.py --seasons 2024,2025 --merge-rows rows2024.jsonl,rows2025.jsonl,rows2025b.jsonl --out wf_full.json
```

Environment: `docs/solutions/conventions/local-modeling-runs-python314-gcs.md` (on the docs branch `docs/modeling-runs-2026-12-24`). About 3
hours of wall time on a laptop, most of it the 2025 season.
