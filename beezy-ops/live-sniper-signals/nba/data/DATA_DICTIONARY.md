# NBA Live Port — Training Data Dictionary

Assembled 2026-11-29 per Neon ruling RUL-20261129-nba-live-port-design,
Part 2 section 2. Data engineering only; no model was fit on this set.
All sources are free. Retrieval date for every source below: **2026-11-29**.

Splits (frozen by the ruling): train = 2022-23, 2023-24, 2024-25;
strict out-of-sample = 2025-26; live holdout = 2026-27 YTD (untouched,
see `holdout/`). Nothing before 2022-23 is in the training tables.

## Headline counts (verified, see Verification)

| Season | Split | Reg games | PO games | Events | Possessions |
|---|---|---|---|---|---|
| 2022-23 | train | 1,230 | 84 | 643,948 | 261,837 |
| 2023-24 | train | 1,230 | 82 | 637,012 | 259,208 |
| 2024-25 | train | 1,230 | 84 | 648,310 | 261,154 |
| 2025-26 | oos | 1,230 | 85 | 665,176 | 263,368 |
| **Total** | | **4,920** | **335** | **2,594,446** | **1,045,567** |

Possessions per game ≈ 199. Spec expectation was ~5,200 games / ~1.05M
possessions; obtained 5,255 games / 1,045,567 possessions. The game
surplus vs 5,200 is the full playoff slates; the possession figure is
within 0.5% of the spec band.

## Tables

### events/ (hive parquet: season=/season_type=/data.parquet)

One row per play-by-play action, normalized from playbyplayv3.
Identity is (game_id, action_id); action_number repeats legitimately
(auxiliary block/steal annotation rows share their parent's number).

- `game_id` NBA game id as int (leading zeros dropped: 22500001).
- `season`, `season_type` (regular_season|playoffs), `split`
  (train|oos), `source` = "nbastats_v3".
- `event_seq` row order within game (the feed's stream order; the
  authoritative sequence — clocks are NOT monotonic in it, see Gaps).
- `action_number`, `action_id` source identifiers.
- `period` incl. OT (5+). `clock_seconds` seconds remaining in period
  (float), `clock_tenths` the same in tenths (int).
- `team_id`, `person_id` NBA Stats ids. Team rebounds/attempts carry
  person_id 0 with team credit in `team_id`. `team_tricode`,
  `player_name` (last name as published).
- `description` source text (assist credits, FT numbering context and
  several classifications are parsed from it).
- `event_type` normalized taxonomy: PERIOD_START, PERIOD_END,
  GAME_END, JUMP_BALL, FG_MAKE_2PT, FG_MAKE_3PT, FG_MISS_2PT,
  FG_MISS_3PT, FREE_THROW, REBOUND, TURNOVER_LIVE, TURNOVER_DEAD,
  FOUL, TIMEOUT, SUBSTITUTION, VIOLATION, EJECTION, OTHER.
  `event_subtype` carries the source subtype (shot kind, foul kind
  detail, "Team Field Goal Attempt" for heaves, etc.).
- `is_annotation` true for the auxiliary block/steal rows (empty
  source actionType, ~5% of rows). They carry no points and never
  open/close a possession.
- `score_home`, `score_away` running score, forward-filled within
  game (blank on ~74% of source rows). Occasional decreases are feed
  corrections, absorbed, never synthetic events.
- `points_scored` points credited by this event (from team score
  delta; the source `pointsTotal` field is the shooter's cumulative
  game total and is NOT used as shot value).
- Free throws: `ft_made` (parsed from description; the source
  shotResult is blank on FT rows), `ft_k`/`ft_n` from the subtype
  ("k of n"; null on unnumbered technicals), `ft_kind`:
  standard | and1_or_single | technical | flagrant | clear_path |
  away_from_play | defensive_3_seconds. NOTE: `and1_or_single`
  conflates true and-1s with single standard FTs (e.g. after a made
  basket on a non-shooting foul the feed does not distinguish), and
  FT rows carry no link to their parent foul. Both are schema limits,
  flagged for the next revision.
- `foul_kind`: shooting, personal, take, loose_ball, offensive,
  charge, technical, flagrant_1, flagrant_2, clear_path,
  away_from_play, inbound, double_personal, defensive_3_seconds,
  other. The penalty (team-foul) counter convention is settled under
  T-11 below.
- `turnover_live_ball` true only for Bad Pass / Lost Ball (the
  documented live-ball definition); Out-of-Bounds variants and all
  other turnovers are dead-ball.
- Rebounds: `reb_is_team` (team-credited), `reb_offensive`
  OREB/DREB derived from the rebounding team vs the team of the most
  recent miss (FG or non-technical FT); never null.
- `timeout_team_id` parsed from the description nickname (source
  teamId is 0 on timeout rows). Challenges do not decrement the
  timeout count; mandatory-timeout charging is an approximation.
- Substitutions: `sub_in_person_id`, `sub_out_person_id` (the source
  row names the player OUT; the incoming player is resolved by
  roster last-name match corroborated by the cdnnba split sub rows —
  see Lineups).
- `possession_id` the stitched possession this event belongs to
  (null for annotations' parents aside, period markers, and dead-ball
  team rebounds outside a possession).
- Shot location: `shot_x_legacy`, `shot_y_legacy`, `shot_distance_ft`
  carried RAW from the source (xLegacy/yLegacy). No coordinate
  transform has been applied or verified; per trap T-17 do not build
  on a transform until one is verified against shotdetail.
- `time_actual_utc` real-world UTC timestamp joined from the cdnnba
  twin on (game_id, action_number), per-game gated at >=95% match
  (achieved match ~99.5% where present). Present for all games except
  25 of 85 in the 2025-26 playoffs, whose cdnnba file is incomplete
  (see Gaps). NOT monotonic in stream order (~16% of adjacent pairs
  decrease); sequence by `event_seq`, never by this column.

### possessions/ (hive parquet: season=/season_type=/data.parquet)

One row per stitched possession. `possession_id` = game_id*1000 +
seq; `poss_seq` is the per-game order. Offense/defense team ids,
start/end period + clock, `duration_seconds`, `start_abs` (seconds
from tip at start).

- `poss_points` in {0,1,2,3,4} (capped); `poss_points_exact` is the
  uncapped value (max observed 7, e.g. a 4-point play plus technical
  points inside one possession). Offensive rebounds and free throws
  are grouped inside the parent possession.
- `end_reason`: FG_MAKE, FG_MAKE_AND1, FT_MAKE, DEF_REB, TURNOVER,
  PERIOD_END, GAME_END, IMPLICIT_CHANGE (stitcher fallback when the
  offense changes without a recognized ending event; 0.46% of
  possessions in 2025-26 — validator WARN threshold, not a failure).
- `started_by`: how the possession opened (make, defensive rebound,
  turnover, period start, inbound after FT sequence, etc.).
- State snapshot at possession start (from the post-state of the
  preceding event): `score_home_start`, `score_away_start`,
  `team_fouls_period_offense`, `team_fouls_period_defense` (penalty
  counter, see T-11), `offense_in_bonus` (defense penalty fouls >= 4
  in the period, i.e. the next foul is the 5th; or >= 1 defense foul
  committed inside the final 2:00, i.e. the next is its 2nd there),
  `timeouts_remaining_offense/defense` (7 minus charged regular
  timeouts; approximation per above).
- Lineups: `home_on_court`, `away_on_court` (lists of 5 player ids),
  `starters_on_court_home/away` (count of the game's starters among
  the five), `lineup_resolved` (both fives have exactly 5 players).
  Resolved rate: 99.07% (2025-26), 99.29% (2022-23). Filter on this
  flag for lineup-dependent features.
- Internal stitcher columns retained for audit: `points` (same as
  poss_points_exact), `pending_rebound`, `awaiting`, `first_idx`,
  `last_idx`, `n_events`.

### games.parquet (5,541 rows)

One row per game: the 5,255 core games plus 286 holdout games.
Identifiers, date (from the independent ESPN index match), home/away
teams, finals, `final_score_source` (score_columns |
stitched_tolerance_espn | ramirobentes_pbp), ESPN cross-check fields
(`espn_game_id`, `espn_final_home/away`, `score_match`), event and
possession counts, `n_periods`. Holdout rows have split = holdout
and source = ramirobentes. (A few duplicated final-score columns —
final_home_score vs final_home — survive from the build merges; they
agree; final_home/final_away are canonical.)

### team_game_stats.parquet (10,510 rows)

Per team-game aggregates from the stitched possessions and events:
possessions, points for/against, FGA/FGM/3PA/FTA/FTM, TOV, OREB/DREB,
and derived ORtg, DRtg, pace (per 48 min), 3PA rate, FT rate, TOV
rate, OREB rate. The two team-0 stitcher artifacts in the pre-fix
build are gone in the final build (zero team-0 possessions).

### pretip_fundamentals.parquet (10,510 rows)

Per team-game pre-tip features, frozen before tipoff (strictly prior
games only; zero lookahead): rolling prior-10 and expanding means of
ORtg, DRtg, pace, 3PA rate, FT rate, TOV rate, OREB rate;
`prior_games_used`; `days_rest` (calendar days between games minus
1), `is_back_to_back`; `is_home`. History carries across season
boundaries within the dataset; the earliest 2022-23 games have thin
priors (prior_games_used says how thin). Playoff games use the same
rolling history (regular season included, as it precedes them).

### player_impact_priors.parquet (5,734 rows)

Player impact priors from the sportsdataverse `nba_player_impact`
release (RAPM family: o_rapm/d_rapm/rapm, adj_rapm, SPM, BPM,
obpm/dbpm, WAR, boban projections). JOIN RULE (anti-lookahead):
games in season S join the ratings computed from season S-1
(`prior_season`); playoff games in S join S regular-season ratings.
Multi-stint players keep their highest-minutes stint. Rookies and
players absent in the prior season have no row — that absence is the
documented gap, not an imputation.

### stints/ — QUARANTINED (moved to quarantine/ramirobentes_stints/)

The ramirobentes `lineup_stats` table (321,604 rows, 2022-23 through
2025-26, regular season + playoffs), plus the 2026-27 holdout stint
table (19,594 rows), was moved out of `stints/` on 2026-11-29 per
RUL-20261129-nba-data-layer-conformity item 5. DO NOT INGEST for
Phase 2 rotation modeling (or any modeling): the source's attached
lineups FAILED adjudication against the raw cdnnba feed
(possession-level five agreement only ~14-17%; on game 22500001 its
fives contradict the raw cdnnba split substitution rows from the
first substitution window while ours match exactly). A stint table
built on corrupted lineup attachment has corrupted stints. The
tables are retained under `quarantine/ramirobentes_stints/` for
audit only (see the README there). Phase 2 stints will be generated
from our own verified lineup table (the `possessions/`
home_on_court/away_on_court snapshots, 99.07%/99.29% resolved,
cdnnba-corroborated). `build_scripts/bank_supplements.py` still
writes this source to the old `stints/` path if re-run; do not
re-run it without redirecting its output to the quarantine.

### holdout/ramirobentes/ (untouched)

2026-27 regular season YTD from ramirobentes/nba_data (daily-updated
upstream; this is the frozen 2026-11-29 copy): pbp 147,543 rows,
possessions 56,953, lineup_stats 19,594; 286 games, 2026-10-20 to
2026-11-28. Its pbp is a harmonized cross-feed merge (a processed
derivative, NOT raw playbyplayv3): holdout grading must treat it as
its own dialect. No pre-tip fundamentals were computed for holdout
games (features can be derived at grading time from the banked
tables plus core history; nothing was fit to this data).
`holdout_manifest.json` records provenance. The repo carries no
2026-27 playoffs files yet (the season has not reached them).

CONFORMITY AMENDMENT (RUL-20261129 §4, applied 2026-11-29): the
holdout's attached lineups are STRIPPED — `lineup_home/lineup_away`
removed from `pbp_regular_2027.parquet`, `lineup_team/lineup_opp`
removed from `possessions_regular_2027.parquet` (verified on disk:
zero lineup columns in either file), and its `lineup_stats` table
moved to the quarantine above. The holdout is approved for
LINEUP-NEUTRAL macro game-state calibration only (score, clock,
possession, bonus, timeouts, pre-tip priors); never pass
ramirobentes lineup columns into `starters_on_court` on holdout.
Unstripped originals remain in `raw/ramirobentes/` for audit. The
dialect-adapter validation guard (§4 Job 1) was run on 2025-26 with
anchor alignment (see Conformity amendments below): points agree
99.14% but score (94.69%), duration (66.31% within 0.5s) and derived
bonus state (97.40%) fall below the ruling's 99.0% bar, so holdout
discrepancies must NOT be attributed purely to model drift.

## Conformity amendments (RUL-20261129-nba-data-layer-conformity, 2026-11-29)

Full per-item evidence: `CONFORMITY_STATUS.md` in this directory.

- Validator (22 checks, post-fix runs in `raw/validate_*_postfix.json`):
  FAIL = 0 on 7 of 8 splits. The two pre-fix FAILs are cured
  (2023-24 RS C-12 rebound classification; 2023-24 PO C-18 team-0
  shot-clock turnover). Sole remaining FAIL: 2025-26 playoffs C-05,
  lineup resolution 92.88% vs the 95% gate — 1,082 of the 1,170
  unresolved possessions sit in the 25 playoff games the cdnnba
  source file does not cover (owner-accepted gap: name-match-only
  sub resolution there); covered games resolve at 99.24%.
- `offense_in_bonus` now encodes BOTH triggers, verified against an
  independent event-stream reconstruction (Part B census after the
  fix: zero disagreements on all 1,045,567 possessions):
  defense penalty fouls entering >= 4 (>= 3 in OT), OR final-2:00
  trigger (entering `penalty_fouls_last_2min_defense` >= 1 with
  start clock <= 120s). New columns
  `penalty_fouls_last_2min_offense/defense` are materialized.
  Empirical Part A rates confirm the mechanism (regulation, >2:00,
  entering count 4: 93.5% of common fouls drew bonus FTs; inside
  2:00 with entering last-2:00 count >= 1: ~100%).
- `timeouts_remaining_offense/defense` are rule-exact (superseding
  the "approximation" wording in the possessions section): 7 per
  game, capped at 4 entering Q4, capped at 2 at/inside Q4 3:00,
  2 per OT period. Verified by the zero-disagreement Part B census,
  a global cap census on all 8 splits (max values exactly 4 / 2 / 2
  in the three regimes), and a logged 10-game spot-check against raw
  PBP timeout counts (0 mismatches; `raw/conformity_timeout_spotcheck.json`).
- Player impact priors: leak check passed. `player_impact_priors`
  is built only from prior-season published ratings (RS of S joins
  S-1; PO of S joins S regular season); the only minutes involved
  are prior-season minutes (stint selection). No realized in-game
  minutes from any target game or season enter the table, and no
  downstream aggregate consumes it yet.
- New materialized columns: `is_heave` on events and possessions
  (feed-native heave markers plus the equivalence rule
  clock <= 3s and distance >= 40 ft; 2,944 heave events total,
  1,126 in 2025-26 RS including the 1,094 feed-native rows), and
  `shot_clock_rem` on events (deterministic reconstruction: 24s on
  new possession, 14s on offensive rebound, reset to 14s on a
  non-shooting foul when below 14; bounded [0, 24], no NaNs — an
  approximation from whole-second clocks, not a feed measurement).
- Post-FT possession retention in the stitcher is decoupled from
  the `ft_kind` and-1/single conflation: retention keys on the
  foul-derived kinds (technical handled separately; flagrant /
  clear_path retain) and on the rebound stream after a missed final
  FT. The conflation can affect only an `end_reason` label in a
  rare corner, never retention.
- The 80 off-by-one team-games are audited benign
  (`raw/conformity_offby1_audit.json`): all 80 diffs are exactly +1
  (stitched stream one point above the stored final, the signature
  of single-point feed score revisions), spread over all four
  seasons and 29 of 30 teams, and no possession anywhere carries
  negative points (max `poss_points_exact` 7, on 11 possessions,
  reachable via flagrant/retained-possession sequences).
- KNOWN GAP (Dec 1 work, not yet built): the Stage 0 home-feed
  ingest (`../homefeed/ingest_server.py`) does NOT archive the raw
  forwarded payload. It verifies the HMAC over the raw body, parses
  it, and appends only the validated, parsed play rows to
  `nba_homefeed_events.jsonl`; rejected plays are dropped with only
  an error string returned to the sender, and no raw cdn.nba.com
  JSON is retained. RUL-20261129 §4 Job 2 requires archiving the raw
  daily cdn.nba.com JSONs (first-party witness tape); that archiver
  is Dec 1 work.

## Sources

| Source | What | License/terms |
|---|---|---|
| shufinskiy/nba_data (GitHub) | PRIMARY. nbastatsv3 + cdnnba + shotdetail CSVs, 2022-23..2025-26 reg+PO; full 7-family archive inventory in raw/ | Apache-2.0 |
| ESPN site API (site.api.espn.com) | Independent cross-check: game dates + finals for all 5,255 games; box scores for foul tests and the 3-game spot-check | Public API; UA without "@" per ESPN quirk |
| sportsdataverse-data (GitHub release nba_player_impact) | Player impact priors 2021-22..2025-26 | Public release |
| ramirobentes/nba_data (GitHub Releases, via nbadatar) | Supplement: possessions (3rd segmentation reference), lineup_stats (stints), 2026-27 holdout tables | NO license file in the data repo — internal research use only |
| hoopR (sportsdataverse) | 2022-23 PBP spot reference only (its 2023 file is incomplete: 1,176 games through 2023-04-02) | Public |
| stats.nba.com | NOT reachable from this VM. One bounded header test with the full Chrome-style recipe from TeddyMc/SportsModels.Basketball (scoreboardv3, 2026-11-28): timed out (HTTP 000, curl exit 28, 30s), the expected outcome for cloud egress per the Engelmann guide. No retries were made. GameRotation corroboration is therefore unavailable; cdnnba fills that role. | — |

## Verification (all run 2026-11-29 on the final build)

- Game counts: exactly 1,230 regular-season games per season in the
  source and the build; playoffs 84/82/84/85. Every one of the 5,255
  games matched an ESPN record on date + teams + final score
  (`score_match_all_matched = true`).
- Points reconciliation: stitched possession points + orphan
  technical-FT points vs final score, per team-game: 10,430 of
  10,510 exact, 80 off by exactly 1, none off by >= 2. The +-1 tail
  matches the feed's own score-correction magnitude (trap T-09).
- Parser validator (`validate_possessions.py`, checks C-01..C-18,
  R-01..R-03): **FAIL = 0 on both gated seasons** (2025-26 and
  2022-23 regular season). WARN = 4 in each, all documented feed
  properties: C-08 (24 resp. 14 game-teams explained by feed
  corrections, 0 unexplained), C-09 (532 resp. 417 running-score
  decreases = corrections), C-10 (IMPLICIT_CHANGE share 0.46% /
  0.36%), C-16 (clock increases on 0.57% / 0.49% of non-sub rows —
  source rows are not strictly chronological around stoppages).
- Segmentation vs cdnnba possession field (validator C-17):
  boundary-adjusted action agreement **99.50%** (2025-26) / **99.51%**
  (2022-23); mean per-game possession-count diff 1.49 / 1.42. The
  naive (unadjusted) agreement is ~82% because the CDN field is
  POST-action on change-of-possession rows.
- Segmentation vs ramirobentes possessions (third reference):
  season totals differ by -0.58% / -0.48% / -0.43% / -0.26%
  (regular seasons, ours lower) and within +-0.4% in playoffs except
  2024-25, where their file carries 83 games to our 84. Per-game
  (2025-26): mean |diff| 1.28, 291 games exact, 1,074 of 1,230
  within +-2, max 6. Diagnosis of the largest disagreements: they
  close some possessions at team offensive rebounds (their type_end
  includes "TEAM offensive REBOUND" rows) where we continue the
  possession — a definitional difference, not an error on either
  side. Full detail: reconciliation_ramirobentes.json.
- Lineups vs ramirobentes: starting fives agree **99.84%**
  (2,456/2,460 team-games, both verified seasons). Possession-level
  five agreement as paired is only ~14-17%, and adjudication on
  game 22500001 (2025-26 opener) shows the divergence is THEIR
  attachment, not ours: from the first substitution window their
  fives contradict the raw cdnnba split sub rows, while our
  reconstruction matches those rows exactly (e.g. CDN: Holmgren out
  at 3:26 Q1 for Caruso; ours identical; theirs had a non-starter
  in Holmgren's spot from the game's second possession). Do not use
  their event/possession lineups as a correction source; ours stand
  on the cdnnba corroboration. Their stints table inherits this
  caveat (above).
- Spot-check, 3 games end-to-end vs ESPN box scores
  (spotcheck.json): 2022-23 opener (BOS/PHI), 2023-24 Finals G1,
  first 2025-26 OT game. FGA/3PA/FTA/OREB/DREB exact or off by 1 in
  every team-game; turnovers off by +1/+2 in three team-games (ESPN
  appears to exclude some team turnovers our census counts).
  Stitched possessions run 2-5 per team above the standard
  box-formula estimate, as expected (the formula is an estimator;
  stitched counts include end-of-period holds).
- T-11 team-foul settlement (the checklist's specified test, plus a
  decisive second test): (a) Box-score test — ESPN team PF totals
  vs raw subtype counts on 48 regular-season team-games: the
  INCLUSIVE set (penalty set + offensive/charge/double_personal)
  matches almost exactly (mean |diff| 0.06, exact in 45/48); the
  penalty set undercounts by ~2.1. (b) FT-boundary test — ~28,581
  common fouls with clock > 2:00 across 2022-23 + 2025-26: under the
  PENALTY set, the rate at which a common foul drew bonus FTs steps
  cleanly from ~1-6% at counts 0-3 to 98% at count 4 (the rulebook
  boundary); under the inclusive set the step smears (66-72% at 4).
  The tests measure two different quantities: ESPN's PF column
  counts every personal foul; the bonus mechanism counts penalty
  fouls only. DECISION: `team_fouls_period_*` stores the PENALTY
  counter (its consumer is offense_in_bonus; validator C-15's
  implication holds with 0 violations). The box-PF quantity is fully
  reproducible from the events table's foul_kind census. Raw results:
  raw/t11_box_comparison.json.

## Trap checklist status (SportsModels.Basketball catalogue, design-only adoption; our implementation is original)

- T-01 auxiliary block/steal rows: handled — typed as annotations
  via the empty actionType + shared actionNumber pattern; validator
  C-01/R-01 PASS with exact count parity (32,622 in 2025-26).
- T-02 team heaves: handled — 2025-26-only actionType "Heave"
  (1,094 rows; zero in earlier seasons). Rows carry teamId 0, blank
  tricode, shotDistance placeholder 0, blank shotResult. Typed as
  team-credited FG misses (C-04 requires FG typing; reconciliation
  proves no made heave hides in them), 2PT/3PT split from the legacy
  coordinates (>= 23.75 ft = 3PT), team resolved from the uppercase
  nickname prefixing the description; the one row whose description
  is the subtype text (game 22500119) resolved via its location
  (h/v) through the game's home/away tricodes. Outcome is genuinely
  unresolved in the source; treat as a missed attempt.
- T-03 non-unique action numbers: handled — identity is
  (gameId, actionId), verified unique with zero exact duplicate
  rows (C-02/C-03 PASS).
- T-04 same-clock substitution batches: handled — subs applied as
  same-clock batches; within a batch, pairing of ins/outs is
  arbitrary but net membership is exact. 16,972 batches of >= 2 in
  2025-26, max batch 10 (C-05 detail).
- T-05/T-16 rebound credit and OREB/DREB derivation: handled —
  subtype is mostly "Unknown" in v3, so class is derived (see
  events/); C-12 PASS, zero null classifications.
- T-07 free-throw numbering: handled — k of n parsed from subtype;
  1,084 unnumbered FTs in 2025-26, every one a technical (C-06 PASS).
- T-08 orphan technical points: handled — technical FTs never
  open/close a possession; points by the non-possessing team are
  counted as orphans and reconciled in C-08 (993 unattached FTs in
  2025-26, all technical; C-07 PASS).
- T-09 running-score corrections: handled — forward-fill within
  game only; decreases counted, never repaired (C-09 WARN by
  design). Two games have defective source score columns (see
  Gaps); their finals come from ESPN and are flagged.
- T-10 violations/goaltending: handled — violation rows carry no
  points; goaltending points come from the made shot only (C-13
  PASS).
- T-11 team-foul convention: SETTLED — see Verification. Penalty
  counter stored; box-PF reproducible from events.
- T-14 timeout attribution: handled — team parsed from nickname;
  13,606 timeout rows in 2025-26, 0 unattributed (C-14 PASS).
  Mandatory-timeout charging remains an approximation.
- T-15 ordering/implicit endings: measured — IMPLICIT_CHANGE 0.46%,
  clock increases 0.57% (C-10/C-16 WARN, documented feed properties;
  the stitcher processes stream order and clamps durations at 0).
- T-17 shot coordinates: gap by design — xLegacy/yLegacy carried
  raw; no transform verified, none applied.
- T-18 team-0 guard: handled — core events with team 0 never
  open/close a possession (the "Excess Timeout Turnover" in game
  22200323 is resolved to its team from the preceding technical
  foul row; its phantom possession is gone). C-18 PASS: zero team-0
  possessions and zero team-0 core events in the final build.
- L-1 lineup method: DIVERGENCE, documented. The checklist's target
  is box-seeded Q1 starters + forward replay. What shipped:
  per-period starter inference + clock-ordered sub application,
  with cdnnba split sub rows corroborating every sub-in (the CDN
  feed names both players explicitly). Measured result beats the
  checklist's own gate: lineup_resolved 99.07% / 99.29% vs the 95%
  bar, sub-in unresolved share 0.23% / 0.15% (was 79.9% resolved /
  5.7% unresolved before the CDN corroboration). Starting fives
  independently agree with ramirobentes at 99.84%. Box seeding
  remains the fallback if a future season's CDN twin is missing.
- L-3 (CDN corroboration): adopted as above. GameRotation (the
  Engelmann guide's corroboration source) is unreachable from this
  VM; cdnnba fills the role.

## Full shufinskiy inventory (owner direction: download everything)

All seven families, regular season + playoffs, every season carried:
**276 NBA archives, 1.06 GB compressed, every archive verified
openable** (tar listing), row counts sampled per family. 242 WNBA
entries in the repo index were excluded and are NOT downloaded.
Manifest: raw/shufinskiy/inventory_manifest.json. Extracted on disk:
the training-window core (nbastatsv3, cdnnba, shotdetail 2022-23..
2025-26); everything else stays as tar.xz.

| Family | Archives | Coverage | Registered use |
|---|---|---|---|
| nbastatsv3 | 60 | 1996-97..2025-26 + PO | Training core (2022-23..2025-26); older seasons = rate-prior history |
| cdnnba | 12 | 2020-21..2025-26 + PO | Sub corroboration, timeActual, possession reference; older = history |
| shotdetail | 60 | 1996-97..2025-26 + PO | Shot-location source when T-17 is resolved (v3 already carries raw coords) |
| matchups | 18 | 2017-18..2025-26 + PO | Defensive matchup features (not yet joined) |
| nbastats (v2) | 58 | 1996-97..2025-26 + PO | Long-history backtests; v2/v3 reconciliation |
| pbpstats | 50 | 2000-01..2025-26 + PO | Independent possession segmentation cross-check (not yet run against ours) |
| datanba | 18 | 2016-17..2025-26 + PO | Long-history backtests |

Sample row counts (one regular-season file per family, from the
manifest): cdnnba_2023 674,937; datanba_2020 512,581;
matchups_2021 229,901; nbastats_2010 550,989; nbastatsv3_2011
465,450; pbpstats_2012 1,785,882; shotdetail_2011 161,205.

Total footprint of this data directory: ~2.6 GB (raw inventory and
extracted CSVs ~2.5 GB; built parquet ~135 MB).

## Gaps and defects (stated plainly)

1. **Play-in games are absent** from the source: exactly 6 per
   season (24 total) exist in the ESPN index but in neither the
   regular-season (002-prefix) nor playoff (004-prefix) files.
   Training and OOS sets simply do not contain them.
2. **Clock precision**: source clocks carry hundredths formatting
   but only ~9.3% of rows record nonzero tenths; the rest are whole
   seconds. There is no sub-second truth to recover; clock_tenths
   is "tenths where recorded", not uniform precision.
3. **cdnnba_po_2025 is incomplete**: 60 of 85 playoff games (the
   missing 25 are the later rounds). Consequences: time_actual_utc
   is null for those 25 games, and their sub-ins rely on name
   matching alone (lineup resolution there is in the unresolved
   tail). The v3 backbone for those games is complete.
4. **Two games have defective source score columns.**
   22301202 (2023-24): columns end 119-112; the event stream and
   ESPN agree the final was 122-112. 22500232 (2025-26): columns
   freeze at 60-55 mid-game (impossible final); finals stored from
   ESPN (123-112), flagged via final_score_source =
   stitched_tolerance_espn, and the running-score columns after the
   freeze in that game's events are wrong (single-game defect).
5. **2026-27 is not in shufinskiy** (monthly in-season updates) —
   the holdout is ramirobentes-sourced instead, with the dialect
   caveat above. No same-schema (raw v3) 2026-27 event set exists
   in this delivery; the ESPN route remains available as a future
   same-schema alternative (build script written, not run).
6. **stats.nba.com unreachable from this VM** (one bounded header
   test, timeout — see Sources). No direct-API route exists from
   here; GameRotation corroboration unavailable.
7. **And-1 conflation and missing FT-to-foul linkage** (see
   events/): ft_kind cannot separate true and-1s from single
   standard FTs, and FT rows do not identify their parent foul.
   Next schema revision should add both.
8. **Timeouts remaining is an approximation**: charged-timeout
   counting by nickname parse; challenges excluded (correct), but
   mandatory (official's) timeouts are charged by heuristic.
9. **Live-ball turnover definition is ours** (Bad Pass + Lost Ball
   only), documented rather than source-given; out-of-bounds
   variants of those types are classified dead-ball.
10. **Between-period substitutions are not reliably recorded in
    v3**; the per-period starter inference + CDN corroboration
    absorbs this (residual = the ~0.8% unresolved tail).
11. **ramirobentes caveats**: no license file (internal research
    use); its 2024-25 playoffs file is missing one game (83 vs 84);
    its attached lineups fail adjudication against the raw CDN feed
    (see Verification) — counts and stints are usable with the
    stated caveats, lineups are not a correction source.
12. **hoopR 2022-23 file is incomplete** (1,176 games, through
    2023-04-02) — used for nothing load-bearing.
13. **Impact priors**: prior-season join only; rookies/returnees
    absent by design; the file also contains a "2021-22 playoffs"
    rating block (used for 2022-23 playoff priors per the join
    rule) — filter on applies_to_season_type.
14. **Pre-tip fundamentals for the earliest 2022-23 games** rest on
    few prior games (prior_games_used < 10 for the first ~2 weeks);
    no earlier-season history was admitted (strict 2022-23 cutoff).

## Build provenance

Build scripts live in build_scripts/ (build_core.py,
build_games_fundamentals.py, build_impact_priors.py,
enrich_events.py, bank_supplements.py, reconcile_ramirobentes.py,
spotcheck.py, download_full_inventory.py). QC and validation
artifacts: qc_core_<season>.json, verification.json,
cdnnba_crosscheck.json, spotcheck.json,
reconciliation_ramirobentes.json, raw/validate_<season>.json,
raw/t11_box_comparison.json, TRAP_CHECKLIST.md +
validate_possessions.py (validator, delivered by the parent lane).

## Owner-accepted gaps (Luc, Nov 29, 2026)
The following known gaps are ALLOWABLE and must not block the engine build or any downstream lane: play-in games absent from sources (6/season); cdnnba_po_2025 covering 60/85 playoff games (25 games carry null time_actual_utc); the two defective source score columns (22301202, 22500232 — ESPN finals stored, flagged); clock precision limited to whole seconds on ~91% of rows; and-1/single-FT conflation in ft_kind. They are documented properties of the data, not defects to fix before proceeding.
