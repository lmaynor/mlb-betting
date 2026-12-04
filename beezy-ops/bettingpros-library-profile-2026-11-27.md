# BettingPros library profile — Nov 27, 2026

## Verdict up top

The library is real and it is big: **174,927 daily parquet files, 2.06 GB, 239 market folders across 7 sports**, in the bucket at `Odds/bettingpros_{sport}/` (props) and `Odds/bettingpros_{sport}_games/` (game markets). The BNK-13 backfill finished all 140,310 planned units on Nov 28 (state.json: status complete, 191,607 API requests) and wrote **20,875,690 rows** doing it. The daily banker is still writing: every in-season series is current through **2026-11-26**.

Most of it is good. The core prop and game-line series for NBA, NHL, NFL, and NCAAB are complete from their retention starts (fall 2021 for NBA/NFL/NCAAB, Oct 2022 for NHL) with one stable schema, zero nulls on the fields a backtest needs, stable player IDs, and file dates that match their contents in every sample checked. The earlier MOD-04 memo's inventory claims check out almost exactly (NBA core folders hold 1,423 files vs its "1,421"; NHL core 1,150 vs "1,148"; NFL core 993 vs "990"; the small differences are the extra forward-banked days since Nov 24).

The junk is specific, not general. **Half the backfill's units (70,300 of 140,310) are zero-row marker files** — most are honest "no games that day" markers, but four entire series are empty across their whole history (NFL first-team-penalty, shutout, special-teams-touchdown; NCAAF longest-field-goal), and a tail of novelty markets (coin toss, draft specials) holds almost nothing. The real hazards for anyone using this data are quieter: the early seasons' "consensus" rests on about three independent books, the `team` column is the player's *current* team rather than his team on the game date, NHL's puck line changes folder name mid-stream on Nov 18/19, and a handful of impossible odds (-10,000,000) sit in the files as feed glitches. Each is named with its fix below.

One framing correction to the Nov 25 memo: the backfill itself mostly wrote the *non-core* series. The core markets (NBA points/assists/rebounds/threes/combos, NHL goals/assists/points/saves/shots, NFL's main props, the big three game lines) were already banked by the daily crawl and appear in the plan only as a 35-day top-up. The library's depth is real either way, but credit is split between the backfill and the banker that preceded it.

## Footprint

| Sport | Files | Size | Series (folders) | Backfill rows written | Span |
|---|---|---|---|---|---|
| NBA | 59,854 | 787 MB | 53 (24 props + 29 games) | 10,366,473 | 2021-10-01 → 2026-11-26 |
| NFL | 60,877 | 609 MB | 99 (57 props + 42 games) | 1,962,415 | 2021-09-01 → 2026-11-26 |
| NHL | 14,036 | 217 MB | 12 (6 props + 6 games) | 843,156 | games 2021-01-01 →, props 2022-10-01 → 2026-11-26 |
| NCAAB | 10,252 | 142 MB | 11 | 4,965,164 | 2021-11-01 → 2026-11-26 |
| NCAAF | 19,056 | 186 MB | 42 | 1,635,358 | games 2022-09-01 →, props 2026 only |
| WNBA | 6,992 | 84 MB | 17 | 835,464 | games 2024-05-01 →, props 2025-05-01 → 2026-10-31 |
| UFC | 3,860 | 35 MB | 5 | 267,660 | 2022-01-01 → 2026-11-26 |
| **Total** | **174,927** | **2,060 MB** | **239** | **20,875,690** | |

Rows above are the backfill ledger's count for its own units. The pre-banked core history adds several million more rows on top (NBA points alone runs ~650–6,200 rows/day across 1,423 days, growing with the book panel). Of the 239 folders, 189 are backfill series; the other 50 are 49 draft-special folders (11 NBA + 38 NFL, 8 marker files each, Nov 19–26 — the daily banker's forward placeholders, not backfill output) and one legacy folder, NHL games `spread` (see the puck-line fix below). The `bettingpros_{sport}_futures` prefixes and the frozen MLB wide bank sit outside this profile: futures hold no historical prices by design (weekly snapshots only, starting Nov 2026), and MLB was excluded from the backfill (0 units).

## How this was verified

Three independent passes, all read-only: (1) the backfill's own ledgers (`plan_units.jsonl` / `progress.jsonl` in `~/workspace/beezy/bnk13-backfill/`, plus a copy under `Odds/bettingpros_library_backfill/`), which record rows and status for every one of the 140,310 units; (2) a full bucket enumeration of all 239 folders (file counts, bytes, filename date ranges), cross-checked against the ledger — bucket and ledger agree everywhere except the NHL puck-line naming split described below; (3) 76 sampled parquet files across series and eras (first season / middle / Nov 2026), read in full for schema, nulls, book panels, odds and line ranges, duplicates, and internal date consistency. The 44 entries in `errors.jsonl` (proxy timeouts during the crawl) did not leave holes: every planned unit has a banked file, and the ledger's plan/progress key sets match exactly.

## Coverage

- **No missing files.** Every planned (sport, market, date) unit exists in the bucket. Within the core series, filename dates form a continuous run from the retention start to Nov 26, 2026; the only long gaps are offseasons (longest missing run: 92 days NBA/NHL, 184 days NFL/NCAAB — the summer gap).
- **Markers are mostly honest.** A zero-row file means BettingPros posted nothing that day. Dates where *every* series of a sport is a marker are no-game days (267 NBA dates, 639 NFL dates — the NFL plan deliberately included non-game days). The marker share that matters is markers on dates when the sport did play; those are concentrated in the novelty and leader markets listed under Junk/Fix.
- **Coverage of game dates** (share of a sport's active dates with actual rows): core game lines and core props sit at or near 100% (WNBA games and UFC are exactly 100% of their event dates). The thin tail: NBA first-to-75-points 34.5%, NFL leader props (most-passing-yards etc.) ~50–56%, NFL weekly-fantasy-points 44%, NCAAF second-half/result markets ~42–50%.
- **Duplicates:** none at file level (one object per date per folder, by construction), and exactly 1 duplicated row found across the 76 sampled files. Internal `date` values matched the filename date in every non-empty sample — no misdated files.

## Data quality

- **Schema is stable.** Exactly two schemas exist: props (24 columns: date, sport, market, market_id, event_id, scheduled, season_type, event_status, away, home, player_id, player, team, position, line, side, book_id, book, book_kind, odds, is_main, is_best, is_open, updated) and games (the same minus sport/player/team/position/side, 18 columns). No drift between 2021 files and 2026 files, and zero-row markers carry the full schema, so readers never hit a shape change.
- **Nulls are a non-issue on the fields that matter.** In every non-empty sample, null rates were 0.0% for player_id, player, line (props), odds, book, and event_id. Two designed exceptions: `is_main`/`is_best` are null on all `book_kind='open'` rows (the opening-price snapshots, ~6% of rows), and the games `line` for moneyline is a placeholder — 1.0 in NBA/NHL files, NaN in NCAAB/NCAAF files. Ignore `line` for moneyline.
- **Odds are American integers everywhere**, all eras, no format mixing. Ranges are sane with one exception: 13 rows in a single NCAAB moneyline file (2026-11-03) carry odds of -10,000,000 and -200,000 from Betr and Hard Rock — feed glitches, not prices. Genuine extremes exist and should be kept (NCAAF moneyline -50,000 on a mismatch game). Rule: drop rows with odds below -100,000.
- **Player identity is stable; team is not point-in-time.** player_id is constant across eras (Connor McDavid 16664 in both Jan 2023 and Nov 2026; Stephen Curry 2135 in 2021). But `team` shows the player's *current* team: Kevin Durant's rows for a Nov 2021 Nets game carry team=HOU. Never use `team` (or the name string — it carries suffixes, e.g. "Patrick Mahomes II") for point-in-time joins; join on player_id.
- **The book panel grows by era, and early "consensus" is thin.** NBA points books: 5 listed in fall 2021 (BetMGM, BetRivers, PartyCasino, SugarHouse, Consensus) — but PartyCasino is a BetMGM skin and SugarHouse a BetRivers skin, so the 2021–22 panel is effectively **three independent books plus consensus**. By Jan 2023 it is 8 (DraftKings, FanDuel, Caesars added), by Nov 2024 it is 10 (PrizePicks, Underdog, theScore Bet), and by Nov 2026 it is 19, now including DFS (PrizePicks, Underdog, Sleeper) and exchanges (Kalshi, Novig, ProphetX) under their own `book_kind` values (`dfs`, `exchange`). NHL early panels are thinner still: NHL goals in Nov 2022 has 2 books, saves 3. Any depth gate must count independent books, era by era, and must separate `book_kind` — a 2026 "consensus" built partly from exchange and DFS prices is not the same object as the 2023 one.
- **Each file is one day's full panel**, including a Consensus row per player/market/side (~6% of rows) and an opening snapshot row per book (`book_kind='open'`). Panel builders must filter `book_kind` deliberately or they will double-count opens as books.

## Freshness

The daily banker is alive. Every in-season series' last file is **2026-11-26** (yesterday), including 8 files per core series past the backfill's Nov 18 plan end. The only folders without a forward tail are WNBA (all end 2026-10-31 — its season is over; complete, not stale) and NHL games `spread` (ends 2026-11-18 — that is the puck-line rename below, not a stall). No series stopped early.

## Keep / fix / junk, by series

### Keep — trustworthy as-is for backtests and walk-forward grading

| Series | Span | Why |
|---|---|---|
| NBA props: points, assists, rebounds, threes, points-assists-rebounds, points-rebounds, points-assists, rebounds-assists, steals, blocks, double-double, first-basket, most-points | 2021-10-01 → 2026-11-26, 1,415–1,423 files each | Full history, dense rows (steals 1.12M, blocks 1.06M backfill rows alone), clean samples in every era |
| NBA games: moneyline, spread, total + all period/result markets (29 folders) | 2021-10-01 → 2026-11-26 | Same span and cleanliness; period markets are a panel no other source here has |
| NHL props: goals, assists, points, shots | 2022-10-01 → 2026-11-26, 1,150 files each | Dense and clean; mind the thin early book panel (below) |
| NHL games: moneyline, total, three-way-score, team-total-goals | moneyline/total from 2021-01-01 (legacy), others 2022-10-01 → | Continuous to Nov 26 |
| NFL props: the core stat markets (passing/receiving/rushing yards & TDs, receptions, attempts, completions, touchdowns-scored, first/last-touchdown) | 2021-09-01 → 2026-11-26, 993 files each | Pre-banked history the backfill only topped up; samples clean |
| NFL games: moneyline, spread, total + period/result markets | 2021-09-01 → 2026-11-26 | Complete on game dates |
| NCAAB props points, rebounds; games moneyline, spread, total, team-total-points, result markets | 2021-11-01 → 2026-11-26 | 4.97M backfill rows; the deepest unused pool in the library |
| NCAAF games: moneyline, spread, total + period markets | 2022-09-01 → 2026-11-18 (+ forward) | Complete on game dates |
| WNBA games (4) + main props (points, rebounds, assists, threes, combos) | 2024/2025 → 2026-10-31 | 100% of event dates; season-complete |
| UFC games (5 markets) | 2022-01-01 → 2026-11-26 | 100% of event dates, small and clean |

### Fix — usable after the named repair

| Series / issue | Repair |
|---|---|
| **NHL puck line is split across two folders.** Same market (market_id 195): the backfill and legacy crawl wrote it as `bettingpros_nhl_games/spread/` (through 2026-11-18, content labeled 'spread'); the daily banker writes it as `bettingpros_nhl_games/puck-line/` (from 2026-11-19, labeled 'puck-line'). | Union the two folders at the Nov 18/19 seam and relabel to one market name. Anyone reading only one folder gets a truncated or 8-day series. |
| **NHL blocked-shots: files complete, content mostly absent before 2026.** 1,150 files from 2022-10-01, but sampled 2022 files are zero-row markers (books rarely posted it); the 2026-11-03 file has 696 rows across 6 books. | Treat pre-2026 as no-panel. Grade blocked shots on the 2026 season forward, or on the thin joined subset with eyes open (the Nov 25 backtest found only 633 joined rows). |
| **NHL saves, early years thin.** Nov 2022 sample: 184 rows, 3 books (16 books by 2026). | Era-aware depth gates; the Dec 21 saves decision should weight recent seasons or require per-era book minimums. |
| **All 2021–22 panels (NBA/NFL/NHL).** ~3 independent books behind the panel (see Quality). | Count independent books (skins merged: PartyCasino=BetMGM, SugarHouse=BetRivers) in any depth gate; treat 2021–22 consensus as a thin reference, not a market price. |
| **`team` column is current-team, not game-date team** (Durant = HOU in a 2021 Nets game). | Join on player_id only; drop `team` from any point-in-time feature. |
| **Feed-glitch odds** (13 rows at -10,000,000 / -200,000 in NCAAB moneyline 2026-11-03; likely a sprinkling elsewhere). | Filter odds < -100,000 at read time. |
| **NCAAF props (22 markets).** Retention is 2026 season only: 110 dates each, ~46% of them markers, ~600K rows total. | Usable for 2026-season work only. Not junk, but do not let a query silently treat it as deep history. |
| **NFL leader/novelty props** (most-passing-yards/TDs, most-rushing/receiving-yards, weekly-fantasy-points, touchdowns, team-last-touchdown). | Rows on only 8–56% of game dates. Usable only with a per-date availability check before any grading. |

### Junk — drop from the working library; would poison results if used

| Series | Evidence |
|---|---|
| NFL games **first-team-penalty**, **shutout**, **special-teams-touchdown** | 985 files each, **zero rows in five seasons**. Pure markers; any join against them returns empty or, worse, NaN-priced rows. |
| NCAAF props **longest-field-goal** | 110 files, zero rows. |
| NFL games **coin-toss-outcome** (86 rows total) and **coin-toss-winner** (389 rows) across 985 dates | Near-empty novelty markets; nothing gradeable. |
| **Draft-special folders** (11 NBA + 38 NFL: first-overall-pick, total-qb-drafted-in-round-1, fastest-40-yard-dash-*, etc.) | 8 forward marker files each (Nov 19–26, 2026), no history, excluded from the backfill by design because no offers attach outside draft windows. Placeholders, not data. |
| **Futures prefixes** (`bettingpros_{sport}_futures`) | No historical prices exist — that is why the backfill excluded all 97 futures markets. Their contents are weekly snapshots from Nov 2026 forward only; mistaking them for history would fabricate a price record that was never captured. |

Marker files in healthy series are **not** junk: they are the explicit absence record the library's design wants (BNK-12's incomplete-is-not-invalid rule), and deleting them would make "not offered" indistinguishable from "not crawled."

## Highest-value next uses

1. **Walk-forward grading banks at full depth** — the use the Nov 25 MOD-04 backtests already proved, now metered end to end: the deep NBA/NHL/NFL core prop series (Keep set) support expanding those fold chains to full 2021/2022→2026 spans instead of the partial spans graded so far, especially the two lanes whose fold queues were still running (Cluster (a) steals/blocks full 2025–26 chain, Cluster (c) NHL assists).
2. **Pricing frequency tables for unpriced combo legs** — Luc's RFQ doctrine (Nov 18) prices a missing leg from "the settled pull's measured leg-family frequencies." This library is that pull, at scale: line-and-odds distributions by family, line bucket, and book from the NFL/NBA core prop series, computable once and refreshed by the daily banker.
3. **NHL saves Dec 21 promotion evidence** — the saves series is now verified continuous from Oct 2022 (1,150 files) with a book panel that grows 3 → 16 books; the walk-forward bank for the gate can extend well past the current n≥400 with era-aware depth rules from the Fix list.
4. **Price-basis / line-shopping measurement** (the Projexions question: how much of a track record is venue shopping) — per-book rows with `book_kind` separation across NBA/NFL/NHL core props and game lines let us measure best-price vs consensus gaps on our own tracked populations instead of a vendor's self-reported log.
5. **NCAAB as the next untouched modeling pool** — 4.97M backfill rows of points/rebounds props plus full game lines from Nov 2021, the largest verified-clean series set nobody here has modeled yet; NCAAF games (2022→) is the runner-up, with its props limited to 2026.
