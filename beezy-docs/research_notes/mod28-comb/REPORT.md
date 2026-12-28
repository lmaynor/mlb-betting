# Comb report: MOD-28 (mod-stl-v2), NBA player steals count model

Combed 2026-12-27 by a Sonnet comb worker following beezy-docs/skills/github-model-comb/SKILL.md. Read-only public inspection through the shared throttled GitHub helper. No clone, nothing run, no repo owner contacted in any way. The query record and every repo seen are in `INVENTORY.md` next to this report.

Registry note owed: WORKSTREAMS.md was not edited (many workers run in parallel). The MOD-28 row needs a one-line pointer to this comb, added by the owner or a serial editor.

No contradiction with the row. Nothing found here conflicts with the MOD-28 row text or with MOD-14's.

## Headline verdict

**Pass on adoption. Borrow four ideas and one diagnostic. Nothing public beats what we run.**

No public repo reports a graded steals model. Steals appear only as one column inside a few general NBA prop stacks. The best of those, sportsdataverse-py (MIT, active, documented), describes steals fit constants in its docstrings but publishes no steals-specific score that I could read. Every repo that publishes a headline number reports ROI or hit rate. The only repos that report log loss against a de-vigged market are on points (GradyO21) or game lines (Syrreall), and both report a tiny edge or none.

MOD-28 v2 already has more than the field: causal walk-forward level recalibration, evidence-weighted per-player spread shrink, opponent-turnover context, a blend witness against a de-vigged consensus on 17,969 priced K>=3 lines, and a recorded kill ledger. The comb's value is a short list of cross-checks that could tighten the one bar that passed thinly (dispersion IQR 0.1428 against the 0.14 floor).

## 1. What the row is, and what was combed

MOD-28 is the v2 refit of MOD-14 (NBA player steals as a count model). Per the row: a per-player shrunk count likelihood with an evidence-weighted spread shrink (s_i = s_max * n_prior / (n_prior + k), with (s_max, k, alpha) = (0.65, 10, 0.025)); a causal monthly per-line logit intercept (shrunk n/(n+2000), clipped to +-0.6) that repairs the era-level bias; opponent-TOV context (gamma 0.78). Graded on a holdout of games >= 2024-10-01 with expected minutes >= 20 (38,022 player-games); all five bars passed, dispersion thinly. It is a Tier-2 blend component at about c* = 0.28 weight, not a standalone source (priced-slice slope 0.73), and the Dec 15 liquidity gate still applies.

Combed: 14 repo searches (the market's long and short forms, the league qualifier, and the metric vocabulary: brier, log loss, calibration, ECE, walk-forward, CLV, negative binomial, hierarchical, empirical Bayes) and 4 code searches; 10 repos inspected in depth. The full record is in INVENTORY.md section 1. Seven of 14 repo queries returned zero hits, which is itself a finding: the steals market has almost no public vocabulary of its own, so the field is reachable only through general NBA prop repos.

## 2. Per-repo grades (inspected in depth)

Grades use the SKILL rubric. Anything below taken from a README or docstring is a claim, not a verified fact.

### sportsdataverse/sportsdataverse-py (MIT, 141 stars, pushed 2026-12-28): BORROW-IDEA, best of the field

- **What it is.** A broad sports-data library whose NBA module includes a player-prop distribution model (`nba_player_props.py`) with stl, blk, tov, fgm, ftm alongside pts/reb/ast/fg3m. Steals are a first-class stat there.
- **Construction (docstring claims, two files read).** Per-minute rates, projected onto expected minutes and a pace factor. Each player's rate is shrunk toward the pooled rate of his minutes-and-role tier (four minutes bands, split by starter share >= 0.5) with k pseudo-minutes per stat; the tier rate pools this season's games before the cut plus the whole previous regular season. Counts are priced Negative Binomial with var = dispersion * mean. A recent-window (last 10 games) mixture has a weight that is logistic in the minutes shift (last-10 minus season mean, scaled by the player's minutes SD), intended to catch role changes.
- **Evaluation discipline (claims).** k is fit per stat by minimizing mean CRPS over a grid of pseudo-minutes on pregame-only rows from two seasons. The committed constants are checked once on a held-out earlier season (2021-22), comparing raw against shrunk rates "with bootstrap SEs clustered by game day and, separately, by player"; the mixture is checked on 2018-19. The fit script says the check is run once per window, after the fit is frozen. Extra-stat dispersions (stl included) are the median single-game var/mean over rotation player-seasons (>= 15 games, >= 15 mpg).
- **Doctrine.** No odds dependency visible in the two files read. Compatible as a model family in principle.
- **Gaps.** The metric is CRPS, not log loss against a de-vigged price. No market comparison and no steals-specific result were visible in what I read. Each holdout is a single season, and the statement that the window was checked is the author's. No Brier or ECE for steals thresholds.
- **License.** MIT. Adaptation is permitted with the copyright notice. I still specify reimplementation, because our banks, ids and stack differ.
- **Activity.** Created 2021, pushed the day of this comb, CI badges present.

### emets393/new-wagerproof (no license, 0 stars, pushed 2026-12-28): BORROW-IDEA, ideas only

- **What it is.** A commercial betting-analytics app repo. One research script is of interest: `research/bball-odds/nba_props_count_model.py`.
- **Construction (about the first 10,000 characters read, which is most of the file).** It argues that small-count props (blocks and steals at 0.5, threes at 1.5) should be priced as a count distribution at the line, not by a binary classifier. A Poisson-objective LightGBM predicts the mean, and the exact threshold is priced three ways: Poisson; Negative Binomial with dispersion fit by method of moments on train residuals only; and an empirical bucket (P(X > line) read from train rows with a similar predicted mean, bucket edges from train quantiles only). Rolling-origin refits every two months, minimum 4,000 train rows.
- **Evaluation.** Graded at the real T-60 price against a blind-under comparator on identical rows (because the prop market shades overs). The metric is ROI and win rate, not log loss. Edge is measured against the market's de-vigged P(over), not 0.5. I did not see a results table; the script only writes one.
- **Doctrine.** Unknown. The feature set comes from a sibling module that I did not read, so I cannot say whether market columns feed the mean model. If they do, it is incompatible as a model. Using the de-vigged consensus only to measure edge is benchmark use and allowed.
- **License.** None, so default copyright: ideas only, no code.

### GradyO21/Prop-EV-Calculator (no license, 0 stars, created and pushed 2026-12-24): WATCH

- NBA points props: NB GLM with pace, opponent defence, recent form, home and back-to-back effects, player effects shrunk by empirical Bayes, and a four-part minutes mixture (early exit, blowout, regular, overtime). It then blends with the market (fitted weight 0.87 on the market as of Dec 24), which makes it incompatible as a model under our doctrine.
- Honest reporting, per its own README (claims): 631 lines, blended LL 0.68990 against de-vigged market 0.69237 and Brier 0.24838 against 0.24961, described as "not proof of an edge", with the blend weight and injury setting chosen on those same lines. On a held-out season, CRPS 4.291 against 4.311 for a recent-rate x recent-minutes baseline (about 0.5%) and 4.400 for a career-rate baseline; it says an older, larger gain came from a weak baseline.
- Value to us: the disclosure pattern (naive baselines in the same table, say when selection happened on the evaluation set, say how small the gain is). Points only; nothing steals-specific.

### merrittocratic/nba-props (no license, 0 stars, pushed 2026-12-27): WATCH, one data fact

- Capture-only repo (its README: "Capture only: nothing is cleaned or joined"). Its `docs/decisions.md` records that on 2026-10-25 the Kalshi steals series KXNBASTL had 87 open markets with any volume in 2, and that no sportsbook steals line was captured (the Odds API player_steals market was not requested). Blocks, stocks and double-doubles look similar. This is a single-snapshot observation by a stranger, but it points the same way as our own liquidity gate for steals. No model, no scores.

### Rejects (details in INVENTORY.md)

- **johnshun001/nba-props:** points, rebounds and assists only; its README admits one day of odds and every gate closed. No evidence.
- **RonTonPeso/nba_alpha_prop (MIT):** points, rebounds and assists only; shows model probability next to the Kalshi mid and says "no edge claims". No steals, no scores in the README.
- **ron2k1/courtside-showcase:** headline 75.9% hit rate and +38% ROI on 632 wagers chosen by a bin policy built after viewing deciles; source private; points and assists only. Flattering metrics plus selection on the evaluation set.
- **omedakbari/nba-edge-model:** game-line focus, admits totals are uncalibrated against closing lines; the player-props section was not read.
- **Syrreall/nba-model:** an honest negative. Its game model loses to the closing line (market LL 0.619 against 0.634), and props are untested against prop prices. No steals.
- **vemana05/sports-prop-prediction-engine:** README came back empty; ungradable.

## 3. Borrow list

Everything is a reimplementation from our own banks. The settling test for each runs inside the existing MOD-28 holdout (games >= 2024-10-01, exp. minutes >= 20, same five bars) and is scored as a paired log-loss difference against shipped v2 on identical rows. Variants count toward the multiple-testing tally the CLAUDE.md evidence rules require; this comb proposes four model variants.

1. **Tier prior as the shrink target for the player's steal rate (sportsdataverse-py).** MOD-28 shrinks spread per player by evidence. This adds a role-and-minutes tier prior to the player's mean rate: rate = (steals_sum + k * tier_rate) / (minutes_sum + k), tiers from minutes bands x starter share, tier rate pooled from games before the cut plus the prior season, k fit by count likelihood on the fit window only. Serves MOD-28 first, then any MOD count family that carries the same rate shape. Settling test: nested comparison against the current rate input, by season, paired LL with a game-day cluster bootstrap. Kill it if the interval includes zero.
2. **Role-shift recent-window mixture (sportsdataverse-py).** A second predictive from the last 10 games, mixed in with weight logistic(a + b * |recent minutes - season minutes| / minutes SD). Serves MOD-28 role changes (injury-driven promotions, trades). Settling test: fit (a, b) on the fit window only, compare on the holdout by season and on the role-change subset alone (rows where the minutes shift is large), since that is where it can matter. Kill it if the subset interval includes zero.
3. **Clustered paired SEs, by game day and by player (sportsdataverse-py fit script).** Our kill ledger reports a paired SE of 0.00184. Recompute it clustered by game day and separately by player, and report the wider. Serves the MOD-28 ledger and every other MOD paired SE. Settling test: recompute and compare. This is a reporting change, not a model change, and may widen the treatment-versus-flat-prior interval.
4. **Dispersion cross-check by an independent protocol (sportsdataverse-py, new-wagerproof).** Two estimators of steals dispersion on our bank: (a) the median single-game var/mean over rotation player-seasons (>= 15 games, >= 15 mpg); (b) method of moments on train residuals only. Serves MOD-28's thinnest bar (IQR 0.1428 against the 0.14 floor): if either estimator disagrees with our fitted alpha = 0.025 and its implied IQR, the margin is less safe than it reads. Settling test: report the implied IQR at L = 0.5 for each. No model change unless one moves it below 0.14.
5. **Poisson, NB, empirical-bucket triple at the threshold (new-wagerproof), as a diagnostic only.** Price K>=1, 2, 3 with the empirical bucket (train-quantile edges, at least 200 train rows per bucket) beside our model and read the gap by predicted-mean bucket. It is a nonparametric calibration witness for the count shape near the line. Settling test: bucketwise LL gap against ours on the holdout. Do not adopt the ROI-versus-blind-under metric; our doctrine grades LL and CLV.

Not borrowed: any market-blend design (GradyO21; new-wagerproof's edge as a bet filter) as a model component. The blend is already ours via the c* witness, and doctrine keeps the market a benchmark, never an input.

## 4. Verdict on the rest

Nothing in the field beats MOD-28 on any axis I could check. None publishes a steals-specific graded result, none reports a bias repair or the era drift we fixed, and the market-referenced LL results that exist (points, game lines) are marginal or negative. Several repos independently arrive at building blocks we also use (NB count likelihood, empirical-Bayes player effects, walk-forward, a market blend weight), which is weak corroboration only.

Two outside observations point the same direction as our own record. Steals are a thin market (2 of 87 Kalshi steals markets had volume on one snapshot, a claim from one stranger's repo). And a model that adds a small amount over the de-vigged price is the honest ceiling: GradyO21's 0.69237 to 0.68990 on points is the same order as our blend's 0.67164 to 0.67079 on steals, although the banks and markets differ and the numbers are not comparable in level.

## 5. Briefs for owner contact

None. sportsdataverse-py is MIT and needs no permission. new-wagerproof carries no license, so only ideas are borrowed and no code; no exception is requested.

## 6. What I did not check

- No code was run and no repo cloned. What I read: READMEs for the ten repos (vemana05's came back empty; omedakbari's was capped before its props section), two files in sportsdataverse-py (the prop module and the fit script, each capped at 12,000 characters by the helper, so the steals-specific constant values and holdout results were not seen), one file in new-wagerproof (capped, results table not seen), merrittocratic's decisions file, and repo trees for two repos.
- Every performance number above is a README or docstring claim, not verified.
- The sportsdataverse steals constants (`stat_dispersion["stl"]`, `rate_prior_minutes["stl"]`) were not read, so I cannot say what k it fits for steals or how its holdout looks for steals.
- Search depth: 14 repo searches and 4 code searches. GitHub search covers public repos with the queried words in name, description or indexed code; a steals model that reports its scores only inside notebooks or PDFs would be missed. Ten code-search repos (INVENTORY.md section 3) were noted by name and not opened.
- Licenses are the API license field only, except sportsdataverse-py, where the MIT header of the LICENSE file was read.
