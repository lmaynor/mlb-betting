# BNK-10 — Action Network NBA Props Discovery Spike — 2026-11-16

Question: can Action Network's NBA props boards (main AND alternate) be read as JSON by date, how far back do they resolve, and does that make the retail alt-rung hypothesis (value in +150/+300 rungs priced off our distributions, Nov 11 alt-ladder audit) testable historically?

Method: direct calls from this VM with the declared User-Agent `Beezy Research (beezy.fyi; research@beezy.fyi)`, ~1 req/s with jitter, no login, no credentials. Every claim below is from a response actually received (status codes and row counts logged in `action-network-spike/probe_log.json` and `probe_log2.json`; sample payloads in `action-network-spike/samples/`).

## Verdict: GO WITH LIMITS

| Surface | Current dates | Historical | Verdict |
|---|---|---|---|
| Main boards (points / rebounds / assists / threes + combos) | full | real-book rows confirmed 2025-01-15 → today; consensus-only at 2024-01-15 | **GO** |
| Opening-line series (book 30) + consensus (book 15) | full | same horizon; openers validated vs BettingPros (below) | **GO** |
| Alt boards as two-sided alt O/U ladders (DK/FD-style rungs) | do not exist on any surface probed | do not exist | **NO-GO on this source** |
| Alt boards as milestone stacks (one-sided "N+ " Yes prices per book) | full | populated at every ladder date incl. 2025-01-15 | **GO WITH LIMITS** (one-sided; see limits) |

The headline split: Action Network is a strong second source for main-line history and a real source for milestone pricing. It does **not** close the Nov 11 audit's central gap — no surface returns a retail book's two-sided alternate ladder for a past date. The forward alt path stays Novig ladders plus the OddsAccum tier="full" accumulator (LAD-04).

## Endpoint inventory

**Primary (the whole game):** `GET https://api.actionnetwork.com/web/v2/scoreboard/nba/markets`
- Params: `bookIds` (comma-separated), `customPickTypes` (exactly ONE type per call), `date` (YYYYMMDD, ET slate date). No auth. Works with the declared UA plus `Origin`/`Referer` set to actionnetwork.com. All successful calls in this spike were HTTP 200.
- Multi-type calls fail: two types (main + milestone) and the 16-type milestone bundle both returned **400** `{"message":"Invalid data submitted as payload","errorCode":"INVALID_DATA"}`. Omitting `customPickTypes` also 400s. Adding a `gameId` param also 400s. One market = one call; budget accordingly.
- Books requested throughout: 15 (AN consensus), 30 (Opening), 68 (DraftKings), 69 (FanDuel), 75 (BetMGM), 123 (Caesars). Book coverage in responses varies by date and market (details below); BetMGM was absent from all 2026-11-16 responses yet present on 2026-11-13/14 and most historical dates.
- Core bet types: points `core_bet_type_27_points`, rebounds `core_bet_type_23_rebounds`, assists `core_bet_type_26_assists`, threes `core_bet_type_21_3fgm`, PRA `core_bet_type_85_points_rebounds_assists`, PR `86`, PA `87`.
- Milestone types (the "alt" boards): rebounds has 16 thresholds (2+,3+,4+,5+,6+,7+,8+,10+,12+,13+,14+,15+,16+,17+,18+,20+) as `core_bet_type_202_<id>_player_rebounds_milestones_<n>_or_more`; points has 10 thresholds (5+…50+) as `core_bet_type_201_<id>_player_points_milestones_<n>_or_more`. Alt groups also exist for assists (PropTypeID 366) and three-pointers (364) per the site's board config; their threshold keys follow the same pattern (groups confirmed, keys not individually probed).

**Page SSR (`__NEXT_DATA__`)** at `www.actionnetwork.com/nba/props/<slug>?date=YYYYMMDD` also embeds the board JSON and returns 200 with the declared UA, but it is strictly poorer than the API: alt pages embed only the default sub-market, and real-book rows are truncated (the alt-rebounds SSR carried 2 rows each for books 49/68 vs 59 DK rows via the API for the same threshold/date). Use the API, not the pages.

**Game-detail surface (the last alt hope): NO.** The game page (`/nba-game/<away>-vs-<home>/<gameId>`, 200, 805 KB) embeds `game.markets` containing only game lines (spread/total/moneyline, books 15/30) — zero player-prop outcomes, zero alt-flagged outcomes. Its props load client-side from the same date-scoped bulk endpoint. Combined with the 400s on every bulk-endpoint variant (all-types, gameId filter, multi-type), there is no per-game alt surface on the open web app.

## Schema inventory — the decisive fields

Response shape: `games[]`, `players[]` (id → full_name, team_id), `market_rules`, and `markets` keyed by book id → `event` → market-type key → `outcomes[]`. Each outcome carries: `event_id`, `player_id`, `side` (over/under; `noside` for milestones), `value` (the line, or the milestone threshold), `odds` (American), `market_id`, `outcome_id`, `is_live`, `is_alt_market`, `line_status`, `period`, plus `bet_info` (ticket/money %) and, on some books, AN's own `edge` / `projection` / `bet_quality` / `is_best`.

Decisive answers:
- **(a) Alt rungs per book with each book's own odds?** For two-sided alt O/U: **no** — across ~7,000 main-board outcomes sampled (assists + rebounds, 9 dates), `is_alt_market` was false on every row and no alt outcomes ride along with the main types. For milestones: **yes** — each book quotes its own Yes price per threshold (e.g., 2026-11-16, 10+ rebounds: DK 59 players, FD 66, Caesars 41, consensus 88).
- **(b) Rungs per player?** Milestone stacks assemble across calls: sampling 3 of the 16 rebound thresholds for 2026-11-16, DK priced 86 players with 59 carrying ≥2 thresholds (e.g., Jarrett Allen 5+ −1820 / 10+ +121 / 15+ +1040); Caesars 86 players / 32 with ≥2; consensus 106 / 85. FD was present at only one sampled threshold (book-selective); BetMGM had zero milestone rows that date.
- **(c) Which books?** DK and Caesars are the reliable milestone books; FD intermittent; BetMGM intermittent-to-absent on milestones. Main boards: DK/Caesars/FD/BetMGM all appear on recent dates, but historical coverage is book-selective by era (below).
- **Odds reach:** milestone prices span −20000 to +3500 and land in the +150/+300 band routinely (2026-11-16 across 3 thresholds: DK 22 rows in band, Caesars 23, consensus 26).
- **Timestamps: none per row.** The payload is a single state per date — live state for upcoming dates, final (closing) state for completed dates. There is no intraday history and no per-quote update stamp (BettingPros has both an opener flag and an `updated` stamp; AN has the book-30 opening snapshot instead). One date = one snapshot.
- **Opening line:** yes, as the book-30 series in the same response (validated below).

## Date-depth test (all HTTP 200; rows = outcome rows in the response)

Alt-rebounds, milestone 10+ (`core_bet_type_202_741_...`):

| Date | Games | Rows | Books present |
|---|---|---|---|
| 20261116 | 8 | 342 | 15, 30, 68, 69, 123 |
| 20261113 | 9 | 441 | 15, 30, 68, 69, 75, 123 |
| 20261101 | 4 | 197 | 15, 30, 68, 69, 75 |
| 20261022 | 2 | 95 | 15, 30, 68, 69, 75 |
| 20260412 | 15 | 486 | 15, 30, 68, 69 |
| 20260115 | 9 | 364 | 15, 30, 68, 69, 75 |
| 20250115 | 11 | 299 | 15, 30, 68, 75, 123 |
| 20240115 | 11 | 70 | **15 only** |

Assists, main board (`core_bet_type_26_assists`):

| Date | Games | Rows | Books present |
|---|---|---|---|
| 20261116 | 8 | 818 | 15, 30, 68, 69, 123 |
| 20261113 | 9 | 953 | all six |
| 20261101 | 4 | 394 | 15, 30, 68, 69, 75 |
| 20261022 | 2 | 204 | 15, 30, 68, 69, 75 |
| 20260412 | 15 | 506 | **15, 30 only** |
| 20260115 | 9 | 843 | all six |
| 20250115 | 11 | 1,045 | all six |
| 20240115 | 11 | 280 | **15 only** |

Horizon: real-book boards are populated from **2025-01-15 through today** at every rung of the ladder (the owner's probes independently confirm 2025-04-15 playoff assists). At 2024-01-15 the games and structure return but only the consensus series carries rows — the real-book archive starts somewhere in the 2024-25 season. Book presence is not uniform inside the horizon: on 2025-01-15 rebounds, FanDuel is entirely absent from AN's response and BetMGM carries 8 rows, while DK/Caesars are full; on 2026-04-12 assists, only books 15/30 carry rows while the same date's milestone board has DK/FD. Treat per-(date, market, book) coverage as a measured variable in any build, not a constant.

## Validation diff — AN vs our banked BettingPros panel (rebounds, 2025-01-15)

Same-date, full-population comparison. AN side: `api_rebounds_20250115.json` (1,300 rows, 11 games). Banked side: `Odds/bettingpros_nba/rebounds/2025-01-15.parquet` (local mirror `res07-work/data/`, 3,384 rows). The preferred 2026-11-15 diff could not run: no Nov 2026 BettingPros rebounds panel exists under the documented GCS path (prefix listing for `Odds/bettingpros_nba/rebounds/2026-11-` returned empty), so the deep-history point carries the headline, per the brief's fallback.

- **Player overlap:** AN 174 players with real-book rows; BP 186 (main, over); **172 shared — 99% of AN's players, 92% of BP's.**
- **Book overlap:** DK, Caesars, BetMGM match by name; FanDuel unmatched because AN returned no FD rows that date (BP has 336 FD rows). Matched (player, book) pairs: 244 (DK 130, Caesars 110, BetMGM 4).
- **Line agreement (over side, current vs BP main non-open):** **88.1% exact** (215/244); mean signed difference **+0.049** rebounds (AN − BP), median 0.0; every disagreement is a full rebound (books hanging genuinely different lines, e.g. 9.5 vs 10.5), never a half-point quoting offset. By book: **DraftKings 97% exact, mean 0.000 (n=130)**; Caesars 79% exact, mean +0.118 (n=110); BetMGM n=4, too thin to grade that date.
- **Opener validation (AN book 30 vs BP `is_open` rows):** 75 matched pairs, **90.7% exact, mean signed difference 0.000** — the book-30 series is what it claims to be.
- **Consensus validation (AN book 15 vs BP per-player modal line):** 173 players, 82.7% exact, mean +0.003.

Read: AN's lines are the same lines BP banks, from an independent pipeline, with no systematic offset. The disagreements are the known cross-source noise (snapshot timing on a moving line), concentrated at Caesars. AN is trustworthy as a second panel and as the opener/consensus source.

## Build cost (the build this spike would green-light)

Scope: main boards (7 calls/date: points, rebounds, assists, threes, PRA, PR, PA) + milestone boards (rebounds 16 + points 10 + assists/threes est. ~20 combined ≈ 46 calls/date) ≈ **53 calls per board-date**. One call per market is forced by the 400 behavior above.

- **Volume:** ~210 board-dates per NBA season (regular season + playoffs) → **~11,100 calls/season**; two seasons of real-book depth (2025-26 + 2026-27 to date, plus the 2024-25 tail from Jan 2025) ≈ **~19,000–22,000 calls**.
- **Time:** at the polite 1 req/s with jitter, ~3.5–4 hours per season of pure request time; run as an overnight batch, resumable by partition (skip dates already banked), it is a non-event operationally. Observed payload sizes: main boards 90–570 KB, milestones 50–280 KB.
- **Storage:** raw-first JSON (gzipped) ≈ 0.4–0.6 GB/season; normalized parquet (one row per outcome, partitioned by date/market) a few hundred MB/season. Bank at `gs://concrete-crow-445205-m4-mlb-data/Odds/actionnetwork_nba/{market}/{date}.json.gz` with the normalized parquet beside it, mirroring the `bettingpros_nba` layout, so existing loaders diff against it with no new conventions.
- **Forward running:** ~53 calls/day for the closing state, or ~150/day at 3 snapshots if intraday states are wanted later. Trivial either way.
- **Sequencing note:** build main boards first (the validated, highest-value surface), milestones second, and record per-(date, market, book) row counts in the banking ledger so the coverage holes measured here (FD Jan 2025, BetMGM intermittency, consensus-only pre-2025) are data, not surprises.

## Caveats

- Action Network publishes no public data API; these are the web app's own endpoints, used here at research scale and research politeness (declared UA, ~1 req/s, no auth bypass, no PRO-gated content — note the payload nonetheless includes AN's `edge`/`projection` fields on some books; a build should decide explicitly whether to bank or drop those fields).
- Milestone prices are one-sided: no de-vig is possible from a single book's Yes price. The +200-rung test on this data runs as our distribution vs best/consensus milestone price across books, the same framing the audit applied to Bovada/DFS milestones — usable, but it is not the two-sided retail ladder test, and results must not be reported as if it were.
- One snapshot per date means AN backfill cannot speak to intraday movement or decision-time prices; it complements the forward accumulator, it does not substitute for it.

Samples: `~/workspace/beezy/action-network-spike/samples/` (23 payloads: main boards × 9 dates, milestone boards × 10, rung-stack thresholds, one game page). Drivers: `probe_driver.py`, `probe_driver2.py` in the same folder.
