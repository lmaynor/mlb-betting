# BNK-12 — Canonical odds layer: specification

**Status:** spec only, Nov 16, 2026, at Luc's direction ("Spec the canonical odds
layer"). No code, no migration, no PR. Written so a builder can start from it
without re-asking the inventory questions. Registry: BNK-12 in
`~/workspace/beezy/WORKSTREAMS.md`. Companion evidence: BNK-11 build memo,
the AN replication audit, LAD-05, RES-09, RES-10, DEC-09 (all Nov 16, 2026,
`~/workspace/beezy/`).

## 0. Why this exists, in one page

Every odds source we bank lands in its own native shape behind a per-source
adapter, and every analysis lane since has rebuilt its own staging: its own
name resolution, its own book map, its own market vocabulary, its own
timestamp assumptions. Nov 16 produced five receipts in a single day:

1. **LAD-05** resolved Action Network player names against the NBA boxscore
   master per game date and **dropped 101,096 of 2,532,820 quote rows (4.0%)
   as unresolved**, silently, inside one study's staging code.
2. **RES-09** found AN stamps the player's **current** team on historical
   rows (a 2024-10-27 row carrying the player's 2025-26 team; J.J. McCarthy
   listed with a team he never played for that season). Naive team equality
   produced 261 false mismatches in NBA points alone; settling on the
   **event team pair** instead took mismatches to 0 and settled rows from
   814 to 1,095. Every future AN consumer would have to rediscover this.
3. **RES-10** rebuilt the NBA PRA distribution frame itself (27,377
   player-games) because no aligned version existed, and hand-rolled the
   game-date resolution rule (event start_time vs slate date) that would
   have caught the football replication.
4. **DEC-09** keyed NFL first-scorer sets on shortened name keys and
   credited a false +1250 hit: "a brown" is both A.J. Brown and Amon-Ra
   St. Brown in the same game. The grader's first headline rested on the
   artifact until a fail-closed `key_collision` exclusion was added, again
   inside one study.
5. **The replication audit**: AN's endpoint ignored the `date` parameter
   for NFL/NCAAF and returned the harvest week's slate under every
   historical date. The harvester banked ~4.71M fictitious NFL rows and
   ~0.48M NCAAF rows because **no check anywhere compared the payload's
   games against the requested date**, and both normalizers stamp the
   requested date onto every row unconditionally.

The pattern is not five bugs. It is one missing layer: odds are never
aligned once, at the door, under fail-closed rules. This spec defines that
layer.

**Design stance (the short version).** Raw per-source banks stay exactly as
they are: they are the audit trail, and the replication audit was only
possible because AN raws survived to prove the defect was upstream of us.
The canonical layer is a **derived, aligned read layer** on top of raw:
rebuildable from raw at any time, disposable, and the only surface new
consumers read. Alignment happens once per source, at ingest, with
identity resolution and validation that **fail closed**: a row that cannot
be resolved or validated is rejected into a counted quarantine, never
silently dropped and never force-fit.

---

## 1. Source inventory

Verified against the code (`~/workspace/mlb-betting-main`, plus the BNK-11
worktree for the AN banker) and the live bucket layout
(`gs://concrete-crow-445205-m4-mlb-data`), Nov 16, 2026. "Identity form" is
what the source gives us to know who a price is about. "Timestamp semantics"
is what the time fields on a row actually mean, which differs per source
and is the single most misread property in the current banks.

### 1.1 BettingPros — player props (long format)

- **Code:** `mlb_core/odds/bettingpros.py` (client), `bettingpros_props.py`
  (NFL/NBA/NHL long table), `bettingpros_loader.py` (consensus builder).
- **Lives at:** `Odds/bettingpros_{nfl,nba,nhl}/{market_slug}/{date}.parquet`.
- **Row:** one row per (event, player, market, line, side, book). Columns:
  `date, sport, market, market_id, event_id, scheduled, season_type,
  event_status, away, home, player_id, player, team, position, line, side,
  book_id, book, book_kind, odds, is_main, is_best, is_open, updated`.
- **Book namespace:** BettingPros book IDs — 0 Consensus, 2 Pinnacle,
  10 FanDuel, 12 DraftKings, 13 Caesars, 14 Fanatics, 18 BetRivers,
  19 BetMGM, 24 bet365, 38 ProphetX, 49 Hard Rock, 60 Novig, 68 Kalshi,
  73 Polymarket, 75 Polymarket US, plus DFS (36 Underdog, 37 PrizePicks,
  63 Sleeper, …). `book_kind` (consensus/sharp/exchange/dfs/book) is
  classified at read time from the ID sets in the module.
- **Market vocabulary:** stat labels resolved live from the BP catalog per
  sport (slugs + per-sport `market_id`s; ids differ by sport).
- **Identity:** BP's own `player_id` + name string. **`team` is the
  player's CURRENT team, not the game team** — the client header documents
  this and prescribes joining on name + date. Same defect class as AN.
- **Timestamps:** `updated` is the quote's last-change stamp (UTC),
  source-provided. BP keeps ONE snapshot per (market, day): the last
  quoted state of a settled day — a **closing proxy, not a time series**.
  Openers are separate `is_open` rows: ONE quote per side (the posting
  book), not one per book. History crawls write only closed days.
- **Sidedness:** two-sided main lines; a book counts only where both sides
  exist at one line (the loader enforces this at consensus-build time, not
  at bank time).

### 1.2 BettingPros — game lines

- **Code:** `mlb_core/odds/bettingpros_games.py`; NBA copy at
  `Odds/bettingpros_nba_games` (same schema), NHL at
  `Odds/bettingpros_nhl_games`.
- **Row:** one row per (event, market, side, book, quoted line) at
  `{prefix}/{market}/{date}.parquet`. Markets: moneyline / spread (puck
  line) / total, catalog IDs per sport (NHL: 193/195/194). A 0-row parquet
  is the "crawled, nothing there" marker.
- **Timestamps:** same `updated` semantics as props; the opening line is
  one quote per side, not per book. A book that re-posts after tip leaves
  an in-play quote in the "close" — consumers must apply the post-tip
  grace filter themselves today.

### 1.3 BettingPros — MLB (wide format, legacy)

- **Code:** the parsers in `mlb_core/odds/bettingpros.py` emit a WIDE csv
  (one column per book from a fixed, trimmed book map) for MLB. The module
  header of `bettingpros_props.py` documents why this cannot serve other
  sports: the trimmed map **drops Novig / ProphetX / Kalshi book IDs** and
  mixes DFS books in. MLB BettingPros history also feeds the legacy
  `Odds/history/` store (see 1.10).
- **Canonical treatment:** the wide csv is a lossy derivative. Canonical
  ingest for MLB BettingPros, if ever needed, must go back to the API
  shape, not translate the wide csv (see §5.4).

### 1.4 ParlayAPI / OddsAccum snapshots

- **Code:** `nba/odds/accumulator.py` (the banker; sport-agnostic),
  `nba/odds/parlay_extract.py`, `nba/config.py` (market/book config).
  ParlayAPI is The-Odds-API-shaped; its own historical prop archive is
  only ~7 days deep, which is why we bank snapshots forward.
- **Lives at:** `OddsAccum/{sport}/raw/{date}/{kind}_{HHMM}.json` (raw API
  payloads) and `OddsAccum/{sport}/{date}/{kind}_{HHMM}.csv` (flattened),
  plus `OddsAccum/{sport}/latest.json`. Sports keyed by Odds API sport
  keys: `basketball_nba`, `icehockey_nhl`, `baseball_mlb`. Kinds: `props`,
  `game_lines`. Snapshot cadence is scheduler-driven through the day
  (the AUT-01 step-c captures run every 30 min in-window).
- **Book namespace:** Odds API bookmaker keys (strings: `draftkings`,
  `fanduel`, `betmgm`, `caesars`, `bet365`, `hardrockbet`, `novig`,
  `prophetx`, `pinnacle`, …). DFS keys (`sleeper`, `underdog`,
  `prizepicks`, `dabble`, `betr`, `fliff`) are in `DFS_BOOKS`.
- **Market vocabulary:** Odds API keys — NBA `player_points`,
  `player_rebounds`, `player_assists`, `player_threes`,
  `player_points_rebounds_assists`; NHL `player_goals`,
  `player_shots_on_goal`, `player_points`, `player_assists`,
  `player_total_saves`; game markets `h2h`, `spreads`, `totals`;
  alternates under `*_alternate` keys (`PARLAY_PROP_MARKETS_ALT`, incl.
  the FanDuel / Hard Rock two-sided ladders LAD-04 put on daily banking).
- **Identity:** player NAME STRINGS only. No source player ID. Event
  identity is the API's event id + commence_time; teams come from the
  event. All identity resolution today happens per-consumer.
- **Timestamps:** **observed time only** — the snapshot's ET date + HHMM
  lives in the filename/key, not in the flattened rows. The raw payloads
  DO carry per-bookmaker `last_update` stamps; the flattened CSVs lose
  them. Canonical ingest must read the raw JSONs (§5).
- **Critical shape fact:** the flattened props CSV is **best-book only** —
  `best_book_props` collapses per-book rows to one row per player-market.
  Per-book prices for historical OddsAccum snapshots survive ONLY in the
  raw JSON payloads. Any consumer needing per-book history (RES-11) must
  go to raw.
- **Sidedness:** main markets two-sided; `*_alternate` rungs are two-sided
  per rung when both outcomes are present in the payload — sidedness must
  be determined per (book, line) from the payload, never assumed from the
  market key (the config comment from Oct 14 calls alternates "one-sided
  prices"; LAD-04's Nov 16 banking treats the FD/HR ladders as two-sided.
  The payload is the arbiter).

### 1.5 Action Network — backfill + daily banking (BNK-11)

- **Code:** `nba/odds/action_network.py` (client + normalizers),
  `scripts/bank_action_network.py` (runner), in the BNK-11 worktree /
  PR #316 (merged). Daily jobs: 14 `an-daily-{league}` Cloud Run jobs +
  schedulers, live Nov 16, banking the 7 ET dates ending yesterday under
  shard name `daily`.
- **Lives at:** `Odds/actionnetwork_{league}/{market}/{date}.parquet` with
  raw gzipped JSON at the same key as `.json.gz`; checkpoints at
  `Odds/actionnetwork_{league}/checkpoints/{shard}.json`. 14 leagues.
- **Row (props):** one row per (date, event, player, market, book, side):
  `date, event_id, player_id, player_name, team_id, team_abbr, home_abbr,
  away_abbr, start_time, game_status, market, source_type, is_milestone,
  threshold, book_id, book_name, side, line, odds, is_alt_market,
  line_status, period, market_id, outcome_id, scraped_at`. Game lines:
  same skeleton per outcome (total/spread/moneyline/team totals), incl.
  bet_info ticket/money percentages. AN's own edge/projection/bet_quality
  fields are dropped from normalized rows (preserved in raw).
- **Book namespace:** AN book IDs — **15 consensus, 30 open** (AN's own
  series, not books), 68 DraftKings, 69 FanDuel, 75 BetMGM, 79 bet365,
  123 Caesars; 71 (ESPN Bet) and 49 (Fliff) appear in game-lines payloads
  only. Note the collision hazard: AN 68/69 are DraftKings/FanDuel while
  BettingPros 68/69 are Kalshi/FanDuel Picks — **numeric book IDs are
  meaningless across namespaces**, which is the canonical registry's
  reason to exist (§2.4).
- **Market vocabulary:** `core_bet_type_*` type keys mapped to slugs per
  league (NBA: points `…_27_…`, rebounds 23, assists 26, threes
  `…_21_3fgm`, PRA 85, PR 86, PA 87; NHL: saves 38, shots_on_goal 31,
  points 280, assists 279; milestones generated as
  `core_bet_type_{group}_{id}_player_{stat}_milestones_{n}_or_more`).
  Partition market names are the slugs (e.g. `rebounds`,
  `rebounds_milestone_12plus`, `anytime_touchdown_scorer`, `gamelines`).
- **Identity:** AN's payload-internal `player_id` + `full_name`;
  `team_abbr` resolved from the payload's team table = **current team**
  (RES-09 finding 2). `home_abbr`/`away_abbr` are event-true.
- **Timestamps:** `scraped_at` (our capture time, UTC) and the event's
  `start_time`. **There is no posted/updated time anywhere in the AN
  substrate.** For backfilled historical dates the board is a
  **closing-state snapshot**: the frozen final board for that date,
  fetched later. For daily banking it is a next-morning capture of the
  requested dates' boards. Neither is a decision-time price, and the
  canonical layer must say so on every AN row (§2.6).
- **Sidedness:** main boards two-sided; **milestones are one-sided "N+
  Yes" prices** — the normalizer already flags them (`is_milestone`,
  `side="noside"` in the raw outcome sense; line = threshold from the
  type key because milestone outcomes carry value=0). No two-sided retail
  alt ladders exist on AN (BNK-10 NO-GO).
- **Known-void content:** NFL/NCAAF partitions are replicated (audit);
  genuine football content exists only keyed by `start_time`/`scraped_at`
  from Nov 15, 2026 captures forward. Soccer ×6 + NCAAW are game-lines
  only (no prop keyspace exists on this surface).

### 1.6 BestBook

- **Code:** `mlb_core/odds/bestbook.py` (client), `ev/bestbook_events.py`,
  `ev/bestbook_game_lines.py`.
- **Lives at:** `Odds/bestbook_live/{sport}/latest.json` and
  `Odds/bestbook_live/{sport}/game_lines_latest.json` — **latest-only,
  overwritten every fetch. There is no banked BestBook history.** (The
  BestBook raw archive is separately gated on the OPS-01 cookie restore.)
- **Shape:** a cross-book aggregator feed (SSE snapshot + change stream).
  Game keys are `{UTC date}-{AWAY}-{HOME}`. One game's snapshot is
  thousands of rows across books and markets (props for NFL/NBA/NHL;
  CBB game lines only, probed Nov 3; no MLB slate observed).
- **Identity:** player name strings in rows; game key carries the event.
- **Timestamps:** observed/fetch time only (`fetched_at` on the snapshot
  envelope); no per-quote posted times are banked.
- **Status:** feed DOWN since ~Nov 9 (OPS-01: token issuance moved behind
  Cloudflare Turnstile; restore waits on Luc's `bb` cookie seed). The
  canonical layer must not depend on BestBook existing; when it returns,
  it enters as a live writer (§5.2) — there is nothing historical to
  migrate.

### 1.7 Kalshi

- **Code:** `mlb_core/odds/kalshi.py` (client + MLB normalizer),
  `ev/kalshi_props.py`, `ev/kalshi_game_banked.py`, `ev/kalshi_map.py`.
- **Lives at:** `Odds/kalshi/`, `Odds/kalshi_live/`; also ingested as one
  synthetic book (`book="kalshi"`) into the legacy `Odds/history/` store.
- **Shape:** a CFTC event EXCHANGE, not a sportsbook. Prices are binary
  contracts: `yes_bid_dollars / yes_ask_dollars / no_bid_dollars /
  no_ask_dollars` (dollar strings), sizes in contracts (`*_fp`), volume,
  open interest. `floor_strike` carries the threshold for N+ markets.
  Event tickers encode date + teams (`KXMLBHR-26JUL231507TBTOR` =
  2026-07-23, TB @ TOR; trailing G2 = doubleheader game 2). Markets carry
  `close_time`.
- **Identity:** the player is encoded in the market title/ticker — name
  strings, no player ID.
- **Timestamps:** observed time (fetch); the order book is live at fetch.
  `close_time` is the market's own close, a real posted semantic no other
  source gives us.
- **Price semantics (canonical hazard):** the executable price is the ASK
  for a buy; the mid is a no-vig fair estimate (the module banks
  `fair_prob = order-book mid`). A canonical row must never silently
  substitute mid for ask — §2.5 carries bid/ask/mid as distinct fields.

### 1.8 Novig + the AUT-01 capture stack

Three distinct captures, all decision-time (the richest timestamps we own):

- **Novig paper-executor shadow bank** (`ev/novig/shadow_bank.py`):
  append-only, create-only JSONL chunks at
  `Novig/shadow_ledger/{ET day}/{run_id}_{sha8}.jsonl.gz`. Rows are
  decisions / orders / fills from the paper executors (NHL + NBA every
  30 min in-window): decision fields include `p_cons, p_hat, n_books,
  ask, ev, contracts, limit_price, lag_class, inputs_json` (which carries
  consensus age at firing, book age, dispersion). Fills carry the
  executed price. **Named gap (Nov 15 setup memo): the feed exposes book
  depth; the executor does not bank it** — L1/top-3 ask sizes at firing
  are specified for Phase 1 instrumentation and are NOT banked today.
- **Closing panel** (`ev/closing_panel.py`): a DERIVED panel built from
  the OddsAccum snapshot series: per (market, player, point) and book,
  the quote at two marks — close = commence_time, t15 = commence − 15 min
  (per RUL-20261115-autopilot-clv-definition) — written to
  `ClosingPanel/{nba,nhl}/{day}.json.gz`. It is a view over OddsAccum,
  not an independent source; canonical ingest takes the underlying
  snapshots, and the panel becomes a canonical-derived product.
- **AUT-01 shadow funnel** (`ev/autopilot/shadow_job.py`): first-sighting
  intent records evaluated against OddsAccum boards (post-Nov 13 regime;
  slices NBA rebounds, NBA threes, NHL SOG), written to
  `Autopilot/shadow_ledger/latest.jsonl.gz` (derived, overwritten per
  firing) + `Autopilot/shadow_ledger/runs/{run_id}.json`. The live window
  runs Nov 16–30, 2026, scored Dec 1 — **this window is read-only for
  migration purposes until Dec 1** (§5.3).
- **Novig identity:** Novig's own market/player mapping (`ev/novig/map.py`)
  ties its contracts to consensus keys; prices are exchange quotes
  (bid/ask) with the same semantics as Kalshi (§1.7).

### 1.9 SGO (SportsGameOdds)

- **Code:** `mlb_core/odds/sgo.py` (client + extractors), snapshots via
  `mlb/runners/snapshot_odds.py`.
- **Lives at:** `Odds/sgo/{date}/snapshot_{HHMM_UTC}.json` (archive) —
  full-slate JSON snapshots, SGO-shaped events with per-bookmaker odds.
- **Shape:** MLB only. Extractors slice markets by SGO oddIDs (HR, K,
  OUTS, HITS, TB, ER, SB, NRFI/F5 family). The priced contract in the
  extractors is **DraftKings only**, with `fairOdds` + `openBookOdds`
  captured alongside. `BOOK_CANONICAL` in sgo.py is yet another book-name
  namespace (SGO bookmaker names → display names).
- **Identity:** player name strings; MLB resolution via
  `mlb_core/data/id_resolver` (see 1.10).
- **Timestamps:** observed time (snapshot filename, UTC). No per-quote
  posted times.
- **Status:** the live MLB path now runs on ParlayAPI through
  `parlay_adapter.py`, which synthesizes SGO-shaped events so the nine
  runners never changed; SGO itself supplies only the inning markets
  ParlayAPI cannot express (NRFI / first-inning / F5 family), merged per
  game. The snapshot archive is a live-path artifact, superseded daily.

### 1.10 The legacy MLB odds_history store + id_resolver (the proto-canonical layer)

- `Odds/history/` is the one place a canonical-ish normalization was
  already attempted: BettingPros (P0.3) + SGO (P0.2) + Kalshi normalized
  into one store via `mlb_core/data/id_resolver.py` — (date, teams) →
  MLB `game_pk`, (name, team) → **MLBAM player_id** via the MLB Stats
  API. Its documented caveats are the canonical layer's inheritance:
  player team is matched on CURRENT team (both BP and the players
  endpoint use it); a doubleheader (date, away, home) maps to >1 game_pk
  and the resolver returns game 1 with a counter, because BP rows carry
  no game number.
- Scope limit: MLB only. **No equivalent master resolver exists for NBA,
  NHL, or NFL** — each lane resolves names against the outcome masters
  ad hoc (LAD-05/RES-09/RES-10 all did it differently).

### 1.11 The DK scraper (retired — inventory honesty)

`mlb_core/odds/dk_scraper.py` is **not an odds source**. The scraping
client was retired 2026-09-04 (ParlayAPI became primary 2026-06-29);
only `resolve_team()` / the DK team-name map survives, imported by the
Parlay adapter and others. DraftKings prices reach us via BettingPros,
ParlayAPI, and AN. The canonical layer has no DK-scraper ingest; it is
listed here so no builder goes looking for one.

### 1.12 Inventory summary

| Source | Per-book rows survive? | Player identity | Book namespace | Timestamp semantics | Sidedness |
|---|---|---|---|---|---|
| BP props (long) | yes | BP player_id + name; team=current | BP numeric IDs | `updated` last-change; one snapshot/day = close proxy; openers 1/side | two-sided mains |
| BP games | yes | n/a (teams) | BP numeric IDs | same as props | two-sided |
| BP MLB (wide) | lossy (trimmed map) | name | column-per-book | same as props | two-sided |
| OddsAccum | **raw only** (CSV = best-book) | name strings | Odds API keys | observed (filename); `last_update` in raw only | two-sided; alt rungs per-payload |
| AN | yes | AN player_id + name; team=current | AN numeric IDs (collide with BP's) | `scraped_at` only; historical = closing-state snapshot | two-sided mains; milestones one-sided |
| BestBook | latest only, no history | name strings | venue names | observed (`fetched_at`) | two-sided + props |
| Kalshi | n/a (single venue) | name in title/ticker | venue itself | observed; `close_time` posted | binary contracts (bid/ask) |
| Novig captures | yes (decisions/fills) | Novig map → consensus keys | venue itself | **decision-time** (firing stamps) | exchange quotes |
| ClosingPanel | derived from OddsAccum | name strings | Odds API keys | derived marks (close, T-15m) | two-sided |
| AUT-01 funnel | intents, not a quote bank | name strings | Odds API keys | first-sighting (decision-time) | two-sided boards |
| SGO | snapshots (DK-priced) | name strings | SGO names | observed (filename, UTC) | two-sided + inning markets |
| odds_history (legacy) | yes (MLB) | **MLBAM id** via resolver | mixed, normalized | inherits sources | two-sided |

---

## 2. The canonical row

One row per **quote**: one book's price for one side of one market in one
event at one observation. Anything that is not a quote (a decision, a
fill, a consensus value computed by us) is not a canonical odds row; §2.8
draws that boundary.

### 2.1 Schema

| Column | Type | Rule |
|---|---|---|
| `league` | string | Canonical league key: `nba, nhl, nfl, mlb, wnba, ncaab, ncaaf, ncaaw, epl, mls, laliga, bundesliga, seriea, ligue1`. Source sport keys (Odds API `basketball_nba`, BP `NBA`) map at ingest. |
| `event_id` | string | Canonical event identity (§2.3). Never a source-local id alone. |
| `game_date_et` | date | America/New_York date of the event's start. Derived from the event, never from the request/partition label. |
| `start_time_utc` | timestamp | The event's scheduled start, from the payload/schedule. |
| `away_team`, `home_team` | string | Canonical team abbreviations (per-league normalization table). **Event teams, from the event — never the player's stamped team.** |
| `player_id` | string | Master player ID (§2.2). Null is not permitted in the canonical store; unresolved rows live in quarantine (§3). |
| `player_name` | string | Display name as banked (audit/debugging; never a join key). |
| `player_team` | string | The player's team **in this event** (one of away/home), established by the resolution rule in §2.2. The source's stamped team is preserved in `source_player_team` for audit and never used as identity. |
| `market` | string | Canonical market key (§2.5). |
| `market_class` | enum | `main`, `alternate`, `milestone`, `scorer`, `game_line`, `team_total`, `binary_contract` (§2.5). |
| `line` | float | The line/threshold for this side. For milestones, the threshold (N+). Null only for moneyline/binary contracts without a strike. |
| `side` | enum | `over, under, yes, no, home, away`. Milestones carry `yes` only (§2.6). |
| `book_id` | string | Canonical book registry key (§2.4). |
| `price_american` | int, nullable | American odds where the source quotes American. Null for pure-probability venues (Kalshi/Novig native cents) — never fabricated. |
| `price_decimal` | float | Decimal odds, the universal executable price. For exchanges: the ask-side decimal for the side being bought. |
| `implied_raw` | float | `1 / price_decimal`, vig-inclusive. The number RES-10's screen compares against; no de-vigging at this layer, ever. |
| `bid_decimal`, `ask_decimal`, `mid_prob` | float, nullable | Exchange order-book fields (Kalshi, Novig, ProphetX, Polymarket). `mid_prob` is a fair estimate, **not** a price; it is populated only from the source's book, never computed into `price_decimal`. |
| `is_main_line` | bool | True when this (book, line) is the book's main line for the market in this capture (sources that flag it: BP `is_main`, AN `line_status`; else derived per capture as the modal line and marked derived in `source_extras`). |
| `observed_at` | timestamp (UTC) | **When we captured this quote.** Always present, always ours. For BP history it is the crawl/write time of the partition; the quote's own stamp is separate (next row). |
| `source_updated_at` | timestamp, nullable | The source's own last-change stamp where one exists (BP `updated`; Odds API `last_update` from raw payloads). Null where the source provides none (AN, SGO, BestBook). |
| `price_kind` | enum | What this price IS (§2.6): `live_snapshot`, `closing_snapshot_unstamped`, `last_quote_close_proxy`, `opener`, `exchange_book`, `derived_mark`. |
| `source` | string | Ingest source key: `bettingpros`, `oddsaccum`, `actionnetwork`, `bestbook`, `kalshi`, `novig`, `sgo`. |
| `source_ref` | string | Pointer to the raw object this row came from (bucket key + row locator). Every canonical row must be traceable to exactly one raw record. |
| `source_player_id` | string, nullable | The source's own player id where it has one (BP, AN). Kept for alias auditing; never the join key. |
| `source_player_team` | string, nullable | The team the source stamped on the player (current-team defect preserved for audit). |
| `source_extras` | json | Source-specific fields worth keeping but not promoting (AN `line_status`/bet_info percentages, BP `is_best`, Kalshi volume/open interest/`close_time`, SGO `fairOdds`). Promotion of an extras field to a column is a schema change, reviewed like one. |

**Uniqueness key:** `(league, event_id, player_id, market, line, side,
book_id, observed_at)`. A second row with the same key from the same
capture is a duplicate (§3, V5); from a different capture it is a new
observation and both stand.

### 2.2 Player identity: master ID, resolved at ingest, fail-closed

**Master ID = the outcome master's player ID for that league.** Settlement
is the join that matters, so canonical identity is the identity outcomes
are banked under: MLBAM id (MLB, via `id_resolver`), the NBA/NHL
boxscore-master player ids, the nflverse player id (NFL). The alias table
(`_registry/player_aliases`, §4) maps every (source, source_player_id or
normalized name) to a master ID, with the evidence that established it.

**Resolution algorithm (in order; first success wins):**

1. **Verified alias.** (source, source_player_id) already in the alias
   table from a prior verified resolution → master ID. (BP and AN carry
   source player ids, so steady-state ingest is mostly this step.)
2. **Name + event team pair + date.** Normalize the name (case, accents,
   punctuation, suffixes — one shared normalizer, the DEC-09 lesson:
   normalization must be *distinctness-preserving*, i.e. it may merge
   "D.J. Moore"/"DJ Moore" but must never merge two different people;
   the normalizer ships with a collision test set). Candidates = master
   players whose normalized name matches AND who belong to one of the
   event's two teams on that date (per the outcome master / roster
   bank). Exactly one candidate → resolved; the player's event team is
   recorded in `player_team`. **The source's stamped team is never used
   as the candidate filter** (it is the current-team defect); it may be
   used as a tiebreak hint only when it agrees with the event pair.
3. **Boxscore/roster fallback** (MLB pattern, generalized): the game's
   own boxscore/roster name index for that event. Exactly one candidate
   → resolved.

**Fail-closed outcomes** (row goes to quarantine with a reason code,
counted in the ingest report, §3):

- `unresolved` — no candidate by any step.
- `ambiguous` — ≥2 candidates survive (namesakes on the two event teams,
  or a same-name pair on one team). **Never** pick one, never split the
  difference, never key on a shortened name (DEC-09). Namesakes carry no
  trailing history until a human or a stronger key (source id verified
  against a boxscore) disambiguates them into the alias table.
- `team_mismatch` — the only name candidate belongs to neither event
  team (the RES-09 signature: it means the row or the stamp is wrong;
  either way it does not join).

Resolution is **at ingest, once**. Consumers never resolve names again.
When a lane today reports "4% unresolved and dropped" (LAD-05), under
this layer that number is a property of the ingest report for the whole
partition — visible, comparable across sources, and alarming at the
right threshold (§5.5), instead of a footnote inside one study.

### 2.3 Event identity

`event_id` is canonical per league: the outcome/schedule master's game id
(MLB `game_pk`; NBA/NHL master game ids; NFL nflverse `game_id`), with
`(league, game_date_et, away_team, home_team)` carried as columns for
human keys and cross-checks. Resolution mirrors §2.2: source event ids
map through the schedule by (date, team pair); **doubleheaders get an
explicit game-number component** — where the source cannot distinguish
games (BP rows carry no game number; the legacy resolver silently took
game 1), the row is quarantined as `ambiguous_event` on doubleheader
dates unless the source payload itself separates the games (AN event ids
do; Kalshi tickers do, via the G2 suffix). Silent game-1 collapse is the
one legacy behavior this layer explicitly does not inherit.

**Date keying rule (the audit's lesson, generalized):** a canonical row's
date is its event's ET date, derived from `start_time_utc`. The date a
source was *asked for* is an ingest-report field, never a row field.
Any consumer keying AN football by partition date after this layer exists
is reading raw, and raw reads are on them.

### 2.4 The canonical book registry

One registry (`_registry/books`, §4), one row per real-world book or
series, keyed by a canonical slug. Source namespaces map into it:

| Canonical | AN id | BP id | Odds API key | SGO name | kind | bettable | sharp* |
|---|---|---|---|---|---|---|---|
| `draftkings` | 68 | 12 | draftkings | DraftKings | sportsbook | yes | no |
| `fanduel` | 69 | 10 | fanduel | FanDuel | sportsbook | yes | no |
| `betmgm` | 75 | 19 | betmgm | BetMGM | sportsbook | yes | no |
| `caesars` | 123 | 13 | caesars | Caesars | sportsbook | yes | no |
| `bet365` | 79 | 24 | bet365 | bet365 | sportsbook | yes | no |
| `hard_rock` | — | 49 | hardrockbet | — | sportsbook | yes | no |
| `pinnacle` | — | 2 | pinnacle | — | sportsbook | yes | **yes** |
| `novig` | — | 60 | novig | — | exchange | yes | **yes** |
| `prophetx` | — | 38 | prophetx | — | exchange | yes | **yes** |
| `kalshi` | — | 68† | kalshi | — | exchange | yes | no (veto-only in props consensus) |
| `polymarket` / `polymarket_us` | — | 73 / 75† | — | — | exchange | yes | no |
| `fanatics` | — | 14 | fanatics | — | sportsbook | yes | no |
| `betrivers` | — | 18 | betrivers | — | sportsbook | yes | no |
| `espn_bet` | 71 | — | — | — | sportsbook | yes | no |
| `fliff` | 49† | 39 | fliff | — | dfs/social | no | no |
| `underdog`, `prizepicks`, `sleeper`, … (DFS set) | — | 36/37/63… | DFS_BOOKS | — | dfs | no | no |
| `consensus_an` | 15 | — | — | — | derived_series | **no** | — |
| `open_an` | 30 | — | — | — | derived_series | **no** | — |
| `consensus_bp` | — | 0 | — | — | derived_series | **no** | — |
| `best_odds_bp` | — | (is_best flag) | — | — | derived_series | **no** | — |
| `bestbook_*` (per-venue rows via BestBook) | — | — | — | — | maps to the venue's canonical row, `source=bestbook` | per venue | per venue |

\* `sharp` is an **attribute**, per Luc's doctrine as encoded in PRD-04:
sharp-weighted = {pinnacle, novig, prophetx}; **DK/FD are not sharp**;
Kalshi is never a props-consensus input (veto-only fallback). The
registry stores the attribute and the consensus weight class
(`sharp / primary_retail / secondary_soft / dfs_zero`); it does not bake
any consumer's weighting into row data.
† The collisions that make this table necessary: AN 68 = DraftKings but
BP 68 = Kalshi; AN 49 = Fliff but BP 49 = Hard Rock; BP 75 = Polymarket
US but AN 75 = BetMGM. Any join on raw numeric ids across sources is
wrong by construction.

Rules:
- **Consensus and Open are series, not books.** They get registry entries
  (rows reference them) with `kind=derived_series, bettable=false`.
  Screens that treat `open_an` as a book (RES-10's Open cells) read it as
  what it is: AN's opening-line series for the underlying books, useful
  as a price surface, never an executable venue.
- **Unknown book = fail-closed.** A source payload carrying a book with
  no registry mapping quarantines those rows as `unknown_book` and pages
  the ingest report. Books are added to the registry by a reviewed
  change, never auto-created from payloads. (BP's own rule — "an unknown
  id is kept as book_{id}, never dropped" — is right for a raw bank and
  wrong for the canonical layer; raw keeps everything, canonical admits
  only what it can name.)
- BestBook is an aggregator, not a book: its rows map to the venue each
  row names, with `source=bestbook` preserving provenance.

### 2.5 Canonical market vocabulary

Canonical keys are snake_case stat keys, aligned to the Odds API
vocabulary where it exists (it is the most complete of our namespaces),
with game lines separated by name. `market_class` carries the structural
distinctions; the key carries the stat.

**Player props — `main` class** (two-sided over/under at a line):

| Canonical | AN slug/type | Odds API | BP stat label | Notes |
|---|---|---|---|---|
| `points` | points (27) | player_points | Points | NBA/NHL/NCAAB/WNBA share the key; league column disambiguates |
| `rebounds` | rebounds (23) | player_rebounds | Rebounds | |
| `assists` | assists (26/279) | player_assists | Assists | |
| `threes` | threes (21, 3fgm) | player_threes | Threes / 3-Pointers | AN type name says 3fgm; key is the stat, not the string |
| `pra` | pra (85) | player_points_rebounds_assists | Points+Rebounds+Assists | RES-10 rebuilt this frame by hand; here it is one mapping row |
| `pr` | pr (86) | — | — | AN carries PR/PA; Odds API does not. Canonical keeps them; absence in a source is a coverage fact, not an error |
| `pa` | pa (87) | — | — | |
| `shots_on_goal` | shots_on_goal (31) | player_shots_on_goal | Shots on Goal | |
| `saves` | saves (38) | player_total_saves | Saves | goalie market; player = goalie |
| `goals` | (scorer family) | player_goals | Goals | main two-sided where quoted |
| `passing_yards`, `rushing_yards`, `receiving_yards`, `receptions`, … (NFL set) | NFL keyspace slugs | player_pass_yds etc. where OddsAccum carries them | BP NFL labels | full NFL list is a mapping-table artifact, built from the BNK-11 verified manifest (87 types) at build time, not hand-typed into code |
| `hits`, `total_bases`, `home_runs`, `strikeouts`, `pitching_outs`, `earned_runs`, `rbis`, `runs_scored`, `stolen_bases`, `hits_allowed`, `walks`, `singles`, `doubles`, `triples` (MLB set) | AN MLB slugs | player_hits, player_home_runs, player_strikeouts, player_outs, … | BP MLB labels | SGO oddIDs (HR/K/OUTS/HITS/TB/ER/SB) map here too |

**`alternate` class:** the same stat keys at non-main lines (Odds API
`*_alternate` rungs; AN `is_alt_market` rows). Class distinguishes them;
the key does not change. A rung is two-sided only where the capture
carries both sides for that book (§2.6).

**`milestone` class:** one-sided threshold prices. Canonical key =
`{stat}_milestone` with `line` = threshold N (AN
`rebounds_milestone_12plus` → market `rebounds`, class `milestone`,
line 12.5-equivalent threshold 12, side `yes`). Kalshi N+ contracts
(`floor_strike`) map here as well, class `milestone` on
`binary_contract` venues — the class records the market's shape, the
venue kind records the price mechanics.

**`scorer` class:** `anytime_scorer`, `first_scorer`, `last_scorer`
(league-prefixed by the stat family: goals in NHL, touchdowns in NFL,
first basket in NBA via DEC-08's banking). One-sided `yes` prices.

**Game lines:** `moneyline` (side home/away, line null), `spread` (side
home/away, line = that side's handicap), `total` (side over/under),
`team_total` (side over/under, plus a `team` column value via
`player_id = null` and team in `away_team/home_team` + `side_team`
in extras until a builder promotes it). Player columns are null for
game lines; `player_id` nullability is by market class, enforced in
validation (a prop row with null player is quarantine; a game-line row
with a player is a mapping bug).

### 2.6 Sidedness and price_kind: the two honesty fields

**Sidedness is a property of the capture, not the market name.** Each
canonical row is one side's quote. The ingest report records, per
(book, market, event), whether the capture carried both sides
(`two_sided_complete`), one side (`one_sided`), or a one-sided market by
construction (milestones, scorers: `one_sided_by_design`). A milestone
row must never be readable as half of a two-sided market: class
`milestone` + side `yes` + no `no` row is the complete, truthful
representation, and any de-vig over milestone rows is a consumer error
the schema makes visible rather than prevents by silence. LAD-05's whole
framing (raw implied vs realized, no de-vig possible) is the correct
consumer posture and the schema encodes why.

**`price_kind` — what the price is:**

| Value | Sources | Meaning |
|---|---|---|
| `live_snapshot` | OddsAccum, SGO, BestBook, Kalshi/Novig live | a quote observed at `observed_at`, executable in principle at that moment |
| `closing_snapshot_unstamped` | AN (all) | a frozen closing-state board; **no time attaches to the price** beyond our capture; decision-time availability unknown and unknowable from this source |
| `last_quote_close_proxy` | BP history | the last quote BP kept for a settled day, stamped `source_updated_at`; close-ish, may include post-tip re-posts (grace filter is the consumer's, the stamp is preserved so they can apply it) |
| `opener` | BP `is_open` rows, AN book-30 series rows | an opening price/series; for BP, one quote per side (posting book in `book_id`); for AN, a series (`open_an`), not a book's quote |
| `exchange_book` | Kalshi, Novig captures | bid/ask live at `observed_at`; `price_decimal` = ask for the side |
| `derived_mark` | ClosingPanel (if republished canonically) | a quote selected at a rule-defined mark (close / T-15m) from a snapshot series; the underlying snapshots are the canonical ingest, the panel is a derived product and should be regenerated from canonical, not ingested |

AN daily-banking rows are `closing_snapshot_unstamped` for the dates
they close and `live_snapshot`-adjacent for same-day captures; rather
than split hairs, AN rows carry `price_kind=closing_snapshot_unstamped`
whenever the slate date is before the capture date, and the ingest
report states the capture lag. The flag exists so no future screen
quietly treats AN's board as decision-time data — the exact caveat
RES-08, RES-10, and LAD-05 each had to restate by hand.

---

## 3. Ingest validation — fail-closed at the door

Every ingest run (one source × one partition/snapshot batch) runs V1–V7
before a single canonical row is written. A failed check does not
"warn and continue": the affected rows go to quarantine, the failure is
recorded in the ingest report, and the thresholds in §5.5 decide whether
the partition publishes at all. Raw banking is upstream of all of this
and is never blocked by canonical validation — raw is evidence; if
canonical ingest dies, raw still lands and canonical catches up.

**V1 — Slate/date match (the replication check).** Generalizes the
audit's specced `payload_matches_date`: for date-keyed sources (AN above
all), collect the ET dates of the payload's games from their start
times; require **at least one game on the requested date**, and record
the full distribution of payload game dates vs the requested date in
the ingest report. A non-empty payload with **zero** games on the
requested date is a hard failure (`slate_mismatch`): nothing from that
payload publishes canonically, and three consecutive mismatches in a
shard stop the writer and page, mirroring the banker's 403-wall rule.
Weekly-slate sources (NFL/NCAAF on AN) will fail V1 for historical
dates by design — that is the check working; their genuine content
enters canonical keyed by event date (§5.4), not by request date.
*Note:* V1 subsumes the standalone fail-closed banker fix currently
pending Luc's call. Build it once, here or there, not twice: if the
banker fix lands first, the canonical AN writer calls the same helper.

**V2 — Identity resolution accounting.** Per partition: rows in, rows
resolved at each step of §2.2, rows quarantined by reason
(`unresolved / ambiguous / team_mismatch`). The rates are first-class
output (ingest report + a rolling per-source baseline). A partition
whose resolution rate falls >2pp below its source's trailing baseline,
or below the source floor in §5.5, does not publish until a human looks.
This is the LAD-05 4% drop, promoted from a study footnote to a gate.

**V3 — Team-pair consistency.** For every resolved prop row:
`player_team ∈ {away_team, home_team}` for its event, and
`away_team/home_team` match the schedule master's pair for `event_id`.
Violations quarantine as `team_mismatch`. The source's stamped team is
compared and the disagreement rate reported (it is a source-health
metric — AN and BP both stamp current teams — but never a join input).

**V4 — Event sanity.** `start_time_utc` present and within the league's
plausible window for `game_date_et`; event resolves to exactly one
canonical `event_id` (doubleheader rule, §2.3); game-date keying is
derived, never copied from the request.

**V5 — Duplicate and collision detection.** Within a capture: exact
duplicate quotes (same uniqueness key, §2.1) are counted and collapsed
to one (RES-10 removed 44,896 excess duplicate copies from the AN panel
by hand; that is an ingest job). Across the alias table: any new
(source id → master) mapping that would collide with an existing
verified mapping for a *different* master quarantines for review.
Within an event: two master players sharing a normalized name trigger
the `ambiguous` path for name-only sources in that event, automatically
(DEC-09's collision, caught at the door instead of in a grader).

**V6 — Price sanity.** Per (book, market, event): two-sided implied
sums for `main` markets should sit in a plausible band (report the
median per book; RES-10's check — BetMGM 1.070 vs a 1.060–1.078 field —
is the template); a book whose median sum leaves [1.00, 1.40] on a
partition is flagged in the report. Line-vs-field check: a book's main
line differing from the cross-book modal line by more than a
league-specific bound is flagged (not rejected — books do shade lines;
the flag is what let RES-10 prove the BetMGM pops were not line
garbling). Null line on a lined market, null price anywhere: reject the
row (`malformed`). AN's proving numbers (null line 0.008%, null odds
0%) are the expected order of magnitude.

**V7 — Coverage shape.** Per partition: distinct events, per-book row
counts, per-market row counts vs the source's trailing baseline.
Near-constant per-date yield in a league whose calendar is not constant
was the replication's visible tell (full ~31.8k-row NFL boards under
Tuesdays); a yield-shape anomaly (e.g. a date whose event count is
>3× the league's median date, or identical event-id sets across ≥2
requested dates in one ingest run) fails the partition for review.
**Identical event sets across different requested dates is a hard
failure, full stop** — it is the replication signature, and V7 makes it
impossible to bank twice.

**Quarantine.** `CanonicalOdds/_quarantine/{source}/{date}.parquet`,
same schema plus `reject_reason` and `reject_detail`. Quarantine is
data, not a trash can: it is counted in every ingest report, sampled by
the conformance suite (§5.5), and reprocessable when an alias or mapping
is fixed (reprocessing writes new canonical rows; it never edits
published ones — corrections are new ingest runs over the same raw,
superseding by `ingest_run_id`).

**Ingest report.** `CanonicalOdds/_ingest_reports/{source}/{date}.json`:
rows in / published / quarantined by reason, resolution rate, V1–V7
results, per-book and per-market counts, capture lag, `ingest_run_id`,
raw `source_ref`s consumed. If a number in a future memo cannot be tied
to an ingest report, it was computed off raw and the memo should say so.

---

## 4. Storage layout

Bucket: `concrete-crow-445205-m4-mlb-data` (the existing odds bucket; no
new bucket, no new project).

```
CanonicalOdds/
  {league}/{YYYY-MM-DD}.parquet            # canonical rows, one file per league-day
  _quarantine/{source}/{YYYY-MM-DD}.parquet
  _ingest_reports/{source}/{YYYY-MM-DD}.json
  _registry/
    books.parquet                           # §2.4 registry (versioned; changes are reviewed PRs)
    markets.parquet                         # §2.5 vocabulary + per-source mapping tables
    player_aliases/{league}.parquet         # §2.2 alias table with evidence columns
    teams.parquet                           # per-league team abbreviation normalization
  _snapshots/{source}/{YYYY-MM-DD}/         # intraday sources only: one parquet per
      {HHMM}.parquet                        #   capture, same row schema (see below)
```

- **Partitioning.** Historical/closing sources (AN, BP) publish one
  parquet per (league, game date) with all markets and books as columns
  — the read pattern of every screen to date is "one league-day, slice
  by market/book in memory." Intraday sources (OddsAccum, Kalshi/Novig
  live, BestBook when live) publish per capture under `_snapshots/` with
  the identical schema, because their read pattern is time-series
  (RES-11's retention math needs the snapshot sequence, and collapsing
  snapshots into a day file would destroy `observed_at` resolution).
  A daily rollup job MAY publish the day file for an intraday source
  (all captures, `observed_at` intact) once consumers ask for it; the
  per-capture files remain the primary form.
- **Coexistence with raw — stated explicitly:** raw per-source banks
  (`Odds/actionnetwork_*`, `Odds/bettingpros_*`, `OddsAccum/`, `Odds/sgo/`,
  `Novig/shadow_ledger/`, …) are **unchanged and remain the source of
  truth and the audit trail**. Canonical is a derived read layer:
  every row traces to raw via `source_ref`, and the whole layer can be
  deleted and rebuilt from raw + the registry. Nothing writes to raw
  except the existing bankers; nothing writes to canonical except the
  canonical ingest writers. Consumers built after this spec read
  canonical; consumers built before keep reading raw until migrated
  (§5) — there is no flag day.
- **Registry as data.** Books, markets, aliases, and team tables live
  in the bucket as versioned parquets AND in the repo as the source
  files they are generated from (the mapping tables are code-reviewed
  artifacts, not runtime state). An ingest run records the registry
  version it used in its report.
- **Size expectation.** AN's genuine banks are ~13M rows; BP long props
  are the same order; canonical adds roughly the sum of translated
  history plus forward accrual — tens of millions of rows, single-digit
  GB as parquet. This is not a BigQuery-shaped problem today; if a
  consumer ever needs ad-hoc SQL over the layer, the parquet layout is
  directly external-table-able without redesign.

---

## 5. Migration plan

Sequenced by pain: live writers first (so forward data is born
canonical), then the consumers that hurt most, then historical
translation where it pays. Each phase is independently shippable and
independently reversible (canonical is derived; stopping a writer loses
nothing in raw).

### 5.1 Phase 0 — Registry, schema, conformance harness (build first)

- The four registry tables (§4) as repo artifacts + bucket parquets.
  The market mapping table is built from evidence, not memory: AN from
  the BNK-11 verified-markets manifests in each league's bucket prefix;
  BP from its live catalog resolution; Odds API from `nba/config.py` +
  the ParlayAPI catalog.
- The shared name normalizer with its collision test set (DEC-09 cases
  as fixtures: A.J. Brown / Amon-Ra St. Brown must remain distinct;
  "D.J. Moore"/"DJ Moore" must merge).
- The conformance suite (§5.5) running against fixtures before any real
  writer ships.

### 5.2 Phase 1 — Live writers (forward data born canonical)

1. **AN daily banking** (14 `an-daily-{league}` jobs): after each run's
   raw + native parquet banking completes, a canonical translation step
   reads the day's raw payloads and publishes canonical rows + ingest
   report. (Translating from raw, not from the native parquet, so V1/V7
   run on payloads.) NFL/NCAAF daily content publishes keyed by event
   date from the payload — the daily jobs' genuine captures become
   truthful canonical history from the day this ships, while their
   partition labels remain what they are in raw.
2. **OddsAccum accumulator**: canonical writer reads each snapshot's
   **raw JSON** (recovering per-book rows and `last_update` stamps the
   CSV flattening destroys) and publishes per-capture canonical files.
   The existing CSV writes continue untouched (AUT-01 and the closing
   panel read them; see 5.3 for their boundary).
3. **Kalshi / Novig live captures**: canonical writer for new captures
   as they bank (small volume; the exchange fields exercise §2.5's
   bid/ask design early, before RES-11 needs it).
4. **BestBook**: no writer until OPS-01 restores the feed; then it
   enters as a live writer on the same pattern (latest-snapshot
   canonical publish per fetch, `_snapshots/` layout, so history starts
   accruing canonically from restore day).

### 5.3 Phase 2 — Consumers that hurt most

1. **RES-10 forward confirmation** (the BetMGM-unders / SOG-tail /
   anytime-scorer families, accruing on AN daily banking from Nov 17):
   the confirmation scorer is the **first canonical-native consumer** —
   it reads `CanonicalOdds/nba` + `CanonicalOdds/nhl` day files and the
   ingest reports, and its per-family n starts from canonical coverage,
   not from a hand-built panel. This is the cheapest possible proof of
   the layer: one consumer, two leagues, daily cadence.
2. **RES-11 Stage 2** (forward shadow, Nov 22 – Dec 13 if Stage 1
   passes): the shadow logger reads OddsAccum through the canonical
   snapshot files (per-book rows + `last_update` freshness, which its
   quote-age guard needs and the CSVs cannot give it), and writes its
   trigger records against canonical `event_id`/`player_id`. If Stage 2
   starts before the Phase 1 OddsAccum writer lands, it starts on raw
   JSON with the same key discipline and switches at the writer's ship
   date — the spec's key/mapping tables are the contract either way.
3. **AUT-01 — boundary, do not touch mid-window.** The Nov 16–30 shadow
   window and its Dec 1 scoring run on the existing captures exactly as
   armed. Canonical versions of its inputs (OddsAccum snapshots, closing
   panel regenerated from canonical) are built in parallel as a
   *derived view* and reconciled against the armed pipeline's outputs;
   any divergence is a conformance finding, not a mid-window change.
   From Dec 1, AUT-01's next phase reads canonical.
4. **PRD-04 shadow / Daily Card**: reads BP + OddsAccum today through
   its own loaders. Migration is a loader swap behind its existing
   consensus code (the registry's weight-class attributes carry the
   PRD-04 doctrine), scheduled after the Nov 24 day-8 read so the
   shadow's measurement basis never changes mid-read. Cutover judgment
   stays Luc's, as already recorded.

### 5.4 Phase 3 — Historical translation (selective, evidence-priced)

Translate, in this order:

1. **AN genuine leagues** (NBA, NHL, NCAAB, MLB, WNBA props + game
   lines; soccer ×6 + NCAAW game lines): mechanical mapping from the
   banked raw payloads (raw-first, so V1/V7 validate history too —
   expect V7 to catch the known one-date holes as coverage facts, e.g.
   2026-02-19 pre-fix). This is the panel LAD-05/RES-08/RES-09/RES-10
   all staged by hand; translating it once retires four staging code
   paths.
2. **AN football, genuine content only:** the Nov 15+ captures keyed by
   event `start_time` (NFL games of ET Nov 12+; NCAAF games of ET
   Nov 17+), published under their true game dates. Everything else in
   the football prefixes is **not translated** (§5.4 exclusions).
3. **BettingPros long props + games** (NFL/NBA/NHL): already long,
   already source-id'd; translation is a mapping exercise and gives
   RES-01/RES-07-class work a second canonical panel with real
   `source_updated_at` stamps — the only historical panel that can
   support quote-age analysis at all.
4. **OddsAccum raw JSON history**: translate per-capture from raw where
   raw survives. This is the only route to per-book intraday history
   (the AUT-01 replay and RES-11 replay both want it).

**Explicitly NOT migrated, and why:**

- **AN NFL/NCAAF replicated partitions** — fictitious content; translating
  them would launder the defect into the aligned layer. They stay in raw
  as evidence, flagged by the audit. (If Luc later orders the football
  prefixes deleted from raw, that is a separate decision; canonical
  simply never admits them.)
- **OddsAccum flattened CSVs as a per-book source** — the per-book
  information was destroyed at flattening; a CSV-derived canonical row
  would falsely claim best-book prices are a book's prices. CSVs may be
  translated only as explicitly-labeled best-book series rows
  (`book_id` = a `best_price_oddsaccum` derived-series registry entry)
  if a consumer ever needs the legacy series; default is no.
- **BettingPros MLB wide csv** — lossy by construction (trimmed book
  map dropped exchange ids at write time). The information is not in
  the file; translating it would canonize the loss. MLB BP history, if
  needed, is a re-crawl decision, not a translation.
- **SGO snapshot archive** — a live-path artifact superseded daily; the
  priced content (DK) reaches canonical via ParlayAPI going forward.
  Translating the archive buys a second copy of prices no consumer
  reads historically.
- **BestBook latest snapshots** — overwritten by design; there is no
  history to translate. The loss is already incurred and is the
  standing argument for the Phase 1 writer pattern (canonical accrues
  from restore day).
- **The legacy `Odds/history/` MLB store** — frozen in place. It works
  for the MLB systems that read it; canonical supersedes it for new
  work, and dual-maintaining it helps no one. Its resolver caveats
  (doubleheader game-1, current-team matching) are documented in §1.10
  so nobody mistakes its joins for canonical-grade.
- **NBA/NHL/NFL outcome masters and DEC-08 banking** — not odds
  sources; out of scope. (DEC-09's grader reads canonical for prices
  once Phase 3.1 lands, which removes its private staging; its outcome
  side is untouched.)

### 5.5 Conformance: how a source proves its mapping

A source's canonical writer is "live" only when its conformance pack
passes in CI and on a live sample. The pack, per source:

1. **Count reconciliation.** Per partition: raw rows = canonical rows +
   quarantined rows + documented structural exclusions (e.g. AN
   non-player outcomes), each term counted. Any unexplained delta fails.
2. **Resolution-rate floors.** Per source, from today's measured
   baselines: AN genuine leagues ≥ 99.5% player resolution (proving
   window measured 99.76%); BP ≥ 99% via source player_id aliasing;
   name-only sources (OddsAccum) ≥ 97% on NBA/NHL main boards at ship
   time, with the floor revisited after the first month of ingest
   reports. Below floor = partition does not publish (V2).
3. **Slate fixtures.** The captured NFL replicated payload must fail V1
   for its labeled date and pass for 2026-11-15; the NBA/NHL sample
   payloads must pass for theirs (the audit's fixture set, reused).
   The RES-09 team-stamp fixtures (the 2024-10-27 current-team row;
   J.J. McCarthy) must resolve via event pair or quarantine — never
   misjoin.
4. **Cross-source trust diff.** On an overlap date, canonical rows from
   two sources for the same market must agree the way the raw sources
   do: the BNK-10 template (AN vs BP, rebounds 2025-01-15: ≥ 85% exact
   line agreement overall on shared player-games, ≥ 95% for
   DraftKings, opener series ≥ 88%). A mapping bug shows up here before
   it shows up in a study.
5. **Uniqueness audit.** Zero duplicate uniqueness keys per published
   partition; zero canonical rows whose `player_team` is outside the
   event pair; zero milestone rows carrying a `no` side; zero prop rows
   with null `player_id`. These run on every publish, not just at ship
   time.
6. **Quarantine sampling.** A human (or a review lane) eyeballs a
   sample of each source's first-week quarantine weekly until the
   reasons stabilize; `ambiguous` namesakes get alias-table entries
   only through this review, never automatically.

---

## 6. Open decisions

Three genuine decisions remain. Everything else in this spec is
derivation from evidence already on the record.

**D1 — Master player identity: outcome-master IDs (recommended) vs a
beezy-internal ID space.** *Recommendation: outcome-master IDs*
(MLBAM / boxscore-master / nflverse ids), with the alias table doing
the cross-source work. Settlement joins are the layer's reason to
exist, and an internal ID inserts a second join — with its own failure
modes — between every price and its outcome. *Tradeoff:* canonical
identity inherits each outcome master's cadence and quirks: when an
outcome mirror goes stale (the NBA PBP mirror behind DEC-09 is banked
only through Nov 10, 2026), new players cannot resolve until it
refreshes, and namesake handling inherits the masters' conventions.
An internal ID space insulates ingest from that, at the cost of
maintaining master↔internal mappings forever. **Luc's call** (it sets
the identity contract every future source joins under).

**D2 — Canonical as a derived read layer (recommended) vs the primary
write target.** *Recommendation: derived layer over raw, as specced*
(§4): bankers keep writing raw exactly as today; canonical translates.
The replication audit is the argument — the defect was provable only
because raw payloads survived untouched, and a write-target design
puts the alignment code (the newest, least-tested code we have) on the
capture path, where its bugs would destroy evidence instead of merely
delaying a read layer. *Tradeoff:* roughly double storage on odds
bytes (single-digit GB — cheap) and a translation lag of minutes, in
exchange for never losing raw. **Luc's call** if he wants the simpler
topology despite that; Argon's review is the right venue if he wants a
second opinion on the storage shape specifically.

**D3 — Historical translation depth: the §5.4 list (recommended) vs
forward-only.** *Recommendation: translate the §5.4 list* (AN genuine
history, BP long history, OddsAccum raw history) and nothing else.
Forward-only is cheaper this month and is the honest temptation after a
day of infrastructure findings; but every screen on the Nov 24 –
Dec 21 calendar (RES-01, RES-06 re-run, the saves holdout, RES-10
confirmation baselines) would keep re-staging the same panels by hand,
which is where today's five receipts came from. *Tradeoff:* the
translation is one real build lane (days, not hours) plus the
conformance work in §5.5, spent before the next screen runs; forward-
only spends that time inside each screen instead, invisibly, with
worse failure modes. **Luc's call** — it is a sequencing decision
about the next two weeks, not a technical one.

---

*End of spec. Build order, if approved as written: Phase 0 registry +
harness, Phase 1 AN-daily + OddsAccum writers, Phase 2 RES-10
confirmation consumer, Phase 3 translation in the §5.4 order. The
fail-closed banker fix (V1's helper) should land exactly once — inside
whichever of this build or the standalone BNK-11 fix ships first.*

---

## Amendment — Luc, Nov 16, 2026: incomplete is not invalid

Standing rule for this layer, stated by Luc after the spec landed: we do not throw away valid information because a source gives us less than the best version of it. A row whose source lacks an attribute (no posted timestamp, no per-book split, one-sided only, no opener) is KEPT in the canonical store with the missing fields NULL and its price_kind set honestly. Nulls preserve the option to use the row later; exclusion destroys it. The only rows that do not enter canonical are INVALID ones (identity unresolvable or ambiguous, slate/date mismatch, duplicate collision) — and those go to the counted quarantine, never silently deleted. The raw per-source banks are untouched in all cases.
