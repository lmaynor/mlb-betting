# NHL Shifts / TOI Pull — Coverage Report

Scope: the 163 distinct games behind the OPS-20 saves bank (410 bank rows, game dates
2026-11-02 → 2026-11-25), mapped to official NHL game IDs via the modeling-build1-cache
games_master (163/163 matched on date + away/home). No games outside the bank set were pulled.

## Route results

**Primary — NHL shiftcharts JSON** (`api.nhle.com/stats/rest/en/shiftcharts?cayenneExp=gameId=<id>`;
note the plain `?gameId=` form returns HTTP 400 "Missing gameId", the cayenneExp form is required):

- 163/163 games returned HTTP 200 — the API is reachable from this egress.
- 102 games carried data: 76,587 shift rows.
- **61 games returned HTTP 200 with total = 0 — the known empty-block trap. Empty-block rate on
  our game set: 61/163 = 37.4%** (the scan's 2025-26 sample said 38%; consistent). The empties are
  not random: they cluster in a solid block from Nov 12 (2026020299) through Nov 19 (2026020358),
  plus one game on Nov 24 (2026020385). An empty response here is a feed gap, never a real game.

**Fallback — official NHL HTML TOI reports** (`nhl.com/scores/htmlreports/20262027/{TH|TV}<game#>.HTM`):

- 122/122 reports fetched (61 games × home/visitor), all HTTP 200.
- Parsed 45,258 shift rows; **all 61 empty games recovered. Games still missing: none.**

## Final coverage

- **163/163 bank games have shift data** (102 JSON + 61 HTML), 121,845 shift rows total,
  ~38 players per game, in [shifts_all.parquet](sandbox://workspace/beezy/nhl-shifts/shifts_all.parquet)
  and [shifts_all.csv.gz](sandbox://workspace/beezy/nhl-shifts/shifts_all.csv.gz)
  (columns: game_id, player_id, player_name, team_abbr, period, shift_number, start/end, duration_sec, source).
- HTML parsing notes: OT shifts are labelled "OT" in the reports (mapped to period 4; shootout
  attempts are not listed and box TOI excludes them, so period < 5 is the TOI basis). HTML reports
  use full legal names (William Borgen) where the box masters use short forms (Will Borgen):
  21 player-games (394 rows) were resolved by last-name + first-initial match inside the game's
  roster; 0 rows remain unresolved.

## Goalie TOI validation (shifts vs official box)

Box reference: modeling-build1-cache goalie master (Nov 25 vintage). Full per-game detail in
[goalie_toi_summary.csv](sandbox://workspace/beezy/nhl-shifts/goalie_toi_summary.csv)
(starter flag, box TOI, shifts TOI, diff, >30s flag, last-shift period/end for pull/hook timing).

- 343 goalie-games actually played (326 starters + 17 relief appearances): **all 343 have shift data.**
  The other 309 box rows are dressed backups who never played (box TOI 0, no shifts — correct).
- **341 of 343 match box TOI exactly to the second; 342 of 343 are within 30s.**
- The single >30s flag: **Joey Daccord, 2026020399 (Nov 25, SEA)** — box 3,407s vs shifts 4,366s.
  This is a feed artifact in the JSON itself: Daccord's period 1 carries two overlapping rows
  (00:00–20:00 and 00:00–17:06). Dropping the duplicate partial row reconciles shifts TOI to the
  box exactly (3,407s). The row was left in the data and flagged here, not silently removed.
- Cross-vintage check: box TOI is identical between the Nov 14 (res07) and Nov 25 (cache) master
  vintages on all 190 overlapping goalie-games — unlike saves, TOI is not revised after the fact.
  Against the Nov 14 vintage, shifts TOI is exact on 189/190 and never off by more than 30s.
- Pull/hook signal for the Dec 3 saves build: 45 of 326 starters took their final shift ending
  before the end of period 3 (late pulls, hooks, empty-net finishes); 69 starters have OT shifts.
  Per-goalie last-shift period and end time are in the summary CSV.

## Files

- `shifts_all.parquet` / `shifts_all.csv.gz` — combined shift table (JSON + HTML, source column)
- `goalie_toi_summary.csv` — per bank game goalie TOI: shifts vs box, flags, pull/hook timing
- `raw_json/` (163 files), `raw_html/` (122 files) — untouched source pulls
- `fetch_log.csv`, `fetch_html_log.csv` — per-game fetch outcomes
- Scripts: `fetch_json.py`, `fetch_html.py`, `parse_json.py`, `parse_html.py`, `combine.py`,
  `fix_aliases.py`, `goalie_toi.py`
