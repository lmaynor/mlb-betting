# CBB Phase 1 — Data Layer Report (MOD-06)

*Built Nov 29, 2026, on Luc's direction ("CBB should also have a model").
Source decision was already made Nov 27, 2026 (named-repos eval): the
historic play-by-play source Luc found is **sportsdataverse** — its
NCAAB play-by-play, box scores, and schedules back to 2003. This phase
banks the data layer the model stands on. Phase 2 (model v1 + verdict)
follows in CBB-MODEL-V1.md.*

## What is banked (~/workspace/beezy/cbb/)

- **Raw** (`raw/`, SHA-256 manifest with retrieval timestamps):
  sportsdataverse-data release files via the pinned loader package
  sportsdataverse==0.2.0b1 — play-by-play, player box, team box, schedule
  for seasons 2021-22 through 2025-26 complete, plus 2026-27 in progress
  (through Nov 28, 2026). 24 files, all hashed; upstream rebuilds nightly,
  so the manifest pins exactly these bytes.
- **Games** (`data/games.parquet`): 37,179 scheduled games, 32,619
  completed, with neutral-site and conference flags, ESPN team/conference
  ids, final scores.
- **Possessions** (`data/possessions/`): 4,454,203 possessions segmented
  from play-by-play, per-possession outcomes and component counts.
- **Team game logs** (`data/team_game_logs.parquet`): 65,180 team-games
  with possessions (PBP-counted for 98%+ of rows, box-formula for the
  rest, source flagged per row), points per possession, and the four
  factors in both directions.
- **Player game logs** (`data/player_game_logs.parquet`): 1,040,861
  player-games keyed on ESPN athlete_id (props are out of scope for the
  v1 model; the logs are banked because the source supports IDs and a
  later phase will want them).
- **Validation** (`data/validation.json`): PBP covers 97.5–99.6% of
  completed games per season; box scores agree with schedule finals in
  100.0% of games; possession counts sit in a sane band (mean ≈ 69 per
  team-game, 0.1–0.35% outside [50, 95]) and track the box-score formula
  closely (median |difference| ≈ 1.1 possessions). Full field notes and
  the defect list are in `data/DATA_DICTIONARY.md`.

Defects found and written down rather than smoothed over: missed free
throws are mislabeled as makes in the source's type field (read from the
scoring flag instead); ESPN's display spread and win-probability fields
were dropped entirely (odds are never a model input); early-season PBP
running scores are noisy (box scores are authoritative and are what the
team logs use); ~360 D1 programs plus non-D1 opponents make up the
679–727 team ids per season.

## Grading benchmark inventory — the honest picture

What NCAAB closing-line history do we already bank?

- **BettingPros: props only, no game lines.** GCS holds
  `Odds/bettingpros_ncaab/{points,rebounds}/` — 934 daily parquets each,
  2021-11-01 → 2026-11-28 — but those are player-prop offers. Game lines
  exist only as the live `bettingpros_live/ncaab/game_lines_latest.json`
  snapshot: no history.
- **Action Network: a real but thin closing history.** GCS holds
  `Odds/actionnetwork_ncaab/gamelines/` — 683 daily files, 2024-11-01 →
  2026-11-28, per-book market rows (consensus + DraftKings, FanDuel,
  others, plus an 'open' book). Extracted and matched here
  (`benchmark/an_closes.parquet`, `an_matched.parquet`): **1,700 games
  with closing moneyline/spread/total matched to ESPN game ids (98.4%
  match rate)** — 771 in 2024-25, 756 in 2025-26, 173 in 2026-27 YTD,
  with opening lines for ~1,620 of them. That is roughly **12% of each
  season's games, skewed to marquee matchups** (the bank tracked ~7–19
  games a day out of 50–150 played).
- **2021-22 through 2023-24: nothing.** No banked closing lines exist for
  the first three seasons in the data layer. Those seasons can be graded
  on accuracy and calibration against outcomes only, not against the
  market.

Consequence for Phase 2, stated plainly: the market gate can only be run
where closes exist — the 2025-26 holdout grades against the AN-matched
subset (~756 games, marquee-skewed), and 2024-25 serves as the
development-season market check. The forward shadow must bank its own
closes from BestBook, which carries CBB — but see the gap noted in
CBB-MODEL-V1.md: the standing BestBook recorder does not currently
subscribe to CBB, so forward banking has not started yet.

## Registry

Registered as **MOD-06 | cbb-fundamental-model** in WORKSTREAMS.md.
