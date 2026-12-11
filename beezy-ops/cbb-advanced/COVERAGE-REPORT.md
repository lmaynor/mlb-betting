# CBB Advanced Layer — Coverage Report (BNK-22, slug cbb-advanced-layer)

*Banked Dec 2, 2026, on Luc's order ("Bank the CBB advanced layer now").
Banking and coverage only; no modeling was done. Registry note: the brief
expected BNK-21, but that id was claimed the same day by the NHL QoC/QoT
shift build, so this layer is BNK-22.*

## What is now banked that the models never had

Both college game-line builds (MOD-CBB-GL-v1 and v2) ran on one number per
team per direction: a Torvik adjusted efficiency, plus tempo and home
court. The layer underneath those ratings did not exist in our data. It
does now, for every season from 2018-19 through 2025-26 plus the current
partial 2026-27, at both team-season and game level:

- **The four factors, both ends, per team-season and per game.**
  Effective field-goal percentage, turnover rate, offensive rebound rate,
  and free-throw rate, on offense and on defense. 5,954 team-seasons and
  97,354 team-games. Two teams with identical ratings can now be told
  apart by how they get there: Alabama 2024-25 (75.4 possessions a game,
  46.6% of shots from three, .566 eFG) versus Houston 2024-25 (62.9
  possessions, .448 defensive eFG, .369 offensive rebound rate) are
  different kinds of good, and the bank now carries that.
- **Shot profile, both ends.** Two-point and three-point percentage,
  three-point attempt rate, free-throw percentage, and a rim / midrange /
  three split of attempts and accuracy. The split is a proxy built from
  the play-by-play play type (layup, dunk, and tip count as rim; a two
  point jumper counts as midrange), because the ESPN college feed's shot
  coordinates turned out to be unusable (see Gaps). Points-in-the-paint
  share is included where the box score carries it (2023-24 on).
- **Roster and style layer.** Bench minutes percentage, minutes
  continuity (the share of this season's minutes played by athletes who
  logged minutes for the same team last season), a minutes-weighted
  experience proxy, roster size, distinct starters, and guard / forward /
  center minute shares from ESPN's published position tags. The two new
  metrics separate cleanly in the portal era: Kentucky 2024-25 returned
  0.1% of its minutes (continuity) with a veteran transfer roster
  (experience proxy 2.9 prior seasons), while Duke 2025-26 returned
  49.4% of minutes with a freshman-heavy experience proxy of 0.84.
- **Three more seasons of everything.** The workspace previously held
  ESPN box and play-by-play data only from 2021-22 on. The 2018-19,
  2019-20, and 2020-21 seasons are now banked from the same source, so
  the layer spans nine seasons.
- **Torvik's current-season table.** Torvik's published ratings for the
  in-progress 2026-27 season (365 teams) are banked alongside the eight
  completed seasons, and every team-season row carries its Torvik
  reference values (adjusted offense, defense, tempo, barthag, WAB),
  joined at 100% coverage.

## Tables (~/workspace/beezy/cbb-advanced/tables/)

| Table | Rows (read back) | Grain |
|---|---|---|
| team_game_factors.parquet | 97,354 | one row per team per game, 2018-19 → 2026-27 partial |
| team_season_factors.parquet | 5,954 | one row per team-season, factors from summed counting stats, both ends, plus Torvik reference columns |
| team_season_style.parquet | 5,960 | one row per team-season (6 team-seasons have player-box minutes but no team-box row) |
| validation.json | — | machine-readable validation output |

Per-season team-season rows: 652 (2018-19), 658, 493 (2020-21, the COVID
season with fewer recorded opponents), 679, 706, 717, 700, 727, 622
(2026-27 partial). Each season's table covers roughly 650-730 ESPN team
ids: the ~360 Division I programs plus the non-D1 opponents on their
schedules.

## Sources, and what is published versus computed

Everything in the factor, shot, and style tables is **computed by us**
from ESPN box scores and play-by-play as distributed by
sportsdataverse-data. Nothing was copied from a ratings site except the
Torvik reference columns, which are labeled `torvik_*` wherever they
appear.

| Source | What was taken | URL / location |
|---|---|---|
| sportsdataverse-data (ESPN), seasons ending 2022-2027 | team box, player box, schedule, play-by-play (already banked by MOD-06) | ~/workspace/beezy/cbb/raw/ ; release pattern https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_mens_college_basketball_{team_boxscores,player_boxscores,schedules,pbp}/ |
| sportsdataverse-data (ESPN), seasons ending 2019-2021 | same four file families, banked by this lane with SHA-256 manifest | ~/workspace/beezy/cbb-advanced/raw_sdv/ (scripts/download_sdv_2019_2021.py) |
| Torvik (published) | team results tables, seasons ending 2019-2027: adjusted efficiencies, tempo, barthag, SOS, WAB | https://barttorvik.com/{year}_team_results.csv — the only plain-HTTP table his site serves; banked at ~/workspace/beezy/cbb-advanced/torvik/ with manifest. The 2019-2026 pulls are the same bytes as the copies banked earlier under ~/workspace/beezy/cbb/torvik/ (md5-verified on 2025); 2027 is new |

Definitions used in the computed tables, stated once here and in the
build script: possessions per team-game = FGA + 0.44 × FTA − ORB + TOV
(the standard box-score formula, the same one MOD-06 used, with the same
turnover-column rule); eFG% = (FGM + 0.5 × 3PM) / FGA; turnover rate =
TOV / possessions; offensive rebound rate = ORB / (ORB + opponent DRB);
free-throw rate = FTA / FGA. Defensive factors are the opponent's
offensive factors. Game minutes come from the schedule's period count
(40 + 5 per overtime). Season factors are computed from summed counting
stats, never averaged from game ratios.

Two source defects were handled, not smoothed over. The Torvik files for
2019-2021 merge the last two header columns, which silently shifts every
column on a naive read; they are read positionally (the wave-3 build's
verified repair). The play-by-play changes format in 2025: earlier files
lack a points-attempted column, so three-point attempts there are read
from the play text ("Three Point Jumper"), which agrees with the
made-shot value on 100% of made shots.

## Validation (scripts/validate.py, output tables/validation.json)

- **Join coverage: 100% of Division I teams, all nine seasons.** Every
  team on Torvik's D1 list (347 to 365 per season) matched into the
  banked tables through the existing beezy team matcher
  (~/workspace/beezy/cbb-odds-backfill/team_match/cbb_team_match.py).
  The matcher alone left two name forms unmatched, both resolved with
  documented one-off overrides in the build script: Torvik's "St.
  Francis NY" is ESPN's St. Francis Brooklyn, and Torvik's "Tarleton
  St." is ESPN's Tarleton (renamed Tarleton State by ESPN from 2022-23).
  Cross-check against the MOD-06 games master: 99.6-100% of its team
  universe per completed season (82.8% for 2026-27, which counts
  scheduled-but-unplayed fixtures). Every matched D1 team is also
  present in the style table.
- **Internal consistency: exact where it should be.** On all 65,180
  team-games shared with MOD-06's team game logs (2021-22 → 2025-26),
  this layer's eFG, free-throw rate, offensive rebound rate, and
  formula possessions match MOD-06's to a mean absolute difference of
  0.0. Turnover rate differs by 0.0034 on average, and only because
  MOD-06 divides by play-by-play-counted possessions where it has them
  while this layer uses the box formula everywhere, by design, so the
  basis is uniform across all nine seasons.
- **Shot profile sanity.** League-average accuracy by zone sits in the
  expected bands every season: rim .586-.633, midrange .364-.412.
  Play-by-play shot coverage (PBP field-goal attempts ÷ box attempts,
  carried per team-season as `pbp_shot_coverage`) runs 84% in 2018-19
  rising to 98-99% in recent seasons, so early-season zone shares rest
  on a thinner, disclosed base. Our possessions per 40 minutes correlate
  .96 with Torvik's adjusted tempo for 2024-25; raw offensive efficiency
  correlates .86 with his adjusted offense (raw includes schedule
  effects his number removes).
- **Spot checks.** Alabama 2024-25: 75.4 possessions per game, .566 eFG,
  .466 three-point attempt rate, .396 rim share — the fastest,
  most rim-and-three offense in the country, as advertised. Houston
  2024-25: 62.9 possessions, .448 defensive eFG, .369 offensive rebound
  rate, .143 turnover rate — slow, defensive, glass-crushing. UConn
  2023-24: .569 eFG, .676 rim accuracy, .367 offensive rebound rate —
  the title team's profile. The highest-turnover D1 team of 2024-25 in
  the bank is Tarleton State at .259, a plausible name for that list.
  One proxy limitation shows in the Alabama row: their two-point jumper
  accuracy reads .526 on 329 attempts, because ESPN's "JumpShot" type
  lumps short floaters in with true midrange jumpers; treat the midrange
  band as "non-rim twos," not as a distance band.

## Gaps, stated plainly

- **True shot location does not exist in any free source we can reach.**
  ESPN's college play-by-play coordinates are 73% missing, and the rest
  are synthetic placeholders (dunks sit at a median recorded distance of
  15.7 feet; every tip shot in the sample sits at exactly 16.6). The
  rim / midrange / three split banked here is therefore a play-type
  proxy, labeled as such in every column name (`*_pbp` shares,
  `rim/mid` = play type, not distance). Torvik publishes genuine
  shot-location splits on his team pages, but those pages sit behind a
  JavaScript browser-verification check that this lane did not bypass.
  KenPom does not publish shot location either.
- **Height is not banked.** KenPom's average height, effective height,
  and experience (in class years) are his own computed products behind
  his subscription, and we have no login; no credential workaround was
  attempted. ESPN's box data carries no height and no class year. What
  the style layer offers instead is computed from player boxes: bench
  minutes, minutes continuity, an experience proxy counted in prior
  seasons observed in this dataset (left-censored at 2018-19, so a
  senior in 2018-19 reads as a first-year player; the proxy is honest
  from 2020-21 on and labeled a proxy in the column name), and position
  minute shares from ESPN's coarse G/F/C tags (centers read low, about
  4% of minutes, because ESPN tags many bigs as forwards).
- **Points in the paint exists only from 2023-24 on** in the ESPN team
  box; `pip_share` is null before that, never zero-filled.
- **Records are final game records**, the standing caveat for this
  source family: right for completed-game features, not point-in-time.
  Nothing here is as-known-then, and the 2026-27 rows move as the
  season plays.
- **Game level cost note, as asked:** game-level factors did not require
  a new pull. The box scores were already banked (and are now banked
  back to 2018-19), so both grains are in the bank; there is no
  team-season-only compromise to report.

## Scripts (~/workspace/beezy/cbb-advanced/scripts/)

- `pull_torvik.py` — Torvik tables 2019-2027 + SHA-256 manifest.
- `download_sdv_2019_2021.py` — sportsdataverse 2019-2021 files + manifest (idempotent).
- `build_layer.py` — builds all three tables (about 3 minutes).
- `validate.py` — coverage, consistency, and spot checks → tables/validation.json.
