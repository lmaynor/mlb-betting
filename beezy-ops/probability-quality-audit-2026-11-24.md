# Probability Quality Audit — do our predicted probabilities actually predict? (2026-11-24)

Read-only audit of banked history. Every priced board row was graded, selected or not: **40,532 board rows** (NBA/NHL/NFL props, Nov 2–24, 2026) joined to box-score outcomes, plus the MLB tracked ledger (13,062 settled rows with model probabilities). The question is not "did our picks win" — it is "is our number right," family by family, against the market's number on the *same rows*.

**Headline:** on all priced rows, the raw model probability the board serves (engine `empirical_ewm_v2` — every winter board row in this window) beats the market's probability in **no family**, ties it in four, and loses to it in most. The served *blend* scores the same as the market almost everywhere (NBA pooled log-loss: blend 0.6846, market 0.6846) — because the blend weights are small, the blend is mostly the market wearing our label. **No family has earned probability-only gating at full weight on this evidence.** This is consistent with, and stronger than, the take-distinction memo's Finding 3, which reached the same conclusion from the selected population and the blend-weight fits.

## Verdict table — winter props, all priced rows (Nov 2–24, 2026)

"Our number" = the board's raw model probability of the over (`p_over_model`). "Market" = the board's consensus fair probability on the same row, de-vigged from the best available prices (verified arithmetically against a sample row) — i.e., the strongest fair the market offered, a hard benchmark. Scores are paired on identical rows; z is the paired test on per-row score differences.

| Family | n (head-to-head) | Verdict | Why, in one line |
|---|---:|---|---|
| NBA steals | 996 | **AS GOOD** | The one clean NBA row: calibration slope 1.07 ± 0.12, scores statistically tied (point estimates favor us), our ECE better than the market's. Closest NBA family to earning trust; a 23-day window still does not earn full weight. |
| NHL goals | 5,364 | **AS GOOD** | Slope 0.83, our ECE (0.011) beats the market's (0.016), score differences not significant. Our number is a real probability here; it just isn't better than theirs. |
| NHL blocked shots | 242 | **AS GOOD** (thin) | Scores tied, point estimates favor us, slope 0.67 ± 0.29. Small n; treat as provisional. |
| NFL receiving yards | 225 | **AS GOOD** (thin, slope flag) | Scores tied, but slope 0.18 ± 0.22 — the model's variation is mostly noise even though its average scores fine. Do not gate on it alone. |
| NBA points | 1,937 | **WORSE** | Slope −0.07 ± 0.07: the model's variation across rows carries no line-relative information in this window; log-loss 0.744 vs market 0.692 (z +5.0). Its average level is right (+0.2pp bias); its shape is noise. |
| NBA rebounds | 1,859 | **WORSE** | Slope 0.31 ± 0.10; log-loss 0.698 vs 0.682 (z +2.7). |
| NBA assists | 1,589 | **WORSE** | Slope 0.45 ± 0.10; log-loss 0.697 vs 0.683 (z +2.3); the board fit already zeroed this family's blend weight. |
| NBA threes | 1,625 | **WORSE** | Slope 0.50 ± 0.10; log-loss 0.689 vs 0.676 (z +3.1). |
| NBA points+rebounds (pr) | 1,804 | **WORSE** | Slope −0.12; log-loss 0.746 vs 0.693 (z +5.6); ECE 0.103, the worst on the board. |
| NBA points+assists (pa) | 1,520 | **WORSE** | Slope −0.17; log-loss 0.749 vs 0.694 (z +4.4). |
| NBA points+reb+ast (pra) | 1,571 | **WORSE** | Slope −0.11; log-loss 0.743 vs 0.692 (z +4.3). |
| NBA reb+ast (ra) | 1,493 | **WORSE** | Slope +0.04; log-loss 0.719 vs 0.690 (z +3.6). |
| NBA blocks | 544 | **AS GOOD** (borderline) | Point estimates favor the market on both scores but neither reaches significance (z +1.7 / +1.9); slope 0.59 ± 0.14. One notch from WORSE; corroboration required. |
| NHL shots on goal | 3,037 | **WORSE** | Slope 0.55 ± 0.08 — real signal, spread too wide (overconfident); log-loss 0.687 vs 0.678 (z +3.0). Consistent with the trained fit (c +0.30): the probability informs, at roughly a third of full weight. |
| NHL assists | 3,331 | **WORSE** (by a hair) | Slope 0.84 (healthy), our ECE beats the market's, but both scores are significantly worse by a whisker (Δlog-loss +0.006, z +2.2). Statistically worse, practically a coin flip; the blend edges the market here. |
| NHL points | 3,945 | **WORSE** (by a hair) | Same shape as assists: slope 0.86, Δlog-loss +0.005 (z +2.4). |
| NHL saves | 289 board rows | **UNMEASURED** | The probability with the proven record is the *trained* model (blend-weight fit c +0.75, t 7.3, Nov 1 serving study) — but the board served the EWM engine for saves in this window, and no banked all-rows store of trained-model saves probabilities with contemporaneous market probabilities exists to audit. The 289 EWM rows that were served show slope 0.06 ± 0.45 (no measurable signal) at tied scores. What is missing: bank the trained model's probability on every priced saves row, with the market's, for one slate cycle. |
| NFL receptions | 295 | **WORSE** (thin, low confidence) | Log-loss 0.731 vs 0.683 (z +2.1), slope 0.23. Graded subset only (283 of 579 board rows absent from nflverse player stats — inactives and zero-stat games are indistinguishable there), so confidence is limited. |
| NFL anytime TD | 243 matched of 1,165 | **UNMEASURED** | 55% of board rows have no nflverse player-stats row; absent cannot be separated into "inactive" vs "played, recorded nothing," so the graded subset's base rate is untrustworthy. |
| NFL pass yds / attempts / completions / TDs / interceptions | 37–41 each | **UNMEASURED** | Ten game days of boards; ~41 graded head-to-head rows per family. Nothing can be judged at this n. |
| NFL rush attempts / rush yards | 97 / 106 | **UNMEASURED** | Same — below the n≈200 floor for a verdict. |

## MLB — graded on the tracked ledger (selected population; read the caveat)

The MLB ledger rows carry both probabilities (`model_prob`, `market_prob` = consensus at pick time) on the taken side, so the same head-to-head was run per family — but this population is the *tracked, stake-bearing ledger* (kelly-triggered rows as served by the API), **not** all priced rows. No banked all-rows MLB store with outcomes joined exists today; that is the missing piece for an MLB audit on this memo's standard.

Pooled: **WORSE** — model log-loss 0.6710 vs market 0.6544 (z +7.3, n=13,062); model slope 0.75 vs market 1.09.

| MLB family | n | Verdict |
|---|---:|---|
| Game markets: HOME (n=134), AWAY (n=100), F1H away (n=111), NRFI (n=167) | 512 | **WORSE** — significantly worse scores (z +2.0 to +4.4), model bias +14 to +27pp on HOME/F1H/NRFI. The game-market model probabilities are materially overconfident in the ledger record. |
| Home runs (HR) | 505 | **WORSE** — log-loss 0.406 vs 0.380 (z +2.4), slope 0.60. |
| Pitcher earned runs over 2.5 | 292 | **WORSE** — z +2.4, bias +13.9pp. |
| Batter total bases over 1.5 (Hard Rock slice) | 203 | **WORSE** — z +3.9; note both probabilities were bad here (market bias +17.1pp) — a soft-book slice, graded as recorded. |
| Pitcher strikeouts (K over/under slices) | 125–185 each | **AS GOOD** — point estimates favor the market, differences not significant except K over 4.5 (z +2.0, borderline WORSE); model bias runs +7 to +15pp, so the level is generous even where scores tie. |
| Batter hits (over/under 0.5 and 1.5, all book slices) | 101–570 each | **AS GOOD** — no significant differences; the one family group where our number is competitive (hits over 0.5 at BetMGM point-favors us, z −1.7). |
| Batter total bases (other slices), outs, pitcher ER unders, first-inning slices (1I) | 100–528 each | **AS GOOD** — differences not significant at these n. |
| Any MLB family | — | **BETTER: none.** |

## The selection-bias check — why this audit grades all rows

Same model, same window, three views (bias = mean stated probability minus realized hit rate, in points; the taken-side view is the one every past pick-based exam effectively reported):

| Family | All priced rows (over event) | Selected rows only (over event) | Selected rows, taken side (what a gate bets) |
|---|---:|---:|---:|
| NHL shots on goal | bias +0.5pp, ECE 0.040 | bias +1.1pp, ECE 0.043 (n=1,581 of 3,105) | **bias +6.4pp**, ECE 0.064 |
| NBA points | bias +0.1pp, ECE 0.093 | bias +1.2pp, ECE 0.045 (n=781 of 1,953) | **bias +3.7pp**, ECE 0.041 |
| NBA rebounds | bias −0.2pp, ECE 0.045 | bias +0.8pp, ECE 0.046 (n=815 of 1,892) | **bias +4.7pp**, ECE 0.060 |

Two distortions, in opposite directions. (1) **Level:** grading only the picks makes the model look 4–6 points more overconfident than it is on all rows — selection conditions on our probability beating the price, which imports the winner's curse into the model's own numbers (the take-distinction memo's quintile table is this effect). (2) **Shape:** the selected view *hides* the real defect — NBA points' ECE looks better on selected rows (0.045) than on all rows (0.093), because selected rows cluster in a narrow probability band where nothing can look too wrong. The all-rows audit is the honest one for the doctrine question: it shows a model whose average level is usually fine and whose *spread* is the problem (slopes 0.3–0.6 on the volume families — variation that is half signal, half noise), which is exactly what a fractional blend weight exists to correct.

## What this means for probability-first gating

- **Probability-only gating (our raw p vs the price, consensus ignored) is earned by no family in this audit.** The families where our probability is a genuinely good probability (NHL goals, NHL assists/points by shape, NBA steals) are AS GOOD, not better — under the doctrine that is enough for *price-led* taking (the price supplies the edge; our number just has to not be wrong), but only where the slope is healthy: NHL goals/points/assists and NBA steals qualify on shape; NFL receiving yards does not (slope 0.18) despite tied scores.
- **The blend is not a loophole.** It scores like the market because it mostly is the market at these weights. Gating on the blend at full weight would be gating on the market's probability while calling it ours.
- **NHL saves stays the open question, not a settled asset.** Its supporting evidence is a blend-weight fit on the trained model, and tonight's Kalshi depth read makes the family more interesting, not less — but on this audit's standard (all priced rows, our probability vs the market's, out-of-sample) the trained saves probability is UNMEASURED because the rows were never banked. Banking them is a one-cycle instrumentation job.
- **The NBA volume families (points, rebounds, threes, assists, and all four combos) should never gate on the raw model probability.** Their slopes (0.3–0.5, combos ≈ 0) mean a stated 60% is not 60%. The corroboration requirements in the adopted gate are doing real work here, and this audit says keep them.

## Metrics (head-to-head rows; model / market)

Winter boards — slope is the logistic recalibration slope of outcome on our probability (1.0 = perfectly spread; <1 = overconfident spread); ECE in 10 equal-width bins; ΔLL and ΔBrier are model minus market (positive = we are worse), with paired z.

| Family | n | Slope ± SE | ECE m / k | Log-loss m / k (Δ, z) | Brier m / k (Δ, z) | Bias m / k (pp) | Blend LL |
|---|---:|---:|---:|---:|---:|---:|---:|
| NBA points | 1,937 | −0.07 ± 0.07 | .093 / .032 | .744 / .692 (+.053, +5.0) | .267 / .249 (+.018, +5.9) | +0.2 / +3.0 | .692 |
| NBA rebounds | 1,859 | +0.31 ± 0.10 | .048 / .045 | .698 / .682 (+.016, +2.7) | .250 / .244 (+.006, +2.3) | −0.1 / +4.4 | .681 |
| NBA assists | 1,589 | +0.45 ± 0.10 | .056 / .015 | .697 / .683 (+.014, +2.3) | .251 / .245 (+.006, +2.2) | −3.4 / +0.3 | .682 |
| NBA threes | 1,625 | +0.50 ± 0.10 | .039 / .031 | .689 / .676 (+.013, +3.1) | .248 / .242 (+.006, +3.1) | −0.0 / +2.1 | .676 |
| NBA steals | 996 | +1.07 ± 0.12 | .038 / .048 | .647 / .653 (−.007, −1.1) | .228 / .230 (−.003, −1.1) | +0.9 / +4.7 | .653 |
| NBA blocks | 544 | +0.59 ± 0.14 | .056 / .042 | .680 / .667 (+.013, +1.7) | .243 / .237 (+.006, +1.9) | −1.3 / +1.3 | .667 |
| NBA pr | 1,804 | −0.12 ± 0.07 | .103 / .049 | .746 / .693 (+.053, +5.6) | .269 / .250 (+.019, +6.0) | +3.7 / +4.9 | .694 |
| NBA pa | 1,520 | −0.17 ± 0.08 | .088 / .038 | .749 / .694 (+.055, +4.4) | .268 / .251 (+.018, +5.5) | +2.7 / +3.8 | .695 |
| NBA pra | 1,571 | −0.11 ± 0.08 | .090 / .044 | .743 / .692 (+.051, +4.3) | .266 / .250 (+.016, +5.2) | +2.7 / +4.4 | .693 |
| NBA ra | 1,493 | +0.04 ± 0.10 | .065 / .033 | .719 / .690 (+.029, +3.6) | .258 / .248 (+.010, +3.5) | +2.0 / +3.2 | .690 |
| NHL sog | 3,037 | +0.55 ± 0.08 | .039 / .018 | .687 / .678 (+.009, +3.0) | .247 / .243 (+.004, +3.0) | +0.5 / +1.8 | .678 |
| NHL goals | 5,364 | +0.83 ± 0.05 | .011 / .016 | .404 / .402 (+.002, +1.2) | .124 / .123 (+.001, +1.2) | −0.2 / +1.6 | .401 |
| NHL assists | 3,331 | +0.84 ± 0.07 | .019 / .027 | .603 / .597 (+.006, +2.2) | .206 / .204 (+.002, +2.2) | −1.4 / +0.9 | .596 |
| NHL points | 3,945 | +0.86 ± 0.06 | .021 / .022 | .646 / .640 (+.005, +2.4) | .227 / .225 (+.002, +2.3) | −0.8 / +0.8 | .640 |
| NHL saves (EWM rows) | 289 | +0.06 ± 0.45 | .067 / .036 | .701 / .692 (+.008, +1.1) | .254 / .250 (+.004, +1.1) | −0.3 / +0.3 | .694 |
| NHL blocked shots | 242 | +0.67 ± 0.29 | .064 / .059 | .684 / .691 (−.007, −0.6) | .245 / .249 (−.004, −0.7) | +2.3 / +4.1 | .690 |
| NFL receptions | 295 | +0.23 ± 0.15 | .106 / .054 | .731 / .683 (+.049, +2.1) | .261 / .245 (+.016, +1.9) | −4.6 / −0.8 | .683 |
| NFL rec_yds (hier.) | 225 | +0.18 ± 0.22 | .092 / .044 | .715 / .694 (+.021, +1.3) | .260 / .251 (+.009, +1.2) | −3.7 / −1.5 | .693 |
| NFL anytime TD | 243 | +0.20 ± 0.08 | .070 / .038 | .568 / .455 (+.113, +1.7) | .153 / .144 (+.009, +2.0) | +0.5 / +2.3 | .455 |

Pooled winter: NBA (n=14,938) model LL 0.717 vs market 0.685, ECE .070 vs .037. NHL (n=16,208) model LL 0.566 vs market 0.561, ECE .022 vs .021 — the NHL book is close; the NBA book is not. NFL pooled is not meaningful (match-limited subsets).

## Method, sources, and fit/eval caveats

- **Population.** EVSweep board archives, final pre-game state per day, Nov 2–24, 2026: every row with a line and a model probability (40,532 rows after removing 8 duplicate NFL anytime-TD rows). Each row contributes one Bernoulli trial — the *over* event at the consensus line — graded against the box-score actual (integer-line pushes excluded; players who did not play excluded as voids). Head-to-head metrics use the subset of rows also carrying a market probability (31k+ rows); model-only metrics were computed on all graded rows and do not change any verdict.
- **Outcomes.** NBA `player_boxscores_master.csv`, NHL `skater_boxscores_master.csv` + `goalie_boxscores_master.csv` (saves), NFL nflverse `player_stats_2026.parquet` joined by week (board day → 2026 weeks 9–12). Combo stats (pra/pr/pa/ra) are sums of components from the same box-score row.
- **Dating (RES-13 hazard), handled explicitly.** The NBA master dates games by UTC tip: 84% of NBA matches landed at board-day +1, as predicted, with the join searching ±1 day and validating on team and (when ambiguous) opponent; residual NBA non-matches were ~22% of rows, spread across all teams (83–100% name-match by team), with no single dialect collapse. NHL masters match the board day directly (97%+ at offset 0). Join noise, where it exists, hits model and market identically (same rows, same outcomes) — and the market's recalibration slopes on the same NBA rows (0.99–1.42 on the single-stat families) confirm the joins are sound: wrong-game outcomes would have crushed the market's slope too.
- **Walk-forward honesty.** The board engine (`empirical_ewm_v2`, every winter row except 469 NFL hierarchical rows) computes each day's probabilities from prior game logs only, and the archives are the final *pre-game* state — so every graded probability was fixed before its outcome existed. Two qualifications: (1) the *blend* weights were fit in the Nov 1 serving study and the Nov 10 board fit, on data overlapping this window's early days — blend figures for Nov 2–10 are partly in-fit (the raw model figures, which carry the verdicts, are unaffected); (2) EWM hyperparameters were tuned historically and cannot be separated from the banking. Verdicts describe this serving configuration in this 23-day window, not the models for all time.
- **The market comparator.** `p_over_market` is the board's consensus fair, de-vigged across the best available over/under prices — the most favorable fair the market offered, not a single book's close and not a closing-line file. It is a strong benchmark by construction; beating it was never the bar for AS GOOD.
- **Combo market probabilities** are themselves partly constructed (the market comparator's own recalibration slopes on combos are erratic: pr +0.33, pa −0.59), so combo verdicts rest primarily on the model's absolute calibration (slopes ≈ 0, ECE 0.09–0.10), which needs no market to condemn.
- **NFL limits.** nflverse player stats omit players who recorded no statistic; inactives and zero-stat appearances are indistinguishable, which is why anytime TD is UNMEASURED and receptions is low-confidence. NFL board coverage is game days only (10 days in window).
- **Thresholds.** Verdicts: BETTER requires a significant paired win on log-loss or Brier (and no significant loss on the other) with slope in [0.75, 1.33]; WORSE is the mirror; AS GOOD is no significant difference; UNMEASURED is <200 graded head-to-head rows or an unreliable match. "By a hair" flags mark significant-but-tiny differences (|ΔLL| ≤ 0.006).

## Sources

- Boards: `gs://concrete-crow-445205-m4-mlb-data/EVSweep/{nba,nhl,nfl}_props/archive/2026-11-{02..24}.json` (working copies `/tmp/novigcut/arch/`).
- Outcomes: `gs://concrete-crow-445205-m4-mlb-data/NBA/player_boxscores_master.csv`; `.../NHL/skater_boxscores_master.csv`; `.../NHL/goalie_boxscores_master.csv`; `.../NFL/nflverse/player_stats/player_stats_2026.parquet`.
- Pick ledger (selection check + MLB): `beezy.fyi/api/picks` pulls retained at `/tmp/novigcut/props_{nba,nhl,nfl}.json` and `/tmp/novigcut/mlb_all.json`.
- Analysis: `~/workspace/beezy/probability-audit-work/audit.py`, full results `~/workspace/beezy/probability-audit-work/audit_results.json`.
- Companions: `~/workspace/beezy/take-distinction-2026-11-24.md` (selected-population view + blend-weight fits), `~/workspace/beezy/novig-picks-record-2026-11-24.md` (population definitions).
