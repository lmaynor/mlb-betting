# Inventory - MOD-67 comb (NFL kicking points), 2026-12-27

Read-only, via the shared throttled GitHub helper. Stars, license (GitHub API field) and last push are as the helper reported them on the comb date. "None" license = default copyright, ideas only.

## Query record

Repo searches (14 completed, all returned; empty results noted):

1. `nfl kicker points` - 1 result (sliebs/BSA-DJ-Kicker)
2. `nfl kicker brier` - 0 results
3. `field goal probability` - results incl. jldbc/field-goal-models, isaackleislemurphy/field-goal-probability
4. `field goal make model` - results incl. lneuendorf/nfl-field-goal-model, plus an unrelated serializer repo
5. `nfl kicker fantasy model` - 0 results
6. `kicker points prop` - 0 results
7. `nfl field goal log loss` - 0 results
8. `kicker prop model` - 1 result (cooneyfa/kicker-model)
9. `nfl kicker prediction` - 1 result (Code-JL/NFL-Kicker-Predictor)
10. `nfl kicker calibration` - 1 result (PetersQuinn/KickersGalore-)
11. `kicker walk-forward nfl` - result list not retained (the run's output was cut; no new repo recorded from it)
12. `kicker poisson nfl` - 1 result (cooneyfa/kicker-model again)
13. `nfl kicker bayesian` - 5 results (tysiemens/nfl-kicker-accuracy-bayesian, ax-95174/NFL-Kicker-Analysis, rplain1/just4Kicks, Ethan5S/NFL-Kicker-Performance-, anandvad/best-nfl-kicker)
14. `nfl kicker clv` - 0 results

Code searches (3 completed, 1 rate-limited):

1. `field_goal_result kick_distance brier` - 20 hits across fourth-down, win-probability and FG-model repos (AddversitY/coach, sportsdataverse-py changelog, brweinstein/fourth-down, Eric-DuBose/fineprintsports, khgaled/nfl_win_probability_analytics, c-tonneslan/fourth-down-audit and playcaller, racingmodel/nfl-2026-visualizer, others)
2. `kicker points over under nfl` - 20 hits, all noise (vocabulary lists, unrelated READMEs) except heberto98/kickedge README
3. `kicking_points poisson fgm` - 11 hits (calverrd/dynasty-trade-calc, travist6983/proplab, jjoseph203146/Wynners_Fantasy_Spot, drgregmscott-tech/DFS_Optimizer, AndrewSerulneck/Trivia-Predictions, others); not opened
4. `kicker props calibration brier` - HTTP 429 from GitHub (rate limit), not retried

## Repos inspected

| Repo | Stars | License | Last push | Depth | Verdict | Reason |
| --- | --- | --- | --- | --- | --- | --- |
| cooneyfa/kicker-model | 0 | none | 2026-11-13 | README, tree, METHOD.md, results.md, head of backtest.py | Instructive; doctrine-incompatible model | Poisson-thinning kicking points/FGM/PAT; takes market spread/total as input; own backtest Brier worse than constant (claim); live 14-3 on n=17 with hand-set bar |
| heberto98/kickedge | 0 | none | 2026-10-06 | README, tree (partial), two docs | Borrow process | XPM-only Poisson GLM; market/weather not predictors; preregistered one-shot 2025 holdout protocol (claimed PASS) |
| isaackleislemurphy/field-goal-probability | 0 | none | 2026-09-12 | metadata, tree, head of val.py (no README) | Idea source, thin | hierarchical GP/AR FG make; leg/accuracy/blocked decomposition; no metrics visible |
| lneuendorf/nfl-field-goal-model | 0 | none | 2025-07-31 | README, metadata | Idea source | Bayesian hierarchical FG make; claims Brier 0.1064; split unstated |
| PetersQuinn/KickersGalore- | 0 | none | 2026-01-02 | README, tree | Pass (market input) | Vegas win probability is a feature; ensemble weights grid-searched; Brier 0.10976 claim; benchmark band only |
| jldbc/field-goal-models | 8 | none | 2016-08-02 | README, tree | Pass | stale FG make / points-above-expected research from 2016 |
| brweinstein/fourth-down | 0 | none | 2026-09-15 | README | Reject | fourth-down decision model; FG make a sub-model only |
| c-tonneslan/fourth-down-audit | 0 | MIT | 2026-12-19 | README | Reject (benchmark only) | fourth-down audit; FG make Brier 0.119 (claim) |
| Eric-DuBose/fineprintsports | 0 | none | 2026-12-28 (API value, one day after the comb date; timezone artifact assumed) | README, head of nfl/review/fg_review.py | Reject | NHL graphics repo with NFL desk; FG logistic quadratic vs linear own-model review, not a kicker-points model |
| sliebs/BSA-DJ-Kicker | 0 | none | 2026-02-14 | README, tree | Reject | data-journalism article on kicker XPA, no model |
| Code-JL/NFL-Kicker-Predictor | 0 | MIT | 2025-01-05 | README, tree | Reject | ESPN scraper and GUI of kicker averages, no model or metrics |

## Repos seen in listings, not opened

| Repo | Stars | License | Last push | Verdict | Reason |
| --- | --- | --- | --- | --- | --- |
| tysiemens/nfl-kicker-accuracy-bayesian | 0 | none | 2026-12-20 | Not opened | Bayesian kicker accuracy; no description; depth budget spent |
| ax-95174/NFL-Kicker-Analysis | 0 | none | 2025-09-20 | Not opened | Stan hierarchical state-space kicker leaderboard (description); skill ranking, not a points distribution |
| rplain1/just4Kicks | 0 | none | 2025-07-06 | Not opened | PyMC Bayesian model on sparse kicker data (description) |
| Ethan5S/NFL-Kicker-Performance- | 0 | none | 2026-02-02 | Not opened | scouting evaluation tool (description) |
| anandvad/best-nfl-kicker | 0 | none | 2026-05-05 | Not opened | extreme-value analysis of 50+ yard FGs (description) |
| travist6983/proplab | n/a | n/a | n/a | Not opened | appeared in code search for `kicking_points poisson fgm` (distributions and project modules); general props tool, worth a later look if budget allows |
| jjoseph203146/Wynners_Fantasy_Spot | n/a | n/a | n/a | Not opened | `current_kicker_stat_forecast.py` in code search; fantasy forecast script |
| calverrd/dynasty-trade-calc | n/a | n/a | n/a | Not opened | `props_implied.py` in code search; trade calculator |
| drgregmscott-tech/DFS_Optimizer, AndrewSerulneck/Trivia-Predictions, khgaled/nfl_win_probability_analytics, c-tonneslan/playcaller, AddversitY/coach, racingmodel/nfl-2026-visualizer | n/a | n/a | n/a | Not opened | code-search hits; fantasy, trivia, win-probability or visualizer projects with an FG component at most |
| Joel-hanson/advanced-serializer-usage | 4 | none | 2019-06-02 | Rejected | unrelated (serializer demo) surfaced by "field goal make model" |

Not available to repo searches: star counts and license for repos seen only in code-search listings (the helper's code search returns repo and path only).
