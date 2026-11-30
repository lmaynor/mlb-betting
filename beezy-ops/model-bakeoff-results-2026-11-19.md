# RES-16 model bake-off: results (Nov 19, 2026)

Pre-registration: `~/workspace/beezy/model-bakeoff-prereg-2026-11-19.md` (written before any model was fit). Code, frames, predictions, and full numeric output: `~/workspace/beezy/bakeoff-outputs/` (`results.csv` / `results.json`). Measurement only; nothing in production was changed.

## The answer in plain words

Luc asked why we do not use more advanced modeling, and whether a modern learned model would beat what we serve. We trained one (gradient boosting, on four-plus seasons of banked player history) and walked it forward against the exact numbers we serve today, in 22 market cells, on roughly 31,600 graded main-line rows and 8,500 milestone rows.

**The gap is not mainly the model class.** In 17 of 22 cells, the learned model blended with the market by the same procedure production uses is statistically indistinguishable from what we serve. The clearest evidence of why: the blend-fitting procedure itself assigned the learned leg **zero weight** in most cells. On the calibration blocks, the learned leg did not beat the market, so the procedure ignored it, and the "learned" served number became the market number. Our production leg earns positive weight in those same cells because it was built as a market residual; a general-purpose learned model trained on player history mostly re-derives the market and adds variance.

**Where the learned model genuinely won: the NBA points 10+ milestone, and it was not close.** Log-loss 0.514 for the learned blend vs 0.591 for the production Form A tail (difference +0.0496, 95% CI [+0.0227, +0.0765], positive in every scored block). The learned leg also beat the Form A tail head-to-head, unblended (0.551 vs 0.614), and it is the only cell family where the blend fitter consistently gave the learned leg real weight (0.15 to 0.22). This is the same weakness RES-15 found from the other direction: our 10+ points marginals run hot (production ECE here is 0.073, far over the 0.015 doctrine bar; the learned blend's is 0.037).

**Where production won:** NBA rebounds 10+ and assists 10+ milestones, where the Form A tails are genuinely good (they beat the learned model and the market), and NHL goals by a hair (−0.0014 at n=5,066; production's own blend adds a small real edge over the market there, which a zero-weight learned blend cannot match).

**One verdict needs an honest label:** NFL rushing attempts reads LEARNED WINS, but the learned leg got zero blend weight there too. That verdict really says the market alone beat our served number on 194 rows over 9 dates. It is a small-sample production weakness, not a learned-model win.

**The raw legs tell a more favorable story for the learned model, and it still does not change the conclusion.** Unblended, the learned distribution beat the production distribution in 7 cells (NBA points, points 10+, NHL goals, NHL assists, NHL points, NFL anytime TD, and it tied most others). The learned model is a better raw forecaster than our empirical engine in several places. But the market is better than both legs, and once each leg is blended with the market under the same rule, the served numbers converge. The binding constraint is the market anchor, not the forecaster.

**The market-as-feature variant (b) failed as constructed and proves nothing either way.** It could only train on the few hundred earlier panel rows, and it produced far worse probabilities than every other source (NBA main-line log-loss 0.87–0.92 vs ~0.68 for everything else). That is data starvation in the probe's design, not a measurement of what a market-aware model trained at scale could do. It is reported as inconclusive.

**Calibration is nobody's win.** Production's ECE exceeds the standing 0.015 bar in several cells in this window (NBA rebounds 0.027, threes 0.028, NHL assists 0.030, points 10+ 0.073). The learned blends are not systematically better (NHL saves 0.069; NFL interceptions 0.156 on n=88).

**Bottom line for the modeling question:** swapping in a modern model class wholesale buys nothing measurable on main lines, because the served number is dominated by the market blend. The one concrete, adoptable finding is the points 10+ tail, with the raw-leg results in NHL skater stats and NFL anytime TD as secondary candidates. Any adoption is Luc's separate call; this run changed nothing.

## Per-cell results, primary comparison (learned blend vs production served vs market)

ΔLL is production log-loss minus learned-blend log-loss; positive favors the learned model. CIs are date-clustered 95% intervals. Primary rows are the blocks after each cell's calibration seed block.

| Cell | n (primary) | LL production | LL learned blend | LL market | ΔLL [95% CI] | Verdict | ECE prod | ECE learned |
|---|---|---|---|---|---|---|---|---|
| NBA points | 1366 | 0.6924 | 0.6928 | 0.6921 | +0.0002 [-0.0020, +0.0023] | TIE | 0.021 | 0.020 |
| NBA rebounds | 1305 | 0.6818 | 0.6821 | 0.6821 | -0.0004 [-0.0015, +0.0008] | TIE | 0.027 | 0.028 |
| NBA assists | 1103 | 0.6825 | 0.6833 | 0.6833 | +0.0001 [-0.0018, +0.0020] | TIE | 0.011 | 0.016 |
| NBA threes | 1161 | 0.6801 | 0.6807 | 0.6807 | +0.0002 [-0.0017, +0.0020] | TIE | 0.028 | 0.021 |
| NBA points 10+ | 1109 | 0.5910 | 0.5136 | 0.5117 | +0.0496 [+0.0227, +0.0765] | LEARNED WINS | 0.073 | 0.037 |
| NBA rebounds 10+ | 1244 | 0.2345 | 0.2411 | 0.2411 | -0.0077 [-0.0152, -0.0002] | PRODUCTION WINS | 0.024 | 0.041 |
| NBA assists 10+ | 602 | 0.1320 | 0.1431 | 0.1431 | -0.0142 [-0.0185, -0.0099] | PRODUCTION WINS | 0.034 | 0.046 |
| NHL goals | 5066 | 0.3971 | 0.3984 | 0.3984 | -0.0014 [-0.0025, -0.0003] | PRODUCTION WINS | 0.016 | 0.019 |
| NHL assists | 3176 | 0.5879 | 0.5884 | 0.5884 | -0.0007 [-0.0017, +0.0003] | TIE | 0.030 | 0.037 |
| NHL points | 3775 | 0.6356 | 0.6360 | 0.6360 | -0.0005 [-0.0012, +0.0001] | TIE | 0.020 | 0.021 |
| NHL shots on goal | 2940 | 0.6774 | 0.6780 | 0.6780 | +0.0000 [-0.0012, +0.0013] | TIE | 0.016 | 0.019 |
| NHL saves | 260 | 0.6896 | 0.6881 | 0.6908 | +0.0059 [-0.0060, +0.0177] | TIE | 0.032 | 0.069 |
| NFL anytime TD | 261 | 0.4603 | 0.4554 | 0.4554 | +0.0040 [-0.0028, +0.0109] | TIE | 0.025 | 0.035 |
| NFL receptions | 584 | 0.6797 | 0.6765 | 0.6819 | -0.0018 [-0.0075, +0.0040] | TIE | 0.046 | 0.041 |
| NFL receiving yards | 528 | 0.6886 | 0.6872 | 0.6912 | +0.0047 [-0.0047, +0.0141] | TIE | 0.028 | 0.016 |
| NFL rushing yards | 256 | 0.6865 | 0.6870 | 0.6867 | -0.0021 [-0.0100, +0.0058] | TIE | 0.015 | 0.015 |
| NFL rushing attempts | 194 | 0.7054 | 0.6985 | 0.6985 | +0.0143 [+0.0024, +0.0263] | LEARNED WINS* | 0.047 | 0.052 |
| NFL passing yards | 88 | 0.6910 | 0.6903 | 0.6929 | +0.0061 [-0.0156, +0.0279] | TIE | 0.035 | 0.037 |
| NFL pass completions | 88 | 0.6964 | 0.6839 | 0.6840 | +0.0161 [-0.0037, +0.0360] | TIE | 0.064 | 0.089 |
| NFL pass attempts | 88 | 0.7027 | 0.6954 | 0.6954 | +0.0102 [-0.0080, +0.0284] | TIE | 0.077 | 0.044 |
| NFL passing TDs | 86 | 0.6678 | 0.6715 | 0.6715 | -0.0007 [-0.0062, +0.0048] | TIE | 0.075 | 0.080 |
| NFL interceptions | 88 | 0.6899 | 0.7650 | 0.6870 | -0.0740 [-0.2285, +0.0806] | TIE | 0.082 | 0.156 |

\* NFL rushing attempts: the learned leg's fitted blend weight was 0.00 in every block, so the "learned blend" column is the market. Read this verdict as market-beats-served on a small sample, not as a learned-model win.

**Verdict counts (primary): LEARNED WINS 2 (one of them the market artifact above), TIE 17, PRODUCTION WINS 3.**

Fitted blend weights worth noting: the learned leg earned weight only in NBA points (0.08/0.22/0.00 by block), points 10+ (0.15–0.22 throughout), NHL saves (0.01/0.55/0.42), and scattered NFL cells in single blocks. Everywhere else the walk-forward fitter set it to zero.

## Secondary read: raw legs head-to-head (unblended, all blocks)

| Cell | n (raw) | LL production leg | LL learned leg | ΔLL raw [CI] | Raw verdict |
|---|---|---|---|---|---|
| NBA points | 1669 | 0.7628 | 0.7392 | +0.0270 [+0.0020, +0.0519] | LEARNED WINS |
| NBA rebounds | 1604 | 0.7098 | 0.7181 | -0.0099 [-0.0307, +0.0109] | TIE |
| NBA assists | 1401 | 0.7048 | 0.7063 | -0.0026 [-0.0219, +0.0168] | TIE |
| NBA threes | 1441 | 0.6970 | 0.6944 | +0.0002 [-0.0079, +0.0083] | TIE |
| NBA points 10+ | 3026 | 0.6140 | 0.5507 | +0.0383 [+0.0200, +0.0565] | LEARNED WINS |
| NBA rebounds 10+ | 3532 | 0.2323 | 0.2488 | -0.0178 [-0.0235, -0.0122] | PRODUCTION WINS |
| NBA assists 10+ | 1985 | 0.1419 | 0.1637 | -0.0251 [-0.0308, -0.0193] | PRODUCTION WINS |
| NHL goals | 7111 | 0.4119 | 0.3974 | +0.0147 [+0.0070, +0.0224] | LEARNED WINS |
| NHL assists | 4656 | 0.6005 | 0.5863 | +0.0101 [+0.0027, +0.0176] | LEARNED WINS |
| NHL points | 5395 | 0.6474 | 0.6385 | +0.0098 [+0.0027, +0.0169] | LEARNED WINS |
| NHL shots on goal | 4232 | 0.6885 | 0.6864 | +0.0018 [-0.0048, +0.0083] | TIE |
| NHL saves | 363 | 0.7132 | 0.6968 | +0.0162 [-0.0246, +0.0570] | TIE |
| NFL anytime TD | 1208 | 0.5293 | 0.4627 | +0.0735 [+0.0170, +0.1301] | LEARNED WINS |
| NFL receptions | 743 | 0.7163 | 0.7084 | +0.0043 [-0.0110, +0.0197] | TIE |
| NFL receiving yards | 687 | 0.7758 | 0.7001 | +0.0642 [-0.0086, +0.1369] | TIE |
| NFL rushing yards | 329 | 0.7975 | 0.7537 | +0.0217 [-0.0762, +0.1196] | TIE |
| NFL rushing attempts | 245 | 0.8948 | 0.8299 | -0.0018 [-0.0953, +0.0918] | TIE |
| NFL passing yards | 111 | 0.8359 | 0.7518 | +0.1090 [-0.1829, +0.4009] | TIE |
| NFL pass completions | 111 | 0.9984 | 0.7738 | +0.1287 [-0.1454, +0.4029] | TIE |
| NFL pass attempts | 111 | 0.9669 | 0.8951 | -0.0799 [-0.3578, +0.1980] | TIE |
| NFL passing TDs | 109 | 0.6750 | 0.7620 | -0.0050 [-0.2155, +0.2055] | TIE |
| NFL interceptions | 111 | 0.7901 | 0.7288 | +0.0584 [-0.2907, +0.4075] | TIE |

The NFL raw CIs are wide because the passing cells rest on ~110 rows over 4 game dates; treat the NFL raw point estimates as directional only. The production passing legs' raw log-losses (0.84–1.00) are poor in absolute terms; production's served numbers are fine only because production blends them heavily toward the market.

## Variant (b), market features (ceiling probe, reported separately per the pre-reg)

Trained per cell on earlier scored panel blocks only (a few hundred rows), variant (b) scored far worse than production, the market, and variant (a) in every cell (examples: NBA points LL 0.870 vs 0.692 production; NHL goals 0.494 vs 0.397; NFL receptions 0.908 vs 0.680; milestone points 10+ 0.661 vs 0.591). Its ECEs run 0.09–0.26. With training sets that small, a boosted model handed the market price mostly learns noise around it. **This probe is inconclusive about market-aware modeling at scale** and is not counted in any verdict. Full numbers are in `results.csv` (`ll_b`, `ece_b` columns).

## Methods (as run)

- Learned model: sklearn `HistGradientBoostingClassifier`, one fixed hyperparameter set for all cells (max_iter=250, lr=0.06, max_leaf_nodes=63, min_samples_leaf=100, l2=1.0). Fit on (player-game × query line) examples with target 1[actual > line] and the line as a feature; query lines from the .5-grid inside [EWM mean ± 1.25 × rolling SD], max 5 per game, always including the grid line nearest the EWM mean. Milestone cells fit at the fixed line (9.5). Features are pre-game only: shift(1) rolling/EWM history of the target stat and of minutes/TOI (volume proxies per sport), season-to-date mean, rest days, home flag, starter-rate history, games played, the query line and line-minus-EWM; NFL adds position group, week, and volume EWMs. Training window: master games from Oct 1, 2022 up to each block start.
- Walk-forward: main-line panel in 4 blocks over Oct 17–Nov 17, 2026 (ET); milestones in monthly blocks over Jan–Jun 2026 (March has no AN milestone prices banked; documented in the pre-reg). First block of each cell is the blend-calibration seed; the primary comparison scores the later blocks. Blend weights fit per block on earlier blocks only, grid 0.00–1.00 step 0.01 minimizing log-loss, the RES-14 procedure.
- Scoring rows: panel rows joined to the box-score masters by a self-verifying join (normalized name + team + date, accepted only when exactly one candidate's realized stat equals the panel's banked actual). Panel settled outcomes verified equal to 1[actual > line] on 100% of settled rows, zero pushes.
- Leakage checks: (1) all features shift(1) within player; (2) training rows strictly before each block start; (3) blend weights fit on earlier blocks only; (4) hand-check: Jalen Duren's Nov 18, 2022 features recomputed by hand from his 15 prior games matched the pipeline exactly; (5) target-shuffle check on NBA points block 2: with shuffled training targets the model collapsed to climatology (LL 0.6883 vs base-rate 0.6879), confirming no leakage channel carries the real fits.
- Verification: the coordinator independently recomputed four cells (points 10+, NHL goals, NFL rushing attempts, NBA points) from the raw frames and prediction files with separate code, including the blend refits and clustered CIs; all values matched `score.py` to four decimals.

## Deviations and incidents (all disclosed, none affecting verdicts)

- The pre-reg's early stopping was replaced by a fixed 250 iterations before fitting, because sklearn's internal early-stopping split is random rather than the latest training dates; recorded in the pre-reg as an implementation note before the run.
- Two implementation fixes during the run, both in the harness, neither touching the protocol: all-NaN feature columns (NFL's placeholder minutes columns) crashed sklearn's binner and are now dropped at fit time (they carry no information at weekly grain); prediction frames are reindexed to the fitted feature order (NFL position column ordering).
- The VM rebooted twice during the run. Predictions are written per cell-block and the runner skips completed work, so no cell was re-run and no results were lost; the run resumed from NHL shots-on-goal block 3 and later from the NFL cells.
- NFL passing cells rest on ~110 settled panel rows each (the panel's passing coverage is thin); their CIs are correspondingly wide and all five verdicts are TIE.

## Exclusions (from the pre-reg, unchanged)

All MLB cells (no production distributions banked to grade against); NBA combo stats (pa/pr/pra/ra) and blocks/steals (the panel carries no production model probability for them); NHL blocked shots (same); NFL markets absent from the panel (passing/rushing/receiving beyond the ten listed, kicking, team markets); NBA/NHL/NFL game lines (closed nulls, and the panel carries prop rows only); soccer (no production player-prop distributions).

## Files

- Pre-registration: `~/workspace/beezy/model-bakeoff-prereg-2026-11-19.md`
- Code: `~/workspace/beezy/bakeoff-outputs/code/` (`prep.py`, `frames.py`, `run_cells.py`, `score.py`)
- Frames: `~/workspace/beezy/bakeoff-outputs/frames/`; predictions: `predictions/` and `predictions_b/`; machine-readable results: `results.csv`, `results.json`; run log: `logs/progress.log`
