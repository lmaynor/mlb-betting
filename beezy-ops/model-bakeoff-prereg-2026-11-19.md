# RES-16 — Model bake-off: pre-registration

Written Nov 19, 2026, BEFORE any learned model is fit. Luc approved this run Nov 19, 2026 ("Run the bake-off here overnight") after asking why the stack does not use more advanced modeling techniques. This document fixes the comparison, the metrics, the verdict rule, and the cell list in advance. Any deviation discovered during the run is reported as a deviation, never silently absorbed.

## The question

Cell by cell: does a modern learned model (gradient boosting) beat the probability we actually serve, tie it, or lose to it — measured on identical out-of-sample rows, under the house scoring rules?

## The comparison (three sources, identical rows)

For every graded row in a cell, three probabilities for the SAME event are scored:

1. **Production served** — the probability production actually served for that row. Main-line cells: `p_over_blend` from the board panel (the production distribution blended with the market, exactly as served). Milestone cells: the Form A distribution tail probability, which is what production serves for milestones (milestones are not market-blended in production).
2. **Learned, blended** — the learned model's raw probability for the event, blended with the market using the SAME walk-forward blend-fitting procedure production's fits use (RES-14 Job 1a): `p = c·p_learned + (1−c)·p_market`, with `c` chosen from the grid 0.00–1.00 in 0.01 steps to minimize log-loss, fit ONLY on rows from earlier walk-forward blocks than the row being scored.
3. **Market alone** — main-line cells: `p_over_market` from the board panel. Milestone cells: the median implied probability across books in the Action Network milestone panel.

**Secondary read (reported, never the verdict):** the raw model legs head-to-head, unblended — production's raw leg (`p_model` main-line; Form A tail for milestones) vs the learned raw probability, on ALL blocks including the calibration-seed block.

**Identical-rows rule:** a row is scored only if all three sources and the learned prediction exist for it. Rows lost to a failed join (e.g., panel games after the box-score master's last date) are excluded from every source and counted per cell.

## Events graded

- **Main-line cells:** the over/under at the served line; outcome = 1[actual > line] (verified: the panel's settled `outcome` equals this on 100% of settled rows; no pushes exist among settled rows).
- **Milestone cells (NBA only):** the 10+ event, outcome = 1[actual ≥ 10].

## Metrics and verdict rule

- **Primary metric: log-loss** per cell, mean over scored rows, probabilities clipped to [0.001, 0.999].
- **Secondary metric: ECE** — 10 equal-width bins on [0,1], weighted mean |bin accuracy − bin mean probability|; reported against the standing 0.015 doctrine. ECE informs; it does not decide the verdict.
- **Verdict:** let Δ = LL(production served) − LL(learned blended) per cell (positive favors the learned model). Uncertainty is date-clustered, house style: per-date mean paired differences d_t of per-row log-loss (production minus learned), T = number of distinct game dates; 95% CI = mean(d) ± 1.96 · sd(d)/√T.
  - **LEARNED WINS** — CI lower bound > 0.
  - **PRODUCTION WINS** — CI upper bound < 0.
  - **TIE** — otherwise.
- The same rule applied to the raw head-to-head gives the secondary verdict.

## Walk-forward scheme

House convention (RES-09 / RES-14): expanding window; EVERYTHING — rolling feature statistics, blend weights, model fits — is computed on training dates only; each test block is scored once, after its model is frozen.

- **Main-line cells:** the board panel (Oct 17 – Nov 17, 2026 ET) is split into 4 blocks by ET date: B1 Oct 17–24, B2 Oct 25–Nov 1, B3 Nov 2–9, B4 Nov 10–17. The learned model scoring block k is trained on box-score-master games with master date < block k's first ET date (training history from Oct 1, 2022 onward). B1 is the blend-calibration seed: the primary three-source comparison is scored on B2–B4 (the learned blend weight for B2 is fit on B1 rows; B3 on B1+B2; B4 on B1+B2+B3). The raw head-to-head is scored on B1–B4.
- **Milestone cells:** the graded population is NBA player-games with an Action Network 10+ milestone price for the stat, Jan 1 – Jun 13, 2026 (Form A frame span), split into 6 monthly blocks (Jan, Feb, Mar, Apr, May, Jun 1–13). January is the blend-calibration seed; the primary comparison is scored Feb 1 – Jun 13; the raw head-to-head on all six blocks. Models trained on master games before each block start (history from Oct 1, 2022).

## The learned model

- **Algorithm:** sklearn `HistGradientBoostingClassifier` (the VM has no LightGBM; HistGBM is the same histogram-boosting family). Fixed hyperparameters for every cell and block, chosen for this VM (1.5 shared CPUs, ~6 GB RAM): max_iter=300 with early stopping (n_iter_no_change=30, validation_fraction=0.1, the validation tail taken as the LATEST training dates), learning_rate=0.06, max_leaf_nodes=63, min_samples_leaf=100, l2_regularization=1.0. No per-cell tuning — tuning on test cells would void the pre-registration.
- **Event probabilities directly:** the classifier is fit on (player-game × query line) examples with target 1[actual > line], the query line entering as a feature. Query lines for a training game are drawn ONLY from pre-game information: the .5-grid values inside [EWM mean − 1.25·rolling SD, EWM mean + 1.25·rolling SD] of the player's pre-game distribution for that stat, at most 5 lines, always including the grid line nearest the EWM mean (SD floored per stat to avoid degenerate ranges). At scoring time the model is queried at the row's served line (main-line) or 9.5 (milestones). This is the ONE modeling approach for the whole run; no switching mid-run.
- **Two variants:**
  - **(a) NO market features — the primary variant.** Features are player/context only (below). This is the candidate replacement for our model leg.
  - **(b) WITH market features — ceiling probe only.** Same features plus the market probability for the event (and, main-line, the served line's relation to consensus is NOT added — market prob and line only). Trained only on earlier panel/frame blocks (the only rows carrying market prices), so it exists from the second block onward and its training set is small by construction. Reported separately; NEVER mixed into the primary verdict.

## Features (variant a) — legality rule

Only information available before the game may enter. All rolling statistics are computed within the box-score master per player with a one-game shift (the game's own line never sees itself), sorted by master date.

Per player-game: EWM mean of the target stat (halflife 5 games), mean of last 5, mean of last 10, season-to-date mean, SD of last 20, EWM of minutes/TOI (halflife 5) and mean minutes/TOI last 5, games played so far in the training history, days of rest before this game, is_home, starter rate over last 10 (NBA; NHL goalies: starter flag history; NHL skaters: shifts EWM instead), the query line, and (query line − EWM mean). NBA adds EWM field-goal attempts (usage proxy). NHL skaters add EWM shots on goal for non-SOG stats and EWM TOI in seconds. NFL (weekly grain) adds: EWM over prior weeks of the target stat and of the player's primary volume stat (attempts/targets/carries), week of season, days since the player's last game (bye-aware), is_home (from the schedule), position group as a categorical. Opponent defensive features are NOT used (production's empirical engine is likewise opponent-light; stated as a limitation, not a leak).

**Leakage checks (run and reported):**
1. Construction audit: features are shift(1) rolling within the master — verified by recomputing one player's features for one game by hand from raw game logs and matching the pipeline output.
2. Date separation assert for every fit: max training master date < block start ≤ min test date.
3. Blend separation assert: blend weight for block k fit only on blocks < k.
4. Query-line audit: lines derive only from shifted (pre-game) EWM mean/SD — asserted in code by construction (the line generator receives only shifted columns).
5. Target-shuffle sanity: one cell refit with permuted training targets must score at climatology level on its test block (a pipeline that still "wins" under shuffling is leaking).

## Cell list (enumerated from what the banks actually hold)

**Main-line cells** — board panel settled rows (counts are settled rows in the panel BEFORE the feature join; scored n will be ≤ these and is reported per cell):

| Cell | Panel settled n |
|---|---|
| NBA points | 1,835 |
| NBA rebounds | 1,770 |
| NBA assists | 1,540 |
| NBA threes | 1,588 |
| NHL goals | 7,192 |
| NHL assists | 4,708 |
| NHL points | 5,449 |
| NHL shots on goal | 4,285 |
| NHL saves | 370 |
| NFL anytime TD | 1,221 |
| NFL receptions | 756 |
| NFL receiving yards | 699 |
| NFL rushing yards | 333 |
| NFL rushing attempts | 249 |
| NFL passing yards | 111 |
| NFL pass completions | 111 |
| NFL pass attempts | 111 |
| NFL passing TDs | 109 |
| NFL interceptions | 111 |

**Milestone cells** — NBA player-games with an AN 10+ price for the stat, Jan–Jun 2026 (player-game counts before the frame join): points 10+ (3,139), rebounds 10+ (3,713), assists 10+ (2,120).

**Excluded, with reasons (stated in advance):**
- **MLB — all cells.** Production distributions are mostly absent from the banks (the breadth examination's finding stands); there is no production comparator to grade against. Not forced.
- **NBA combo stats in the panel (pa, pr, pra, ra) and blocks/steals** — outside the directed scope (the four main stats plus milestones); combos are sums of graded cells, not separate model legs.
- **NHL blocked shots** — outside the directed scope.
- **NFL panel rows whose games fall in weeks missing from the banked nflverse 2026 file** (banked through week 10) — features for those rows use prior weeks only, which is legal; rows are excluded only if the player cannot be matched to the master at all. Any such exclusion is counted per cell.

## Date-alignment rule (known hazard)

The box-score masters date games by UTC tip date; the panel carries ET dates. Features are therefore built entirely INSIDE the master (shift(1) in master-date order, so a game's features can never include itself regardless of convention), and panel rows are joined to the player's master game by normalized name + team + opponent with master date ∈ {ET date, ET date + 1}. A join is accepted only if the master's realized stat for that game equals the panel's `actual_value`; mismatches are dropped and counted. This makes the join self-verifying. Name normalization follows the house rule (strip Jr./Sr./II/III/IV and punctuation) applied identically to both sides.

## Fences

Measurement only. No production code, weights, distributions, thresholds, or config changes regardless of outcome; adoption of any winning cell is Luc's separate call. No schedulers, no deploys, no pushes, no external sends. The run is resumable: per-cell-block predictions are written to disk as they complete and never recomputed.
