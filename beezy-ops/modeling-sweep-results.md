# BettingPros Library v1 — Exhaustive Close-Prediction Family Sweep Results

**Updated:** 2026-11-28 15:49 UTC  
**Status:** COMPLETE (152 / 152 CORE series accounted)  
**Progress:** `152/152` CORE (`60` TESTED, `92` NOT TESTED, `0` pending) | **Gate Passes (Stage 2 Shadow Candidates Only):** `1`

## 1. Plain-Language Summary

This sweep evaluates every one of the **152 CORE series** in `bettingpros-library-v1/manifest.json` under the clean open-as-of Build 1 close-prediction template (`RUL-20261128` 7-layer recalibrated walk-forward gates + Audit A1 + future-garble test). No models are promoted, served, or staked; passing all gates makes a family a **Stage 2 shadow candidate only**.

### Census Disposition Breakdown
- **TESTED (60):** `1` PASS (Stage 2 shadow candidate), `2` KILLED (carried legacy NHL props), `57` FAIL.
- **NOT TESTED (92):** `51` novelty structure, `25` panel too thin (includes historical NBA/NFL/NCAAF half/quarter spreads where BettingPros collapsed `side` onto one label pre-Nov 2026), `13` insufficient history (`0` pre-2025 rows in WNBA props; short-history combo/quarter markets), `3` outcome join below 95% (UFC fighter markets at `0.00%` without a fighter-ID crosswalk).
- **Open-as-of integrity:** `0` as-of timestamp violations and `0` future-garble leaks across all newly tested series.

### Stage 2 Shadow Candidates (Ranked by 1pp EV-at-Close)

| Rank | Series | n_eval | n_bets (G) | Fire/Wk | EV-at-Close (95% CI) | Prob CLV | Outcome ROI | Prior-Kill Flag |
|---:|---|---:|---:|---:|---|---:|---:|---|
| 1 | `nba/props/rebounds` | 17,926 | 77 (55) | 2.28 | +5.80% [+1.67, +9.93] | +1.73pp | +33.05% | None |

## 2. Full 152-Row CORE Census

| # | Series | Sport | Family | Status | Verdict / Reason | n_eval (G) | n_bets (1pp) | EV-at-Close | ROI (1pp) | Prior-Kill / Notes |
|---:|---|---|---|---|---|---:|---:|---:|---:|---|
| 1 | `nba/props/assists` | NBA | props | TESTED | **FAIL** | 13,194 (212) | 64 (51) | +5.83% | -9.35% | prior_kill_old_outcome_program; panel+nba_pit_form_rest_official_injuries |
| 2 | `nba/props/blocks` | NBA | props | TESTED | **FAIL** | 3,269 (211) | 0 (0) | — | — | panel+nba_pit_form_rest_official_injuries |
| 3 | `nba/props/double-double` | NBA | props | NOT TESTED | panel too thin (paired_open_close=37021, n_books_ge4=679 [1.8%], eval_depth=677) | — | — | — | — |  |
| 4 | `nba/props/first-basket` | NBA | props | NOT TESTED | novelty structure (multi-way sides: 823 distinct outcomes) | — | — | — | — |  |
| 5 | `nba/props/most-points` | NBA | props | NOT TESTED | novelty structure (multi-way sides: 677 distinct outcomes) | — | — | — | — |  |
| 6 | `nba/props/points` | NBA | props | TESTED | **FAIL** | 18,407 (212) | 36 (34) | +5.16% | -3.39% | panel+nba_pit_form_rest_official_injuries |
| 7 | `nba/props/points-assists` | NBA | props | TESTED | **FAIL** | 9,646 (212) | 14 (13) | +9.26% | -6.79% | prior_kill_old_outcome_program; panel+nba_pit_form_rest_official_injuries |
| 8 | `nba/props/points-assists-rebounds` | NBA | props | TESTED | **FAIL** | 9,695 (212) | 0 (0) | — | — | prior_kill_old_outcome_program; panel+nba_pit_form_rest_official_injuries |
| 9 | `nba/props/points-rebounds` | NBA | props | TESTED | **FAIL** | 12,993 (212) | 25 (24) | +6.73% | -22.80% | prior_kill_old_outcome_program; panel+nba_pit_form_rest_official_injuries |
| 10 | `nba/props/rebounds` | NBA | props | TESTED | **PASS** | 17,926 (212) | 77 (55) | +5.80% | +33.05% | panel+nba_pit_form_rest_official_injuries |
| 11 | `nba/props/rebounds-assists` | NBA | props | TESTED | **FAIL** | 10,072 (212) | 15 (15) | +1.16% | -28.53% | prior_kill_old_outcome_program; panel+nba_pit_form_rest_official_injuries |
| 12 | `nba/props/steals` | NBA | props | TESTED | **FAIL** | 5,058 (211) | 2 (2) | +28.09% | +101.75% | panel+nba_pit_form_rest_official_injuries |
| 13 | `nba/props/threes` | NBA | props | TESTED | **FAIL** | 13,620 (211) | 10 (5) | -3.69% | -24.03% | panel+nba_pit_form_rest_official_injuries |
| 14 | `nhl/props/assists` | NHL | props | TESTED | **KILLED** | 21,546 (211) | 5 (3) | -10.29% | -100.00% | panel+nhl_pit_form_goalie_assist_split (legacy Phase 1) |
| 15 | `nhl/props/goals` | NHL | props | TESTED | **FAIL** | 17,775 (210) | 0 (0) | — | — | dead_taking_RUL-20261127_retained_RFQ_only; panel+nhl_pit_form_opp_goalie (open_asof; no injury feed) |
| 16 | `nhl/props/points` | NHL | props | TESTED | **FAIL** | 19,288 (193) | 5 (5) | +1.54% | -2.00% | panel+nhl_pit_form_opp_goalie (open_asof; no injury feed) |
| 17 | `nhl/props/shots` | NHL | props | TESTED | **KILLED** | 19,082 (211) | 14 (12) | -1.73% | -14.58% | panel+nhl_pit_form_goalie_assist_split (legacy Phase 1) |
| 18 | `nfl/props/first-touchdown-scored` | NFL | props | NOT TESTED | novelty structure (multi-way sides: 1385 distinct outcomes) | — | — | — | — |  |
| 19 | `nfl/props/interceptions` | NFL | props | TESTED | **FAIL** | 498 (64) | 0 (0) | — | — | panel+nfl_pit_form_rest (open_asof; no 2025 injury timestamps) |
| 20 | `nfl/props/last-touchdown-scored` | NFL | props | NOT TESTED | novelty structure (multi-way sides: 1363 distinct outcomes) | — | — | — | — |  |
| 21 | `nfl/props/passing-attempts` | NFL | props | TESTED | **FAIL** | 465 (64) | 0 (0) | — | — | panel+nfl_pit_form_rest (open_asof; no 2025 injury timestamps) |
| 22 | `nfl/props/passing-completions` | NFL | props | TESTED | **FAIL** | 474 (64) | 16 (12) | -0.82% | -8.80% | panel+nfl_pit_form_rest (open_asof; no 2025 injury timestamps) |
| 23 | `nfl/props/passing-touchdowns` | NFL | props | TESTED | **FAIL** | 505 (64) | 0 (0) | — | — | panel+nfl_pit_form_rest (open_asof; no 2025 injury timestamps) |
| 24 | `nfl/props/passing-yards` | NFL | props | TESTED | **FAIL** | 136 (41) | 0 (0) | — | — | panel+nfl_pit_form_rest (open_asof; no 2025 injury timestamps) |
| 25 | `nfl/props/receiving-yards` | NFL | props | TESTED | **FAIL** | 1,973 (64) | 6 (5) | +18.50% | -8.33% | panel+nfl_pit_form_rest (open_asof; no 2025 injury timestamps) |
| 26 | `nfl/props/receptions` | NFL | props | TESTED | **FAIL** | 2,643 (64) | 21 (18) | +5.02% | -4.61% | panel+nfl_pit_form_rest (open_asof; no 2025 injury timestamps) |
| 27 | `nfl/props/rushing-attempts` | NFL | props | TESTED | **FAIL** | 699 (64) | 5 (4) | +5.51% | +41.60% | panel+nfl_pit_form_rest (open_asof; no 2025 injury timestamps) |
| 28 | `nfl/props/rushing-receiving-yards` | NFL | props | NOT TESTED | insufficient history (tr_inner=0, val_inner=0, grade_eval=188) | — | — | — | — |  |
| 29 | `nfl/props/rushing-yards` | NFL | props | TESTED | **FAIL** | 979 (64) | 0 (0) | — | — | panel+nfl_pit_form_rest (open_asof; no 2025 injury timestamps) |
| 30 | `nfl/props/touchdown-scored` | NFL | props | NOT TESTED | novelty structure (multi-way sides: 2259 distinct outcomes) | — | — | — | — |  |
| 31 | `wnba/props/assists` | WNBA | props | NOT TESTED | insufficient history (0 rows <= 2024-12-31 for WNBA fit<=2024/grade=2025 split; span 2025-05-16..2026-10-31) | — | — | — | — |  |
| 32 | `wnba/props/blocks` | WNBA | props | NOT TESTED | panel too thin (paired_open_close=1, n_books_ge4=0 [0.0%], eval_depth=0) | — | — | — | — |  |
| 33 | `wnba/props/first-basket` | WNBA | props | NOT TESTED | novelty structure (multi-way sides: 151 distinct outcomes) | — | — | — | — |  |
| 34 | `wnba/props/points` | WNBA | props | NOT TESTED | insufficient history (0 rows <= 2024-12-31 for WNBA fit<=2024/grade=2025 split; span 2025-05-16..2026-10-31) | — | — | — | — |  |
| 35 | `wnba/props/points-assists` | WNBA | props | NOT TESTED | insufficient history (0 rows <= 2024-12-31 for WNBA fit<=2024/grade=2025 split; span 2025-05-16..2026-10-31) | — | — | — | — |  |
| 36 | `wnba/props/points-assists-rebounds` | WNBA | props | NOT TESTED | insufficient history (0 rows <= 2024-12-31 for WNBA fit<=2024/grade=2025 split; span 2025-05-16..2026-10-31) | — | — | — | — |  |
| 37 | `wnba/props/points-rebounds` | WNBA | props | NOT TESTED | insufficient history (0 rows <= 2024-12-31 for WNBA fit<=2024/grade=2025 split; span 2025-05-16..2026-10-31) | — | — | — | — |  |
| 38 | `wnba/props/rebounds` | WNBA | props | NOT TESTED | insufficient history (0 rows <= 2024-12-31 for WNBA fit<=2024/grade=2025 split; span 2025-05-16..2026-10-31) | — | — | — | — |  |
| 39 | `wnba/props/rebounds-assists` | WNBA | props | NOT TESTED | insufficient history (0 rows <= 2024-12-31 for WNBA fit<=2024/grade=2025 split; span 2025-05-16..2026-10-31) | — | — | — | — |  |
| 40 | `wnba/props/steals` | WNBA | props | NOT TESTED | panel too thin (paired_open_close=0, n_books_ge4=0 [0.0%], eval_depth=0) | — | — | — | — |  |
| 41 | `wnba/props/steals-blocks` | WNBA | props | NOT TESTED | panel too thin (paired_open_close=0, n_books_ge4=0 [0.0%], eval_depth=0) | — | — | — | — |  |
| 42 | `wnba/props/threes` | WNBA | props | NOT TESTED | insufficient history (0 rows <= 2024-12-31 for WNBA fit<=2024/grade=2025 split; span 2025-05-16..2026-10-31) | — | — | — | — |  |
| 43 | `wnba/props/turnovers` | WNBA | props | NOT TESTED | panel too thin (paired_open_close=0, n_books_ge4=0 [0.0%], eval_depth=0) | — | — | — | — |  |
| 44 | `ncaab/props/points` | NCAAB | props | TESTED | **FAIL** | 1,029 (101) | 0 (0) | — | — | PARTIAL eval season; panel-only |
| 45 | `ncaab/props/rebounds` | NCAAB | props | TESTED | **FAIL** | 782 (96) | 0 (0) | — | — | PARTIAL eval season; panel-only |
| 46 | `nba/games/first-half-over-under` | NBA | games | TESTED | **FAIL** | 1,204 (206) | 0 (0) | — | — | panel+nba_pit_team_form_rest |
| 47 | `nba/games/first-half-spread` | NBA | games | NOT TESTED | panel too thin (paired_open_close=48, n_books_ge4=48 [100.0%], eval_depth=48) | — | — | — | — |  |
| 48 | `nba/games/first-to-10-points` | NBA | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'first-to-10-points', top_sides=['home', 'away']) | — | — | — | — |  |
| 49 | `nba/games/first-to-20-points` | NBA | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'first-to-20-points', top_sides=['home', 'away']) | — | — | — | — |  |
| 50 | `nba/games/first-to-25-points` | NBA | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'first-to-25-points', top_sides=['home', 'away']) | — | — | — | — |  |
| 51 | `nba/games/first-to-50-points` | NBA | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'first-to-50-points', top_sides=['home', 'away']) | — | — | — | — |  |
| 52 | `nba/games/first-to-75-points` | NBA | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'first-to-75-points', top_sides=['away', 'home']) | — | — | — | — |  |
| 53 | `nba/games/moneyline` | NBA | games | TESTED | **FAIL** | 1,285 (206) | 16 (13) | -6.33% | -34.29% | panel+nba_pit_team_form_rest |
| 54 | `nba/games/overtime` | NBA | games | TESTED | **FAIL** | 724 (200) | 0 (0) | — | — | panel+nba_pit_team_form_rest |
| 55 | `nba/games/q1-over-under` | NBA | games | TESTED | **FAIL** | 1,206 (205) | 3 (3) | +41.17% | -25.33% | panel+nba_pit_team_form_rest |
| 56 | `nba/games/q1-spread` | NBA | games | NOT TESTED | panel too thin (paired_open_close=50, n_books_ge4=47 [94.0%], eval_depth=47) | — | — | — | — |  |
| 57 | `nba/games/q2-over-under` | NBA | games | TESTED | **FAIL** | 1,025 (203) | 0 (0) | — | — | panel+nba_pit_team_form_rest |
| 58 | `nba/games/q2-spread` | NBA | games | NOT TESTED | panel too thin (paired_open_close=49, n_books_ge4=36 [73.5%], eval_depth=36) | — | — | — | — |  |
| 59 | `nba/games/q3-over-under` | NBA | games | TESTED | **FAIL** | 590 (184) | 0 (0) | — | — | panel+nba_pit_team_form_rest |
| 60 | `nba/games/q3-spread` | NBA | games | NOT TESTED | panel too thin (paired_open_close=49, n_books_ge4=32 [65.3%], eval_depth=32) | — | — | — | — |  |
| 61 | `nba/games/q4-over-under` | NBA | games | TESTED | **FAIL** | 416 (180) | 0 (0) | — | — | panel+nba_pit_team_form_rest |
| 62 | `nba/games/q4-spread` | NBA | games | NOT TESTED | panel too thin (paired_open_close=49, n_books_ge4=28 [57.1%], eval_depth=28) | — | — | — | — |  |
| 63 | `nba/games/result-after-first-half` | NBA | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'result-after-first-half', top_sides=['home', 'away', 'draw', 'knicks', 'nets']) | — | — | — | — |  |
| 64 | `nba/games/result-after-q1` | NBA | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'result-after-q1', top_sides=['home', 'away', 'draw', 'hawks', 'cavaliers']) | — | — | — | — |  |
| 65 | `nba/games/result-after-q2` | NBA | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'result-after-q2', top_sides=['away', 'home', 'draw', 'cavaliers', 'hawks']) | — | — | — | — |  |
| 66 | `nba/games/result-after-q3` | NBA | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'result-after-q3', top_sides=['away', 'home', 'draw', 'nets', 'bucks']) | — | — | — | — |  |
| 67 | `nba/games/result-after-q4` | NBA | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'result-after-q4', top_sides=['away', 'home', 'draw', 'knicks', 'bulls']) | — | — | — | — |  |
| 68 | `nba/games/result-after-second-half` | NBA | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'result-after-second-half', top_sides=['away', 'home', 'draw', 'knicks', 'hawks']) | — | — | — | — |  |
| 69 | `nba/games/second-half-over-under` | NBA | games | NOT TESTED | panel too thin (paired_open_close=6638, n_books_ge4=2 [0.0%], eval_depth=2) | — | — | — | — |  |
| 70 | `nba/games/second-half-spread` | NBA | games | NOT TESTED | panel too thin (paired_open_close=44, n_books_ge4=11 [25.0%], eval_depth=11) | — | — | — | — |  |
| 71 | `nba/games/spread` | NBA | games | TESTED | **FAIL** | 1,205 (205) | 0 (0) | — | — | panel+nba_pit_team_form_rest |
| 72 | `nba/games/team-to-score-first` | NBA | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'team-to-score-first', top_sides=['away', 'home']) | — | — | — | — |  |
| 73 | `nba/games/team-total-points` | NBA | games | TESTED | **FAIL** | 1,096 (183) | 0 (0) | — | — | panel+nba_pit_team_form_rest |
| 74 | `nba/games/total` | NBA | games | TESTED | **FAIL** | 1,166 (206) | 0 (0) | — | — | panel+nba_pit_team_form_rest |
| 75 | `nhl/games/moneyline` | NHL | games | TESTED | **FAIL** | 1,321 (211) | 3 (2) | -3.52% | +86.05% | panel+nhl_pit_team_form_rest |
| 76 | `nhl/games/team-total-goals` | NHL | games | TESTED | **FAIL** | 2,137 (202) | 0 (0) | — | — | panel+nhl_pit_team_form_rest |
| 77 | `nhl/games/three-way-score` | NHL | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'three-way-score', top_sides=['home', 'away', 'yes', 'no', 'draw']) | — | — | — | — |  |
| 78 | `nhl/games/total` | NHL | games | TESTED | **FAIL** | 1,292 (210) | 24 (21) | +3.06% | -6.92% | panel+nhl_pit_team_form_rest |
| 79 | `nfl/games/first-challenge` | NFL | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'first-challenge', top_sides=['away', 'home']) | — | — | — | — |  |
| 80 | `nfl/games/first-field-goal` | NFL | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'first-field-goal', top_sides=['away', 'home']) | — | — | — | — |  |
| 81 | `nfl/games/first-half-over-under` | NFL | games | TESTED | **FAIL** | 258 (63) | 0 (0) | — | — | panel+nfl_pit_team_form_rest |
| 82 | `nfl/games/first-half-spread` | NFL | games | NOT TESTED | panel too thin (paired_open_close=17, n_books_ge4=15 [88.2%], eval_depth=15) | — | — | — | — |  |
| 83 | `nfl/games/first-score` | NFL | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'first-score', top_sides=['home', 'away']) | — | — | — | — |  |
| 84 | `nfl/games/first-timeout` | NFL | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'first-timeout', top_sides=['home', 'away']) | — | — | — | — |  |
| 85 | `nfl/games/first-to-10-points` | NFL | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'first-to-10-points', top_sides=['away', 'home']) | — | — | — | — |  |
| 86 | `nfl/games/first-to-15-points` | NFL | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'first-to-15-points', top_sides=['away', 'home', 'cowboys']) | — | — | — | — |  |
| 87 | `nfl/games/first-to-20-points` | NFL | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'first-to-20-points', top_sides=['away', 'home']) | — | — | — | — |  |
| 88 | `nfl/games/first-to-25-points` | NFL | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'first-to-25-points', top_sides=['away', 'home']) | — | — | — | — |  |
| 89 | `nfl/games/last-score` | NFL | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'last-score', top_sides=['away', 'home']) | — | — | — | — |  |
| 90 | `nfl/games/last-score-first-half` | NFL | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'last-score-first-half', top_sides=['away', 'home']) | — | — | — | — |  |
| 91 | `nfl/games/longest-field-goal` | NFL | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'longest-field-goal', top_sides=['home', 'away', 'neither']) | — | — | — | — |  |
| 92 | `nfl/games/moneyline` | NFL | games | TESTED | **FAIL** | 259 (64) | 0 (0) | — | — | panel+nfl_pit_team_form_rest |
| 93 | `nfl/games/overtime` | NFL | games | TESTED | **FAIL** | 175 (55) | 0 (0) | — | — | panel+nfl_pit_team_form_rest |
| 94 | `nfl/games/q1-over-under` | NFL | games | TESTED | **FAIL** | 260 (64) | 5 (4) | -4.48% | +35.60% | panel+nfl_pit_team_form_rest |
| 95 | `nfl/games/q1-spread` | NFL | games | NOT TESTED | panel too thin (paired_open_close=17, n_books_ge4=14 [82.4%], eval_depth=14) | — | — | — | — |  |
| 96 | `nfl/games/q2-over-under` | NFL | games | NOT TESTED | insufficient history (tr_inner=276, val_inner=262, grade_eval=26) | — | — | — | — |  |
| 97 | `nfl/games/q2-spread` | NFL | games | NOT TESTED | panel too thin (paired_open_close=17, n_books_ge4=12 [70.6%], eval_depth=12) | — | — | — | — |  |
| 98 | `nfl/games/q3-over-under` | NFL | games | NOT TESTED | insufficient history (tr_inner=286, val_inner=275, grade_eval=30) | — | — | — | — |  |
| 99 | `nfl/games/q3-spread` | NFL | games | NOT TESTED | panel too thin (paired_open_close=17, n_books_ge4=12 [70.6%], eval_depth=12) | — | — | — | — |  |
| 100 | `nfl/games/q4-over-under` | NFL | games | NOT TESTED | insufficient history (tr_inner=270, val_inner=256, grade_eval=20) | — | — | — | — |  |
| 101 | `nfl/games/q4-spread` | NFL | games | NOT TESTED | panel too thin (paired_open_close=17, n_books_ge4=11 [64.7%], eval_depth=11) | — | — | — | — |  |
| 102 | `nfl/games/result-after-h1` | NFL | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'result-after-h1', top_sides=['away', 'home', 'yes', 'draw', 'no']) | — | — | — | — |  |
| 103 | `nfl/games/result-after-q1` | NFL | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'result-after-q1', top_sides=['away', 'home', 'yes', 'draw']) | — | — | — | — |  |
| 104 | `nfl/games/result-after-q2` | NFL | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'result-after-q2', top_sides=['home', 'away', 'yes', 'draw']) | — | — | — | — |  |
| 105 | `nfl/games/result-after-q3` | NFL | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'result-after-q3', top_sides=['home', 'away', 'yes', 'draw']) | — | — | — | — |  |
| 106 | `nfl/games/result-after-q4` | NFL | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'result-after-q4', top_sides=['away', 'home', 'yes', 'draw']) | — | — | — | — |  |
| 107 | `nfl/games/result-after-second-half` | NFL | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'result-after-second-half', top_sides=['away', 'home', 'yes', 'draw']) | — | — | — | — |  |
| 108 | `nfl/games/safety` | NFL | games | TESTED | **FAIL** | 186 (52) | 0 (0) | — | — | panel+nfl_pit_team_form_rest |
| 109 | `nfl/games/second-half-over-under` | NFL | games | TESTED | **FAIL** | 105 (40) | 0 (0) | — | — | panel+nfl_pit_team_form_rest |
| 110 | `nfl/games/second-half-spread` | NFL | games | NOT TESTED | panel too thin (paired_open_close=16, n_books_ge4=11 [68.8%], eval_depth=11) | — | — | — | — |  |
| 111 | `nfl/games/spread` | NFL | games | TESTED | **FAIL** | 206 (54) | 0 (0) | — | — | panel+nfl_pit_team_form_rest |
| 112 | `nfl/games/team-first-touchdown` | NFL | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'team-first-touchdown', top_sides=['home', 'away', 'saints', 'no touchdown']) | — | — | — | — |  |
| 113 | `nfl/games/total` | NFL | games | TESTED | **FAIL** | 206 (59) | 201 (57) | -3.81% | -8.03% | panel+nfl_pit_team_form_rest |
| 114 | `nfl/games/total-points` | NFL | games | TESTED | **FAIL** | 178 (47) | 0 (0) | — | — | panel+nfl_pit_team_form_rest |
| 115 | `wnba/games/moneyline` | WNBA | games | TESTED | **FAIL** | 276 (108) | 0 (0) | — | — | panel+wnba_pit_team_form_rest |
| 116 | `wnba/games/spread` | WNBA | games | TESTED | **FAIL** | 214 (104) | 1 (1) | — | — | panel+wnba_pit_team_form_rest |
| 117 | `wnba/games/team-total-points` | WNBA | games | TESTED | **FAIL** | 122 (52) | 1 (1) | — | — | panel+wnba_pit_team_form_rest |
| 118 | `wnba/games/total` | WNBA | games | TESTED | **FAIL** | 201 (102) | 33 (28) | -4.23% | +9.58% | panel+wnba_pit_team_form_rest |
| 119 | `ncaab/games/moneyline` | NCAAB | games | TESTED | **FAIL** | 4,712 (173) | 23 (12) | -0.12% | +22.30% | PARTIAL eval season; panel+ncaab_pit_team_form_rest |
| 120 | `ncaab/games/overtime` | NCAAB | games | NOT TESTED | panel too thin (paired_open_close=18433, n_books_ge4=168 [0.9%], eval_depth=168) | — | — | — | — |  |
| 121 | `ncaab/games/result-after-first-half` | NCAAB | games | NOT TESTED | novelty structure (multi-way sides: 31 distinct outcomes) | — | — | — | — |  |
| 122 | `ncaab/games/result-after-first-half-3-way` | NCAAB | games | NOT TESTED | novelty structure (multi-way sides: 21 distinct outcomes) | — | — | — | — |  |
| 123 | `ncaab/games/result-after-second-half` | NCAAB | games | NOT TESTED | novelty structure (multi-way sides: 13 distinct outcomes) | — | — | — | — |  |
| 124 | `ncaab/games/result-after-second-half-3-way` | NCAAB | games | NOT TESTED | novelty structure (multi-way sides: 15 distinct outcomes) | — | — | — | — |  |
| 125 | `ncaab/games/spread` | NCAAB | games | TESTED | **FAIL** | 4,906 (173) | 0 (0) | — | — | PARTIAL eval season; panel+ncaab_pit_team_form_rest |
| 126 | `ncaab/games/team-total-points` | NCAAB | games | TESTED | **FAIL** | 1,149 (56) | 0 (0) | — | — | PARTIAL eval season; panel+ncaab_pit_team_form_rest |
| 127 | `ncaab/games/total` | NCAAB | games | TESTED | **FAIL** | 4,506 (173) | 0 (0) | — | — | PARTIAL eval season; panel+ncaab_pit_team_form_rest |
| 128 | `ncaaf/games/first-half-over-under` | NCAAF | games | TESTED | **FAIL** | 1,568 (127) | 43 (21) | +3.14% | -31.02% | PARTIAL eval season; panel+ncaaf_pit_team_form_rest |
| 129 | `ncaaf/games/first-half-spread` | NCAAF | games | NOT TESTED | novelty structure (multi-way sides: 19 distinct outcomes) | — | — | — | — |  |
| 130 | `ncaaf/games/first-team-to-score` | NCAAF | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'first-team-to-score', top_sides=['away', 'home']) | — | — | — | — |  |
| 131 | `ncaaf/games/moneyline` | NCAAF | games | TESTED | **FAIL** | 2,493 (132) | 2 (2) | -1.13% | -9.02% | PARTIAL eval season; panel+ncaaf_pit_team_form_rest |
| 132 | `ncaaf/games/q1-over-under` | NCAAF | games | TESTED | **FAIL** | 1,452 (126) | 169 (46) | +7.82% | -13.33% | PARTIAL eval season; panel+ncaaf_pit_team_form_rest |
| 133 | `ncaaf/games/q1-spread` | NCAAF | games | NOT TESTED | panel too thin (paired_open_close=76, n_books_ge4=73 [96.1%], eval_depth=73) | — | — | — | — |  |
| 134 | `ncaaf/games/q2-spread` | NCAAF | games | NOT TESTED | panel too thin (paired_open_close=71, n_books_ge4=23 [32.4%], eval_depth=23) | — | — | — | — |  |
| 135 | `ncaaf/games/q3-spread` | NCAAF | games | NOT TESTED | panel too thin (paired_open_close=73, n_books_ge4=11 [15.1%], eval_depth=11) | — | — | — | — |  |
| 136 | `ncaaf/games/q4-spread` | NCAAF | games | NOT TESTED | panel too thin (paired_open_close=72, n_books_ge4=11 [15.3%], eval_depth=11) | — | — | — | — |  |
| 137 | `ncaaf/games/result-after-first-half` | NCAAF | games | NOT TESTED | novelty structure (multi-way sides: 13 distinct outcomes) | — | — | — | — |  |
| 138 | `ncaaf/games/result-after-q1` | NCAAF | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'result-after-q1', top_sides=['home', 'away', 'draw', 'golden bears', 'huskies']) | — | — | — | — |  |
| 139 | `ncaaf/games/result-after-q2` | NCAAF | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'result-after-q2', top_sides=['home', 'away', 'longhorns', 'coyotes']) | — | — | — | — |  |
| 140 | `ncaaf/games/result-after-q3` | NCAAF | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'result-after-q3', top_sides=['away', 'home', 'longhorns', 'orange', 'coyotes']) | — | — | — | — |  |
| 141 | `ncaaf/games/result-after-q4` | NCAAF | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'result-after-q4', top_sides=['home', 'away', 'coyotes', 'longhorns']) | — | — | — | — |  |
| 142 | `ncaaf/games/result-after-second-half` | NCAAF | games | NOT TESTED | novelty structure (non-line/multi-way/3-way market 'result-after-second-half', top_sides=['home', 'away']) | — | — | — | — |  |
| 143 | `ncaaf/games/second-half-over-under` | NCAAF | games | NOT TESTED | panel too thin (paired_open_close=2908, n_books_ge4=4 [0.1%], eval_depth=4) | — | — | — | — |  |
| 144 | `ncaaf/games/second-half-spread` | NCAAF | games | NOT TESTED | panel too thin (paired_open_close=43, n_books_ge4=0 [0.0%], eval_depth=0) | — | — | — | — |  |
| 145 | `ncaaf/games/spread` | NCAAF | games | TESTED | **FAIL** | 2,338 (123) | 0 (0) | — | — | PARTIAL eval season; panel+ncaaf_pit_team_form_rest |
| 146 | `ncaaf/games/total` | NCAAF | games | TESTED | **FAIL** | 2,521 (128) | 0 (0) | — | — | PARTIAL eval season; panel+ncaaf_pit_team_form_rest |
| 147 | `ncaaf/games/total-points` | NCAAF | games | NOT TESTED | insufficient history (tr_inner=0, val_inner=796, grade_eval=912) | — | — | — | — |  |
| 148 | `ufc/games/fight-distance` | UFC | games | NOT TESTED | outcome join below 95% (0.00%; numeric BP fighter IDs without fighter-ID crosswalk) | — | — | — | — |  |
| 149 | `ufc/games/fight-ending` | UFC | games | NOT TESTED | novelty structure (unrecognized sides ['submission', 'points', 'ko-tko-dq', 'draw', 'ko-tko']) | — | — | — | — |  |
| 150 | `ufc/games/method-of-victory` | UFC | games | NOT TESTED | novelty structure (multi-way sides: 24 distinct outcomes) | — | — | — | — |  |
| 151 | `ufc/games/moneyline` | UFC | games | NOT TESTED | outcome join below 95% (0.00%; numeric BP fighter IDs without fighter-ID crosswalk) | — | — | — | — |  |
| 152 | `ufc/games/total-rounds` | UFC | games | NOT TESTED | outcome join below 95% (0.00%; numeric BP fighter IDs without fighter-ID crosswalk) | — | — | — | — |  |

### Upstream Exclusions (Non-CORE, Carried for Completeness)
- `nhl/props/blocked-shots` (`status: FIX`): excluded upstream by manifest read-restriction (pre-2026 rows withheld; not re-litigated).

## 3. Per-Family 7-Layer Gate Grids (`RUL-20261128`, Walk-Forward Column)

| Series | Verdict | L1 Accuracy (`ΔLL_open` / KL% / z) | L2 Features (`ΔLL_cal` / z) | L3 Close Cal (Slope / ECE) | L4 CLV (EV / Prob) | L5 Attribution | L6 Outcome (`y-pc` / exECE) | L7 Sample (`n`, `G`, `/wk`, `N`) | A1 Clean | Garble |
|---|---|---|---|---|---|---|---|---|---|---|
| `nba/props/assists` | **FAIL** | PASS (`+0.000683`/14.8%/z=15.8) | FAIL (`+0.000022`/z=1.3) | PASS (0.920/0.0016) | FAIL (+5.83%/+1.69pp) | PASS (Δ=-80.74/m=+3.44%) | FAIL (-5.54pp/+0.0002) | PASS (n=64,G=51,1.9/wk,N=13,194) | PASS | PASS |
| `nba/props/blocks` | **FAIL** | FAIL (`-0.000108`/-5.0%/z=-4.4) | FAIL (`-0.000056`/z=-2.2) | FAIL (0.921/0.0088) | FAIL (—/—) | FAIL (Δ=—/m=—) | FAIL (—/+0.0031) | FAIL (n=0,G=0,0.0/wk,N=3,269) | PASS | PASS |
| `nba/props/points` | **FAIL** | PASS (`+0.000384`/28.9%/z=20.7) | FAIL (`+0.000016`/z=6.7) | PASS (1.173/0.0014) | PASS (+5.16%/+2.26pp) | FAIL (Δ=-0.87/m=+0.56%) | FAIL (-3.63pp/-0.0062) | FAIL (n=36,G=34,1.07/wk,N=18,407) | PASS | PASS |
| `nba/props/points-assists` | **FAIL** | PASS (`+0.000375`/35.7%/z=21.7) | FAIL (`+0.000006`/z=3.5) | FAIL (0.776/0.0009) | PASS (+9.26%/+4.24pp) | PASS (Δ=+0.63/m=—) | FAIL (-7.29pp/-0.0156) | FAIL (n=14,G=13,0.42/wk,N=9,646) | PASS | PASS |
| `nba/props/points-assists-rebounds` | **FAIL** | PASS (`+0.000310`/28.9%/z=26.6) | FAIL (`+0.000010`/z=4.2) | PASS (0.852/0.0013) | FAIL (—/—) | FAIL (Δ=—/m=—) | FAIL (—/-0.0163) | FAIL (n=0,G=0,0.0/wk,N=9,695) | PASS | PASS |
| `nba/props/points-rebounds` | **FAIL** | PASS (`+0.000369`/35.7%/z=23.6) | FAIL (`+0.000010`/z=5.8) | PASS (0.909/0.0002) | PASS (+6.73%/+3.09pp) | PASS (Δ=-0.63/m=+3.41%) | FAIL (-13.40pp/-0.0168) | FAIL (n=25,G=24,0.74/wk,N=12,993) | PASS | PASS |
| `nba/props/rebounds` | **PASS** | PASS (`+0.000671`/16.8%/z=16.9) | PASS (`+0.000094`/z=7.9) | PASS (0.987/0.0023) | PASS (+5.80%/+1.73pp) | PASS (Δ=-24.03/m=+2.14%) | PASS (+9.62pp/+0.0029) | PASS (n=77,G=55,2.28/wk,N=17,926) | PASS | PASS |
| `nba/props/rebounds-assists` | **FAIL** | PASS (`+0.000701`/24.6%/z=20.5) | FAIL (`+0.000042`/z=4.6) | PASS (0.887/0.0021) | FAIL (+1.16%/+0.15pp) | FAIL (Δ=-14.34/m=-1.05%) | FAIL (-12.75pp/-0.0025) | FAIL (n=15,G=15,0.44/wk,N=10,072) | PASS | PASS |
| `nba/props/steals` | **FAIL** | FAIL (`-0.000292`/-18.6%/z=-8.7) | FAIL (`-0.000177`/z=-6.9) | FAIL (0.954/0.0112) | FAIL (+28.09%/+13.05pp) | PASS (Δ=—/m=+28.09%) | FAIL (+37.17pp/+0.0103) | FAIL (n=2,G=2,0.06/wk,N=5,058) | PASS | PASS |
| `nba/props/threes` | **FAIL** | FAIL (`+0.000157`/5.1%/z=6.5) | FAIL (`-0.000007`/z=-0.5) | PASS (0.954/0.0058) | FAIL (-3.69%/-2.30pp) | FAIL (Δ=—/m=-7.24%) | FAIL (-6.01pp/+0.0043) | FAIL (n=10,G=5,0.3/wk,N=13,620) | PASS | PASS |
| `nhl/props/assists` | **KILLED** | FAIL (`-0.000176`/-54.6%/z=-26.1) | FAIL (`-0.000093`/z=-12.2) | PASS (0.970/0.0031) | FAIL (-10.29%/-3.57pp) | FAIL (Δ=—/m=-10.29%) | FAIL (-31.53pp/+0.0024) | FAIL (n=5,G=3,0.14/wk,N=21,546) | FAIL | PASS |
| `nhl/props/goals` | **FAIL** | FAIL (`+0.000037`/5.8%/z=6.3) | PASS (`+0.000065`/z=13.7) | PASS (1.013/0.0034) | FAIL (—/—) | FAIL (Δ=—/m=—) | FAIL (—/-0.0048) | FAIL (n=0,G=0,0.0/wk,N=17,775) | PASS | PASS |
| `nhl/props/points` | **FAIL** | FAIL (`-0.000119`/-10.5%/z=-12.5) | FAIL (`-0.000054`/z=-5.8) | PASS (1.010/0.0033) | FAIL (+1.54%/+0.55pp) | FAIL (Δ=—/m=+1.54%) | PASS (-1.16pp/-0.0019) | FAIL (n=5,G=5,0.14/wk,N=19,288) | PASS | PASS |
| `nhl/props/shots` | **KILLED** | FAIL (`-0.000008`/-1.0%/z=-0.9) | FAIL (`+0.000024`/z=2.6) | PASS (1.011/0.0019) | FAIL (-1.73%/-1.22pp) | FAIL (Δ=—/m=-1.73%) | FAIL (-6.33pp/+0.0018) | FAIL (n=14,G=12,0.39/wk,N=19,082) | FAIL | PASS |
| `nfl/props/interceptions` | **FAIL** | FAIL (`+0.000020`/0.9%/z=0.3) | FAIL (`+0.000007`/z=0.3) | PASS (1.000/0.0026) | FAIL (—/—) | FAIL (Δ=—/m=—) | FAIL (—/-0.0269) | FAIL (n=0,G=0,0.0/wk,N=498) | PASS | PASS |
| `nfl/props/passing-attempts` | **FAIL** | FAIL (`+0.000159`/23.0%/z=6.2) | FAIL (`+0.000011`/z=0.2) | FAIL (0.624/0.0046) | FAIL (—/—) | FAIL (Δ=—/m=—) | FAIL (—/+0.0014) | FAIL (n=0,G=0,0.0/wk,N=465) | PASS | PASS |
| `nfl/props/passing-completions` | **FAIL** | FAIL (`-0.000041`/-3.4%/z=-0.4) | FAIL (`-0.000096`/z=-2.6) | PASS (1.155/0.0057) | FAIL (-0.82%/-0.40pp) | PASS (Δ=+1.48/m=-0.87%) | FAIL (-3.26pp/+0.0057) | FAIL (n=16,G=12,0.71/wk,N=474) | PASS | PASS |
| `nfl/props/passing-touchdowns` | **FAIL** | FAIL (`+0.000071`/4.7%/z=1.4) | FAIL (`-0.000025`/z=-0.9) | PASS (0.996/0.0024) | FAIL (—/—) | FAIL (Δ=—/m=—) | FAIL (—/+0.0040) | FAIL (n=0,G=0,0.0/wk,N=505) | PASS | PASS |
| `nfl/props/passing-yards` | **FAIL** | FAIL (`+0.000007`/0.1%/z=0.1) | FAIL (`-0.000124`/z=-1.9) | FAIL (1.572/0.0092) | FAIL (—/—) | FAIL (Δ=—/m=—) | FAIL (—/+0.0138) | FAIL (n=0,G=0,0.0/wk,N=136) | PASS | PASS |
| `nfl/props/receiving-yards` | **FAIL** | FAIL (`+0.000122`/7.1%/z=2.5) | FAIL (`-0.000022`/z=-2.5) | FAIL (0.735/0.0027) | PASS (+18.50%/+6.70pp) | PASS (Δ=+0.90/m=—) | FAIL (-7.67pp/+0.0009) | FAIL (n=6,G=5,0.27/wk,N=1,973) | PASS | PASS |
| `nfl/props/receptions` | **FAIL** | PASS (`+0.000378`/10.3%/z=5.8) | FAIL (`+0.000084`/z=2.7) | PASS (1.044/0.0053) | FAIL (+5.02%/+2.05pp) | PASS (Δ=—/m=+4.89%) | FAIL (-3.94pp/+0.0057) | FAIL (n=21,G=18,0.93/wk,N=2,643) | PASS | PASS |
| `nfl/props/rushing-attempts` | **FAIL** | PASS (`+0.000460`/14.6%/z=4.4) | FAIL (`+0.000032`/z=1.0) | PASS (1.037/0.0021) | FAIL (+5.51%/+2.32pp) | PASS (Δ=+2.61/m=+1.19%) | PASS (+14.96pp/+0.0015) | FAIL (n=5,G=4,0.22/wk,N=699) | PASS | PASS |
| `nfl/props/rushing-yards` | **FAIL** | FAIL (`+0.000020`/0.9%/z=2.4) | FAIL (`-0.000024`/z=-2.6) | FAIL (0.608/0.0056) | FAIL (—/—) | FAIL (Δ=—/m=—) | FAIL (—/+0.0016) | FAIL (n=0,G=0,0.0/wk,N=979) | PASS | PASS |
| `ncaab/props/points` | **FAIL** | FAIL (`+0.000175`/13.3%/z=3.9) | FAIL (`-0.000030`/z=-3.1) | PASS (0.855/0.0027) | FAIL (—/—) | FAIL (Δ=—/m=—) | FAIL (—/-0.0034) | FAIL (n=0,G=0,0.0/wk,N=1,029) | PASS | PASS |
| `ncaab/props/rebounds` | **FAIL** | FAIL (`+0.000104`/6.4%/z=3.5) | FAIL (`-0.000018`/z=-1.0) | PASS (0.885/0.0036) | FAIL (—/—) | FAIL (Δ=—/m=—) | FAIL (—/+0.0039) | FAIL (n=0,G=0,0.0/wk,N=782) | PASS | PASS |
| `nba/games/first-half-over-under` | **FAIL** | FAIL (`-0.000009`/-1.2%/z=-1.6) | FAIL (`+0.000033`/z=3.4) | PASS (0.924/0.0027) | FAIL (—/—) | FAIL (Δ=—/m=—) | FAIL (—/-0.0067) | FAIL (n=0,G=0,0.0/wk,N=1,204) | PASS | PASS |
| `nba/games/moneyline` | **FAIL** | FAIL (`-0.000174`/-2.9%/z=-1.9) | FAIL (`-0.000141`/z=-1.6) | PASS (0.982/0.0042) | FAIL (-6.33%/-2.07pp) | FAIL (Δ=—/m=-6.33%) | FAIL (-8.93pp/+0.0023) | FAIL (n=16,G=13,0.47/wk,N=1,285) | PASS | PASS |
| `nba/games/overtime` | **FAIL** | FAIL (`+0.000142`/46.3%/z=5.8) | FAIL (`-0.000037`/z=-4.9) | FAIL (0.331/0.0006) | FAIL (—/—) | FAIL (Δ=—/m=—) | FAIL (—/-0.0006) | FAIL (n=0,G=0,0.0/wk,N=724) | PASS | PASS |
| `nba/games/q1-over-under` | **FAIL** | FAIL (`+0.000258`/20.6%/z=1.9) | FAIL (`-0.000009`/z=-0.5) | PASS (1.074/0.0048) | FAIL (+41.17%/+18.31pp) | FAIL (Δ=-21.14/m=—) | FAIL (-30.41pp/+0.0048) | FAIL (n=3,G=3,0.09/wk,N=1,206) | PASS | PASS |
| `nba/games/q2-over-under` | **FAIL** | FAIL (`+0.000144`/23.3%/z=14.0) | FAIL (`-0.000052`/z=-3.8) | FAIL (0.527/0.0041) | FAIL (—/—) | FAIL (Δ=—/m=—) | FAIL (—/+0.0005) | FAIL (n=0,G=0,0.0/wk,N=1,025) | PASS | PASS |
| `nba/games/q3-over-under` | **FAIL** | FAIL (`+0.000174`/26.7%/z=6.4) | FAIL (`-0.000126`/z=-5.6) | FAIL (0.317/0.0067) | FAIL (—/—) | FAIL (Δ=—/m=—) | FAIL (—/-0.0301) | FAIL (n=0,G=0,0.0/wk,N=590) | PASS | PASS |
| `nba/games/q4-over-under` | **FAIL** | FAIL (`+0.000087`/13.1%/z=10.0) | FAIL (`-0.000166`/z=-5.8) | FAIL (0.356/0.0079) | FAIL (—/—) | FAIL (Δ=—/m=—) | FAIL (—/+0.0093) | FAIL (n=0,G=0,0.0/wk,N=416) | PASS | PASS |
| `nba/games/spread` | **FAIL** | FAIL (`-0.000015`/-1.2%/z=-0.8) | FAIL (`-0.000023`/z=-1.6) | FAIL (0.345/0.0032) | FAIL (—/—) | FAIL (Δ=—/m=—) | FAIL (—/-0.0585) | FAIL (n=0,G=0,0.0/wk,N=1,205) | PASS | PASS |
| `nba/games/team-total-points` | **FAIL** | FAIL (`+0.000081`/9.4%/z=3.5) | FAIL (`+0.000002`/z=0.5) | FAIL (1.402/0.0009) | FAIL (—/—) | FAIL (Δ=—/m=—) | FAIL (—/-0.0098) | FAIL (n=0,G=0,0.0/wk,N=1,096) | PASS | PASS |
| `nba/games/total` | **FAIL** | FAIL (`-0.000006`/-0.2%/z=-0.3) | FAIL (`-0.000002`/z=-0.1) | FAIL (0.293/0.0029) | FAIL (—/—) | FAIL (Δ=—/m=—) | FAIL (—/-0.0154) | FAIL (n=0,G=0,0.0/wk,N=1,166) | PASS | PASS |
| `nhl/games/moneyline` | **FAIL** | FAIL (`+0.000114`/4.1%/z=3.6) | PASS (`+0.000229`/z=6.5) | PASS (0.926/0.0060) | FAIL (-3.52%/-1.93pp) | FAIL (Δ=—/m=-3.52%) | PASS (+47.95pp/+0.0043) | FAIL (n=3,G=2,0.08/wk,N=1,321) | PASS | PASS |
| `nhl/games/team-total-goals` | **FAIL** | FAIL (`+0.000023`/2.4%/z=1.2) | PASS (`+0.000117`/z=10.3) | PASS (1.100/0.0054) | FAIL (—/—) | FAIL (Δ=—/m=—) | FAIL (—/+0.0030) | FAIL (n=0,G=0,0.0/wk,N=2,137) | PASS | PASS |
| `nhl/games/total` | **FAIL** | PASS (`+0.000241`/15.9%/z=4.9) | PASS (`+0.000264`/z=6.4) | PASS (1.108/0.0048) | FAIL (+3.06%/+1.45pp) | PASS (Δ=—/m=+3.06%) | FAIL (-4.90pp/-0.0036) | FAIL (n=24,G=21,0.67/wk,N=1,292) | PASS | PASS |
| `nfl/games/first-half-over-under` | **FAIL** | FAIL (`+0.000115`/23.7%/z=5.3) | FAIL (`+0.000074`/z=1.4) | FAIL (0.698/0.0033) | FAIL (—/—) | FAIL (Δ=—/m=—) | FAIL (—/-0.0041) | FAIL (n=0,G=0,0.0/wk,N=258) | PASS | PASS |
| `nfl/games/moneyline` | **FAIL** | FAIL (`-0.000067`/-0.2%/z=-0.3) | FAIL (`+0.000079`/z=1.6) | FAIL (1.085/0.0174) | FAIL (—/—) | FAIL (Δ=—/m=—) | FAIL (—/+0.0112) | FAIL (n=0,G=0,0.0/wk,N=259) | PASS | PASS |
| `nfl/games/overtime` | **FAIL** | PASS (`+0.001137`/58.6%/z=6.3) | FAIL (`-0.000307`/z=-3.9) | FAIL (0.145/0.0061) | FAIL (—/—) | FAIL (Δ=—/m=—) | FAIL (—/-0.0061) | FAIL (n=0,G=0,0.0/wk,N=175) | PASS | PASS |
| `nfl/games/q1-over-under` | **FAIL** | FAIL (`-0.000033`/-2.5%/z=-0.2) | FAIL (`+0.000070`/z=1.7) | PASS (1.199/0.0074) | FAIL (-4.48%/-2.00pp) | FAIL (Δ=-1.68/m=—) | PASS (+17.41pp/-0.0185) | FAIL (n=5,G=4,0.22/wk,N=260) | PASS | PASS |
| `nfl/games/safety` | **FAIL** | FAIL (`+0.000010`/2.1%/z=0.7) | FAIL (`-0.000086`/z=-2.2) | FAIL (0.371/0.0002) | FAIL (—/—) | FAIL (Δ=—/m=—) | FAIL (—/+0.0002) | FAIL (n=0,G=0,0.0/wk,N=186) | PASS | PASS |
| `nfl/games/second-half-over-under` | **FAIL** | FAIL (`-0.000077`/-7.5%/z=-1.9) | FAIL (`+0.000003`/z=0.1) | PASS (0.877/0.0067) | FAIL (—/—) | FAIL (Δ=—/m=—) | FAIL (—/-0.0237) | FAIL (n=0,G=0,0.0/wk,N=105) | PASS | PASS |
| `nfl/games/spread` | **FAIL** | FAIL (`-0.000143`/-0.6%/z=-2.0) | FAIL (`+0.000473`/z=2.7) | FAIL (3.163/0.0063) | FAIL (—/—) | FAIL (Δ=—/m=—) | FAIL (—/-0.0173) | FAIL (n=0,G=0,0.0/wk,N=206) | PASS | PASS |
| `nfl/games/total` | **FAIL** | FAIL (`-0.002735`/-41.9%/z=-3.7) | FAIL (`-0.000004`/z=-0.2) | FAIL (0.796/0.0371) | FAIL (-3.81%/-2.00pp) | FAIL (Δ=+0.00/m=—) | FAIL (-2.19pp/+0.0148) | FAIL (n=201,G=57,8.91/wk,N=206) | PASS | PASS |
| `nfl/games/total-points` | **FAIL** | FAIL (`+0.000063`/11.1%/z=0.9) | FAIL (`-0.000061`/z=-2.2) | FAIL (0.680/0.0050) | FAIL (—/—) | FAIL (Δ=—/m=—) | FAIL (—/-0.0187) | FAIL (n=0,G=0,0.0/wk,N=178) | PASS | PASS |
| `wnba/games/moneyline` | **FAIL** | FAIL (`-0.000088`/-0.9%/z=-0.8) | FAIL (`+0.000028`/z=0.9) | FAIL (0.994/0.0107) | FAIL (—/—) | FAIL (Δ=—/m=—) | FAIL (—/-0.0002) | FAIL (n=0,G=0,0.0/wk,N=276) | PASS | PASS |
| `wnba/games/spread` | **FAIL** | FAIL (`-0.000091`/-1.5%/z=-1.0) | FAIL (`+0.000174`/z=2.8) | FAIL (-0.049/0.0032) | FAIL (—/—) | FAIL (Δ=—/m=—) | FAIL (-52.86pp/-0.0036) | FAIL (n=1,G=1,0.05/wk,N=214) | PASS | PASS |
| `wnba/games/team-total-points` | **FAIL** | FAIL (`-0.000365`/-11.6%/z=-1.6) | FAIL (`-0.000205`/z=-1.3) | FAIL (0.240/0.0129) | FAIL (—/—) | FAIL (Δ=—/m=—) | FAIL (-55.70pp/-0.0197) | FAIL (n=1,G=1,0.1/wk,N=122) | PASS | PASS |
| `wnba/games/total` | **FAIL** | FAIL (`-0.002512`/-30.2%/z=-1.8) | FAIL (`-0.001922`/z=-1.4) | FAIL (0.131/0.0163) | FAIL (-4.23%/-2.22pp) | PASS (Δ=+2.71/m=-4.06%) | PASS (+7.31pp/-0.0216) | FAIL (n=33,G=28,1.62/wk,N=201) | PASS | PASS |
| `ncaab/games/moneyline` | **FAIL** | FAIL (`+0.000005`/0.1%/z=0.2) | PASS (`+0.000070`/z=3.3) | PASS (0.981/0.0042) | FAIL (-0.12%/+0.28pp) | FAIL (Δ=—/m=-0.12%) | PASS (+12.89pp/-0.0023) | FAIL (n=23,G=12,0.41/wk,N=4,712) | PASS | PASS |
| `ncaab/games/spread` | **FAIL** | FAIL (`+0.000097`/11.4%/z=11.0) | FAIL (`-0.000001`/z=-0.4) | PASS (0.912/0.0008) | FAIL (—/—) | FAIL (Δ=—/m=—) | FAIL (—/-0.0045) | FAIL (n=0,G=0,0.0/wk,N=4,906) | PASS | PASS |
| `ncaab/games/team-total-points` | **FAIL** | FAIL (`+0.000095`/5.1%/z=3.2) | FAIL (`+0.000008`/z=1.2) | FAIL (1.676/0.0009) | FAIL (—/—) | FAIL (Δ=—/m=—) | FAIL (—/-0.0477) | FAIL (n=0,G=0,0.0/wk,N=1,149) | PASS | PASS |
| `ncaab/games/total` | **FAIL** | FAIL (`+0.000047`/2.1%/z=3.4) | FAIL (`+0.000024`/z=2.4) | FAIL (1.269/0.0008) | FAIL (—/—) | FAIL (Δ=—/m=—) | FAIL (—/-0.0274) | FAIL (n=0,G=0,0.0/wk,N=4,506) | PASS | PASS |
| `ncaaf/games/first-half-over-under` | **FAIL** | PASS (`+0.000399`/37.4%/z=8.6) | FAIL (`+0.000019`/z=3.7) | PASS (1.097/0.0026) | PASS (+3.14%/+1.47pp) | PASS (Δ=+0.74/m=—) | FAIL (-16.09pp/-0.0058) | FAIL (n=43,G=21,0.65/wk,N=1,568) | PASS | PASS |
| `ncaaf/games/moneyline` | **FAIL** | FAIL (`+0.000124`/1.3%/z=1.9) | FAIL (`-0.000035`/z=-1.0) | PASS (0.973/0.0059) | FAIL (-1.13%/+0.66pp) | FAIL (Δ=—/m=—) | FAIL (+7.58pp/+0.0116) | FAIL (n=2,G=2,0.03/wk,N=2,493) | PASS | PASS |
| `ncaaf/games/q1-over-under` | **FAIL** | PASS (`+0.001580`/40.2%/z=4.9) | FAIL (`-0.000026`/z=-1.0) | PASS (0.883/0.0016) | PASS (+7.82%/+3.24pp) | PASS (Δ=+1.07/m=+1.48%) | FAIL (-8.93pp/-0.0023) | FAIL (n=169,G=46,2.57/wk,N=1,452) | PASS | PASS |
| `ncaaf/games/spread` | **FAIL** | FAIL (`+0.000026`/1.0%/z=1.7) | FAIL (`-0.000023`/z=-3.1) | FAIL (0.464/0.0042) | FAIL (—/—) | FAIL (Δ=—/m=—) | FAIL (—/+0.0008) | FAIL (n=0,G=0,0.0/wk,N=2,338) | PASS | PASS |
| `ncaaf/games/total` | **FAIL** | FAIL (`+0.000034`/1.5%/z=2.4) | FAIL (`+0.000014`/z=1.7) | PASS (1.032/0.0016) | FAIL (—/—) | FAIL (Δ=—/m=—) | FAIL (—/-0.0125) | FAIL (n=0,G=0,0.0/wk,N=2,521) | PASS | PASS |

## 4. Frozen SHAs & Reproducibility

- **Repo / Branch:** `~/workspace/mlb-betting-modeling` (`feat/modeling-build1`)
- **Code HEAD SHA:** `7782175de83f73d147cad2de4dc53a62c36ba548`
- **Manifest SHA256:** `6b620a506d6667f1489775dbbf31ffae00e38f54e5dabc570de0ea8e3a7b71ca` (`/home/hatch/workspace/beezy/bettingpros-library-v1/manifest.json`)
- **Sweep Results JSON SHA256:** `ac1feda1fa842c1182c3c1517dd01300d8255f28530ca87837251bd86c7d85fe` (`docs/analysis/modeling_build1/sweep_results.json`)
