# Named repos as data sources — verdicts on ncaahoopR, shufinskiy/nba_data, sportsdataverse-py

*Evaluation Nov 27, 2026. Read-only inspection: READMEs, file trees, data dictionaries, GitHub API commit/issue metadata, loader source code, and a local clone of ncaahoopR. Extends [new-data-options-2026-11-27.md](sandbox://workspace/beezy/new-data-options-2026-11-27.md); it does not repeat that memo's landscape survey. All three repos are free, consistent with Luc's Nov 27 free-data-only decision.*

## Plain-language summary

All three are usable, none is a complete answer by itself, and they divide the work cleanly:

- **shufinskiy/nba_data — ADOPT.** This is the NBA backbone for Build 1 (NBA Rebounds/Points). It is a pre-built archive of NBA play-by-play, shot charts, and defensive-matchup data, downloadable as one file per season, no scraping, no rate limits, Apache-2.0 license. Coverage runs 1996-97 through the just-completed 2025-26 season in its current formats. It gives us player game outcomes and rich context (shot locations, matchup assignments, possession data) keyed on the NBA's own player and game IDs.
- **sportsdataverse-py — ADOPT WITH CAVEATS.** This is the general loader layer for everything else: the primary NCAAB outcome join for Build 2 (schedules, team box scores, play-by-play as tidy parquet files, 2003 forward, updated nightly), the NHL loaders for Build 1 (play-by-play, player and goalie box scores, 2010 forward, which covers our 2022+ NHL window easily), and NBA schedules/rosters/officials. The caveats: the version whose README describes these loaders is a beta pre-release (pin it, or just use its plain download URLs), and its bundled pre-trained models have documented drift — take its data, not its models, without revalidation.
- **ncaahoopR — ADOPT WITH CAVEATS, in a supporting role.** Do not build the pipeline on the R package. Do use its companion data repo and its team-name dictionary: the data repo is an independent scrape of the same ESPN college data (useful to cross-check completeness of the sportsdataverse files), and the package's built-in dictionary mapping team names across NCAA, ESPN, BartTorvik, and Warren Nolan is exactly the crosswalk we need to match BettingPros NCAAB team names to ESPN games. Caveats: the data repo carries no license, its dumps are sporadic (the current season was only dumped through mid-season as of late December 2025), and it is R-only.

None of the three provides odds, injuries, or lineups as-known-then. All three are final game records: exactly right for outcome joins (what bets settle on) and for features computed from completed games, not usable as point-in-time pre-game information. The one odds-adjacent field anywhere here is the pre-game spread ESPN displays, carried inside ncaahoopR play-by-play; that is a display number, not a substitute for the panel's open/close under the closing-line doctrine.

---

## 1. lbenz730/ncaahoopR (+ companion repo lbenz730/ncaahoopR_data)

**Verdict: adopt with caveats — supporting role only (team-name crosswalk + independent NCAAB completeness cross-check). Not a pipeline dependency.**

### What it actually provides
An R package that scrapes ESPN men's college basketball, plus a separate data repo with the pre-scraped output.

- Package functions: `get_pbp` / `get_pbp_game` (play-by-play; with `extra_parse` it adds shot coordinates, shooter/assister names, shot outcome), `get_boxscore` (per-game team box scores), `season_boxscore` (per-game or aggregated player box scores), `get_schedule`, `get_master_schedule` (all games on a date), `get_roster`, `get_shot_locs`, plus win-probability/assist-network/shot-chart plotting.
- Play-by-play fields (from the README glossary): ESPN `game_id`, date, home/away, play sequence, half, clock, description, running score, win probability, pre-game spread (`home_favored_by`, ESPN's displayed Vegas line where available, imputed otherwise, not available pre-2016-17), total line, referees, arena/attendance. Shot data: x/y coordinates, shooter and assister **as name strings**.
- Data repo layout: one folder per season, **2002-03 through 2025-26**, each with `box_scores/`, `pbp_logs/`, `schedules/`, and (most seasons) `rosters/`. Box scores are one CSV per team per game; play-by-play is one CSV per game under date folders, with an aggregated schedule file as the game lookup.

### Coverage and maintenance
- Package: MIT license, created 2018, 380 commits, last commit Feb 8, 2026 ("pbp fix"), with a steady run of in-season fixes through the 2025-26 season (Nov 2025–Feb 2026). Maintained, single-author.
- Data repo: **no license**. Dumps are sporadic — historically end-of-season, most recently Dec 28, 2025 ("First Half 2025-26 Data Dump"). The 2025-26 folder is therefore a partial season until the next dump. An `update.R` script exists to refresh the current season yourself, but that means running the R scraper.

### Join keys
- Games: ESPN `game_id` throughout, plus date and team names. BettingPros event_id is proprietary, so the practical join is date + home/away teams. That is all Build 2 (NCAAB game lines) needs.
- Teams: the package ships two crosswalk datasets — `dict` (team names as listed by NCAA, ESPN, ESPN PBP, Warren Nolan, Trank/BartTorvik, 247Sports) and `ids` (ESPN team id and URL slug). This is the single most useful artifact in the repo for us: BettingPros team names will not match ESPN's exactly, and this dictionary covers the main naming universes.
- Players: **names only, no athlete IDs** in play-by-play or box scores. Any future NCAAB player-prop work would need a name crosswalk (name + team + season). Build 2 is game lines, so this does not bind us now.

### Point-in-time safety
Final records scraped from ESPN after games complete. Safe as an outcome source (final scores and box scores are what bets settle on) and for features derived from completed games. Not as-known-then for anything else: rosters are snapshots from when they were scraped, and the embedded spread/total fields are ESPN's post-hoc display values, not timestamped market data.

### Known caveats (docs and issues)
- ESPN is the only source and it breaks: open issues include "PBP Not Pulling" (Nov 2026), "get_pbp data not available" (Feb 2026), missing PBP reports, a box-score parsing bug, and `get_master_schedule()` returning the same game ID on multiple days (a duplicate-game trap for anyone building a game lookup from it — dedupe on game_id).
- One open issue notes ESPN betting lines and win probability were not returned for 2025-26 games, so the spread/win-prob fields are unreliable this season.
- Early-season coverage is asserted by folder presence only. ESPN did not log every Division I game in 2002-03; treat pre-2010 seasons as partial until counted against a schedule. Our BettingPros NCAAB window is 2021 forward, where ESPN coverage is effectively complete, so this caveat is about not over-trusting the deep archive.
- R-only: our stack is Python. Consuming the CSV data repo from Python is trivial; running the package is not worth an R dependency.

---

## 2. shufinskiy/nba_data

**Verdict: ADOPT — the NBA outcome/context backbone for Build 1 (NBA Rebounds and Points).**

### What it actually provides
A pre-built archive of NBA play-by-play from three upstream sources plus shot and matchup data, packaged as one compressed CSV per dataset per season (518 files indexed in `list_data.txt`), downloadable from raw GitHub URLs with ready-made loader functions in R and Python, and mirrored on Kaggle and Google Drive. No scraping and no stats.nba.com rate limits — that is the entire point of the repo, and it delivers.

Datasets (NBA, regular season and playoffs each):

| Dataset | Contents | Seasons |
|---|---|---|
| `nbastatsv3` | Play-by-play, stats.nba.com v3 format (personId, shot coordinates legacy fields, shot distance/result) | 1996-97 → **2025-26** |
| `shotdetail` | Every shot: coordinates (LOC_X/LOC_Y), zone, distance, action type, made/missed, game date, teams | 1996-97 → **2025-26** |
| `matchups` | Defensive matchup assignments per game (the stats.nba.com matchups feed) | 2017-18 → **2025-26** |
| `cdnnba` | Play-by-play in the NBA live-CDN format, incl. actual timestamps and an `edited` flag | 2020-21 → **2025-26** |
| `nbastats` | Play-by-play, stats.nba.com v2 format (PLAYER1/2/3_ID, descriptions, score/margin) | 1996-97 → 2024-25 |
| `datanba` | Play-by-play from data.nba.com, with event coordinates | 2016-17 → 2024-25 |
| `pbpstats` | Possession-level play-by-play from pbpstats.com (possession start type, time, per-possession shot/rebound/turnover counts) | 2000-01 → 2024-25 |

(WNBA versions of most datasets also exist; not relevant here.) There are **no** standalone box-score, schedule, or lineup files — box scores and schedules are derivable from the play-by-play and shotdetail (game dates and teams ride in shotdetail), and lineups are not in scope for this repo at all.

For our two Build 1 NBA families this is a direct hit: rebounds outcomes and context come from v3 play-by-play / pbpstats possession data (offensive/defensive rebound events, who was on the floor is not in v3 — see caveat), and points outcomes and context come from shotdetail (shot quality/location mix) plus matchups (primary defender). Our modeling window is 2021-22 forward, where every dataset above is present and current-format.

### Coverage and maintenance
- Apache-2.0 license. Created Jan 2023, 230 commits, actively maintained: full 2025-26 regular season added Apr 25, 2026, full 2025-26 playoffs Jul 17, 2026, latest commit Nov 6, 2026. Only 5 open issues.
- Update pattern is chunked, not daily: seasons land whole or in large pieces after the fact. An open issue (Jul 2026) asks about in-season update cadence — i.e., do not count on this repo for the current partial season day-to-day. Pair it with the sportsdataverse ESPN loaders or `nba_api` for the in-progress season tail.

### Join keys
- `GAME_ID` and `PLAYER_ID` / `personId` are the **NBA's own stats IDs** — the same ID system `nba_api` and stats.nba.com use. Internally consistent across all seven datasets, which makes cross-dataset joins (play-by-play ↔ shots ↔ matchups) exact.
- BettingPros player_id is a different namespace, so a crosswalk is required once: NBA stats ID ↔ BettingPros ID, buildable from name + team + season and checkable against the in-repo crosswalk the Argon packet referenced (`NBA/players_xwalk.csv`). Games map to BettingPros events by date + teams. This is a known, bounded piece of work, not a blocker.

### Point-in-time safety
This is final, revised record data. The maintainer has an open issue (Jul 2025) explicitly asking about inconsistencies when the NBA issues stat corrections — the archive reflects corrected values, and the CDN format even carries an `edited` flag per play. For outcome joins that is correct behavior (settlement follows the official final record, and corrections are rare and small). It is not as-known-then data and contains nothing timestamped pre-game: no injuries, no lineups, no availability. Do not use it for any feature that must be known before tip.

### Known caveats (docs and issues)
- A real hole: `nbastatsv3_2012` is missing the last 16 games of the 2012-13 regular season (open issue, Oct 2026). Outside our window, but it proves per-season completeness should be verified by game count against the schedule before training, not assumed.
- One mis-referenced game reported (`GAME_ID 42000133`, 2024) — again, verify game counts.
- The v2 `nbastats`, `datanba`, and `pbpstats` series stop at 2024-25; only v3, shotdetail, cdnnba, and matchups carry 2025-26. Standardize on v3 as the primary play-by-play to avoid a silent one-season-short panel.
- CSV only (a parquet request has been open since 2024); files are large but load in seconds-to-minutes per season with the provided loaders.
- On-floor lineups/stints are not a first-class dataset: v3 play-by-play has substitution events to reconstruct them, but if lineup context becomes a Build 1 feature, pbpstats (possession-level, through 2024-25) or stats.nba.com via `nba_api` is the cleaner route.

---

## 3. sportsdataverse/sportsdataverse-py

**Verdict: ADOPT WITH CAVEATS — the general loader layer: primary NCAAB outcome join for Build 2, NHL loaders for Build 1, NBA schedules/rosters/officials. Pin the pre-release version; consume its data, re-validate or ignore its bundled models.**

### What it actually provides
A Python (polars-first) package mirroring the SportsDataverse R packages (hoopR, fastRhockey, cfbfastR, nflverse loaders). Two kinds of access: **bulk loaders** that download tidy per-season parquet files from the `sportsdataverse-data` GitHub releases (the hoopR/fastRhockey pipelines, rebuilt nightly in season), and **runtime wrappers** around the ESPN, stats.nba.com, NHL api-web/EDGE, stats.ncaa.org, KenPom, and BartTorvik APIs.

Bulk loaders relevant to our builds (season floors are from the loader source):

| League | Loaders | Seasons |
|---|---|---|
| NCAAB (ESPN) | `load_mbb_pbp`, `load_mbb_player_boxscore`, `load_mbb_team_boxscore` | 2003 forward (no published assets for 2004, 2005) |
| NCAAB (ESPN) | `load_mbb_schedule` | 2002 forward |
| NBA (ESPN) | `load_nba_pbp`, `load_nba_shots` | 2002 forward |
| NBA (ESPN) | `load_nba_player_boxscore`, `load_nba_team_boxscore`, `load_nba_schedule`, `load_nba_game_rosters`, `load_nba_officials`, season stats | 1994 forward |
| NHL | `load_nhl_pbp` (+ full), `load_nhl_player_boxscore`, `load_nhl_team_boxscore`, `load_nhl_schedule`, `load_nhl_game_info`, `load_nhl_game_rosters`, `load_nhl_goalie_boxscores`, `load_nhl_linescore`, `load_nhl_officials` | 2010 forward |
| NFL | `load_nfl_*` loaders at nflverse/nflreadpy parity | per nflverse |

Plus stats.ncaa.org MBB loaders (box scores, lineups, RAPM inputs), KenPom and Torvik wrappers for NCAAB team ratings, and an odds module (The Odds API/Kalshi/Polymarket) that is out of scope under the free-data decision. For Build 2, `load_mbb_schedule` + `load_mbb_team_boxscore` is precisely the "clean game-score outcome join" Argon specified — final scores keyed by ESPN game_id with dates and teams, in parquet, no scraping. For NHL Build 1 families (SOG, Assists), the NHL play-by-play and player/goalie box loaders cover our 2022+ window with years to spare.

### Coverage and maintenance
- MIT license. Created 2021, 2,107 commits, pushed the day of this evaluation (Nov 27, 2026) — the most actively developed of the three by an order of magnitude. 33 releases. Data pipelines report nightly status badges; in-season datasets update daily, which beats both other repos on current-season freshness.
- **Version trap:** PyPI's latest stable is 0.1.4, but the README and the loader set above describe **0.2.0, published only as the pre-release `0.2.0b1`**. A plain `pip install sportsdataverse` does not get you this API. Either pin `sportsdataverse==0.2.0b1` (`--pre`) or skip the package and hit the release-asset URLs directly (they are plain, stable GitHub download links — the loaders are thin wrappers around them). Vendoring the URLs is the lowest-risk option for a production join.

### Join keys
- ESPN datasets key on **ESPN game_id and ESPN athlete/team IDs**; NHL loaders key on NHL game IDs. The package also ships dedicated crosswalk modules (basketball crosswalks across ESPN, stats.nba.com, Basketball-Reference, and Torvik; MBB and NBA crosswalk files) — the strongest join-key story of the three repos, and directly useful for the BettingPros mapping.
- As with nba_data, BettingPros IDs are a separate namespace: games join on date + teams (with the crosswalks resolving name variants), players need the one-time crosswalk build. For NCAAB game lines, no player mapping is needed at all.

### Point-in-time safety
Same class as the other two: final game records. The loaders serve completed-game snapshots; schedules carry final scores. Correct for outcome joins and completed-game features; nothing here is as-known-then (the KenPom archive endpoint noted in the companion memo remains the exception in the NCAAB ratings world, and it is KenPom's, not this package's doing). One nuance: because the release files are rebuilt nightly, a file downloaded today for a past season can differ in small corrections from one downloaded last month — pin a download date or hash in the build for reproducibility.

### Known caveats (docs and issues)
- Beta churn: 0.2.0 is a large codegen-driven rewrite (~9,300 public functions across 100+ leagues). Breadth is the point, but expect API drift between pre-releases; the repo itself runs "live-tests drift detected" and "validation drift detected" issues (Aug–Nov 2026).
- Bundled models are not trustworthy out of the box: an open issue documents the shipped `nhl_xg` boosters over-predicting 25–30% for seasons through 2023-24, and another flags ESPN's pre-2013 offensive/defensive rebound split as unreliable in the NBA data (outside our window, but the pattern — inherited upstream quirks — is the point). Use the loaders; treat every bundled model output as unvalidated.
- ESPN MBB play-by-play assets start at 2003 with 2004 and 2005 missing entirely, and early-era ESPN coverage of non-marquee games is thinner than the modern era — for our 2021+ window this is a non-issue, but do not quote "2003 forward" as uniform completeness.
- NHL loader floor is 2010 (the fastRhockey pipeline), not the NHL API's full history; fine for us.

---

## How the three fit the build sequence

- **Build 1 (now):** nba_data v3 + shotdetail + matchups for NBA Rebounds/Points outcomes and context; sportsdataverse-py NHL loaders (play-by-play, player box, goalie box) for NHL SOG/Assists outcomes. One crosswalk task serves both: BettingPros player_id ↔ NBA stats ID (nba_data) and ↔ ESPN/NHL IDs (sportsdataverse).
- **Build 2 (Dec 11–24, NCAAB game lines):** sportsdataverse-py `load_mbb_schedule` + `load_mbb_team_boxscore` as the primary outcome join (date + teams to BettingPros events; ESPN game_id internal). ncaahoopR's `dict` crosswalk resolves team-name mismatches, and ncaahoopR_data box scores serve as the independent completeness check on a sample of games per season.
- **Everywhere:** verify per-season game counts against the schedule file before training (the nba_data 2012-13 hole is the standing lesson), and snapshot/hash every downloaded file, because all three sources revise or rebuild their archives over time.
