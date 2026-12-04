# MOD-NHL-SOG-v3 build report

Verdict up top: this iteration is killed, and the model it was meant to replace stays in place. We rebuilt the shots-on-goal mean on ice time split by game situation (even strength, power play, penalty kill), which is the exact fix the v2 report named for its one failed grade. The fix did not work. On the same 15,515 priced player-games v2 was graded on, overall bias is -1.99 percentage points against a 1.25 point bar (v2: -1.78), and the headline bucket, the 1.5-shot line, is -2.55 points (v2: -2.57). The defect did not move at all. The blend test v2 passed now fails as well: the point estimates are still positive at weights 0.15 to 0.25, but the confidence interval no longer clears zero at any weight. Two prongs fail, one of them is the headline the iteration existed to fix, and a passed prong regressed. MOD-NHL-SOG-v2 remains the model of record, unchanged: partial pass, board-only, blend weight 0.20 to 0.25.

The build was not wasted. It produced two things of value. First, a validated per-game strength ice-time bank for every skater game of the last three seasons, which any future NHL build can consume. Second, a sharper diagnosis: the missing splits were not the binding cause of the bias. The bias has a measured address now. It concentrates in players with little power-play role (-3.58 points in the lowest power-play-share third of rows, -0.10 in the highest third), in low-mean rows (-3.01 points below the median projection), in defensemen at the 1.5 line (-3.46 points), and it grows inside the season (October -0.63 points to February -3.45). Any v4 has to aim there, at within-season role drift for low-minute players, not at situation splits.

## What changed vs v2

One controlled change to the mean, plus three extra inputs to the correction stage. Everything else is v2, untouched: same population, same shrinkage constants, same halflives, same stage-2 form, same NegBin machinery, same count folds, same outside set, same blend grid, same bootstrap seed.

- Per-game strength ice time was reconstructed from the official shift charts banked with the BNK-18 work (raw_shifts, all 3,936 regular-season games, 2023-24 through 2025-26; the 57 games the feed left empty were filled from the HTML report recovery parquet). Classification follows the BNK-18 MoneyPuck convention exactly: even strength is strictly 5 skaters against 5, power play is 5 against 4, penalty kill is 4 against 5, everything else (4 on 4, 3 on 3, 5 on 3, goalie pulls) is other. Goalies are excluded from skater counts using the goalie box master.
- Validation against BNK-18's published season splits (player_strength_toi.csv, 2,784 player-seasons joined): even-strength median difference -1.5%, 98.6% of player-seasons within 5%; power play median +0.6%, 93.9% within 5%; penalty kill median +0.4%, 95.4% within 5%. The small even-strength shortfall is boundary seconds, the same direction the QoC lane measured with its own reconstruction. Reconstructed total ice time matches the box master exactly at the median across all 141,675 covered player-games.
- Attempts and on-net attempts by strength class come from the play-by-play extract's skaters_for and skaters_against fields under the identical classification rule, so every rate's numerator and denominator share one definition. Class sums reconcile with v2's total attempts exactly (max difference 0 across all rows).
- Stage 1 is now a sum over classes: expected minutes in the class, times the player's trailing attempt rate per 60 in the class, times his trailing on-net share in the class, with priors fit per position and class on 2023-24 only. The split carries real signal in the priors: forwards attempt 21.6 shots per 60 on the power play against 13.3 at even strength; defensemen attempt 1.9 per 60 on the penalty kill.
- Stage 2 keeps v2's eight correction features and adds expected even-strength minutes, expected power-play minutes, and power-play share of expected ice time.

One build bug was caught by the validation gate and fixed before any model number existed: the skater box master contains no goalies, so the first reconstruction identified goalies from an empty set, counted them as a sixth skater, and failed validation at -99% on every class. Goalies are now taken from the goalie box master; the re-run is the validated one above. The failed run's outputs were discarded.

Definition trap, stated plainly as required: MoneyPuck's even strength means strictly 5 on 5, and that is the definition used everywhere in this build. The NST extracts in the same folder are all-strengths data; they were not used for any strength feature, and no feature in this build mixes the two definitions. BNK-18's own tables are season-grain, so they serve as the validation target only; the per-game features come from the shift reconstruction, which is the same source family at game grain.

## Count folds (full population, as v2)

| fold | n | NegBin log score | Pearson kappa | count bias |
|---|---|---|---|---|
| 2024-25 (train 2023-24) | 47,082 | 1.5440 | 1.030 | -0.002 |
| 2025-26 (train 2023-24 + 2024-25) | 47,100 | 1.5332 | 1.035 | -0.030 |

Dispersion alpha fits at 0.060 and 0.061. Against v2 (1.5440 / 1.5327, kappa 1.023 / 1.031) the count model is unchanged: the split neither helps nor hurts raw shot-count prediction on the full population. Whatever is wrong lives in the priced subset, exactly as it did for v2.

## Outside grades (BettingPros consensus lines, 2025-26, n = 15,515)

Identical set definition to v2: consensus lines joined on player and date, 483 unmapped names dropped, model fit on all box rows before 2025-10-01, leak assertion passed on a 200-row sample.

| model | log loss | ECE | slope | bias |
|---|---|---|---|---|
| v3 | 0.6840 | 0.0233 | 0.862 | -1.99 pp |
| v2 (reference) | 0.6831 | 0.0197 | 0.895 | -1.78 pp |
| consensus | 0.6815 | 0.0075 | 1.095 | +0.14 pp |
| public v2 column | 0.6818 | 0.0169 | 0.919 | -1.24 pp |

Paired log loss, v3 minus consensus: -0.00251 +/- 0.00077, so v3 is worse than the market head-on, like v2. Paired, v3 minus v2 on identical rows: -0.00087 +/- 0.00038. The iteration made the model slightly worse, not better, by a margin larger than its standard error.

Bias by line bucket, the headline read:

| line | n | v3 bias | v2 bias (reference) | consensus bias |
|---|---|---|---|---|
| 1.5 | 8,311 | -2.55 pp | -2.57 pp | -0.76 pp |
| 2.5 | 6,107 | -1.74 pp | n/a | +0.90 pp |
| 3.5 | 1,062 | +0.81 pp | n/a | +2.56 pp |
| 4.5 | 34 | +6.15 pp | n/a | +9.04 pp |

Blend uplift over consensus (day-clustered bootstrap, B = 2,000, same seed as v2): mean gains +0.00021 (w 0.15), +0.00023 (w 0.20), +0.00024 (w 0.25), +0.00022 (w 0.30), +0.00010 (w 0.40); the 95% lower bound is below zero at every weight (-0.00003 at w 0.15, -0.00015 at w 0.25, -0.00054 at w 0.40). v2's gains were +0.00028 to +0.00036 with lower bounds above zero at 0.15 to 0.25. The prong fails for v3.

## Position slices (reported alongside pooled, per the standing honesty rule)

| group | n | bias | line-1.5 bias (n) | slope | ECE |
|---|---|---|---|---|---|
| Forwards | 12,211 | -1.78 pp | -2.20 pp (5,983) | 0.864 | 0.0215 |
| Defensemen | 3,304 | -2.75 pp | -3.46 pp (2,328) | 0.840 | 0.0307 |

The defect is worse for defensemen, the group whose roles vary most by situation. That is part of the evidence against the split theory: handing the model correct situation splits did not move the group they should have helped most.

## Where the bias actually lives

- By expected power-play share of ice time: lowest third -3.58 pp, middle third -2.27 pp, highest third -0.10 pp. The model prices power-play shooters correctly. The under-prediction of Overs sits with even-strength, low-role players.
- By projection size: rows below the median projected mean carry -3.01 pp of bias; rows above it carry -0.96 pp.
- By month: Oct -0.63, Nov -1.33, Dec -1.81, Jan -2.57, Feb -3.45, Mar -2.09, Apr -2.47 pp. The same within-season growth v2 showed (Oct -0.5 to Feb -3.1), untouched by the splits.

Read together: the model trails players whose usage is growing or shifting inside the season, and the trailing 20-game rate windows lag exactly those players, most of whom sit at the 1.5 line where a small mean error is a large probability error. This is a diagnosis with a measured shape, offered as the target for any future iteration. It is not a proven cause, and this report authorizes no v4.

Stage-1-only read (split structural mean, no correction stage): log loss 0.7005, bias -7.66 pp, slope 0.616, against v2's stage 1 at 0.6951 and -7.0 pp. The split mean is not better than the pooled mean before correction either, so the failure sits in the mean structure on the lined population, not in the correction stage.

## Tier-2 verdict

| prong | bar | v3 | verdict |
|---|---|---|---|
| ECE | < 0.030 | 0.0233 | pass |
| Calibration slope | [0.85, 1.15] | 0.862 | pass, low end |
| Dispersion kappa (count folds) | [0.90, 1.10] | 1.030 / 1.035 | pass |
| Bias, pooled | within 1.25 pp | -1.99 pp | FAIL (headline) |
| Bias, line-1.5 bucket | within 1.25 pp | -2.55 pp | FAIL (headline) |
| Blend uplift LB > 0 at some w in [0.15, 0.40] | required | LB below 0 at all w | FAIL |

KILL. MOD-NHL-SOG-v2 remains the model of record at its partial pass. Nothing is served from v3. Kalshi lists no shots-on-goal series, so this family is board-only evidence either way: it informs, it never trades.

## Era note (verified again, unchanged from v2)

Tip-in share of unblocked attempts rises every season in the bank: 8.64% (2023-24), 8.74% (2024-25), 9.33% (2025-26), 9.87% (2026-27 partial), while total attempt volume falls (120.6 to 112.2 per game). Shot type remains a diagnostic, never a feature, per the standing era rule.

## Files

- nhl-sog-v3/sog_v3_build.py: the build (v2 machinery plus the split stage 1).
- nhl-sog-v3/build_strength_toi.py: the shift-chart strength ice-time reconstruction.
- nhl-sog-v3/outputs/strength_toi_game.parquet: per-game strength ice time, 141,675 player-games. A reusable asset; it survives the kill.
- nhl-sog-v3/outputs/strength_toi_validation.json: the BNK-18 reconciliation.
- nhl-sog-v3/outputs/sog_metrics.json: full metrics, priors, bucket and slice tables.
- nhl-sog-v3/outputs/sog_outside_graded.parquet, sog_count_fold_2024.parquet, sog_count_fold_2025.parquet: graded rows.
- nhl-sog-v3/outputs/kill_ledger_row.json: the ledger row for this build.
