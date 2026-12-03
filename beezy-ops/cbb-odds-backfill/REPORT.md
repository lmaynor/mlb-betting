# BNK-17 — CBB closing-odds backfill: source verdicts and pilot extraction

Dec 2, 2026. Owner question (12:23 CT): "Can we backfill CBB odds from betting pros or action network or something?" Answer: yes — the closes were already in our own bank. MOD-CBB-GL-v1 and the fleet backtest are now price-gradeable on both graded folds.

## Verdict first

**PRIMARY: BettingPros library v1 bank (already in our GCS bucket) — VALIDATED, extraction banked.** Per-book closing spread, total, and moneyline for 11,165 games across the two graded folds (88–89% of each fold), plus a Consensus row per game. The closing convention the backtest-prep lane flagged is confirmed: rows with `is_open=False` are per-book closing quotes (each carries its own `updated` stamp, minutes before tip); `is_open=True` rows are the openers. Extraction: `cbb_closing_lines_pilot.parquet` / `.csv` in this directory (135,974 game-book rows), joined to the games master `game_id` so the backtest joins directly.

**CROSS-CHECKS: Action Network web v2 scoreboard (validated, both folds) and j-ed35/cbb_model CSVs (validated, 2024-25 fold only).** Both agree with the library consensus at closing-line tolerance. AN-web is the second source for the 2025-26 fold; j-ed35 contains no true 2025-26 games (see below).

**BLOCKED / DEAD: SDQL (HTTP 500), SBR classic archive (connection dropped from this egress), garbage-time/CBB_Odds_DB (frozen Feb 2024), brockhutson pickles (2014–2019 only).** The old BNK-11 Action Network banked harvest covers only ~10–15% of slates and is superseded.

## Source-by-source

### 1. BettingPros library v1 bank — PRIMARY, validated
- Location: `gs://concrete-crow-445205-m4-mlb-data/Odds/bettingpros_ncaab_games/{moneyline,spread,total,team-total-points}/`, reader at `~/workspace/beezy/bettingpros-library-v1/` (BNK-13 drip banked it; CORE series, 2021-11-01 → 2026-11-26). Moneyline 633,685 rows, spread 630,536, total 597,914, team-total 733,308.
- This is the same BettingPros access the desk panel uses (`mlb_core.odds.bettingpros`, public /v3); the direct API was also validated end-to-end for NCAAB game lines (markets 224 ML / 225 total / 226 spread) but paginates at 10 offers/page — the bank is the practical route.
- Closing convention, verified three ways: (a) library DraftKings close for Clemson @ Florida State (2025-02-15) is −4.5 @ −112 stamped 16:44:38, byte-identical to a fresh live API pull of the same game, whose opener field reads −4.5 @ −110 created 2025-02-14 17:40 — exactly the library's `is_open=True` row; (b) the extracted Consensus rows match the independent API-pull consensus exactly on 58/58 comparable sample games, all three markets, max diff 0.0; (c) consensus closes agree with two independent sources (below).
- Labeling: `line_type = close` means each book's last quote before tip (per-line `updated` stamps in the bank prove it); the Consensus row is BettingPros' own consensus close.

### 2. Action Network web v2 scoreboard — cross-check, validated both folds
- `GET https://api.actionnetwork.com/web/v2/scoreboard/ncaab?date=YYYYMMDD&division=D1`, no key, browser UA + `Origin: https://www.actionnetwork.com`. Serves completed historical games with final lines under `game['markets']` (dict by book_id: 15 = consensus, 30 = open, 68/69 = real books), each market carrying outcome lists with explicit `side`, `value`, `odds`.
- The bockeljd/basement-bets script Luc found reads `game['odds']`, which is EMPTY in current responses — the script as-is stores nothing. Do not use it beyond the endpoint shape.
- Coverage probed Dec 2: 2025-02-15 → 146/146 games with markets; 2026-02-15 → 32/32; 2026-01-17 → 144/145 games, 127 with markets; 2025-12-10 → 29/38 (misses are non-D1-opponent games under the D1 filter).
- Agreement: vs j-ed35 on the full 2025-02-15 slate (81 joined games): totals exact 59%, within 0.5 on 88%, MAE 0.27, max 1.0; spreads exact 65%, within 0.5 on 94%. Vs BP on 2026-01-17 (Le Moyne @ Chicago State): spread and ML exact, total within 0.5.
- Parsing caveat: a game's spread outcome list can lead with an alternate line (Monmouth @ Towson 2025-02-15: first-listed home outcome −30.5; the true close is −8.5, confirmed by both BP consensus and j-ed35). Any AN-web consumer must select the main line, not the first outcome.

### 3. j-ed35/cbb_model CSVs — cross-check, 2024-25 fold only
- One spread + one total per game (team-perspective, dog positive), ~96% non-null, no book, no moneyline, no timestamp; their odds came via The Odds API (their pull, not ours; using the published CSV is fine).
- DEFECT (confirmed by the team-match adaptation lane and by date inspection): season labels run one season ahead of contents — the file labeled 2026 holds Nov 2024–Apr 2025 games (the 2024-25 fold); there is no file with true 2025-26 games. Join on teams + final scores, never on their labels.
- Agreement vs BP consensus on the 28 joined sample games of the 2024-25 fold: spread exact 71%, within 0.5 on 96%, MAE 0.16, max 1.0, zero disagreements over 1 pt; total exact 46%, within 0.5 on 89%, MAE 0.32, max 1.0. Conclusion: j-ed35's lines are closing lines (corroborated), single-line with no book attribution.

### 4. AN BNK-11 banked gamelines (old harvest) — fails coverage, superseded
9–20 events per date against 97–198 actual games (~10–15%, a featured subset). Where present, its consensus agrees with BP within 1.0 pt on 12/12 spot games. Spot corroboration only; the thinness was the old endpoint/pagination, not AN's data (source 2 is the same network through the current endpoint).

### 5. SDQL / sportsdatabase.com — blocked
The documented query endpoint returned HTTP 500 on two query forms. Not pursued; fallbacks validated.

### 6. SBR classic archive — blocked from this egress
`https://classic.sportsbookreview.com/betting-odds/ncaa-basketball/?date=YYYYMMDD` drops the connection from this VM's egress (curl rc=52, repeated). No workaround attempted per lane constraints. The brockhutson/CBB pickles are the same archive's raw pages for 2014–2019 (~517 KB HTML per date, per-book incl. Pinnacle/BetOnline/Bovada, opener columns) — right pattern, wrong era, unusable for the folds.

### 7. EvMo474/The-Odds-API-CBB-lines — forward bank recommendation (not a backfill source)
Per-game JSONs named by ESPN event id, each with a `closing` block: per-book spread + total for 9 books, a closing timestamp, and the final box score. Coverage is only 2026-11-01 → 2026-12-01 (live capture), so it does not touch the graded folds. Recommendation: adopt it as the forward CBB closing-line bank from Nov 2026 onward (daily pull of the published JSONs; public data, no Odds API key of ours). Its format is also the schema benchmark: the library extraction matches or exceeds it (per-book spread/total/ML plus odds and a Consensus row) except that BP stamps each line's `updated` time instead of one closing timestamp per game.

### 8. garbage-time/CBB_Odds_DB — dead end
SQLite frozen Feb 2024, built from live Odds API snapshots. Skipped per owner steer.

## Extraction (banked in this directory)

`cbb_closing_lines_pilot.parquet` + `.csv`: {date, game_id, season, game, home, away, book, source, spread_close, total_close, ml_home, ml_away, spread_odds_home, spread_odds_away, total_odds_over, total_odds_under, line_type}. `spread_close` is home-perspective. `line_type = close` throughout; `source = bettingpros_library`. 1,326 exact-duplicate book rows in the bank (mirrored feeds, e.g. BetMGM/PartyCasino) were deduped.

| Fold | Master games | With closes | Graded-frame matched | Consensus spread | Consensus total | Consensus ML |
|---|---|---|---|---|---|
| 2024-25 (season 2025) | 6,292 | 5,553 (88.3%) | 5,548 / 6,285 (88.3%) | 5,535 | 5,553 | 5,514 |
| 2025-26 (season 2026) | 6,300 | 5,612 (89.1%) | 5,612 / 6,298 (89.1%) | 5,612 | 5,610 | 5,607 |

Books: 11 in 2024-25 (BetMGM, BetRivers, Caesars, DraftKings, FanDuel, Hard Rock, PartyCasino, SugarHouse, bet365, theScore Bet, + Consensus); 19 in 2025-26 (adds Betr, Fanatics, Fliff, Kalshi, Novig, Polymarket, Polymarket US, ProphetX).

Join method: the bank's BP abbreviations differ from the games master's ESPN abbreviations for about a third of schools (COOK vs BCU, ARPB vs UAPB, TXAM vs TA&M). Pass 1 exact on normalized abbreviations; pass 2 derived a 65-entry BP→ESPN alias map from same-date pairs differing on exactly one side (unique both ways), iterated. 97.4% of library events resolved to a master game. The residue (~150 library events and ~590 master games per season) is mostly non-D1-opponent and unpriced small-school games — the same population AN-web's D1 filter misses. `extraction_stats.json` carries the counts and the alias map.

Validation sample: 60 games (30 per season, evenly spaced). BP join 58/60 (96.7%) per market on the API route; the two misses (High Point vs Furman 2025-11-03, Texas A&M vs Manhattan 2025-11-21) are name-matching edge cases on the API route, and 59/60 sample games are present in the banked extraction. Sanity on joined lines: home cover rate 0.500, over rate 0.483 (n=58).

## Coordination note for the backtest prep lane

Reconciles with `~/workspace/beezy/BACKTEST-PREP-2026-12-02.md` (CBB section): the prep lane's "extraction joins closes to the 14,163 graded games" item is DONE for the two graded folds — 11,160 of the 12,583 frame games in seasons 2025–2026 carry closes from the BettingPros library (this lane's table, `game_id`-keyed). The prep lane's caution about the closing convention is resolved: `is_open=False` = close (proof above). Per-source game coverage: BettingPros library = the 11,165 games in the table; AN-web = independent closes for both folds (full-slate capable, D1 filter, main-line selection caveat); j-ed35 = spread/total closes for the 2024-25 fold only. CBB price grading in the fleet backtest should run on the Consensus rows, with per-book rows available for book-specific work. Remaining CBB gaps the backtest inherits: ~11% of fold games have no close from any validated source; team-total prices exist in the bank (733,308 rows) but were not extracted (out of this lane's scope); no source yields a closing timestamp per game (BP gives per-line `updated` stamps instead).

## Team-match adaptation (companion lane, Dec 2)

Team-match adaptation (Torvik screener pasted by Luc, Dec 2): matcher extracted to `cbb-odds-backfill/team_match/cbb_team_match.py`; pick filters not adopted. Validated on j-ed35 vs Torvik CSVs + games master: D1 team names 0.0% naive to 100.0% assisted (both seasons, both references, fuzzy audit clean); games 0 naive to 95.3–95.5% via name-mapped fingerprint join (96.8–96.9% of master games covered). j-ed35 season labels run one season ahead of contents: the "2026" file holds 2024-25 games; no true 2025-26 data in j-ed35. Report: `cbb-odds-backfill/team_match/REPORT.md`. Note: this lane's library join used abbreviation matching (the bank carries no names); the name matcher is the tool for any future name-side joins (AN-web display names, j-ed35, Torvik).
