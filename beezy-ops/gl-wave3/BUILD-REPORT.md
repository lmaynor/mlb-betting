# Wave 3 second lane: MOD-CBB-GL-v1 and MOD-NHL-GL-v1

Built 2026-12-02 in `~/workspace/beezy/gl-wave3/` (src/build_cbb.py, src/build_nhl.py; outputs/ holds the metrics JSONs, graded parquets, ablations, and kill_ledger_rows.json). Strict out-of-time walk-forward everywhere: every prediction comes from a fit on strictly earlier games, with the assertion in the training code. Paired grades use a game-clustered bootstrap, B=2,000 (one row per game, so games are the clusters). Nothing is served or armed.

Headline: the CBB ratings core beats its rating baseline decisively but fails the Tier-2 calibration bar, and its M17 availability delta is a clean null for the third time. The NHL Dixon-Coles model loses to the closing market and to the existing goals-engine baseline on both moneyline and totals, and the M10 xG form features make it worse in 2025-26. Both kill-ledger rows are written at the end of this report and in outputs/kill_ledger_rows.json.

---

## MODEL 1 — MOD-CBB-GL-v1 (college basketball ML / spread / total)

### Coverage, stated first

Priced coverage is zero, by construction. No CBB closing-line archive has ever been banked. The only priced source on disk, the BestBook live tape, holds 43,378 CBB rows (263 moneyline, 18,239 spread, 17,169 total, 7,458 team total, plus player props), and every one of those rows is for an event dated 2026-12-02. The outcome layer ends 2026-11-28. Alignable priced games: 0. **Verdict on priced grading: ungradeable-on-price.** Everything below is probability grading against outcomes and rating baselines.

Probability-grading population (both teams matched to the prior-season Torvik file):

| Fold | Completed games | Graded | Excluded | Postseason graded |
|---|---|---|---|---|
| 2025 season | 6,285 | 5,608 | 677 | 118 |
| 2026 season | 6,298 | 5,622 | 676 | 103 |
| 2027 season (partial, through Nov 28, 2026) | 1,580 | 1,220 | 360 | 0 |

Exclusions are almost all non-Division-I opponents with no Torvik row. Training seasons: 2022-2024. Holdout: 2025, 2026, and the 2027 partial.

### Design as built

- Prior: prior-season Torvik final ratings (adjoe / adjde / adjt), blended into within-season opponent-adjusted efficiency ratings at G0 = 3 games-equivalent weight (chosen on training seasons by walk-forward margin RMSE over G0 in {3, 6, 10}; train RMSE 15.06). Ratings state resets each season; the only cross-season carry is the Torvik prior.
- Home court: 6.09 points, fit closed-form on training residuals. This is above the recent literature range (roughly 3.5 to 4.5); flagged under defects below.
- Margin distribution: Student-t, nu = 7 and scale 12.25 fit on training residuals (never point ratings into a fixed sigma). Total distribution: Normal, sigma 17.65 fit the same way.
- Availability delta (M17): for each team-game, U = total trailing-10-game mean minutes of players averaging at least 8 minutes with at least 3 appearances in the team's last 10 games who were DNP in the team's immediately preceding game (revealed status only, no future information). U > 0 in 38.6% of team-games. Coefficients fit by OLS on training-season walk-forward residuals: own −0.0349 (t = −3.99), opponent −0.0470 (t = −5.43), rest −1.424 (t = −37.4), postseason −2.00 (t = −2.60), intercept +0.29.
- Torvik-raw baseline: the static prior-season Torvik ratings with the same HCA form and its own training-fit dispersion (sigma 12.94). No-availability ablation: the same model minus the two U terms, with its own refit rest/postseason/intercept.

### Grades (win probability)

| Fold | Full LL | No-delta LL | Torvik-raw LL | Full ECE | Full slope | Full bias |
|---|---|---|---|---|---|---|
| 2025 | 0.5447 | 0.5449 | 0.5911 | 0.0250 | 0.925 | +0.48pp |
| 2026 | 0.5482 | 0.5477 | 0.5927 | 0.0328 | 0.877 | +1.59pp |
| 2027 partial | 0.4909 | 0.4916 | 0.5035 | 0.0437 | 0.854 | +1.28pp |
| Pooled 2025+2026 | 0.5464 | 0.5463 | 0.5919 | 0.0244 | 0.900 | +1.04pp |

Paired, pooled (bootstrap 95% CI): full vs Torvik-raw **+0.0455 [+0.0385, +0.0522]**; full vs no-delta **−0.0002 [−0.0009, +0.0005]**. Per fold, full vs Torvik-raw is +0.0464 and +0.0446 with CIs well clear of zero; the 2027 partial is +0.0126 [−0.0070, +0.0308] (early season, priors dominate, small n). Density scores, pooled: margin log score −3.952 vs Torvik-raw −4.032; total log score −4.287 vs −4.431. The full model is better on both distributions. Blend uplift of the full model over Torvik-raw passes easily: best in-band lower bound +0.033 at w = 0.40.

Tier-2 game-line bars, pooled: slope 0.900 in [0.85, 1.15] **pass**; bias +1.04pp under 1.25pp **pass** (but the 2026 fold alone is +1.59pp, a fold-level miss); blend uplift LB > 0 **pass**; ECE 0.0244 vs the 0.022 bar **fail**, and ECE fails in both full folds (0.0250, 0.0328). **The model does not clear Tier-2. The failing prong is calibration (ECE), not accuracy.**

### The M17 availability delta: third strike, called structural

The delta adds nothing out of sample. The paired difference against the no-delta ablation is −0.0002 pooled, and every fold's CI spans zero (2025 +0.0002, 2026 −0.0005, 2027 +0.0006). The opponent coefficient is also wrong-signed against the M17 form: M17 says opponent absences should help the home team; the fit says −0.047 (opponent absences predict a *worse* home margin). Binned training residuals show why: own-U behaves correctly and monotonically (residual 0.30 / −0.02 / −0.60 / −0.71 across rising U bins, worth about a point at the top), but the away-U effect is a level shift, not a dose response (residual +1.01 with no away absences, then −2.39 / −1.74 / −1.17 for any revealed absence). That pattern is a game-context proxy (strong visiting teams resting a rotation player in mismatch spots, favorites coasting), not an availability channel. Graded cleanly, the availability leg of the CBB feature-set theory has now failed three times. **Call: the gap is structural for box-score revealed-DNP aggregates. Do not spend a fourth attempt on this feature family in this form.**

### Ablation decomposition (graded pooled, each config with its own training-fit terms, intercept, and dispersion)

| Config | WP LL | ECE | Slope | Bias |
|---|---|---|---|---|
| Ratings + HCA only | 0.5339 | 0.0262 | 1.062 | +2.27pp |
| + availability | 0.5344 | 0.0258 | 1.056 | +2.25pp |
| + rest + postseason | 0.5462 | 0.0222 | 0.902 | +1.03pp |
| Full (all terms) | 0.5464 | 0.0244 | 0.900 | +1.04pp |

The ratings core carries all of the signal. The rest and postseason terms *cost* about 0.012 LL out of sample despite the rest coefficient's t = −37 in training. The binned pattern is non-monotone (residual +12.3 in the extreme negative rest-diff bin, flat −1.7 to −2.1 through the middle): rest differential is proxying season phase, not rest. Home residuals by month run +4.89 (Nov), +2.00 (Dec), −2.78 (Jan), −3.05 (Feb), −1.62 (Mar), +4.46 (Apr) against the base model, and mean rest differential by month tracks the same calendar. The terms soak up training variance that does not repeat, tighten the fitted dispersion, and leave the holdout overconfident. Reported as a specification defect of this build, not fixed post-hoc: selecting the base-only config because it graded best would be holdout shopping. (Process note: an earlier draft of this build fit a stage-2 intercept and dropped it at prediction time. That bug flattered the availability delta at +0.0011. It was caught by the ablation cross-check, fixed, and every number in this report is from the corrected build.)

Reference ceiling, for honesty about the RUL-20261201-B bar: a same-season final-file Torvik proforma (the ratings page as published at season end, applied to that season's games) scores LL 0.4974 (2025) and 0.5040 (2026). That baseline uses end-of-season information to "predict" November games, so it is a look-ahead ceiling, not a tradable forecast. Against that reading the model fails the "beat the proforma" bar by roughly 480bps; against the only out-of-time reading (prior-season file) it beats the baseline by 455bps paired. The operative bars for this lane were the Tier-2 set above, and the model fails those on ECE.

### CBB data defects found

1. **Torvik file-year semantics are a leakage trap.** File year = season *ending* year, and the file holds that season's FINAL ratings (2024 file: Connecticut 37-3, the 2023-24 champions). Using file S for season S leaks the whole season. The build uses file S−1 as season S's prior throughout.
2. **Torvik 2019-2021 CSVs are malformed.** The header merges the last two columns ("Fun Rk, adjt") while data rows carry both values, so a named pandas read silently shifts every column by one (the "team" column returns conference names). Repaired with a positional read (team = col 1, adjoe = col 4, adjde = col 6, adjt = last), verified by plausible adjoe means. The 2021 file matters: it is the 2022 season's prior.
3. **Crosswalk coverage**: Torvik-to-ESPN name matching (normalization + alias table) matched 344/347 (2021) through 362/365 (2026) per file. Residual unmatched teams are schools with no Division-I schedule rows in the data layer.
4. **HCA estimate of 6.09 points** is high against the literature, and the ratings+HCA ablation carries +2.27pp pooled bias: the walk-forward ratings understate home teams early (buy-game season) in a way a single constant does not fully absorb. Recorded, not patched over.
5. Priced coverage is zero (above). Any future CBB market grading needs a banked closing archive that does not exist yet.

---

## MODEL 2 — MOD-NHL-GL-v1 (NHL moneyline / total, Dixon-Coles per M4)

### Coverage, stated first

Market grading population: the HF closing file for 2025-26, 1,394 games (1,312 regular season + 82 postseason). Join to games_master: **1,394 of 1,394 (100%)** after accent normalization (see defects). Totals: 77 games pushed at the closing line, leaving 1,317 graded totals. Every graded game was predicted from a monthly checkpoint fit on games strictly before its month (9 checkpoints, 2025-10-01 to 2026-06-01).

Devig caveat: the HF file ships already-devigged fair probabilities (its close_home_win_prob equals 1 / close_fair_home_odds, verified). It contains no raw book odds, so a POWER re-devig from raw prices is not possible; "the devigged close" below is the file's own fair line. That is the best closing reference that exists for this league on disk, and the caveat applies to every market comparison in this section.

### Settlement mapping (explicit, per M4)

The model fits **regulation scores only**; the decider goal in OT/shootout games is stripped before fitting (verified in the data: 100% of OT games are tied in regulation, 100% of shootout games are tied ex-shootout, and the shootout winner's goal appears only in the final score). Market settlement is then rebuilt from the regulation score matrix:

- **Moneyline (settles incl. OT/SO):** P(home win) = P(regulation home win) + tied-regulation mass × [ q × r + (1 − q) × s_so ], where q = fitted probability the game is decided in OT rather than a shootout, conditional on total goals (binned, shrunk to the overall OT-decide rate 0.72), r = OT home-win probability tilted by goal-share (gamma 0.50 to 1.45 across checkpoints), s_so = fitted home shootout win share (≈ 0.507, shrunk to 0.5).
- **Totals (settle incl. the OT goal, excl. shootout):** total = regulation total + 1 exactly when the game is OT-decided, + 0 when it reaches a shootout.
- **Puckline −1.5:** P(regulation margin ≥ 2) off the (boosted) matrix.

### Design as built

- Dixon-Coles Poisson MLE on regulation goals, attack/defense per team, home term, tau low-score adjustment (rho hit its −0.05 bound at all 9 checkpoints; see defects), exponential decay half-life **120 days**, chosen on 2024-25 (mapped ML LL 0.6723 at 120d vs 0.6734 / 0.6748 / 0.6770 at 240 / 480 / infinite).
- B2B log-rate shifts, fitted per checkpoint: b_att −0.05 to −0.14 (a tired team's attack rate falls 5 to 13%), b_con +0.02 to +0.07 (its opponent's rate rises). Signs and sizes are sane.
- Weibull-count diagonal tie-boost replacing the constant OT probability (M4): shape fitted to empirical tied-score shares (kw ≈ 3.05, lw ≈ 3.45 at the first checkpoint), boost constant k = 0.58 to 0.70 across checkpoints, matching a fitted tie rate of 0.21 to 0.25.
- M10 xG form features from the banked shot extract: trailing-10-game net-xG differential, 5v5 xG share differential, and combined xGF volume, entering as log-rate thetas fitted on 2024-25 monthly refits (theta = [+0.101, −0.882, +0.435]; in-window objective gain +0.0083 per game). Era rule applied: tip-in xG is relabeled by an expanding goals-per-xG factor computed on strictly prior games only (prior factor 0.950 from 2023-24; full-season measured factors 0.883 for 2024-25 and 0.731 for 2025-26, so the shot model's tip-in overprediction grows across the era boundary and the relabel grows with it).
- Ablation witness: the existing NHL goals serving bundle's team rates (player mu aggregates mapped to team rates, scaled to regulation by a training-fit factor), independent Poisson, same OT/SO checkpoint mapping.

### Grades, all 1,394 games (moneyline)

| Variant | ML LL | ECE | Slope | Bias | Paired vs market |
|---|---|---|---|---|---|
| Closing market (HF fair) | 0.6808 | 0.0298 | 0.877 | +1.57pp | — |
| Goals-engine baseline | 0.6812 | 0.0230 | 0.886 | +0.54pp | −0.0004 [−0.0065, +0.0055] |
| Weibull DC (M4, no form) | 0.6927 | 0.0524 | 0.496 | +1.36pp | −0.0119 [−0.0182, −0.0058] |
| Final-score DC (no tau) | 0.6931 | 0.0610 | 0.487 | +1.40pp | −0.0123 [−0.0190, −0.0060] |
| Constant-map DC (tau, no Weibull) | 0.6940 | 0.0574 | 0.471 | +1.53pp | −0.0132 [−0.0199, −0.0070] |
| **Full spec: Weibull + xG form (M4+M10)** | **0.6972** | **0.0750** | **0.424** | **+1.54pp** | **−0.0164 [−0.0245, −0.0085]** |

Totals (push-excluded, n = 1,317): market 0.6894; engine 0.6929 (paired −0.0035 [−0.0106, +0.0033], a tie); Weibull DC 0.7049 (paired −0.0155); full spec 0.7828 (paired −0.0933). Regulation W/D/L log loss: Weibull 1.0777 (best of the DC variants), engine 1.0898, constant-map 1.0992, full spec 1.0889.

Ablation pairs (bootstrap 95% CI): Weibull vs constant-map **+0.0013 [+0.0006, +0.0021]** on ML — the M4 diagonal mechanism itself works. Weibull vs engine **−0.0115 [−0.0204, −0.0022]** ML and **−0.0120 [−0.0223, −0.0022]** totals — the DC stack loses to the goals-engine rates. xG form vs Weibull **−0.0045 [−0.0091, −0.0001]** ML and **−0.0778 [−0.1036, −0.0527]** totals — the M10 features hurt out of window, and the totals damage comes through the volume theta (+0.435), which inflates both teams' rates in exactly the games where trailing xG volume was high.

Regular season vs postseason: engine ties the market in both blocks (regular paired −0.0007; postseason +0.0041 at n = 82) and beats it on regular-season totals (0.6886 vs 0.6893, ns); the DC variants lose in both blocks. By month, the Weibull variant beats the market only in February (n = 74, the Olympic-break month) and ties in March; nothing rescues it.

Tier-2 bars for the full-spec model: ECE 0.0750 vs 0.022 **fail**; slope 0.424 vs [0.85, 1.15] **fail**; bias +1.54pp vs 1.25pp **fail**; blend uplift: no weight in [0.15, 0.40] has LB > 0 (the blend is negative at every weight, and the same holds for the Weibull variant, best in-band LB −0.0018). **Fails every prong. KILL.** The calibration failure is the story: slopes of 0.42 to 0.50 mean the DC probabilities are far too extreme, a defect the 120-day decay and the bound-hitting rho both feed.

Two honest credits inside a killed model. First, the Weibull tie-boost does what M4 asked (+0.0013 paired over the constant mapping, and the best regulation W/D/L score). Second, the ablation witness is the finding: **the existing goals-engine team rates tie the closing market on moneyline and totals across a full season** (and carry the best ECE of anything graded here, 0.0230, a hair above the 0.022 bar; even the market's own ECE on this file is 0.0298). Any future NHL game-line work should start from the engine rates, not from a Dixon-Coles attack/defense stack.

### NHL data defects found

1. **games_master state vocabulary.** Completed games are mostly state "OFF" (9,482) with only 713 marked "FINAL". Filtering on state == "FINAL" silently drops 93% of history and zeroed this build's training pool on its first run. The build accepts both.
2. **Montréal accent breaks the HF join.** games_master uses "Montréal Canadiens", HF uses "Montreal Canadiens"; a naive (date, home, away) join matches 88.2% and loses every Montreal game. NFKD accent stripping takes the join to 100%, with zero score mismatches among joined games.
3. **HF devig is the file's own** (above). No raw odds exist to re-devig with POWER.
4. **rho at its bound at every checkpoint** (−0.05): the tau low-score correction wants more negative correlation than the design allows, because a fifth to a quarter of regulation games end tied and the independent-Poisson diagonal is far too thin. The Weibull boost carries that load instead; a future DC attempt needs a wider rho range or a different tie mechanism, though the engine-baseline result argues against spending that effort.
5. **xg_ours is in-sample for its own training season.** The shot model's xG was trained on 2023-24 and scores that same season in-sample. Form features are only used for 2024-25 onward, but early-2024-25 trailing windows touch late-2023-24 games. Disclosed; second-order, and it does not explain the 2025-26 reversal (if anything it flattered the theta fit window).

---

## Kill-ledger rows (fleet format; also in outputs/kill_ledger_rows.json)

Paired_SE here is the standard error of the paired mean difference. (The per-variant "se" fields inside the metrics JSONs carry the per-game difference standard deviation instead; the bootstrap CIs quoted above are the authoritative intervals.)

```json
[
  {
    "family": "MOD-CBB-GL-v1", "slot": "cbb_game_lines",
    "baseline_LL": 0.5919, "treatment_LL": 0.5464, "paired_SE": 0.00347,
    "slope_before": 0.877, "slope_after": 0.900,
    "verdict": "FAIL Tier-2 on ECE (0.0244 pooled vs 0.022 bar); availability delta NULL third strike (paired vs no-delta -0.0002, CI spans 0) - structural; ratings core beats Torvik-raw prior baseline +0.0455 paired LL"
  },
  {
    "family": "MOD-NHL-GL-v1", "slot": "nhl_game_lines",
    "baseline_LL": 0.6808, "treatment_LL": 0.6972, "paired_SE": 0.00410,
    "slope_before": 0.877, "slope_after": 0.424,
    "verdict": "KILL: fails every Tier-2 bar (ECE 0.075, slope 0.424, bias +1.54pp, no blend uplift); paired ML vs close -0.0164 and vs goals-engine baseline -0.0160; M10 xG form features significantly negative in 2025-26 (ML -0.0045, totals -0.0778 paired)"
  }
]
```

## Files

- `src/build_cbb.py`, `src/build_nhl.py` — full build code, strict-prior assertions in the training paths.
- `outputs/cbb_metrics.json` — design constants, coverage, per-fold grades, paired and blend tables.
- `outputs/cbb_graded.parquet` — all 14,163 holdout games with predictions; the `graded` flag marks the 12,450-game report population (11,230 pooled + 1,220 in the 2027 partial).
- `outputs/cbb_ablations.json` — the four-config decomposition on the graded population.
- `outputs/torvik_crosswalk_report.json`, `outputs/cbb_availability.parquet` — crosswalk audit and the cached availability layer.
- `outputs/nhl_metrics.json` — half-life validation, form/theta record, per-checkpoint fit log (rho, B2B, Weibull, mapping), HF join audit, all grading blocks (all / regular / postseason / by month).
- `outputs/nhl_graded.parquet` — 1,394 games × all variants' ML / over / regulation-WDL / cover probabilities plus market references.
- `outputs/nhl_supplementary.json` — ablation pairs and blend tables computed from the graded parquet.
- `outputs/kill_ledger_rows.json`, `outputs/cbb_kill_row.json`, `outputs/nhl_kill_row.json`.
