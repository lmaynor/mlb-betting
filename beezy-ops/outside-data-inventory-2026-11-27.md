# Outside-data inventory — what we hold beyond the BettingPros odds panels

Built Nov 27, 2026, from three read-only passes: the GCS bucket
(`concrete-crow-445205-m4-mlb-data`), the repo data layer
(`~/workspace/mlb-betting-main`), and local stores under `~/workspace`.
Companion to `bettingpros-library-profile-2026-11-27.md` (the odds panels
themselves: join on BettingPros `player_id`, never on `team`).

## Plain-language summary: what is genuinely joinable for NBA/NHL props modeling

The honest headline: **we hold deep outcome history and shallow price history,
and for NBA/NHL props that is enough to build the Argon hybrid — with two
specific holes (NHL injuries, NBA pre-game lineups) that no source we hold
fills.**

What genuinely joins today, for NBA props:

- **Outcomes (labels):** ESPN box scores via the hoopR mirror
  (`NBA/hoopr/…`, ESPN `game_id`/`athlete_id`, 2019 → today, includes the
  2026-27 season the older SportsBlaze masters lack), plus the SportsBlaze
  masters themselves (2018/19 → 2025-26). Every DNP is a row with a reason.
- **Availability (the strongest point-in-time asset we own):** the official
  NBA injury-report PDF archive, banked per published version back to
  Oct 2021 (`NBA/injuries/official/`), with a tip-minus-30-minutes selection
  rule already enforced in code. Plus a forward-banked ESPN injury list
  (Oct 2026 →, timestamped snapshots, as-of reconstruction that refuses when
  its heartbeat has a gap).
- **Identity bridge:** `NBA/players_xwalk.csv` (ESPN id ↔ name ↔ team), and a
  measured SportsBlaze↔ESPN bridge (505 of 629 players). BettingPros
  `player_id` is a third id space — it joins by name+date through these
  bridges, not by a shared key. Budget for that mapping work; it is the
  single most important join in the build.
- **Context features:** schedule/rest/back-to-back features are already built
  in code from the schedules (no travel features exist). Shot charts and
  season tracking aggregates exist but are secondary.

For NHL props:

- **Outcomes:** official NHL API masters — skater/goalie box scores, raw
  play-by-play and shift-level shots, 2019 → today, native NHL `player_id`
  (the same id space the walk-forward bank uses). SOG TOI splits
  (EV/PP/SH ice time, shot attempts) banked for 2023-24 → 2025-26 — directly
  relevant to SOG/saves modeling.
- **Starting goalies:** RotoWire lineups are scraped live and only the
  derived confirmed-goalie cache is kept (2-hour TTL) plus a daily archive
  copy — usable going forward, **not** a historical series.
- **The cleanest forward ledger in the project:** the NHL paper track
  (`NHL/paper_track/snapshots|settled/`, Nov 1 → today) — served predictions
  logged before the game, settled on the real box score. Plus the OPS-20
  walk-forward bank for NHL saves (410 rows, Nov 2–25, PIT exclusions
  enforced at build).

For NFL props (secondary for this build): the nflverse mirror is complete
and current — weekly player stats, play-by-play, snap counts, participation,
weekly injury reports, depth charts, schedules with rest/weather/QB fields,
2018 → today, GSIS ids with a full crosswalk to ESPN/PFR/PFF ids.

Market-side outside data (for Head 1 / Stage 2, not features): the Kalshi
RFQ production tape (Nov 25 →, timestamped at receipt, never restated),
ProphetX order-book snapshots (Nov 24 →, ~877 MB), our own Odds-API
accumulator (intraday snapshots, Oct 15/16 2026 →, NBA/NHL), the
ClosingPanel daily closes (Nov 14 →, NBA/NHL), EVSweep served-prediction
archives (Oct 2026 →), and the bayesratings witness (market-free team
ratings; NFL history deep, NBA/NHL current-season only).

**Point-in-time discipline in one paragraph:** box-score masters and the
nflverse/hoopR mirrors are post-game truth overwritten in place — safe as
labels and for prior-games-only features, never as as-of features. The
genuinely as-of assets are the dated ones: NBA official injuries, the ESPN
injury bank, the NHL paper track, EVSweep archives, OddsAccum dated dirs,
ClosingPanel, the Kalshi tape, ProphetX runs. Every `latest.*` file and
`Rosters/*.json` is current-state only and leaks if used historically.

## Catalog

### Outcomes / box scores / game logs

| Dataset | Where | Coverage | Join keys | PIT safety | Freshness |
|---|---|---|---|---|---|
| NBA box scores — hoopR/ESPN mirror (preferred) | GCS `NBA/hoopr/{player_boxscores,team_boxscores,schedules,pbp}/` parquet by season; code `nba/data/hoopr.py`, adapter `nba/props/espn_data.py` | 2019 → 2026-27 in progress (PBP files 2002 → upstream) | ESPN `game_id`, `athlete_id`, team abbrev, `game_date_time` (real tip, ET) | Post-game truth, per-season files overwritten on refresh; features must use prior games only | Live — refresh manifest 2026-11-27 |
| NBA box scores — SportsBlaze masters | GCS `NBA/games_master.csv`, `NBA/team_boxscores_master.csv`, `NBA/player_boxscores_master.csv` (72 MB); code `nba/data/{sportsblaze,flatten,masters}.py` | Seasons 2018/19 → 2025-26; **no 2026-27** (why the scorer refused slates) | `game_id`, SportsBlaze UUID `player_id` (opaque — needs the §identity bridge); `date` is UTC tip date, not ET game day (~24% coincide — a real trap) | Post-game truth, upsert keep-last, no as-of versioning | Live but stale-ended — last refresh 2026-11-26, content ends with 2025-26 |
| NHL box scores + PBP + shots | GCS `NHL/{games,team_boxscores,skater_boxscores,goalie_boxscores}_master.csv`, `NHL/raw/{pbp,boxscores}/` per-game JSON.gz, `NHL/shots/shots_{season}.csv`; code `nhl/data/{client,ingest,flatten,masters}.py` | 2019-09 → 2026-11-25, nightly (trailing 2 days force re-fetched for corrections) | NHL `game_id` (structured int), NHL `player_id`, team abbrev; goalie master carries `starter` flag | Post-game truth; only final games banked, so no partial-game freezes | Live — `NHL/last_refresh.json` 2026-11-27 |
| NHL SOG / TOI splits | GCS `NHL/sog_backfill/{season}/{date}.jsonl` (EV/PP/SH TOI, shifts, attempts); `NHL/toi_splits/toi_splits.csv` (shift-chart derived, PP unit is a threshold guess) | 2023-24 → 2025-26 | `game_id`, `player_id`, date, team | Post-game truth (feature source for prior games) | Banked through 2025-26 season data |
| NHL walk-forward xG | Local only, `nhl/xg/build.py` outputs (`xg_{skater,goalie,team}_game.parquet`) | Out-of-season walk-forward values by construction | `game_id`, `player_id` | Safe by construction (no in-sample leak); note `sog_xg` in the gamelog loader is a hand-set proxy, not this fitted xG | Produced on demand, not a standing bank |
| NFL player stats / PBP / snaps | GCS `NFL/nflverse/{player_stats,pbp,snap_counts,participation,team_stats,ftn_charting,ngs_*,pfr_*}/` parquet by season; derived `NFL/derived/{player,team}_game_pbp/`; code `nfl/data/{ingest,nflverse,derived}.py` | 2018 → 2026 in this repo (upstream: stats/PBP 1999+, snaps 2012+, participation 2016+) | nflverse `game_id`, GSIS `player_id`, `season`+`week` (weekly grain — join schedules for date); snap counts keyed by PFR id, bridged via players table (~99.9%) | Post-game truth; nflverse itself is post-hoc corrected — use with lag discipline | Live — `NFL/last_refresh.json` 2026-11-27 |
| NBA shot charts / tracking | GCS `NBA/shots/shots_{year}.parquet`; `NBA/tracking/{year}/{table}.csv` (season aggregates only) | Shots per season; tracking 2014 → 2026 (rebound-chance tables incomplete after 2023) | NBA personId / name_norm | Post-game truth; tracking is season-aggregate (end-of-season restatement risk) | Mirrored manually, not automated |
| MLB masters (Statcast, scoring, lineups, umpires) | GCS `Statcast/`, `Scoring/`, `Lineups/`, `Umpires/`, `AuxData/` | Through 2026 season end | `game_pk`, MLBAM ids | Post-game truth | Frozen 2026-10-28 (season end) — out of scope for this build, listed for completeness |

### Injuries / availability / lineups

| Dataset | Where | Coverage | Join keys | PIT safety | Freshness |
|---|---|---|---|---|---|
| NBA official injury reports (PDF archive) | GCS `NBA/injuries/official/{ET date}/report_{HHMM}.csv` + raw PDFs beside; code `nba/data/nba_injury_report.py`, selection rule `nba/props/official_availability.py`, banker `scripts/bank_nba_designations.py` (**gated off by default** — needs `--execute` + env flag) | Potentially every game day since **2021-10** at decision-time fidelity; in practice only the stamps the gated backfill has run (default 1:30 PM + 5:30 PM ET reports) | Player **name** + team tricode; `resolve_ids()` adds ESPN id, fail-closed | **Strongest PIT asset in the project** — every published version preserved with `report_ts_et`; a game counts as covered only with a report stamped ≤ tip − 30 min; absent team = "nothing reported", never "healthy" | Archive live to 2026-11-27; depth depends on backfill runs |
| NBA ESPN injury list, banked forward | GCS `NBA/injuries/espn/{ET day}/injuries_{HHMMSS}.csv` + `latest.json`; code `nba/data/{espn_injuries,injury_bank}.py` | 2026-10-20 → 2026-11-27 (~39 dated dirs) | ESPN player id (from athlete links), name, team abbrev | Safe — timestamped snapshots; `state_asof()` reconstructs as-of and **refuses** if the poller heartbeat doesn't cover the time | Live to 2026-11-27 |
| NHL injuries | **No dedicated source.** Only the INJURIES section of the RotoWire lineups scrape (`nhl/data/rotowire_lineups.py`), retained inside the daily archive copy | Forward only | Name, team abbrev | Snapshot at scrape time; historical depth does not exist | Live scrape; archive = last pre-game state per day |
| NHL lineups / starting goalies (RotoWire) | Derived cache `EVSweep/nhl_games/confirmed_goalies.json` (Confirmed only, 120-min TTL) + archive `NHL/lineups/rotowire/{ET day}.json` (overwritten each firing); also `NHL/lines/lines_{date}.json` 2026-11-11 → 25 | Forward only — no historical lineup series | Team abbrev + goalie **name** (resolved via `NHL/players_master.csv`) | Pre-game snapshot at scrape time; HTML itself not stored | Live |
| NBA pre-game lineups | **None.** `starter` exists only in the box score (post-tip truth); the minutes model deliberately excludes it from decision-time features | — | — | — | — |
| NFL injury reports (nflverse) | GCS `NFL/nflverse/injuries/injuries_{season}.parquet`; consumers `nfl/features/{props_features,context_gaps}.py` | 2009+ upstream, mirrored 2018 → 2026; final game-status report per team-week (`report_status`, `practice_status`) | GSIS id, team, season+week | PIT-honest in its consumers (own status from target week's report; teammate absence built from prior-game usage only; no report → NaN, never 0). Known hole: IR players on `rosters_weekly` status RES are not read by the props builder | Live with nflverse refresh |
| NFL depth charts (nflverse) | GCS `NFL/nflverse/depth_charts/depth_charts_{season}.parquet` | 2001+ upstream, mirrored | GSIS id, team, season (+week/date in newer format) | **Deliberately unused** by the props builder: 2025 format break (weekly → dated snapshots, ending in March); snap share carries the same signal | Live mirror, unused |
| RotoWire NBA news prose (minutes restrictions) | Code `nba/data/rotowire_archive.py`, `scripts/pull_rotowire_prose.py`; would bank to `NBA/news/rotowire_archive/…` | Archive back to 2021-22 by design | RotoWire player id, name | Verbatim dated blurbs incl. superseded updates — PIT-shaped | **Built but never run** (double-gated off) |
| Rosters (current) | GCS `Rosters/{nba,nfl,nhl}.json` (name_norm → team, 6-h TTL); code `ev/rosters.py`; NHL from official API, NBA from xwalk/ESPN, NFL from nflverse rosters_weekly newest week | Current only | `name_norm` | **Current-state only — leakage if used historically.** PIT rosters exist only via nflverse `rosters_weekly` (NFL) and the dated injury files | Live — fetched 2026-11-28 |

### Identity / crosswalks (the join spine)

| Dataset | Where | Keys | Notes |
|---|---|---|---|
| NBA players xwalk | GCS `NBA/players_xwalk.csv`; code `nba/data/espn_players.py` | `espn_id` ↔ full_name / name_norm / team tricode | Fail-loud reads; daily job `nba-espn-players` |
| NBA SportsBlaze↔ESPN bridge | Code `nba/props/identity.py` (built in memory, not banked as a file) | Name+team over 550 days of history | 505 of 629 players bridged when last measured; one-to-one enforced, ambiguity poisons the claimant |
| NHL players master | GCS `NHL/players_master.csv`; code `nhl/data/players.py` | NHL `player_id` ↔ name / name_norm / team / position | Refreshed nightly; team-vocab bridge (API ↔ Kalshi abbrevs) in `nhl/config.py` |
| NFL players crosswalk | GCS `NFL/nflverse/players/players.parquet` | `gsis_id` ↔ `pfr_id`, `espn_id`, `pff_id`, names | The richest crosswalk we hold; book/Kalshi name → GSIS resolver in `nfl/props/resolve.py` resolved 531/532 banked strings exactly |
| Shared name machinery | `mlb_core/data/player_names.py` (`norm_name`, `PlayerResolver`, fail-closed on ambiguity) | name (+team hint) → native id | Same normalization keys rosters, game logs, and quote frames (`ev/props.py:norm_name`) |
| Cross-market game key | `ev/kalshi_map.game_key` | `{sport}:{ET date}:{AWAY}@{HOME}` | The spine joining odds boards, EVSweep, and Kalshi across all three sports |
| IdResolver (MLB-origin) | GCS `IdResolver/players/2026.json`, `IdResolver/schedule/{date}.json` | name/id across sources, date | Frozen 2026-10-28; MLB-scoped |

### Schedules / rest / travel / weather

| Dataset | Where | Coverage | Join keys | PIT safety | Freshness |
|---|---|---|---|---|---|
| NBA schedule + rest features | hoopR schedules parquet (tip on every row, ET); SportsBlaze `NBA/raw/schedule_{year}.json` (only place real tip survives on that path); features built in `nba/props/features.py` (rest days, B2B, density) and `nba/game/features.py` (Fatigue: rest diff, 3-in-4, 4-in-6) | 2019 → | ESPN `game_id`, team, date | Schedule is known in advance — safe; note ~24% of SportsBlaze master dates are UTC/ET-mismatched, use hoopR tip times | Live |
| NHL schedule | On `NHL/games_master.csv` + raw `NHL/raw/schedule/{day}.json` | 2019 → | `game_id`, team abbrev, ET date | Safe (known in advance). **No rest/B2B feature module exists for NHL** — rest is derivable from master dates but nothing builds it today | Live |
| NFL schedules (nflverse) | GCS `NFL/nflverse/schedules/schedules.parquet` (single file, 1999+) | Includes `home_rest`/`away_rest`, roof, surface, temp, wind, QB ids, coaches, referee, stadium | nflverse `game_id`, teams, season/week | Safe; rest features derived in `nfl/game/pbp_features.py` (short week, bye) | Live |
| Travel (any sport) | **Nothing held** — no distance/timezone features anywhere in NBA/NHL/NFL code | — | — | — | — |
| NFL weather | Code only: `nfl/data/weather.py` — stadium coords/roof table + Open-Meteo forecast at decision time; **banks nothing**. Post-game truth sits in nflverse schedules (`temp`, `wind` — usually NaN until played) | Live-computed | Team, kickoff time | Forecast path is PIT-honest by design (failures return None, never 0); the schedules' observed values are post-game and must not be used as pre-game features | Live code, no bank |
| MLB weather master | GCS `Weather/weather_master.csv` | 2021-04 → 2026-10 | `game_pk`, date | Observed game-time weather — forecast-vs-actual leakage risk if misused | Frozen 2026-10-28 |

### Settled ledgers / results (the outcome source for grading)

| Dataset | Where | Coverage | Join keys | PIT safety | Freshness |
|---|---|---|---|---|---|
| NHL paper track | GCS `NHL/paper_track/snapshots/{day}.jsonl` + `settled/{day}.jsonl`; code `nhl/props/paper_track.py` | 2026-11-01 → 27 | game/player/stat/line per record; first + last pre-game sighting, model mu/p, result | **Cleanest forward ledger in the project** — predictions logged pre-game (staleness refused), settled on the real box score | Live |
| OPS-20 walk-forward bank (NHL saves) | Local `~/workspace/ops20-wf-bank/family=nhl_saves/…/data.parquet` + `sidecar.parquet` (410 rows; builder `scripts/bank_walkforward.py`, source `~/workspace/mod03-allrows-backfill`) | Game dates 2026-11-02 → 25; 395/410 graded (trained 349, board 46) | `prediction_id`; `game_key`, (`game_date`, `player_norm`/`player_id`, `line`) outward | **Enforced at build** — 241 board rows excluded for PIT cutoff violations; `feature_cutoff_ts < event_start_ts` verified in samples | One-shot bank, 2026-11-27; not refreshing |
| EVSweep archives (served predictions vs boards) | GCS `EVSweep/{nba,nfl,nhl}_props/{day}/…` + `archive/`; game lines under `EVSweep/{sport}_games/` | NBA props 2026-10-21 →, NHL 2026-10-26 →, NFL 2026-10-04 → 2026-11-27 (~397 MiB total). Caution: some archive files are future-dated (scheduled/pre-written) — check before use | `game_key`, player name, market, book | Dated dirs are SAFE-BANKED pre-game snapshots; `*_latest.json` twins are restated | Live to 2026-11-27 |
| EV alert grading | `EVSweep/{sport}_props/{day}/graded.csv`; code `ev/grade_props.py` (actuals fetched live: ESPN summary for NBA, NHL API for NHL) | Forward from sweep start | `game_key`, league `player_id`, stat, point, side, book | Grades banked first-sighting quotes against actuals; DNP = void | Live |
| NBA model forward evidence | GCS `EVProps/nba_model/{day}/model_props_{HHMMSS}.csv` (only when `--gcs` passed; default is local) + CLV grading in `nba/props/forward.py` vs last banked pre-tip snapshot | Protocol pre-registered in code (first sighting, line-shopped, CLV gate) | player, game, stat | Safe by protocol | Depends on run flags |
| NFL prop grading | Code `nfl/props/grade.py` — independent grader vs nflverse `player_stats` (Kalshi settlement is grader #1) | In-memory; no dedicated GCS ledger | GSIS id, game | States incl. void-vs-loss from snap-count played flag | Live code |
| Autopilot shadow ledger | GCS `Autopilot/shadow_ledger/runs/20261116..20261127…` + `latest.jsonl.gz` | 2026-11-16 → 27 | timestamp, market/event in-file | Dated runs safe; latest restated | Live |
| OwnBettor runs/audit | GCS `OwnBettor/runs/…`, `OwnBettor/audit/…` | **2026-11-16 → 22 only** | run ts, Kalshi ticker | Immutable run files | **Frozen** 2026-11-22 (lane stopped) |
| Bets DB | Postgres via `MLB_DB_URL` (`mlb_core/tracking/bet_tracker.py`, `mlb/runners/settle_bets.py`) | MLB-era bets table; EV-alert history backfilled from `Alerts/{day}/*.parquet` | bettor/system keys | Not a file asset — noted because several "settled" references resolve here | Live DB |
| MOD-04 backtest banks (local) | `~/workspace/mod04-backtests/` (~384 MB, ~2,700 parquets): cluster (a) steals/blocks/NHL blocked shots with daily BP source parquets + OOF predictions (spans Oct 2025 → Nov 2026); (c) assists OOF; (d) points/threes/goals graded rows (to n=43,303); (g) combo copula (research-class only) | Oct/Nov 2026 folds mainly | (`game_id`, `player_id`) merges; documented trap: BP dates are ET slate dates, masters UTC | PIT walk-forward by construction. Recorded caveat: historical injury snapshots exist only from Oct 2026, so injury features are None for all earlier folds | Built Nov 24–27 |
| Breadth-exam outputs (local) | `~/workspace/beezy/breadth-exam-outputs/` — forward: 12 prop markets × 3 days (2026-11-15/16/17); ddtd: NBA P/R/A marginals + copula calibration, n=12,818 | 3 forward days only | player-game keys | Forward exam, tiny window | Nov 17 window, frozen |

### Other market data (outside odds sources for Head 1 / Stage 2)

| Dataset | Where | Coverage | Join keys | PIT safety | Freshness |
|---|---|---|---|---|---|
| Kalshi RFQ tape — production | GCS `Kalshi/rfq_tape/production/{date}/{HHMMSS_NNNNN}.jsonl` (schema 2); derived `…/production_derived/dt=…/{combos,legs}.parquet` + `index/rfq_index.parquet` | **2026-11-25 → 28** (demo tape: 2026-10-26/27 only) | `rfq_id`, `market_ticker`, epoch `ts`; players/teams inside leg payloads | **SAFE-BANKED — timestamped at receipt, never restated** | Live (shards into 2026-11-28). Derived layer lags: only dt=2026-11-25 parsed so far |
| Kalshi fill test / probes | GCS `Kalshi/rfq_fill_test/decisions/`, `Kalshi/probe/dt=2026-11-22..24/`, `Kalshi/paper_taker_demo/` | Nov 2026 | rfq_id, ticker | Safe-banked | Fill test live; probes frozen Nov 24 |
| ProphetX order books | GCS `ProphetX/probe/dt={date}/run-*.jsonl` (~877 MB, ~15-min cadence) | **2026-11-24 → 27** (hard stop 2026-11-29 06:00Z in code) | `event_id`, `market_id`, outcome name, `sample_ts_utc` | Safe-banked genuine intraday depth/price — but only 4 days | Live at sampling |
| Odds-API accumulator (OddsAccum) | GCS `OddsAccum/{sport_key}/{date}/…` + raw + `latest*.json` (~1.08 GiB) | NBA/NHL dated dirs 2026-10-15/16 → 2026-11-28; `historical/` sub-backfill only 2026-10-07 → 13 | Odds-API event id, commence_time, player name, bookmaker, market key | Dated dirs are safe-banked **intraday snapshots** — the closest thing to intraday odds we hold, from Oct 2026 only | Live NBA/NHL; MLB frozen Oct 28 |
| ClosingPanel | GCS `ClosingPanel/{nba,nhl}/{date}.json.gz` | **2026-11-14 → 26 only** (13 days/sport) | event/game id, player name, book, date | Safe-banked close by construction | Live-ish, 1–2 days behind |
| Action Network panels | GCS `Odds/actionnetwork_{league}/{market}/…` (14 leagues, incl. milestone ladders) | In market subdirs | player name, event id, date, book | **Unverified in-file timestamping — audit before any PIT use** | Unknown, likely live |
| Novig captures | GCS `Novig/maker_study/{date}/*.jsonl.gz` (2026-11-14 → 28); `Novig/shadow_ledger/{date}/` (2026-10-12, then Nov 5 → 28, gappy) | Nov 2026 | event/market id, ts in-file | Safe-banked | Live |
| Kaggle odds archives | GCS `Kaggle/*.zip` ×6 (~537 MB): football odds movements 2018–2026, closing odds vs results (14 leagues), line-movement 11.7M rows, market calibration, MLB odds+results, UFC | Per titles | In-zip, unverified | **Unopened** — closing sets likely usable as close labels; any intraday/PIT claim unverified until unzipped and audited | Frozen, single upload |

### External models / exports

| Dataset | Where | Coverage | Join keys | PIT safety | Freshness |
|---|---|---|---|---|---|
| bayesratings (transfer + local DB) | Local `~/workspace/bayesratings-models/` (AGPL — run standalone, consume as external feed only); SQLite `data/bayesratings.db` (63 MB); witness runner `~/workspace/beezy/witness-feed/` (`witness.db`, 273 rows, 2 runs) | NFL deep: schedule 2006 →, leak-free walk-forward team-chance history 4,879 games (2007–2025; graded 4,866: log loss 0.6281 vs 0.6858 naive). NBA/NHL: **current season only** (player game logs Oct/Nov 2026 →). MLB tables empty. Forecasts: 123 rows for games 2026-11-28 → Dec 10 | ESPN `event_id`/`athlete_id`; nflverse `game_id` in NFL tables | Market-free by design (refuses to store odds); walk-forward history fit on earlier games only. Caveat: current-season tables are a Nov 27 snapshot, not frozen pregame snapshots | Snapshot 2026-11-27 — stale the moment its daily job stops; witness feed just started (Nov 27) |
| sports-leader export — **actually downloaded** | Local `~/workspace/research_notes/sports-leader-export-test-20261117/downloads/` (1.2 MB, manifest dated **2026-11-17**) | **Only 6 files, current-season NBA/NHL:** NBA games (210 rows) + player game logs (5,480); NHL games (343), goalie logs (699), lineups (6,830), probables (1,642) | ESPN `game_id`/`team_id`/`player_id` throughout; lineups/probables carry `source`, `valid_from`, `valid_to`, `last_seen` | Validity-span structure is a good start, but the lab's audit trusts `valid_from` and does not require `first_seen ≤ start` — retrospectively repaired spans can leak; NHL lineups mix pregame ESPN rows with postgame shift-chart rows (filter by `source`) | One Nov 17 snapshot; the lab itself was never run locally |
| sports-leader export — **offered, NOT downloaded** | Manifest only (reviewed 2026-11-27): 18 datasets × up to 6 leagues (MLB/NBA/NFL/NHL/CFB/CBB), seasons from 2021, nightly rebuild, sha256 manifest | Would add: `depth_charts` (NFL only), `lineups` (MLB/NBA/NHL), `injuries`/`rosters`/`transactions` (4 leagues), `weather` (MLB/NFL), CFB/CBB history, deep NBA/NHL logs | ESPN ids | Same `first_seen` caveat | **Adoption undecided — none of this is on disk.** The GCS banked copy under `Research/sportsleader_export/` holds only MLB games + pitching logs 2021–2026 |
| ESPN pulls (local `~/workspace/espn/`) | 4 markdown files | **Fantasy leagues only** (rosters/standings, Sep 2026) | ESPN leagueId/teamId | n/a — **no modeling value**; real ESPN data enters via hoopR and the direct fetchers in §identity/injuries | Stale since Sep 23 |
| MoneyPuck (legacy) | Referenced as the source of a legacy 2025-26-only SQLite (`nhl_data.db`) normalized by `nhl/props/gamelog.py` | 2025-26 only, legacy path | NHL ids | Superseded by the official-API masters | Legacy — named in Luc's Nov 27 free-stack decision; no standing MoneyPuck bank was found |
| Model artifacts | GCS `Models/nhl_props/{version}/` (XGBoost, weekly runs 2026-11-02 → 22); `Calibration/*.pkl` ×14 (MLB systems) | NHL props only in GCS; no NBA/NFL artifacts banked there | stat family, feature meta in manifest | Version dirs are reproducible serving artifacts | NHL last train 2026-11-22; calibration frozen 2026-10-26 |

### Known-broken / handle-with-care

- `NBA/training/full_dataset_clean.parquet` — single cleaned training file, provenance/date unknown. **Unsafe until audited.**
- `bettingpros-library-v1/reader.py` exists locally but its `manifest.json` is **missing from the directory** — the reader cannot run until the manifest is placed there. (Data itself is GCS-resident by design.)
- Built-but-never-run code whose data does **not** exist yet: Kaggle stats.nba ingest (never ran — `NBA/stats_nba/raw` does not exist), nbadb inactives (never run), RotoWire NBA prose puller (gated off), official-designation banker (gated off).
- EVSweep archive contains some future-dated files (scheduled/pre-written) — verify dates before training on them.

## Gaps — data the modeling would want that we do NOT hold

1. **NHL injury/availability history.** No dedicated NHL injury source exists at
   any depth — only the forward RotoWire scrape's injuries section. For SOG /
   saves / assists modeling, teammate and opponent availability before 2026
   simply cannot be reconstructed from what we hold. (The sports-leader export
   *offers* NHL injuries from 2021 — not downloaded; adoption undecided.)
2. **NBA pre-game starting lineups, historically.** `starter` is post-tip
   truth only. The official injury archive partially substitutes (status at
   tip − 30 min), but confirmed starters as a dated series do not exist.
   (Sports-leader offers NBA lineups — again, not downloaded.)
3. **BettingPros `player_id` → ESPN/NHL/NFL id crosswalk as a banked
   artifact.** Bridges exist for SportsBlaze↔ESPN and name-based resolvers
   exist everywhere, but there is no maintained, versioned crosswalk from the
   odds panels' own id space. Every odds-to-outcome join currently re-derives
   it by name+date. This is build work, not missing source data — but until it
   exists, join coverage (Argon's ≥95% bar) is unproven.
4. **Intraday odds before Oct 2026, and any odds depth beyond daily
   snapshots.** Per Luc's Nov 27 decision this is accepted: OddsAccum starts
   Oct 2026, ClosingPanel Nov 14 2026, ProphetX Nov 24 2026. Head 2's
   fillability/pickoff questions can only be graded on the recent window;
   Stage 1 must live on daily snapshots (open = first-seen, close = last
   pre-game snapshot).
5. **NHL rest/travel features.** No NHL fatigue module exists and no travel
   features exist for any sport. Rest is derivable from `NHL/games_master`
   dates; travel would need a venue/distance table we don't hold (bayesratings
   has an MLB-era `venues.csv` locally; nothing for NBA/NHL arenas wired in).
6. **NFL pre-game weather as a banked series.** Only a live forecast function
   (banks nothing) plus post-game observed values in schedules. A forward
   forecast bank would have to start now; history is unrecoverable.
7. **Point-in-time rosters for NBA/NHL.** Only current-state `Rosters/*.json`.
   NFL is covered (rosters_weekly); NBA/NHL historical rosters must be
   reconstructed from who-played data and dated injury files.
8. **Deep NHL starting-goalie history.** Confirmed-goalie data is forward-only
   (cache + daily archive from Nov 2026). Historical starters are recoverable
   from the goalie boxscore master (`starter` flag) — but that is post-game
   truth, not the pre-game confirmation signal.
9. **SBR closing-line archive** — named in Luc's Nov 27 free-stack decision,
   but no SBR archive was located in the bucket, repo, or local stores during
   this inventory. Either it lands under a name not yet searched or it is
   still to be acquired.
10. **A graded forward window for the bayesratings witness** — the witness
    feed has 273 rows from 2 runs (Nov 27). It is a collection that just
    started, not yet evidence; it also covers game lines only (it does not
    price props and never will).
