# API index audit — 2026-12-01

**Scope:** every API route in lmaynor/mlb-betting, traced to every database query it can run; missing indexes, N+1 patterns, and full table scans; fixes prepared as a reviewable diff.

**Branch:** `perf/api-index-audit` (worktree `~/workspace/api-index-audit-repo`), based on main HEAD `d379669c` (Merge PR #394). Not merged, not deployed. No production database or Cloud SQL instance was touched; all measurement ran on local synthetic SQLite databases built from the repo's own schema code.

**Evidence labels:** `MEASURED` = EXPLAIN plan or query count captured on a local synthetic database (30,000 synthetic `bets` rows; a synthetic contest with 30 entries, 300 bets, 900 legs). `STATIC` = read from code + schema only. Production is Postgres (pg8000); SQLite plans are labeled "SQLite analog" and are never presented as Postgres measurements. The Postgres-only partial indexes below are STATIC for Postgres (no local Postgres was available) and are justified by exact predicate match with the queries.

## How the API is wired (what actually touches a database)

- The Next.js app (`beezy-vip/`) runs **no SQL at all**. A repo-wide search found no database client usage in the Next layer (the `pg` dependency in `package.json` is unused by route code). Every data route is a proxy to the Flask service via `BETTING_API_URL`, or a call to Clerk/Stripe. All database performance lives in the Flask service.
- Flask public API (`main.py` `/api/public/*`) → `mlb/runners/public_api.py` → the shared `bets` table (schema and indexes are created in code by `BetTracker._init_db` in `mlb_core/tracking/bet_tracker.py`; the repo has no Alembic/migration directory, so DDL constants in these two files **are** the repo's migration style, and the fixes follow it).
- Flask contest API (`contest/api.py`) → `contest/service.py` → `contest/store.py` → the `contest_*` tables (DDL in `contest/schema.py`, applied by `ensure_schema`).
- Several public routes run no SQL at all: they read precomputed GCS JSON/parquet payloads or built artifacts (projections, odds boards, alerts, edge-enrich, shotchart, trends). They are in the map marked "no SQL" so the boundary is explicit.

## Route-to-query map

### Flask public API (all queries against `bets` unless noted)

| Route | Handler → query function | Queries run |
|---|---|---|
| GET /api/public/picks/today | `get_today_picks` | 1 SELECT: `sport = ? AND game_date = today [AND kelly_triggered]`, ORDER BY system, created_at DESC. Plus a once-per-process schema inspection (`ensure_proj_mean_column`). |
| GET /api/public/picks | `get_picks` | 1 dynamic SELECT: `kelly_triggered = true` + optional sport / system / book / date (today, yesterday, last7 range, exact) / status (result NULL, NOT NULL, win, loss); ORDER BY game_date DESC, created_at DESC; LIMIT ≤ 200 + offset. |
| GET /api/public/picks/recent | `get_recent_settled` | 1 SELECT: sport + `result IS NOT NULL AND kelly_triggered AND stake > 0`, ORDER BY game_date DESC, created_at DESC, LIMIT ≤ 100. |
| GET /api/public/alerts/today | — | No SQL. Reads a GCS parquet. |
| GET /api/public/ev/feed | `get_ev_scanner_feed` → `_ev_mlb_rows` (MLB only) | 1 SELECT: `system='EV' AND sport='mlb' AND game_date >= since AND edge >= min_ev`, ORDER BY game_date DESC, edge DESC, LIMIT. NFL/NHL/NBA sections read GCS JSON snapshots (no SQL). |
| GET /api/public/edge/cockpit | `get_multisport_cockpit` → `_mlb_cockpit_rows` | `get_today_picks(include_all=True)` (1 SELECT) + `_ev_mlb_rows(limit*3)` (1 SELECT), filtered in Python. Per-row `cockpit_form.recent_form` calls read TTL-cached GCS artifacts, not SQL (see F10). Other sports: GCS snapshots, no SQL. |
| GET /api/public/edge/shotchart | — | No SQL. Built artifact (`nba/shots/charts.py`). |
| GET /api/public/edge/trends | — | No SQL. Built artifact (`nba/trends.py`). |
| GET /api/public/projections | `get_sport_projections` | No SQL. Precomputed GCS payload, in-process cache. |
| GET /api/public/odds/board | `get_odds_board` | No SQL. Precomputed GCS payload. |
| GET /api/public/games/projections | `get_game_projections` | No SQL. Precomputed GCS payload. |
| GET /api/public/games/odds | `get_game_odds_board` | No SQL. Precomputed GCS payload. |
| GET /api/public/analytics/deep-dive | `get_analytics_deep_dive` | **4 SELECTs on one connection, all unbounded (no LIMIT):** (1) scoped settled bets (kelly, stake>0, result in win/loss/push, sport, optional system) ORDER BY game_date, id; (2) EV-only variant of the same; (3) model-days aggregate (`system <> 'EV'`, GROUP BY game_date); (4) EV counts with MIN/MAX game_date (no result/kelly filter). Heavy grouping/bucketing then happens in Python. |
| GET /api/public/stats/sparkline | `get_pnl_sparkline` | 1 aggregate SELECT: result NOT NULL, kelly, stake>0, game_date ≥ cutoff, sport, optional system; GROUP BY game_date. |
| GET /api/public/stats/window | `get_window_stats` | 1 aggregate SELECT: sport, result IN (win,loss,push), kelly, stake>0, game_date in [since, until). |
| GET /api/public/stats/summary | `get_summary_stats` | 2 aggregate SELECTs over **all** settled non-void rows of one sport, no date bound: one GROUP BY system, one overall. |
| GET /api/public/stats/clv | `get_clv_data` | 1 SELECT: kelly, result NOT NULL and ≠ void, closing_odds NOT NULL, clv_pct NOT NULL, game_date ≥ cutoff, sport, optional system IN list; ORDER BY game_date DESC, LIMIT 2000. |
| GET /api/public/slate/today | `get_today_slate` | 1 SELECT (sport='mlb', game_date = today, kelly) + external MLB schedule API call (not SQL). |
| GET /api/public/edge-enrich | — | No SQL. Reads a GCS JSON. |
| POST /api/public/waitlist | `mlb/runners/waitlist.py` | `CREATE TABLE IF NOT EXISTS` on each call; `SELECT id FROM waitlist_signups WHERE email = ?`, then INSERT … ON CONFLICT (email) DO UPDATE. `email` is UNIQUE, so the lookup is already indexed. No change. |

### Flask contest API

| Route | Path through code | Queries run |
|---|---|---|
| GET /api/contest/\<slug\>/feed | `service.feed` | `contest_by_slug` (slug UNIQUE), `entry_of` (1), `leaderboard` (1 aggregate join over the contest's entries+bets), `bankroll_history` (3: entry lookup, ledger rows, settled bet rows), `games_json` (`load_board` 1 join query + `halftime.open_games` 1 + `games_of` 1), `bets_of` (was 1 + 2 per bet — F1), `visible_bets` (was 2 + 1 per bet — F1). Every action below returns this same feed, so the feed's cost is paid on every contest interaction. |
| POST /api/contest/\<slug\>/place | `service.place` → `store.place_bet` / `place_round_robin` | `load_board` (1), `halftime.open_games` (1, straights only), then per placement: contest/entry lookups, idempotency check (unique index), `_games_for` game+halftime lookups (was per leg incl. duplicates — F5), `_open_risk` aggregate, bet+legs inserts, ledger write, `_bet_dict` per placed bet (round robin: per parlay — now batched). |
| POST /api/contest/\<slug\>/join | `store.join_contest` | Entry lookup (unique), invite UPDATE by PK, name-key check (unique), insert + ledger. All indexed. |
| POST /api/contest/\<slug\>/rename | `store.rename_entry` | Entry lookup by (contest_id, user_id) unique; name-key check (unique); update by PK. All indexed. |
| POST /api/contest/\<slug\>/cashout | `store.cash_out` → `_open_bets_for_cashout` | Was 2 queries per named bet (bet row + legs) — now batched (F5). Then per-bet UPDATEs and ledger writes, `_bet_dict` per bet (now batched). |
| GET /api/contest/\<slug\>/admin | `service._admin_state` | `entries_of` (contest prefix of unique index), `invites_of` (**was a full scan** — F6), `games_of` (contest index), `reconcile` (whole-contest ledger aggregate, by design), `admin_log` (**was a full scan** — F6). |
| POST /api/contest/\<slug\>/admin/\<op\> | `service.admin_action` | rename/adjust/void-game/settle-game/invite/rules/status: PK and unique-index lookups; settle/void reach `_settle_ready` (was 1 leg query per pending bet — F5) and `_grade_open_legs` (per-leg UPDATEs — F9, flagged). Ends with the same admin state read as above. |
| POST /contest-setup | `store.ensure_contest` | Slug lookup (unique), invite PK check/insert. Indexed. |
| POST /contest-refresh | `contest/refresh.py` → `contest/sync.py`, `contest/halftime.py`, `contest/notify.py` | Per ESPN event: `upsert_game` (unique lookup + insert/update), `set_game_meta` (PK update), `write_quotes` (SELECT + INSERT/UPDATE **per quote** — F9, flagged), final games → `settle_game`/`void_game` → `_settle_ready` (F5). Halftime pass: `games_of` (1), per at-halftime game a `MAX(fetched_at)` quote query (F9, flagged) + window PK reads/writes. Notify pass: `contest_notice` PK queries + one COUNT by contest_id (PK prefix). A second `contest_by_slug` runs after the refresh for the notify pass. |

### Next.js API routes (no direct database access anywhere)

| Route(s) | Upstream |
|---|---|
| /api/analytics | Proxy → Flask /api/public/analytics/deep-dive |
| /api/picks, /api/picks/today | Proxy / lib call → Flask /api/public/picks, /api/public/picks/today |
| /api/stats, /api/stats/summary | → Flask /api/public/stats/summary |
| /api/stats/clv | → Flask /api/public/stats/clv |
| /api/sparkline | → Flask /api/public/stats/sparkline |
| /api/slate/today | → Flask /api/public/slate/today |
| /api/ev | → Flask /api/public/ev/feed |
| /api/edge-cockpit, /api/player-search | → Flask /api/public/edge/cockpit (player-search filters the cockpit payload in memory) |
| /api/edge-enrich | → Flask /api/public/edge-enrich |
| /api/projections | → Flask /api/public/projections |
| /api/odds-board | → Flask /api/public/odds/board |
| /api/games/projections, /api/games/odds | → Flask /api/public/games/projections, /api/public/games/odds |
| /api/shot-chart, /api/trends | → Flask /api/public/edge/shotchart, /api/public/edge/trends |
| /api/waitlist | → Flask /api/public/waitlist |
| /api/contest/[slug]/feed is Flask-side; Next /api/contest/[slug]/[action] and /api/contest/[slug]/admin/[op] | Proxy via `lib/contest/backend.ts` (fetchFeed / postAction / fetchAdmin / postAdmin) → the Flask contest routes above; the action route also mirrors a Clerk role on join. |
| /api/og, /api/og/*-card (6 routes), /sitemap.xml | Image/sitemap generation; the card routes fetch Flask /api/public/picks/today and /api/public/stats/summary (so they inherit F2/F4's cost, uncached: `cache: "no-store"`). |
| /api/admin/reconcile-user, /api/cron/stripe-reconcile, /api/stripe/checkout, /api/stripe/portal, /api/webhooks/stripe, /api/user/bankroll, /api/user/discord-link | Clerk + Stripe APIs only. No repo database. (The Stripe reconcile cron iterates all subscriptions and does a Clerk get+update per drifted user — an external-API loop, not a database N+1; out of scope for indexes.) |
| /api/collect | No database. Validates a beacon payload and writes a structured log line. |

### Flask operational routes in `main.py` (not the site API surface; inventoried for completeness)

These are auth-gated job/admin endpoints, not page traffic. The ones with inline SQL were traced; the rest delegate to runner/settle job code and were not traced query-by-query.

| Route | Inline SQL |
|---|---|
| POST /reset-and-run | One `DELETE FROM bets WHERE game_date = ? AND system = ? AND sport='mlb'` per system (served by the dedup index prefix). |
| POST /reset-bets | One DELETE built from date + sport (+ optional system / player ILIKE / game_pk). Date+sport is served by `idx_bets_sport_date`; the `player ILIKE '%…%'` variant cannot use an index (leading wildcard) — admin-only, low frequency, no change. |
| GET /dashboard | **10 sequential aggregate SELECTs, one per system** (each `system = ? AND sport='mlb' AND game_date >= 30 days ago`), then one recent-bets SELECT with LIMIT 500. STATIC. Each query is index-served (dedup index prefix); the pattern is chatty but bounded and admin-only. Flagged, not changed (F9). |
| GET/POST /model-health, /edge-analysis | Each runs one SELECT of the **whole season's** kelly-triggered MLB bets (`game_date LIKE 'YYYY%'`) and aggregates in Python. STATIC. Same shape as F3: a full qualifying-set read by design; the new analytics partial index does not cover these (no result predicate match for model-health's read — it includes pending rows). Flagged as a recommendation only (F9). |
| POST /admin/backfill-notes | 1 SELECT of the date's null-notes bets (sport+date index), then a per-bet UPDATE loop inside per-system transactions. Write-path N+1, admin-only; flagged (F9). |
| POST /run, /build-features, /settle, /capture-closing, /monitor*, /retrain*, etc. | No inline SQL in the handler; they call runner/settle/monitor modules. Not traced (outside the read-API scope above). |

## Findings, ranked by expected impact

### F1 — Contest feed N+1: `visible_bets` and `bets_of` ran one leg query per bet — FIXED (MEASURED)

`service.feed` is the contest page's whole state and is returned by **every** contest action (place, join, rename, cashout all end in `feed(...)`), so this cost is paid on every interaction.

- `store.visible_bets`: 1 halftime-closed query + 1 bets join query, then **one legs join query per bet in the contest**.
- `store.bets_of`: 1 id query, then `_bet_dict` per bet = **2 queries per bet** (bet row + legs).

Measured on the synthetic contest (300 bets × 3 legs, 10 of them the viewer's), counting statements through a SQLAlchemy event listener:

| Call | Before | After |
|---|---|---|
| `bets_of` (10 bets) | 21 queries | **3 queries** |
| `visible_bets` (300 bets) | 302 queries | **3 queries** |

Fix: a new `_bet_dicts` helper fetches all bet rows in one `IN` query and all legs in one `IN` query, grouped in Python, preserving input order and output shape; `visible_bets` batches its legs the same way. Applied at every `_bet_dict` loop call site (`bets_of`, round-robin duplicate and create paths, `cash_out`).

### F2 — `/api/public/stats/summary` aggregates the entire settled history on every call — INDEX ADDED (STATIC for Postgres; MEASURED SQLite analog)

`get_summary_stats` runs two aggregates over every settled non-void row of a sport with no date bound. `bets` grows unboundedly (every scored prediction from every system is logged daily), so this gets slower forever. Before the fix, the only indexes were `(sport, game_date)` and the dedup key `(sport, system, game_date, …)` — neither covers the aggregated columns, so every call heap-fetches every settled row. This endpoint is also fetched uncached by the OG card routes.

Fix: covering index `idx_bets_api_summary ON bets(sport, system, result) INCLUDE (profit, stake, model_prob, market_prob)` — every column either query reads is in the index, so Postgres can answer both with an index-only scan of one sport's settled rows. SQLite analog measured after the fix: `SEARCH bets USING COVERING INDEX idx_bets_api_summary (sport=?)` (before: the dedup index, non-covering). The aggregate still has to *read* every settled row of the sport — that part is inherent to a season-summary endpoint; the fix removes the heap fetches, not the row count. A materialized/rolled-up summary remains a possible future step (recommendation, not done: it changes freshness semantics).

### F3 — `/api/public/analytics/deep-dive` loads the full settled history in 4 unbounded queries — INDEX ADDED, residual flagged (STATIC)

The scoped query and the EV variant return **every** settled, kelly-triggered, staked row of a sport (no LIMIT, no date bound) and bucket them in Python; the counts query reads all EV rows of the sport. This is the heaviest read endpoint in the service and grows with the table.

Fix: partial index `idx_bets_api_analytics ON bets(sport, system, game_date, id) WHERE kelly_triggered = true AND stake > 0 AND result IN ('win','loss','push')`. The partial predicate is exactly the scoped/EV/model-days filter, so the index contains only qualifying rows (the table's majority — unscored and unsettled rows — never enters it), in the queries' ORDER BY order. The counts query deliberately does not match the predicate (it counts pending/void too) and still scans the EV slice via the dedup index; that is one aggregate over one system, accepted.

Residual (recommendation, not changed — it would change query semantics): push the edge-bucket and book-leaderboard aggregation into SQL or cache the response server-side; today the full row set is transferred and grouped in Python on every cold call.

### F4 — `/api/public/picks/recent` (and sparkline/window) filter and sort outside any index — INDEX ADDED (MEASURED SQLite analog; STATIC for Postgres)

`get_recent_settled` filters `result IS NOT NULL AND kelly_triggered AND stake > 0` and orders by `game_date DESC, created_at DESC`, but the only usable index was `(sport, game_date)`. SQLite analog plan before the fix:

```
SEARCH bets USING INDEX idx_bets_sport_date (sport=?)
USE TEMP B-TREE FOR RIGHT PART OF ORDER BY
```

i.e. scan the sport's rows in date order, filter row by row, and sort again for the `created_at` ordering. Fix: partial index `idx_bets_api_settled ON bets(sport, game_date DESC, created_at DESC, id DESC) WHERE kelly_triggered = true AND result IS NOT NULL AND stake > 0` — exact predicate and exact ordering for `get_recent_settled`; `get_pnl_sparkline` and `get_window_stats` read subsets of the same predicate, so they draw from the same much smaller index. (Postgres-only DDL, following the existing `idx_bets_pending` pattern; not created on SQLite.)

### F5 — Contest write/refresh paths: per-bet and per-leg query loops — FIXED (STATIC; covered by the contest test suite)

- `store._settle_ready` (reached from settle/void admin ops and every contest-refresh final) ran **one legs query per pending bet**. Now one batched `IN` query grouped in Python.
- `store._open_bets_for_cashout` (cashout quote + cashout) ran **2 queries per named bet**. Now batched; the refusal checks still run in the caller's order, so which error fires first is unchanged.
- `store._games_for` (place + cashout validation) looked up game + halftime state **once per leg, including duplicate games** in the same slip. Now each distinct game is looked up once.

### F6 — Contest admin reads scanned whole tables: `contest_invite` and `contest_admin_log` had no index on `contest_id` — INDEXES ADDED (MEASURED)

SQLite plans before the fix, on the synthetic contest:

```
invites_of:  SCAN contest_invite / USE TEMP B-TREE FOR ORDER BY
admin_log:   SCAN contest_admin_log
```

After:

```
invites_of:  SEARCH contest_invite USING COVERING INDEX idx_contest_invite_contest (contest_id=?)
admin_log:   SEARCH contest_admin_log USING INDEX idx_contest_admin_log_contest (contest_id=?)
```

Indexes: `idx_contest_invite_contest (contest_id, created_at, code)`, `idx_contest_admin_log_contest (contest_id, id DESC)`. Both tables grow with use (every invite, every organiser action), and the admin state read runs on every admin page load and after every admin action.

### F7 — `bankroll_history` settled-bets read sorted outside an index — INDEX ADDED (MEASURED)

The feed's history read is `WHERE entry_id = ? AND settled_at IS NOT NULL ORDER BY settled_at, id`; the existing `(entry_id, status)` and `(entry_id, group_id)` indexes do not carry `settled_at`, so it sorted per request (`USE TEMP B-TREE FOR ORDER BY` before). Added `idx_contest_bet_entry_settled (entry_id, settled_at, id)`; after the fix the plan is `SEARCH contest_bet USING COVERING INDEX idx_contest_bet_entry_settled (entry_id=? AND settled_at>?)` with no temp B-tree.

### F8 — CLV endpoint filters on unindexed closing-line columns — INDEX ADDED (STATIC for Postgres; MEASURED SQLite analog baseline)

`get_clv_data` filters `closing_odds IS NOT NULL AND clv_pct IS NOT NULL` on top of kelly/settled/non-void and a 90-day window, LIMIT 2000. Baseline SQLite analog used only `(sport, game_date≥cutoff)` and filtered the rest per row. Fix: partial covering index `idx_bets_api_clv ON bets(sport, game_date DESC) INCLUDE (system, bet_type, player, away_team, home_team, edge, result, odds, closing_odds, clv_pct) WHERE kelly_triggered = true AND result IS NOT NULL AND result <> 'void' AND closing_odds IS NOT NULL AND clv_pct IS NOT NULL` — every column the query selects is in the index and the predicate is the query's own, so the 90-day read is an index-only scan over qualifying rows only.

### F9 — Flagged, not fixed (recommendations)

- **Pending picks ordering** — partially addressed: `get_picks?status=pending` had only the global `(result, game_date) WHERE result IS NULL` index. Added `idx_bets_api_pending_recent ON bets(sport, game_date DESC, created_at DESC, id DESC) WHERE kelly_triggered = true AND result IS NULL` (same shape as F4).
- **`get_picks` optional `book` filter** has no index. With sport (+ usually a date) already applied via `(sport, game_date)`, the residual slice is a day or a week of rows; a dedicated `(sport, book, game_date)` index was judged not worth its write cost. Revisit if book-filtered, date-less queries become common.
- **`store.write_quotes`** does a SELECT + INSERT/UPDATE per quote (up to 6 per game per refresh). A dialect-specific upsert (`ON CONFLICT` on the `(game_id, market, side)` PK) would halve it, but the repo supports both Postgres and SQLite and the current form is the portable one; changing it is not purely mechanical. Recommendation only.
- **`store._grade_open_legs`** issues one UPDATE per graded leg. Each leg's result differs, so a single statement would need a CASE form; the volume is bounded by legs on one game. Recommendation only.
- **Halftime pass** runs one `MAX(fetched_at)` quote query per at-halftime game per poll. The quote PK prefix `(game_id)` bounds it to that game's ~6 rows. Negligible today; noted for completeness.
- **`/dashboard`** runs 10 sequential per-system aggregates (see map). Bounded, admin-only, each index-served. Could be one `GROUP BY system` query; that is a handler rewrite, out of this audit's mechanical-fix scope.
- **`/model-health` and `/edge-analysis`** each load a full season of bets into Python (see map). Same recommendation as F3's residual: aggregate in SQL or cache. Not changed.
- **`/admin/backfill-notes`** per-bet UPDATE loop (write path, admin-only, one date at a time). Not changed.
- **Contest `leaderboard` / `reconcile`** aggregate a whole contest's entries, bets, and ledger on every feed/admin read. That is inherent to a full ranking and a full balance check; the joins are on the existing `(entry_id, status)` / `(entry_id)` indexes and contest sizes are small (dozens of entries). No index removes the row count; noted so it is a decision, not an oversight.

### F10 — Not a database problem (recorded so it is not re-audited as one)

The cockpit calls `cockpit_form.recent_form` once per row, but the underlying game-log frames are TTL-cached per (sport, stat) in `mlb_core/data/cockpit_form.py`, so a cold request pays one artifact load per stat, not one per row; the per-row work after that is in-memory dict lookups. No change.

## Indexes added (exact DDL)

In `mlb_core/tracking/bet_tracker.py`, created by `BetTracker._init_db` in the existing style (Postgres partials follow the existing `idx_bets_pending` pattern; the summary index has a plain-column SQLite variant because not every SQLite build accepts `INCLUDE`):

```sql
CREATE INDEX IF NOT EXISTS idx_bets_api_summary
  ON bets(sport, system, result)
  INCLUDE (profit, stake, model_prob, market_prob);            -- SQLite variant: same columns as plain key columns

CREATE INDEX IF NOT EXISTS idx_bets_api_settled
  ON bets(sport, game_date DESC, created_at DESC, id DESC)
  WHERE kelly_triggered = true AND result IS NOT NULL AND stake > 0;

CREATE INDEX IF NOT EXISTS idx_bets_api_pending_recent
  ON bets(sport, game_date DESC, created_at DESC, id DESC)
  WHERE kelly_triggered = true AND result IS NULL;

CREATE INDEX IF NOT EXISTS idx_bets_api_clv
  ON bets(sport, game_date DESC)
  INCLUDE (system, bet_type, player, away_team, home_team, edge, result, odds, closing_odds, clv_pct)
  WHERE kelly_triggered = true AND result IS NOT NULL AND result <> 'void'
    AND closing_odds IS NOT NULL AND clv_pct IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_bets_api_analytics
  ON bets(sport, system, game_date, id)
  WHERE kelly_triggered = true AND stake > 0 AND result IN ('win', 'loss', 'push');
```

In `contest/schema.py` `INDEXES` (applied by `ensure_schema`):

```sql
CREATE INDEX IF NOT EXISTS idx_contest_invite_contest    ON contest_invite (contest_id, created_at, code);
CREATE INDEX IF NOT EXISTS idx_contest_admin_log_contest ON contest_admin_log (contest_id, id DESC);
CREATE INDEX IF NOT EXISTS idx_contest_bet_entry_settled ON contest_bet (entry_id, settled_at, id);
```

**Deploy note (read before merging):** these indexes are created by the existing startup DDL paths, i.e. a plain `CREATE INDEX` inside a transaction on first boot / first contest request after deploy. On a large production `bets` table that build takes an `ACCESS EXCLUSIVE`-adjacent write lock for its duration (Postgres `CREATE INDEX` without CONCURRENTLY blocks writes). If the production table is large, create the four `bets` partial indexes and the summary index manually with `CREATE INDEX CONCURRENTLY` before deploying; the startup `IF NOT EXISTS` will then no-op. The contest indexes are on small tables and are safe as-is. No row counts from production were available to this audit (no prod access, by design), so table sizes here are characterized from code purpose, not measured: `bets` grows unboundedly by design; contest tables are bounded by contest size.

## N+1 summary

Fixed (mechanical, behavior-preserving; output shapes, ordering, and error precedence unchanged):

| Location | Before | After |
|---|---|---|
| `store.bets_of` (feed) | 1 + 2 per bet | 3 total |
| `store.visible_bets` (feed) | 2 + 1 per bet | 3 total |
| `store._bet_dict` loops in round-robin + cashout returns | 2 per bet | 2 total via `_bet_dicts` |
| `store._settle_ready` (refresh/admin settle) | 1 leg query per pending bet | 1 total |
| `store._open_bets_for_cashout` | 2 per named bet | 2 total |
| `store._games_for` | 2 lookups per leg incl. duplicates | 2 per distinct game |

Flagged, not fixed: `write_quotes` per-quote SELECT+write, `_grade_open_legs` per-leg UPDATE, halftime `MAX(fetched_at)` per game, `/dashboard`'s 10 sequential aggregates, `/admin/backfill-notes` per-bet UPDATEs (details in F9).

## Verification

- EXPLAIN / query-count harness: a throwaway script built both schemas from repo code, loaded 30,000 synthetic bets rows and a 300-bet synthetic contest, ran `EXPLAIN QUERY PLAN` (SQLite) and counted statements via a SQLAlchemy listener, before and after the changes. Quoted lines are in F1, F4, F6, F7. Headline numbers: `bets_of` 21 → 3 queries; `visible_bets` 302 → 3 queries; summary read moved to a covering index; invite/admin-log reads moved from `SCAN` to index `SEARCH`.
- Tests (targeted API/data-layer subset, `~/workspace/.pra-venv` — the venv with Flask + SQLAlchemy + pytest; run with `TMPDIR` on the home filesystem): **296 passed, 2 skipped** across `test_public_api.py`, `test_public_api_clv_and_limit.py`, `test_proj_mean.py`, `test_bet_tracker_dedup.py`, `test_bet_tracker_sport.py`, and 15 contest test files (store, service, api, cashout, engine, admin, sync, halftime, blackjack, altlines, sgp, names, ncaab, notify, ratelimit).
- Full suite: attempted (`pytest tests/ -q` in the same venv) and stopped after ~10 minutes without completing — the repo suite includes long-running model/backtest tests unrelated to this change, and produced no failures in the portion that ran (output is buffered, so no partial pass count is claimed). The targeted subset above, which covers every file this branch touches, is the verification of record.

## What did not change

No endpoint behavior, response shapes, or business logic changed. The only code changes are: 8 new index definitions in the two existing DDL homes, one new batched-read helper (`_bet_dicts`) plus its call sites, batched leg loading in `_settle_ready` / `_open_bets_for_cashout` / `visible_bets`, and distinct-game dedup in `_games_for`.


## Recommendations implementation (Dec 1)

Implements the audit's flagged recommendations (F3 residual + the F9 list) on the same branch, `perf/api-index-audit`, as three commits on top of the audit commit `b451404`: `645a8d1` (public_api), `c70b1d4` (contest store + halftime), `543be5b` (main.py handlers). Nothing merged, pushed, or deployed; no production database touched.

**Verification method.** The audit's throwaway harness was rebuilt to its specification: 30,043 synthetic `bets` rows (30,000 seeded-RNG rows plus 43 hand-set rows covering edge-band/bin boundaries, percent-valued edges, and a three-way book-leaderboard tie whose first-appearance order is not alphabetical), built through the repo's own `BetTracker` schema code; and a synthetic contest (4 entries, 5 games, 7 bets, 10 legs, a halftime window in progress) built through `contest/schema.py` + store functions. Every changed path was captured end-to-end (full JSON/HTML output plus statement counts and DBAPI rows-fetched) before and after the change, on identical data, and diffed exactly. Results below are MEASURED on that harness (SQLite) unless labeled STATIC. The harness lives at `~/workspace/api-index-audit-harness/` (harness.py + golden captures), outside the repo so the branch diff stays implementation-only.

### 1. F3 residual — `/api/public/analytics/deep-dive` (`get_analytics_deep_dive`)

Edge buckets and the book leaderboard are now aggregated in SQL over the same scoped predicate; the scoped full-history row transfer to Python is gone. The band CASE and the `_edge_frac` normalization (`ABS(edge) >= 2` → /100) are generated from `_EV_BANDS` / expressed in SQL so the definitions keep one home. Leaderboard ordering is reproduced exactly in SQL: count DESC, ties by first appearance in (game_date, id) order, via a first-appearance CTE — the harness's three-way tie (tiebookb / TieBookC / tiebooka, in that order) comes back in the same order. The bankroll curve and EV headline still read the EV rows per-row, as sanctioned: the curve is sequential per-row math (per-day flat/Kelly accumulation), and the headline dedupes on (date, game, player, bet type) after Python-side book-suffix stripping, which has no clean SQL equivalent. Float columns are CAST to DOUBLE PRECISION inside the aggregates so Postgres — where the columns are REAL (float4) — accumulates in float8, matching the Python sums replaced (STATIC for Postgres; the SQLite harness accumulates in float8 natively).

- Equivalence: **IDENTICAL** on all five harness call variants (default, system=NRFI, system=ev, sport=nhl, alternate bankroll/Kelly/cap).
- Rows fetched (default call): **27,714 → 7,912** (−71%; the remainder is the EV per-row read the curve needs, plus per-day model aggregates). system=NRFI: 10,240 → 7,908. sport=nhl: 3,302 → 1,101. Statements 4 → 5 (two aggregate queries replace the one big row read).

### 2. `/model-health` and `/edge-analysis` (main.py)

**`/edge-analysis` — SQL aggregation.** Two aggregate queries (per system × bin, and all-systems × bin) plus a DISTINCT system list replace the whole-season row fetch and Python bucketing. Bin membership is on the raw edge with the CASE generated from the handler's `BINS`; the per-system population still includes systems whose rows are all unscorable or edge-less (they appear with no buckets, as before). The CLV t-stat is rebuilt from SUM / SUMSQ / COUNT with the variance floored at 0; the old quirk that exactly one CLV value yields mean_clv = None is preserved deliberately.

- Equivalence: **IDENTICAL** (default and ?since= variants). Rows fetched: **24,915 → 60** (default), 9,178 → 59 (since). Statements 1 → 3.

**`/model-health` — bounded TTL cache, 60 seconds**, keyed by (season, since), in the codebase's in-process cache style. SQL aggregation was not used here: the headline statistic is the AUC, a pairwise rank statistic over the season's full probability distribution (plus Brier scores and CLV t-stats per system), which does not reduce to clean aggregates; the cache achieves bit-identical output with zero rows moved on repeat polls. Only the per-system stats are cached — the GCS data-master freshness block still runs on every call, so freshness ages are never served stale.

- Equivalence: per-system stats **IDENTICAL** (default and ?since= variants). The only differing lines in the golden diff are `freshness.*.age_hours` (33.5 vs 33.6): the harness stubs the GCS blob timestamp fixed while the handler computes age from the live clock, and the two captures ran minutes apart across a 0.1h rounding boundary. That is clock drift in the test fixture, not a code difference — the freshness block is uncached in both versions.
- Repeat call inside the window: **0 statements, 0 rows fetched**, body identical. Cold call unchanged (1 statement, full-season read).

### 3. F2 follow-on — `/api/public/stats/summary` (`get_summary_stats`)

The materialized/rolled-up variant was **not** implemented (it changes freshness semantics). Implemented instead as a **60-second in-process TTL cache** keyed by sport, the codebase's `_GAME_ODDS_CACHE` pattern; the freshness window is exactly **60 seconds** from the first (cold) call for that sport. Callers receive fresh row-dict copies so a caller mutating a result cannot corrupt the cached entry. The SQL itself is untouched (it is Postgres-only — `::numeric` casts — so the golden drives the function through a fake engine with canned mapping rows: what is under change is the caching wrapper, and the wrapper's outputs are compared exactly).

- Equivalence: outputs **IDENTICAL** across cold call, repeat call, and a different-sport call. Query executions: 2 → **0** on a repeat call inside the window; a different sport executes (separate key); aging the cache past the TTL re-executes (verified).

### 4. `contest/store.py write_quotes` — dialect-aware upsert

The per-quote SELECT + INSERT/UPDATE pair is now one `INSERT ... ON CONFLICT (game_id, market, side) DO UPDATE SET line/price/fetched_at/source = excluded.*` per quote — the PK is exactly the conflict target, and `ON CONFLICT ... excluded` behaves identically on Postgres and SQLite. The DO UPDATE sets exactly the four fields the old UPDATE set; no other column exists outside the key.

- Equivalence: **IDENTICAL** final `contest_quote` contents after an insert-only call and after a mixed update/insert call with a NULL line and a NULL source. Statements: 10 → **5** (first call), 8 → **4** (second call).

### 5. `contest/store.py _grade_open_legs` — batched UPDATE

Grading is unchanged (`grade_leg` per leg, in Python, same inputs). The writes are now a single `UPDATE ... SET result = CASE id WHEN ... END, graded_at = :t WHERE id IN (...)`; `graded_at` was already the same `now` for every leg.

- Equivalence: **IDENTICAL** across a full settle + void sequence — every leg result, bet status/payout, entry balance/status, and ledger row matches. Leg UPDATE statements: 6 → **1** (settle), 3 → **1** (void).

### 6. `/dashboard` (main.py) — one GROUP BY query

The 10 sequential per-system aggregate SELECTs are one `GROUP BY system` query with the same FILTER aggregates and the same 30-day window expression; the page's fixed system list still drives row order, and a system with no rows in the window falls back to the same (0, NULL, NULL, 0) tuple its per-system query returned (so a missing system renders exactly as before, including the avg-edge `0.0 → "-"` falsy case, which the harness exercises). The handler's SQL is Postgres-only (`TO_CHAR` / `INTERVAL`), so the golden drives both versions through a query-pattern stub fed from one canonical dataset: what is under change is the Python-side assembly, and the rendered HTML is compared exactly; the SQL-side equivalence is standard GROUP BY semantics (STATIC).

- Equivalence: **IDENTICAL** HTML (default and ?system=K&days=3). Aggregate statements: 10 → **1** (11 → 2 total including the unchanged recent-bets query).

### 7. `/admin/backfill-notes` (main.py) — batched UPDATEs

The per-bet UPDATE loop now collects (notes, bet_id) pairs in the original iteration order and issues them as one executemany per system, inside the same per-system transaction. Order is preserved, so a later CSV row still overwrites an earlier one for the same bet (the harness includes a duplicate-row case and verifies last-write-wins), and the `updated` counter still counts executions, not distinct bets. `build_rationale` is now called once per (row, system) with matching bets instead of once per bet — it is a pure formatter of the row, so the produced notes are unchanged.

- Equivalence: **IDENTICAL** response JSON and identical final `notes` for every bet of the target date, including the OUTS→K system mapping, a rationale that returns empty (no update), a wrong-date CSV row (filtered), and an unmatched CSV row. UPDATE statements: 15 → **2** (one executemany per system with updates).

### 8. Halftime pass (`contest/halftime.py`) — batched stored-quote lookup

Implemented (it dropped in cleanly): `halftime_pass` now runs in three phases — price/write fresh quotes for every at-halftime game, answer all "newest stored halftime quote" lookups with **one** `SELECT game_id, MAX(fetched_at) ... GROUP BY game_id` query, then advance the windows in the original event order. Windows are per-game independent, so the reordering is not observable; a game whose event repeats in one poll still sees its own phase-1 writes, because the batched lookup runs after all of them (and a game only needs the lookup when its own fresh-quote write produced nothing).

- Equivalence: **IDENTICAL** window states, `contest_halftime` rows, and `contest_quote` rows on a three-game poll (one fresh-quote game, one stored-quote game that opens, one with nothing). MAX(fetched_at) queries: 2 → **1** (and stays 1 for any number of at-halftime games). Total pass statements 15 → 12 (includes the write_quotes upsert savings from item 4).

### Not implemented (per the audit's own judgment, confirmed)

- `get_picks` optional `book` filter index — not worth its write cost. Not added.
- Contest `leaderboard` / `reconcile` — inherent full-ranking reads. Unchanged.
- F10 cockpit item — not a database problem. Unchanged.

Nothing else was skipped: the halftime item (8) was rated negligible by the audit but dropped in cleanly, so it is implemented rather than skipped.

### Verification (implementation)

- **Golden-output equivalence:** every changed path above was diffed exactly (full JSON/HTML output) before vs after on the rebuilt synthetic harness — all IDENTICAL, with the two explained exceptions: the model-health freshness `age_hours` clock drift in the fixture (item 2) and the summary section's after-only expiry probe (item 3). Statement and rows-fetched counts are quoted per item.
- **Tests:** the audit's targeted subset (20 files) plus the three further files that touch the changed handlers (`test_contest_halftime_capture.py`, `test_admin_auth.py`, `test_model_health_gate.py`): **358 passed, 2 skipped** in `~/workspace/.pra-venv` — the audit's 296 passed / 2 skipped baseline is contained in that run, and the skip count is unchanged. A repo-wide grep confirms no other test file references the changed functions.
- **Full suite:** attempted with a 9-minute bound; it reached ~49% and was stopped by the bound without completing — the same behavior the audit recorded (long-running model/backtest tests dominate the suite). The output produced showed passes only, but no partial pass count is claimed; the targeted subset above, which covers every file this implementation touches, is the verification of record.
- **Scope check:** `git diff b451404..HEAD --stat` on the branch touches exactly four files — `mlb/runners/public_api.py`, `main.py`, `contest/store.py`, `contest/halftime.py` (+275/−128). No endpoint behavior, response shape, or business logic changed; no schema or index changes were needed for this round (the audit's indexes from `b451404` are what the new aggregate queries read through).
