# First-basket / first-TD banking build — Nov 11, 2026

**Status: BUILT.** Three open PRs against `lmaynor/mlb-betting`, all off main `2c20d87` (current main incl. the minutes merges #228-#231), none merged, nothing deployed, nothing provisioned, zero ParlayAPI credits spent. Every runner ships disabled by default behind a two-key gate (`--execute` AND an opt-in env var), verified by tripwire tests. Provisioning commands are in each PR body and in the deploy scripts the PRs add; provisioning follows merge, which is Luc's separate explicit call.

**41 new tests, all passing** (repo-pinned venv, pandas 2.2.3 / pyarrow 17): 18 hoopR (1 replaced + suite), 13 first-scorer banking, 10 outcomes; adjacent suites in the same runs (pinned parlay-budget, NFL ingest) also pass unchanged.

## PR #235 — Play-by-play mirror flip
https://github.com/lmaynor/mlb-betting/pull/235 · branch `feat/first-basket-pbp-mirror` · worktree `~/workspace/mlb-betting-fb-pbp`

- `nba/data/hoopr.py`: `espn_nba_pbp` dataset group `extra` -> `core`, so the default/nightly mirror carries it (~20 MB/season); reason recorded in the Dataset docstring. Explicit `--datasets pbp` unchanged.
- `deploy/setup_nba_hoopr_refresh.sh`: header updated (mirror now includes PBP; core backfill ~210 MB for 2019-2027). Script NOT run.
- `tests/test_nba_hoopr.py`: `test_default_groups_exclude_pbp` -> `test_default_groups_include_pbp`. **18 passed.**

Provisioning on merge: no new job; rebuild feeds image, then one-time `gcloud run jobs execute nba-hoopr-refresh --args backfill` (exact commands in PR body), verify `NBA/hoopr/pbp/play_by_play_{2019..2027}.parquet`.

## PR #236 — Price accumulator with completeness gate
https://github.com/lmaynor/mlb-betting/pull/236 · branch `feat/first-scorer-price-banking` · worktree `~/workspace/mlb-betting-fb-prices`

- `nba/odds/first_scorer.py`: ParlayAPI micro-market accumulator for `player_first_basket` + `player_first_team_basket` (NBA) and `player_1st_td` (NFL). Raw-first archiving (full per-event payload per snapshot before any derived row), snapshots T-120 / T-30 / T-5 via minutes-to-tip windows (105-135 / 20-40 / 0-10), completeness gate >=8 listed outcomes per book (partial lists banked, flagged `priced=False`), spend metered through the existing credit ledger.
- `nba/config.py`: `FIRST_SCORER_MARKETS`, gate/snapshot constants, `FirstScorer/` key helpers. Deliberately NOT in `PARLAY_PROP_MARKETS(_ALT)`; **no new budget** (pinned total in `tests/test_parlay_budget.py` unchanged, 8 tests pass).
- `scripts/bank_first_scorer.py`: guarded runner; gate = `--execute` AND `FIRST_SCORER_BANK_ENABLED=1`; plan mode constructs no client, zero calls, zero writes.
- `deploy/setup_first_scorer_banking.sh`: jobs `first-scorer-nba` / `first-scorer-nfl` + 15-min schedulers. NOT run.
- Tests: **13 new passed** (windows, gate at 7 vs 8, per-book set preservation, raw-before-summary order, no prop spend outside windows, gate tripwires). Fake client/storage only; zero live calls.

Provisioning on merge: rebuild feeds image -> `PROJECT_ID=concrete-crow-445205-m4 ./deploy/setup_first_scorer_banking.sh` -> verify `FirstScorer/basketball_nba/` + executions list. Budget: NBA worst case ~66 credits/night rides the shared `basketball_nba` ledger (optional hard carve noted in PR); NFL job sets `ODDS_BANK_BUDGET_AMERICANFOOTBALL_NFL=500` because that ledger's default is 0.

## PR #238 — Outcomes job
https://github.com/lmaynor/mlb-betting/pull/238 · branch `feat/first-scorer-outcomes` · worktree `~/workspace/mlb-betting-fb-outcomes`

- `nba/data/first_basket_outcomes.py`: hoopR PBP -> one row/game with BOTH settlement variants (`first_point_*` FT-inclusive, `first_fg_*` first field goal) + per-team first scorers in both variants, scorer/team/method/text. Sequence-number stable ordering; unplayed games omitted; FT-only games get a null FG variant.
- `nfl/data/first_td_outcomes.py`: nflverse PBP -> first TD scorer per game (player/team/method/qtr/play_id); no-TD games omitted.
- `scripts/derive_first_scorer_outcomes.py`: guarded runner; gate = `--execute` AND `FIRST_SCORER_OUTCOMES_ENABLED=1`; outputs `FirstScorer/outcomes/basketball_nba/first_basket_{season}.parquet` and `.../americanfootball_nfl/first_td_{season}.parquet`.
- `deploy/setup_first_scorer_outcomes.sh`: jobs `first-scorer-outcomes-nba` / `-nfl`, daily 14:30 UTC. NOT run.
- Tests: **10 new passed** (FT-opener dual-variant case, method classification, sequence vs file order, gate tripwires); adjacent hoopR + NFL ingest suites pass (64 total in that run).

Provisioning on merge (order matters): merge #235 -> its one-time PBP backfill -> rebuild image -> `./deploy/setup_first_scorer_outcomes.sh` -> one-time `gcloud run jobs execute` for both outcome jobs (defaults: hoopR 2019-2027, nflverse 2018-2026) -> verify outcome prefixes.

## Merge order
The three PRs touch disjoint files; any merge order works. Only provisioning has an order: PBP backfill before the NBA outcomes run. No file overlap between the three PRs.

## Pre-registered bars (unchanged from the spike)
At n=300 priced+settled (~4-5 weeks at ~66 credits/night worst case): Decision 1 beats base rates by >=0.02 log loss or it dies; blend beats book-only by >=0.010; top-choice staking >=+3% ROI at best banked price. Interim read at n=150.

## Not built / caveats
- Nothing is provisioned and no credits were spent, per the hard boundary. The classifier itself (Decisions API calls, grading arms) is not part of this build: it grades banked price+outcome pairs, which only exist after provisioning runs for some weeks.
- ESPN PBP derivation uses the column set confirmed by `nba/shots/espn.py` against real files (`scoring_play`, `sequence_number`, `score_value`, etc.); the first triggered outcomes run doubles as the live-schema confirmation, and games that fail to parse derive to omitted, never invented.
- One test-environment note: the `.pra-venv` lacks pyarrow and fails 7 pre-existing parquet tests on pristine main too; all results above use the repo-pinned venv (`/home/hatch/tmp-pip/venv`, pandas 2.2.3 / pyarrow 17) where the suites are fully green.
