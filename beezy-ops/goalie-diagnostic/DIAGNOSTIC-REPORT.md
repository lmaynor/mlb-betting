# NHL Goalie-Inversion Archive Diagnostic (RUL-20261202-G, Section 3A)

**Run type: HISTORICAL_DIAGNOSIS_ONLY.** Read-only on banked predictions and banks. No engine refit, nothing served, no new data pulls. Date: 2026-12-02 (pulled forward by owner order from the ruling's optional Dec 8 slot). Script: `run_goalie_diagnostic.py` (this folder). Full machine-readable results: `diagnostic_results.json`.

## What was found, in plain words

**The market overreacts to backups. That hypothesis (H2) survived, on both of the ruling's pre-registered bars.** In games where at least one backup started, the closing market's probabilities are measurably too extreme (calibration slope 0.788, under the 0.85 bar), and where the market moved away from our goalie-blind engine, results landed back toward the engine at a statistically solid rate (reversion slope −0.211, t = −2.88, past the 2.0 bar). The same reversion test in starter-versus-starter games shows no reversion at all (slope +0.135, t = 1.28), so the pattern is specific to backup games, not a generic engine-versus-market gap.

**The rival story, that the market simply prices goalies better than we do (H1), failed its own test, in an instructive way.** The closing line does contain a real goalie-quality tilt that our engine lacks: prior goalie performance (shrunk goals saved above expected) explains where the close sits relative to the engine with a t-statistic of 5.65, far past the 3.0 bar. But copying that tilt into the engine at the market's own size made the engine worse, not better (the shortfall grew by about 10 percent instead of shrinking by the required 50 percent, and the calibration slope fell from 0.688 to 0.648 instead of rising to 0.85). Outcomes themselves paid nothing for the goalie tilt in these games (t = −0.39 against the engine, −1.02 against the close). The market charges for goalie quality in starter-versus-starter games; in the 2025-26 season, results did not validate the charge.

**The confound story (H3) is partly true and does not carry the verdict.** Rest and home bias are real channels: the engine has no rest input, and its worst single cell in the confirmed-starter slice is home teams on a back-to-back (16 games, bias +16.2pp). Removing the home bias and adding the ruling's back-to-back shift at its central size shrinks the confirmed-starter shortfall from −0.0113 to −0.0043, which does not cross the ruling's −0.003 line. It crosses only at the most aggressive end of the ruling's own shift range (−0.0028). And in the 360 confirmed-starter games where neither team was on a back-to-back, the engine still lost (−0.0077) with a +5.0pp home bias. A pure-noise read is also excluded: the fallback pattern the ruling specifies for H3-as-noise (weak test statistics and consensus slopes near 1.0 on both slices) does not hold, since the backup consensus slope is 0.788 and two test statistics exceed t = 2.8.

**Bottom line for the ruling's Go Conditions:** the Historical Mechanism Proof (Section 4B) is satisfied, twice over: the backup consensus slope is below 0.85 (H2 route) and the GSAx residual t-statistic is 5.65, above the 2.5 bar (H1 route, on the regression prong alone). The mechanism isolated is a non-noise one, and it points at market overreaction rather than market superiority. This changes nothing by itself: NHL game lines stay closed, all four Go Conditions are required, Month 1 must close first, and the forward evidence gate (300-plus games with the confirmation logger) is still owed. Dixon-Coles stays dead.

## Verdict against the pre-registered bars

| Test | Bar (RUL-20261202-G, Section 3A) | Result | Clears? |
|---|---|---|---|
| H1 prong 1: GSAx residual slope | t ≥ 3.0 | t = 5.65 (HC1), coef +0.401 | Yes |
| H1 prong 2: injection cuts shortfall | ≥ 50% | −9.9% (shortfall grew) | No |
| H1 prong 3: injection lifts engine slope | ≥ 0.85 | 0.648 (was 0.688) | No |
| **H1 confirmed** | all three | | **No** |
| H2 prong 1: backup consensus slope | < 0.85 | 0.788 | Yes |
| H2 prong 2: reversion toward engine | slope < 0, \|t\| ≥ 2.0 | −0.211, t = −2.88 | Yes |
| **H2 confirmed** | both | | **Yes** |
| H3: confound control | adjusted gain > −0.003 and \|z\| < 1.0 | mid correction: −0.0043, z = −0.67; high end only: −0.0028, z = −0.44 | No (at central correction) |
| H3 fallback (pure noise) | both \|t\| < 1.5 and consensus slopes ≈ 1.0 | t = 5.65 and −2.88; backup slope 0.788 | No |

## Verification (the frame reproduces the shard diagnosis exactly)

Before any test ran, the rebuilt frame was checked against `shard-diagnosis-2026-12-02/REPORT.md` Read 1. Every published number reproduces: pooled engine LL 0.6812 vs close 0.6808 (gain −0.0004); CONFIRMED_STARTER n = 427, gain −0.0113, z = −2.12, engine slope 0.688, consensus slope 1.119, bias +3.69pp; BACKUP_STARTING n = 947, gain +0.0040, z = +1.14, consensus slope 0.788, bias −1.10pp; UNCONFIRMED n = 20. A1 labels use the shard lane's construction verbatim (realized starter identity from the goalie box bank; a team's game goalie is its most-shots-faced goalie; primary means most prior starts to that date).

## Test 1: confound control (H3)

Staged re-grade of the CONFIRMED_STARTER slice (n = 427, raw gain −0.0113, z = −2.12):

| Stage | Gain | SE | z | Bias after | Slope after |
|---|---|---|---|---|---|
| Raw | −0.0113 | 0.0053 | −2.12 | +3.69pp | 0.688 |
| Home bias removed (−3.69pp) | −0.0085 | 0.0068 | −1.25 | +0.00pp | 0.688 |
| Plus B2B shift, low (0.11 logit) | −0.0061 | 0.0065 | −0.93 | +0.19pp | 0.775 |
| Plus B2B shift, mid (0.21 logit) | −0.0043 | 0.0064 | −0.67 | +0.36pp | 0.833 |
| Plus B2B shift, high (0.31 logit) | −0.0028 | 0.0064 | −0.44 | +0.53pp | 0.869 |

The B2B logit penalty per tired team is derived from the ruling's v1 rate ranges (attack −0.05 to −0.14, opponent +0.02 to +0.07) at league-average scoring: midpoint −0.417 goals of margin, about 5.3pp at pick'em, logit 0.21; low and high rows use the range ends. Both-teams-tired games cancel.

Rest strata (gain = mean LL of close minus engine; positive means the engine wins):

CONFIRMED_STARTER (n = 427):

| Stratum | n | Gain | z | Bias pp | Engine slope | Consensus slope |
|---|---|---|---|---|---|---|
| Neither on B2B | 360 | −0.0077 | −1.41 | +5.00 | 0.879 | 1.176 |
| Away only on B2B | 46 | −0.0188 | −0.85 | −14.03 | 0.916 | 0.664 |
| Home only on B2B | 16 | −0.0659 | −2.28 | +16.23 | n/a (thin) | n/a (thin) |
| Both on B2B | 5 | too thin to grade | | | | |
| Any B2B | 67 | −0.0307 | −1.77 | −3.36 | −0.171 | 0.768 |

BACKUP_STARTING (n = 947), for contrast:

| Stratum | n | Gain | z | Bias pp | Engine slope | Consensus slope |
|---|---|---|---|---|---|---|
| Neither on B2B | 660 | +0.0020 | +0.51 | +1.62 | 1.029 | 0.943 |
| Away only on B2B | 147 | +0.0082 | +0.70 | −7.20 | 1.046 | 0.438 |
| Home only on B2B | 73 | +0.0117 | +0.79 | −6.68 | 0.424 | 0.328 |
| Both on B2B | 67 | +0.0066 | +0.61 | −8.45 | 0.966 | 0.676 |
| Any B2B | 287 | +0.0087 | +1.16 | −7.36 | 0.852 | 0.426 |

Read: the rest channel is real and signed correctly in both slices (the engine, which has no rest input, over-rates tired home teams and under-rates rested home teams), and backup-slice consensus slopes collapse in B2B strata (0.33 to 0.44), which fits the overreaction story: lines move hardest on backup-plus-tired news and overshoot. But 360 of 427 confirmed-starter games had no tired team, and the engine still lost those with a +5.0pp home bias, so rest plus level bias cannot be the whole explanation of the inversion.

## Test 2: GSAx residual regression (H1)

Construction: per goalie-game goals saved above expected (banked xG faced minus goals against, goalie box bank), accumulated strictly before each game date across all banked seasons (2019 onward; only appearances with shots faced and tracked attempts count). Starter rate shrunk as cumulative GSAx / (cumulative shots against + k), k = 1,500 shots (ruling range 1,200 to 1,800). GSAx_diff = (home starter rate − away starter rate) × 30 shots, in goals per game; its standard deviation across the slice is 0.152. No confirmed-starter game had a thin prior (every starter had at least 100 prior shots against banked).

Regression within CONFIRMED_STARTER (n = 427): outcome is logit(p_close) − logit(p_engine).

| Shrinkage k | Slope coef | SE (HC1) | t (HC1) | R² |
|---|---|---|---|---|
| 1,200 | +0.369 | 0.066 | 5.60 | 0.073 |
| 1,500 | +0.401 | 0.071 | 5.65 | 0.075 |
| 1,800 | +0.432 | 0.076 | 5.69 | 0.076 |

The intercept is also positive (t = 3.19): even at equal goalie quality, the close sits above the engine on the home side in this slice, which is the home-bias term showing up in the gap. GSAx explains about 7.5 percent of the market-versus-engine gap variance.

Injection (the ruling's procedure: add the fitted term, β = +0.401, to the engine's logit, re-grade the slice):

| Quantity | Before | After injection | Bar |
|---|---|---|---|
| Paired gain vs close | −0.0113 | −0.0124 (z = −2.41) | cut ≥ 50% |
| Calibration slope | 0.688 | 0.648 | ≥ 0.85 |
| ECE | 0.0575 | 0.0648 | n/a |
| Bias | +3.69pp | +3.76pp | n/a |

Outcome-side checks (same rows, same GSAx_diff), included to size the market's tilt against what results paid for:

| Regression | Slope | t (HC1) |
|---|---|---|
| (result − p_close) on GSAx_diff | −0.158 | −1.02 |
| (result − p_engine) on GSAx_diff | −0.061 | −0.39 |

Outcome-fit sensitivity (in-sample by construction, labeled as such): fitting the slice's own logistic model (result on engine logit plus GSAx_diff) chooses a NEGATIVE GSAx coefficient (−0.243) and still only cuts the shortfall 38 percent, short of the 50 percent bar. No GSAx term of the market's sign, at any size fit on this archive, meets the ruling's injection prongs. H1 fails robustly, while its premise (the close embeds goalie quality) is confirmed as a fact about line formation.

## Test 3: backup overreaction (H2)

Consensus calibration slope inside BACKUP_STARTING: **0.788** (bar: below 0.85). For contrast, the consensus slope inside CONFIRMED_STARTER is 1.119 and pooled is 0.878: the market is well calibrated when starters play and too extreme when backups play.

Reversion regression: outcome is (result − p_close); the regressor is the market-minus-engine logit gap. A negative slope means games where the market moved away from the engine landed back toward the engine.

| Slice | n | Slope | SE (HC1) | t (HC1) | p |
|---|---|---|---|---|---|
| BACKUP_STARTING | 947 | −0.211 | 0.073 | −2.88 | 0.004 |
| CONFIRMED_STARTER (mirror) | 427 | +0.135 | 0.106 | +1.28 | 0.201 |

Supporting descriptive: blending the close toward the engine inside the backup slice improves log loss at every weight the taxonomy reports (uplift +0.0009 at w = 0.10 rising to +0.0021 at w = 0.25), which is the same fact in grading form: in backup games the close alone is not the best available estimate, and the goalie-blind engine carries information the close overshot past.

## Confirmation archive: not used, stated plainly

The labeled secondary slice on the newly banked goalie-confirmation archive was not run. The banking lane's own report (`~/workspace/beezy/nhl-goalie-archive/BANK-REPORT.md`) states its normalized bank is held pending an explicit go-ahead and that no verified bank exists; two CSV files sit in its `bank/` directory with unsettled provenance, and they were not read or used here. The underlying clone is under an execution-risk hold and its contents were not processed. Independently, the archive covers September 30, 2026 forward (the 2026-27 season), which does not overlap this diagnostic's graded 2025-26 archive at all. The diagnostic therefore runs on realized starter identity alone, exactly as the A1 diagnosis form did. Confirmation-timing questions belong to the forward logger the ruling specifies, not to this archive test.

## Caveats

- One season. Everything here is the 1,394-game 2025-26 HF closing archive. H2's confirmation is a statement about that season's line formation, which is precisely why the ruling routes the permanent settlement through forward capture (300-plus games, 100-plus timestamped confirmations) rather than this test.
- A1 is realized starter identity, not price-time confirmation (the known timestamp gap). A backup confirmed all day and a starter scratched at warmups land in the same bucket here. The forward logger exists to separate those.
- "Backup" means "not the team's most-started goalie to that date," so genuine 1A/1B tandems label roughly half their games as backup starts (947 of 1,394). The H2 result is about that labeled population, which is the population the ruling's test specifies.
- The Test 2 injection uses the residual regression's own coefficient, per the ruling's procedure, so its grade is partly in-sample; the outcome-fit sensitivity (also in-sample, opposite-signed coefficient) bounds that concern from the other side.
- The Test 1 B2B correction converts the ruling's rate ranges to a logit penalty at league-average scoring; the staged table reports the full range so the verdict does not hinge on the conversion. At the central value the test does not clear; that is the reported result.

## What this means, and what it does not

The inversion is not noise and not mainly a home-bias artifact. The strongest supported mechanism is that the market moves too far when backups start (and, in B2B backup spots, further still), while its starter-versus-starter goalie pricing, though real, was not validated by results this season. If NHL game lines are ever rebuilt after the Go Conditions clear, the design implication runs opposite to the original suspicion: the opportunity sits in fading the market's backup adjustments and its goalie-quality charge, not in out-pricing goalies. Nothing here authorizes that build. NHL game lines remain closed under RUL-20261202-G; this diagnostic discharges only the Section 3A test and records the Section 4B mechanism proof as satisfied.
