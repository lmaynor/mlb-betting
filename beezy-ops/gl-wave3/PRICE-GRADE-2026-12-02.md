# MOD-CBB-GL-v1 — PRICE GRADE (Dec 2, 2026)

Owner-ordered exception lane (Dec 2, 13:21 CT: "Grade the model"). The as-served MOD-CBB-GL-v1 probabilities, graded against the BNK-17 closing prices that landed today. No refitting, no recalibration: every number below reads the probabilities exactly as the wave-3 build banked them. Method: the fleet backtest frame (`backtest-frame/frame.py`) — POWER-devig consensus over the real-book panel (K ≥ 3), the <s walk-forward rule, game-clustered bootstrap B = 2,000. Code: `gl-wave3/price_grade.py`; full numbers: `gl-wave3/outputs/price_grade_metrics.json`.

## Verdict

**The college model does not beat the closing price. It loses to the closing consensus on all three markets, in both seasons, by margins that are not close.**

- **Moneyline:** the closing consensus is the better probability by 0.0332 log-loss per game (± 0.0025, about 13 standard errors), on 10,747 games. The same gap in each fold (−0.0330 and −0.0335). Adding any amount of the model to the closing consensus makes the consensus worse: the blend test is negative at every weight from 0.15 to 0.40. Against the Torvik prior the model looked strong; against the market it is not a contest.
- **Spread:** worse. The model's cover probabilities lose to the closing spread consensus by 0.0537 per game (± 0.0032), and they are not usable prices in their own right: calibration error 0.120, slope about zero, and a +6.4 point-percentage bias toward the home team covering. In plain terms, the model's predicted margins run about two points hotter for home teams than the closing line, and where the model disagrees with the line, the line is right.
- **Total:** the same shape. Loss of 0.0362 per game (± 0.0025), calibration error 0.099, slope about zero, returns negative at every price type in both folds.
- **The one green-looking number is not a model edge.** Betting the model's positive-expectation sides at the single best price across up to 19 books returns +3.7% on moneylines pooled, but it is −5.3% in the first fold and +11.5% in the second, and at the median book's price the same bets lose 9.7%. That is a price-shopping artifact against soft quotes (the second fold's panel adds the exchange books), concentrated in one season. It does not survive contact with a normal book price, and it does not change the probability verdict.
- **The calibration failure does not improve on the priced population.** ECE on the priced intersection is 0.0236 pooled, against 0.0244 on the unpriced frame and a Tier-2 bar of 0.022. Still a fail, and the blend prong now fails too (it passed against the Torvik prior; against the market it is negative everywhere). The model remains short of Tier-2, on more prongs than before.
- **No hiding place in the shards.** All nine shard buckets (expected-margin bands, price bands, season phases) lose to the close, every one at 6+ standard errors, and every one clears the taxonomy's defensive-restriction tier. The bands where the earlier diagnosis found the calibration miss concentrated are among the worst on price, not refuges: pick'em games and core-band prices lose the most in their axes, and mid-conference games carry the largest bias in the run (+3.8pp).

Nothing about this grade is served or armed. The ratings core remains a real ratings result (it beat the Torvik prior by +0.0455 paired log-loss), but as a price-facing model for Month 1 it is graded and it fails.

## Population

| Stage | 2024-25 fold | 2025-26 fold | Pooled |
|---|---|---|---|
| Probability-graded games (wave-3 build) | 5,608 | 5,622 | 11,230 |
| Joined to BNK-17 closes | 5,403 | 5,479 | 10,882 |
| Moneyline graded (panel K ≥ 3) | 5,327 | 5,420 | 10,747 |
| Spread graded (pushes dropped: 72) | 5,332 | 5,460 | 10,792 |
| Total graded (pushes dropped: 48) | 5,372 | 5,460 | 10,832 |

Conventions. Consensus = POWER devig of each real book's two-way quote, averaged (the BettingPros "Consensus" row is an aggregate, not a book, and is excluded from the panel; its line is the reference line for spread and total, and the spread/total panels are the books quoting that line — where fewer than 3 books sat on the line, the Consensus row's own quote was used: 1,044 spread games and 1,908 total games, counted). Model spread/total probabilities come from the distributions the build actually banked: margin Student-t (ν = 7, scale 12.2544) around `pred_margin_full` with the build's own half-point continuity thresholds (verified: this reproduces `p_full` exactly), total Normal (σ = 17.6542) around `pred_total_base`. Pushes are excluded and both model and market probabilities are conditional on no push. The 2027 partial fold has no closes in the BNK-17 extraction and is not graded here.

## Moneyline vs the closing consensus

| Fold | n | LL model | LL consensus | Paired gain | 95% CI | ECE model | ECE cons | Slope m / c | Bias m / c |
|---|---|---|---|---|---|---|---|---|---|
| 2024-25 | 5,327 | 0.5467 | 0.5137 | −0.0330 | [−0.0400, −0.0259] | 0.0243 | 0.0134 | 0.931 / 1.043 | +0.73 / −0.30 pp |
| 2025-26 | 5,420 | 0.5536 | 0.5201 | −0.0335 | [−0.0402, −0.0271] | 0.0317 | 0.0155 | 0.870 / 0.993 | +1.68 / +0.17 pp |
| Pooled | 10,747 | 0.5502 | 0.5170 | −0.0332 | [−0.0380, −0.0283] | 0.0236 | 0.0095 | 0.898 / 1.017 | +1.21 / −0.06 pp |

Paired gain is consensus LL minus model LL; negative means the model loses. The consensus is also the better-calibrated probability on identical rows (ECE 0.0095 vs 0.0236).

**Blend re-read (the witness is now the market, not the Torvik prior).** Logit blend of model into closing consensus, pooled: gain at w = 0.15 is −0.0008 [−0.0015, −0.0001], and it worsens monotonically to −0.0053 at w = 0.40. No weight in the Tier-2 band has a positive lower bound. The build's blend pass was real but it was a pass against a ratings prior; against the closing market the model adds nothing at any weight.

**Tier-2 re-read on the priced population (game-line bars).** ECE 0.0236 vs the 0.022 bar: **fail** (both folds fail individually). Slope 0.898 in [0.85, 1.15]: pass. Bias +1.21pp vs the 1.25pp bar: pass pooled, fail in the 2025-26 fold (+1.68pp). Blend uplift LB > 0: **fail**. The model fails Tier-2 on the priced population on two prongs.

**Betting reads (flat 1u, a side fires when the model's probability beats the price).**

| Price | Fold | Fires | Win rate | ROI | 95% CI | CLV on fires* |
|---|---|---|---|---|---|---|
| Median book | 2024-25 | 4,144 | 44.8% | −11.6% | [−15.6, −7.5] | +10.20 pp |
| Median book | 2025-26 | 4,122 | 46.4% | −7.8% | [−11.9, −3.7] | +9.92 pp |
| Median book | Pooled | 8,266 | 45.6% | −9.7% | [−12.6, −6.8] | +10.06 pp |
| Best book | 2024-25 | 4,808 | 45.9% | −5.3% | [−10.0, −0.0] | +8.98 pp |
| Best book | 2025-26 | 5,515 | 47.7% | +11.5% | [+6.1, +17.2] | +7.53 pp |
| Best book | Pooled | 10,323 | 46.9% | +3.7% | [+0.2, +7.6] | +8.21 pp |

*CLV here is the task-defined measure: model probability minus closing consensus fair probability on the fired side, in points. It measures how much the model disagreed with the close on the bets it took; it is not entry-to-close line movement (this grade has no entry price separate from the close). The disagreement was large (+8 to +10 pp) and, at median prices, it lost money at exactly the rate a worse probability should.

**Log growth (standing rule: blend w = 0.25 toward the market, quarter-Kelly, best price).** Pooled mean +0.00867 per fire over 9,217 fires (total +79.9 log points) — but the split is the story: 2024-25 contributes +2.9 over 3,608 fires (mean +0.0008, effectively zero) and 2025-26 contributes +77.0. Same best-price, same-fold concentration as the ROI artifact. At the blend re-read's least-bad weight (w = 0.15, sensitivity only) the pooled total is +81.0 — the same artifact, not a different answer.

## Spread vs the closing consensus (at the consensus line)

| Fold | n | LL model | LL consensus | Paired gain | 95% CI | ECE model | ECE cons | Slope model | Bias model |
|---|---|---|---|---|---|---|---|---|---|
| 2024-25 | 5,332 | 0.7457 | 0.6929 | −0.0528 | [−0.0618, −0.0438] | 0.1219 | 0.0220 | −0.02 | +5.90 pp |
| 2025-26 | 5,460 | 0.7478 | 0.6932 | −0.0546 | [−0.0634, −0.0455] | 0.1210 | 0.0140 | −0.03 | +6.91 pp |
| Pooled | 10,792 | 0.7468 | 0.6930 | −0.0537 | [−0.0601, −0.0475] | 0.1203 | 0.0088 | −0.03 | +6.41 pp |

The market side validates the construction (consensus cover ECE 0.0088, slope 1.02 on identical rows); the model side is the failure. A calibration slope of about zero means realized covers barely respond to the model's cover probability at all: the model's margin deviations from the closing line carry no information, and its level is biased two points toward the home team (the +6.41 pp cover bias at the line). Blend of the model's cover prob into the consensus is negative at every weight (best −0.0017 at w = 0.15). Betting reads: median-book ROI −5.5% pooled (fires 9,502), best-book −3.5% (fires 10,028), both folds negative at both prices; log growth at the standing rule is negative (total −5.9).

## Total vs the closing consensus (at the consensus line)

| Fold | n | LL model | LL consensus | Paired gain | 95% CI | ECE model | ECE cons | Slope model | Bias model |
|---|---|---|---|---|---|---|---|---|---|
| 2024-25 | 5,372 | 0.7292 | 0.6931 | −0.0362 | [−0.0432, −0.0294] | 0.0995 | 0.0112 | −0.16 | −0.55 pp |
| 2025-26 | 5,460 | 0.7290 | 0.6928 | −0.0362 | [−0.0434, −0.0289] | 0.1016 | 0.0139 | −0.00 | +4.35 pp |
| Pooled | 10,832 | 0.7291 | 0.6929 | −0.0362 | [−0.0411, −0.0312] | 0.0987 | 0.0098 | −0.08 | +1.92 pp |

Same verdict: the model's total deviations from the closing total carry no signal (slope about zero), its calibration error is ten times the consensus's, and the bias flips sign between folds (−0.55 pp, then +4.35 pp), so it is not even a stable level error. Blend negative at every weight (best −0.0015 at w = 0.15). Betting reads: median-book ROI −6.2% pooled, best-book −4.5%, both folds negative at both prices; log growth negative (total −4.3).

## Shards (SHARD_TAXONOMY v1.0, moneyline, pooled folds, run type HISTORICAL_DIAGNOSIS_ONLY)

Every shard is above the 200-game floor; none is THIN. Paired gain is against the closing consensus on identical rows. q is Benjamini-Hochberg across all 9 shards; the heterogeneity p-values are Holm-adjusted across the 3 axes. B3 is read on the consensus favorite's price (the DOG and TAIL_LOW bands are empty by construction under that convention).

| Axis | Bucket | n | Paired gain | z | q (BH) | ECE model | Slope m / c | Bias | Tier |
|---|---|---|---|---|---|---|---|---|---|
| B1 margin | PICKEM [0, 4.5] | 4,306 | −0.0366 | −8.38 | < 0.001 | 0.0744 | 0.24 / 0.86 | +2.87 pp | Defensive |
| B1 margin | MODERATE (4.5, 11.5] | 4,133 | −0.0341 | −8.49 | < 0.001 | 0.0522 | 0.90 / 1.03 | +1.74 pp | Defensive |
| B1 margin | BLOWOUT > 11.5 | 2,308 | −0.0254 | −6.38 | < 0.001 | 0.0315 | 1.24 / 1.16 | −2.85 pp | Defensive |
| B3 price | CORE_BAND [0.35, 0.65] | 3,957 | −0.0382 | −8.39 | < 0.001 | 0.0774 | 0.19 / 0.87 | +2.88 pp | Defensive |
| B3 price | FAV_BAND (0.65, 0.85] | 4,024 | −0.0328 | −8.03 | < 0.001 | 0.0513 | 0.86 / 1.03 | +2.03 pp | Defensive |
| B3 price | TAIL_HIGH > 0.85 | 2,766 | −0.0268 | −7.28 | < 0.001 | 0.0398 | 1.20 / 1.11 | −2.38 pp | Defensive |
| D3 phase | EARLY_NONCONF | 3,596 | −0.0414 | −7.94 | < 0.001 | 0.0350 | 0.85 / 0.99 | −0.33 pp | Defensive |
| D3 phase | MID_CONF | 4,796 | −0.0253 | −8.37 | < 0.001 | 0.0396 | 0.93 / 1.00 | +3.77 pp | Defensive |
| D3 phase | LATE_TOURNEY | 2,355 | −0.0369 | −7.48 | < 0.001 | 0.0276 | 0.92 / 1.12 | −1.68 pp | Defensive |

Heterogeneity: B1 χ² = 4.09, p = 0.129 (Holm 0.258, not significant); B3 χ² = 3.91, p = 0.141 (Holm 0.258, not significant); D3 χ² = 8.92, p = 0.012 (Holm 0.035, significant — early-season games lose most, mid-conference least, but the spread between best and worst phase is 0.016 of log-loss around a loss everywhere).

Read against the Dec 2 diagnosis question: the calibration miss concentrated in MID_CONF, PICKEM and CORE_BAND games. On price, those same bands are where the model loses most in two of the three axes (PICKEM worst in B1, CORE_BAND worst in B3), and MID_CONF pairs the smallest loss in its axis with the largest bias in the run (+3.77 pp). There is no band where the price result flips sign, so there is no carve-out hypothesis to forward-test: no shard clears the offensive tier, and all nine clear the defensive tier (q ≤ 0.10 with z ≤ −2.00). Under the taxonomy this is a diagnosis, not an eligibility change — but the direction it points is restriction, not promotion. (Shard-level best-book ROIs are positive in a few buckets, up to +25.7% in LATE_TOURNEY; they inherit the pooled fold-mix price-shopping artifact described in the verdict and are not shard evidence — the paired log-loss contract above is the shard verdict.)

## Caveats

1. **This grades the close itself.** The closing line is the market's final word; a bettor cannot transact at the closing price after it prints. Losing to the close by 13 standard errors is decisive against the model as a probability. (The converse would not have been sufficient proof of a tradable edge, but that question does not arise.)
2. **Best-book ROI is an upper bound with selection built in.** It takes the softest of up to 19 closing quotes on exactly the sides where a worse-than-market model disagreed most, and its pooled profit comes from one fold. It is reported because the lane spec requires it, with its fold split attached; it should not be quoted without the split.
3. **The CLV column is a disagreement measure** (see the note under the betting table), not realized closing-line value.
4. **Consensus construction.** POWER devig per book, averaged; the BP Consensus pseudo-row is excluded from the panel but supplies the reference line and the counted fallbacks. BNK-17 proved the closes are closes (byte-identical spot checks); this grade inherits that proof.
5. **The spread/total failure is a distribution failure, not just a mean failure.** The same predicted margins that produce a passable win-probability slope (0.898) produce cover probabilities with slope about zero against the line, because the line already contains the market's margin and the model's deviations from it are noise with a home-tilted level. Any future CBB game-line attempt has to beat the line's information, not a ratings prior — the wave-3 report's own reference ceiling (in-season Torvik proforma) is the scale of what that takes.

## Kill-ledger rows (appended to `gl-wave3/outputs/kill_ledger_rows.json`)

- `cbb_game_lines_ml_price` — baseline (closing consensus) LL 0.5170, treatment (model) LL 0.5502, paired SE 0.0025, slope 1.017 → 0.898. Verdict: PRICE GRADE FAIL.
- `cbb_game_lines_spread_price` — baseline LL 0.6930, treatment LL 0.7468, paired SE 0.0032, slope 1.024 → −0.027. Verdict: PRICE GRADE KILL.
- `cbb_game_lines_total_price` — baseline LL 0.6929, treatment LL 0.7291, paired SE 0.0025, slope 2.913 → −0.081. Verdict: PRICE GRADE KILL.

(Slope-before is the closing consensus's calibration slope on identical rows, per the shard contract's slope_consensus convention; slope-after is the model's.)
