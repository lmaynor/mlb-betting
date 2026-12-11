# RES-09: Discovery Screen Engine + First Full Scan

Built and run Nov 16, 2026, per Argon ruling RUL-20261116-profitable-markets-paths (Q2 Rank 2, Q3 section 2 spec), dispatched by Luc Nov 16, 08:35 CT. RES-09 is the work item; "P8" is only the ruling's internal path label.

## Result

**Passing candidates from the first full scan: 0.** The ruling's engine acceptance is at least 2 new passing candidates within 14 days of build; this scan does not meet it. No cell was killed either: a kill requires clearing every sample floor first, and no cell did. The engine-level kill (zero passing candidates AND RES-01 failing) is therefore **not triggered by this scan alone**; it also requires RES-01's verdict, which lands Nov 24 on RES-01's own standard. This scan does not preempt or duplicate that verdict.

Board totals: 84 cells across 14 leagues. Verdicts: 37 insufficient data, 31 no outcome source, 16 no outcome mapping, 0 pass, 0 kill. Total settled rows across settleable cells: 10,624 (NBA 6,055; NHL 3,208; MLB 1,313; NFL 48). Soccer (EPL, MLS, LaLiga, Bundesliga, Serie A, Ligue 1) and NCAAW have no prop keyspace in the AN backfill (game lines only, standing closure), so they contribute inventory only, no cells.

Why nothing cleared: the registered gate (at least 4 real books, two-sided, at one common line) meets AN's actual per-player book depth, which is 1 to 3 books for most player-games. NBA points: 33,732 pre-gate player-games shrink to 1,190 post-gate. MLB hits: 27,089 to 324. NFL yardage markets never reach 4 books at a common line at all (books differentiate by line: max 3). The floors then bind on what survives: out-of-sample n, and the gated-bet count, which on this panel is driven by how often the fitted blend disagrees with the median book by 3 to 12pp.

## Board: settleable cells

Pass standard (all elements required): walk-forward blend c >= 0.25 with t >= 2.0, paired delta-LL < 0, blend ECE <= 0.015, control-subtracted best-price ROI >= +2.0%. Floors: OOS n >= 1,000 across >= 40 game dates and >= 250 gated bets. Metrics below are out-of-sample unless noted.

| Cell | Settled | OOS n | Dates | Gated | c | t | dLL | ECE | Med ROI | Ctrl-sub ROI | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| nba/points | 1,095 | 733 | 83 | 325 | +0.53 | 1.7 | -0.0145 | 0.0728 | +18.2% | +78.6% (ctrl n=7) | insufficient (OOS n) |
| nba/rebounds | 1,394 | 881 | 81 | 164 | +0.56 | 1.4 | -0.0027 | 0.0587 | -5.4% | +7.2% (n=45) | insufficient (OOS n, gated) |
| nba/threes | 1,328 | 887 | 81 | 138 | +0.18 | 0.7 | -0.0005 | 0.0789 | +13.1% | +24.9% (n=112) | insufficient (OOS n, gated) |
| nba/assists | 926 | 611 | 80 | 94 | -0.22 | -0.5 | +0.0029 | 0.1077 | +7.9% | +12.8% | insufficient |
| nba/pra | 424 | 208 | 46 | 94 | +0.12 | 0.3 | +0.0023 | 0.1070 | +4.3% | n/a | insufficient |
| nba/pa | 397 | 163 | 44 | 39 | +0.70 | 1.1 | -0.0052 | 0.1160 | -3.0% | n/a | insufficient |
| nba/pr | 491 | 206 | 46 | 6 | -1.62 | -1.2 | +0.0057 | 0.0931 | -5.5% | n/a | insufficient |
| nhl/shots_on_goal | 2,105 | 1,261 | 86 | 17 | +0.04 | 0.1 | -0.0007 | 0.1133 | +21.6% | -5.0% (n=2) | insufficient (gated) |
| nhl/points | 466 | 201 | 12 | 78 | +0.44 | 0.9 | -0.0042 | 0.0877 | +6.2% | n/a | insufficient |
| nhl/assists | 383 | 148 | 10 | 13 | -1.20 | -1.4 | +0.0173 | 0.1144 | -43.7% | n/a | insufficient |
| nhl/saves | 254 | 24 | 15 | 4 | n/a | n/a | +0.0492 | 0.3791 | -100% | n/a | insufficient |
| mlb/singles | 279 | 50 | 4 | 12 | n/a | n/a | +0.0254 | 0.1922 | -44.6% | n/a | insufficient |
| mlb/doubles | 231 | 27 | 6 | 10 | n/a | n/a | -0.0052 | 0.1612 | +50.9% | n/a | insufficient |
| mlb/hits | 229 | 0 | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | insufficient |
| mlb/rbis | 207 | 0 | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | insufficient |
| mlb/total_bases | 184 | 0 | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | insufficient |
| mlb/strikeouts | 123 | 0 | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | insufficient |
| mlb/pitching_outs | 30 | 0 | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | insufficient |
| mlb/hits_allowed | 18 | 0 | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | insufficient |
| mlb/triples | 7 | 0 | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | insufficient |
| mlb/walks | 5 | 0 | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | insufficient |
| mlb/home_runs | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | insufficient (0 post-gate rows) |
| mlb/stolen_bases | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | insufficient (0 post-gate rows) |
| nfl/receptions | 28 | 0 | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | insufficient (panel void, below) |
| nfl/passing_tds | 6 | 0 | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | insufficient (panel void) |
| nfl/interceptions | 6 | 0 | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | insufficient (panel void) |
| nfl/rushing_attempts | 3 | 0 | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | insufficient (panel void) |
| nfl/receiving_yards | 3 | 0 | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | insufficient (panel void) |
| nfl/pass_completions | 2 | 0 | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | insufficient (panel void) |
| nfl/extra_points_made, field_goals_made, kicking_points, passing_attempts, passing_rushing_yards, passing_yards, rushing_receiving_yards, rushing_yards | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | insufficient (panel void) |

Notes on the nearest cells. NHL shots_on_goal is the only cell clearing the OOS n and date floors; it fails the gated floor (17 of 250) because the fitted blend barely moves off the AN median (c +0.04), so almost no rows land in the 3 to 12pp gate. That is an AN-panel read only: the standing SOG evidence lives on the BettingPros/Pinnacle panel (RES-07), and this screen neither confirms nor contradicts it. NBA points clears the gated floor (325) and posts the largest blend weight (c +0.53), but t = 1.7 is under the bar, OOS n is 733 of 1,000, and ECE is 0.073 against the 0.015 doctrine. Screen c values are trailing-form residual fits on the AN panel; they are not comparable to production blend weights from the PRD-04/BettingPros panels.

No outcome mapping (16 cells, excluded by construction or by data semantics): NHL anytime/first/last goal scorer and to_score_2/3_or_more_goals (one-sided), NFL anytime/first/last touchdown scorer and to_score_2/3_or_more_touchdowns (one-sided), NFL longest_completion/reception/rush (needs play-by-play), NFL tackles_assists (nflverse tackle-credit columns do not map unambiguously to the books' tackles+assists definition), MLB earned_runs (not derivable from Statcast; no earned/unearned attribution), MLB runs_scored (runner advancement not in the PA-level Statcast master).

No outcome source (31 cells): NCAAB (assists, pa, points, pr, rebounds, threes), NCAAF (17 markets), WNBA (8 markets). No banked outcome tables exist for these leagues; odds banking only.

Full machine-readable board: `~/workspace/beezy/p8-screen-cache/res09_first_scan.json`; run log alongside it.

## Data findings from the build

1. **The AN NFL and NCAAF backfills are void.** All 149 NFL partitions contain the same 11 events on 3 game dates (2026-11-12, 15, 16, the harvest week) replicated under fictitious slate dates; NCAAF is the same shape (86 partitions, 5 events, 4 dates). The AN scoreboard endpoint evidently ignored the date parameter for the weekly football leagues. BNK-11's NFL/NCAAF row counts therefore overstate real coverage: there is no historical NFL or NCAAF prop panel in the bank. The engine keys NFL games by the Eastern date of `start_time` (the only truthful key in the payload), which collapses the NFL board to its real size: at most 151 pre-gate player-games in any market, 48 settled rows in total. NBA, NHL, MLB, NCAAB and WNBA partitions were checked the same way and are genuine (unique events match partition counts).

2. **AN stamps the player's current team on historical rows.** Verified examples: a 2024-10-27 NBA row carrying the player's 2025-26 team; J.J. McCarthy listed with a team he never played for that season. The panel's `team_abbr` is therefore unusable as an identity check. Settle instead requires the matched master's team to be one of the event's two teams (home/away in the payload are event-true), after per-league abbreviation normalization. With that rule, NBA points team mismatches went from 261 (naive equality) to 0, and settled rows rose from 814 to 1,095.

3. **The de-vigged AN median carries a level over-bias.** Across all settled NBA points book-lines, mean implied prob minus realized over rate is +1.3pp (2024-25), +3.5pp (2025-26), +2.2pp (2026-27), the same direction LAD-05 measured on AN milestones (+4.5 to 5.4pp). Joins were hand-verified correct on the highest-bias date (2026-02-20, CHA/HOU), so this reads as market over-shading under proportional de-vigging, not a join error. Consequence for the standard: blend ECE on AN cells runs 0.06 to 0.11, so the ECE <= 0.015 element binds on this panel before any model question is reached. The paired signals (delta-LL, c) are relative to the same biased benchmark and remain interpretable; the absolute ECE element is the panel's binding constraint.

4. **MLB coverage is thin in two independent ways.** AN MLB parquet covers only 112 sampled dates per market (three early-season blocks: 2024-03-20 to 2024-05-01, 2025-03-18 to 2025-05-01, 2026-03-25 to 2026-04-30). The MLBAM identity bridge (repo player_map.json) covers 284,831 of 412,198 Statcast player-games (69%); the other 127,367 were dropped fail-closed, never guessed.

5. **Control arms are starved on this panel.** The no-model line-shopping control needs a best quote at least 5pp off consensus on the same row; with 4 to 5 books at one line that is rare (NBA points control n=7, NHL SOG control n=2). The control-subtracted ROIs printed for those cells are unstable and were not decision-grade for any cell; no verdict rested on one.

## Method

Panel: AN parquet partitions per (league, market); real books only (DraftKings 68, FanDuel 69, BetMGM 75, bet365 79, Caesars 123, plus 71 and 49 where present); AN's consensus (15) and open (30) series excluded as not bettable quotes. A book contributes only when it quotes both sides at a single line; the cell line is the modal book line; the market prob is the proportional de-vig of the median book at that line. One-sided markets (milestones, scorer markets) and game lines are excluded by construction.

Game keys, each verified empirically against its master: NBA = UTC tip date (its master keys by UTC date), NHL and MLB = AN slate date (local game date), NFL = Eastern date of start time (see finding 1).

Outcomes from banked actuals only: NBA and NHL box-score masters; nflverse player_stats joined to schedules for game dates; MLB stolen bases from the SB box-score master and all other MLB stats derived from the banked Statcast PA master with MLBAM identity bridged through the repo player map. Settle is fail-closed: exactly one master candidate per (name, date) after dropping did-not-play rows and disambiguating by the event team pair; team must be one of the event's two teams; pushes excluded; every drop counted per cell in the results JSON. Namesakes (one normalized name, two identities) get no trailing history.

Model: trailing-form features from strictly prior played games (last-10 and last-20 mean vs line in trailing SD units, last-10 exceedance gap, quote dispersion, median hold), walk-forward with a 40% date burn-in and 4 expanding test blocks, ridge-logistic residual on the de-vigged median market logit (lambda 1.0), train-fold blend weight c fit in the house c-only form, and c/t scored with the repo's `score_model_vs_market`. Metrics per cell: paired OOS delta-LL of the blend vs de-vigged consensus, house 10-bin equal-frequency ECE of the blend, median-book ROI in the 3 to 12pp edge band, and control-subtracted best-price ROI (model ROI minus no-model line-shopping ROI on the same rows, both at a 5pp disagreement trigger).

## Caveats

AN boards are closing-state snapshots with no timestamps. Three limits follow. First, no quote-age filter is possible on this panel, so the P4 screen's quote-age rule (<= 15 min) cannot be applied here. Second, the best price is the best quote inside the closing snapshot, not a verified executable live price; the control subtraction is same-snapshot, which keeps the comparison honest but cannot prove either arm was bettable at the stamped moment. Third, snapshot timing relative to tip is unverified (RES-07 found 55 to 83% of NBA best quotes on the BettingPros panel stamped at or after tip; AN carries no stamps to run that test). One snapshot per date also means no intraday path: the screen can only judge closing-state information.

The engine is a standing batch (`scripts/discovery_screen.py`, deterministic, cached downloads under `~/workspace/beezy/p8-screen-cache`). It changes nothing in production and runs no scheduler; the quarterly cadence in the ruling is a later decision. Re-running as panels accrue is one command, but note the AN panels only grow if forward AN banking is provisioned, which is Luc's pending decision, not part of this build.

## RES-01 cross-reference

RES-01 judges Nov 24 on its own standard (c >= 0.25 and median-book ROI5 >= +3%, on blocked shots, rushing attempts including the NFL-08 structural arm, and MLB pitcher outs, from its own panels). RES-09's zero-pass first scan is the first half of the ruling's engine-level test; the freeze question (90-day model-discovery freeze) is decided by RES-01's Nov 24 verdict combined with this count, not by this memo. Two of RES-01's subjects appear here in weaker form and should not be read across: MLB pitching_outs here is an AN-panel trailing-form cell with 30 settled rows (insufficient), and NFL rushing attempts has no valid AN panel at all (finding 1).

## Deliverables

- `scripts/discovery_screen.py` and `tests/test_discovery_screen.py` in worktree `~/workspace/mlb-betting-p8`, branch `feat/res-09-discovery-screen`, PR #320 opened unmerged (https://github.com/lmaynor/mlb-betting/pull/320; verified open via the connector). Tests: 7/7 in the new file; 29 passed including the shared `model_vs_market` module tests.
- Results: `~/workspace/beezy/p8-screen-cache/res09_first_scan.json` (full board with per-cell panel and settle counts), inventory at `~/workspace/beezy/p8-screen-cache/inventory.json`.
- Registry: RES-09 row in `~/workspace/beezy/WORKSTREAMS.md` updated with this result.
