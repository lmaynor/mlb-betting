# B1 blowout-minutes experiment — Arm S before/after (Nov 11, 2026)

**Verdict: AUTO-KILLED.** Overall band-mapped MAE improves +0.207 minutes (bar: >= 0.15, PASS), but the |spread| >= 9.5 cut gets worse by 0.228 minutes (bar: >= +0.35, FAIL). Under Argon's auto-kill rule (Nov 11, 2026 game-state consult, section (e)), failing either bar kills the build. The code lands in an open, unmerged PR for the record; the feature set does not promote, and nothing touches live cohorts.

PR: [#237](https://github.com/lmaynor/mlb-betting/pull/237) — branch `feat/minutes-arm-s-b1-blowout`, base `main` @ `2c20d87fa61b0e0ee9ad16d9c599174f09a4f24f`, head `115c1cffa00be3cbe610aeba1551a483dc11dcab`.

---

## The result (every number with source, seasons, n)

Metric: band-mapped MAE = the Arm S harness's minutes MAE (`grade.py`'s arm_s_mae: mean |predicted minutes − realized minutes| on the test split), the quantity Argon's B1 demand is stated in. Both arms graded on the identical joined case set; primary population = non-game-2 cases (the harness's primary population per `grade.py`).

| Cut | n | Before (Arm S, unmodified) | After (Arm S + B1) | Improvement | Bar | Result |
|---|---|---|---|---|---|---|
| Full sample (primary) | 395 | 5.328 | 5.121 | **+0.207** | >= +0.15 | PASS |
| \|spread\| < 9.5 | 288 | 5.305 | 4.936 | +0.368 | — | — |
| \|spread\| >= 9.5 | 107 | 5.390 | 5.619 | **−0.228** | >= +0.35 | FAIL |
| Full incl. game-2 (supplementary) | 723 | 5.387 | 5.032 | +0.355 | — | — |

Per test season (primary population):

| Season | Cut | n | Before | After | Improvement |
|---|---|---|---|---|---|
| 2024-25 | full | 201 | 5.203 | 4.961 | +0.242 |
| 2024-25 | \|spread\| < 9.5 | 152 | 4.965 | 4.624 | +0.341 |
| 2024-25 | \|spread\| >= 9.5 | 49 | 5.941 | 6.004 | −0.064 |
| 2025-26 | full | 194 | 5.457 | 5.288 | +0.170 |
| 2025-26 | \|spread\| < 9.5 | 136 | 5.684 | 5.286 | +0.399 |
| 2025-26 | \|spread\| >= 9.5 | 58 | 4.926 | 5.293 | −0.367 |

Reference: naive predict-baseline MAE on the primary test set = 6.306 minutes (n = 395). The unmodified Arm S "before" (5.328) is itself a 15.5% cut vs naive on this population.

The high-spread failure is not one season's noise: the cut worsens in both test seasons (−0.064 and −0.367), and the overall gain concentrates in close games (+0.368 at |spread| < 9.5), which is not the B1 mechanism.

## Why it failed (dev-set evidence)

The packet's 4.8-minute haircut was measured over **all** starter-games (realized margins). Inside the Arm S **return-case population**, the mechanism does not appear even before modeling: on dev-season cases (2021-22..2023-24, spread-matched, n = 732), starters' mean realized ratio by |closing spread| bucket is flat — 1.030 (|spread| <= 4.5, n = 174), 1.006 (4.5–9.5, n = 139), 1.050 (9.5–14.5, n = 56), 0.977 (> 14.5, n = 12). Returning starters play at or above baseline regardless of the pregame spread; their minutes are set by restriction plans, which swamp the blowout effect. The fitted B1 coefficients agree: `abs_spread_x_starter` −0.034 (standardized), `abs_closing_spread` +0.023, `closing_spread` +0.032, `team_pull_speed` +0.006 — all small; `starter_flag` itself (+0.162) carries more signal than any spread term. This is also consistent with Argon's attenuation nitpick (realized 4.8 min → ~1.1–1.6 min ex-ante) compounding with a population mismatch: the residual ex-ante effect, whatever it is on all starter-games, is not present in return cases at a size this harness can use in high-spread games.

## Protocol and data (so the run is reproducible and auditable)

- **Harness / base.** The Arm S harness (PR #229) was already merged on main at dispatch, so the branch is off latest main (`2c20d87fa6`, which also carries #228, #230, #231). The in-flight coordinator's worktrees (`mlb-betting-arm-s`, `mlb-betting-minutes-run`) were not touched; this work ran in a fresh worktree (`mlb-betting-b1`).
- **Baseline rule.** The in-flight minutes run had produced no Arm S baseline by run time (its Run 2 backtest had not been run), so the "before" is my own baseline, computed with the **unmodified** harness (`arm_s.walk_forward`) on the identical split and the identical spread-matched case set, labeled as such here and in the PR.
- **Split (registered).** Fit on dev seasons 2021-22..2023-24 only (season_start 2021–2023; n_train = 732 spread-matched cases); test = 2024-25 + 2025-26 pooled (the harness's `DEV_SEASONS` / `TEST_SEASONS`, single fit, no refit, Ridge alpha 10, ratio clip [0.2, 1.35] — identical protocol for both arms).
- **Population.** Arm S cases built from box scores alone (`build_cases(box, reports=None)`): return cases (injury-classified absence spell >= 2 games, baseline >= 15 mpg) + the game-2 secondary cohort. Cases by season_start: 2021: 239 (125 return / 114 game-2); 2022: 252 (134/118); 2023: 302 (161/141); 2024: 391 (214/177); 2025: 358 (195/163); total 1,542. **Designation-class cases are excluded from both arms** because the official-report designation backfill (minutes Run 1) was still in flight at run time (227 scattered day-dirs banked in GCS, latest 2024-01-18, non-contiguous chunks). B1's features do not use designations, so the exclusion does not interact with the tested features; it does mean this grades the return population, not the full registered population — when the backfill completes, the same CLI re-runs the experiment on the full population unchanged (cases would need the reports path wired into the CLI, a small follow-up).
- **Closing spreads.** BettingPros NBA game-line partitions in GCS, `Odds/bettingpros_nba_games/spread/{day}.parquet`, 1,366 day-files 2021-10-01..2026-06-30, downloaded with `gcloud storage cp` (never gsutil). Consensus rule mirrors `nba/game/market_eval.py`: non-open rows, real books only (Consensus pseudo-book excluded), quote updated within [tip − 4h, tip + 15 min] (the partitions' near-tip snapshot), modal line across books (ties: smallest |line|), >= 3 books on the modal line, fail closed otherwise. Consensus spreads obtained for 6,184 games; join integrity checked (0 of 6,865 events had an ambiguous home/away/date). Spread signed from the case team's perspective (negative = case team favored). **Pregame closing spread only; realized margin is never read anywhere in the build** (Argon's nitpick is implemented as a hard rule, and a test pins the fresh-window/modal construction).
- **Spread matching.** 1,455 of 1,542 cases matched a consensus spread (94.4%); matched by season_start: 2021: 198, 2022: 234, 2023: 300, 2024: 373, 2025: 350. Unmatched cases (87) cluster in Oct–Nov 2021 (thin early BettingPros game-line coverage) and are excluded from both arms, so the comparison is the features, not the sample. Joined test predictions: 723 (primary non-game-2: 395; high-spread primary n = 107, of which 48.6% starters).
- **Box scores.** hoopR mirror, `NBA/hoopr/player_boxscores/` local copy (seasons ending 2022–2026), the harness's label/feature source.
- **Pull-speed random effect.** Per team, OLS slope of mean starter minutes on |closing spread| across that team's dev-season team-games; league slope = pooled OLS = **−0.121 min per spread point**; shrinkage (n·raw + 82·league)/(n + 82), teams under 20 matched team-games get the league slope. All 30 teams had n = 208–231 matched dev team-games; shrunk effects range −0.238 to +0.007. Fit on dev seasons only — test-season box scores are never read by the effect (pinned by a test). **Grouping is team, not coach: coach identity is not in the banked box scores; team is the stated proxy for the coach pull-speed effect** (per the task spec).
- **Starter flag.** The case frame's box-score `started` flag, used as the backtest proxy for the pregame projected starter flag (Argon's spec names `abs(spread) * starter_flag` explicitly). Caveat: the base harness excludes `started` from decision-time features because lineups publish ~30 min pre-tip, after Arm S's decision time; any decision-time use of this interaction needs the projected-starter input. Documented in the module docstring and the PR.
- **Environment.** Runs used `~/workspace/.minutes-venv` (pandas 2.2.3, numpy 2.1.3, sklearn 1.9.1, pyarrow 26). Tests used `/home/hatch/tmp-pip/venv` (pandas 2.2.3). Raw outputs: CLI JSON/markdown from the run (`n_cases` 1542, `n_cases_spread_matched` 1455, `n_games_with_spread` 6184, `n_train` 732, `used_fallback` false).

## Code and tests

- PR #237 (open, unmerged): `nba/minutes_restriction/blowout.py` (new), `scripts/minutes_arm_s_b1_backtest.py` (new, guarded CLI — plan only without `--execute`), `tests/test_minutes_arm_s_b1.py` (new), `nba/minutes_restriction/__init__.py` (additive exports + docstring addendum only). The base Arm S matrix (`features.py`), model (`arm_s.py`), cases, and grading are untouched.
- New tests: **15 passed**. Neighboring suites (`test_minutes_arm_s.py`, `test_minutes_arm_t.py`): **45 passed**. Combined touched-suite total: 60 passed, 0 failed.
- Repo baseline (per PR #230's evidence): 6 failed / 3 errors pre-existing on main in unrelated suites. Wider sweeps from this branch were attempted twice (full `tests/` and `-k "nba or minutes"`): neither completed inside a ~280 s / ~17 min budget on this VM (the suite is large and the VM has 1.5 shared CPUs); partial output in both attempts showed passes only, no failures, up to the cutoff (~22% and ~27% respectively). Zero failures in every suite that imports the touched package; the change is additive (one new module, one new script, one new test file, additive `__init__` exports) and no existing file's behavior is modified, so regression risk outside the minutes package is nil by construction.

## What would change the verdict

Nothing under the registered rule: Argon's bars are the bars, and the high-spread bar failed decisively (negative, in both seasons). Two honest follow-ups exist if Luc wants them, neither of which rescues B1 as specified: (1) re-run the identical CLI once the designation backfill completes, to confirm the verdict on the full registered population including designation cases; (2) test the spread features on the **all-starter-games** population (where the packet measured the 4.8-min realized effect) as a separate, newly registered experiment — that is a different population and a different claim than B1-inside-Arm-S, and would need its own bar.
