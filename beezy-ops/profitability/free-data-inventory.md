# beezy — Free-data inventory

Built: 2026-11-10. Repo evidence: `~/workspace/mlb-betting-fix` (read-only research, not modified).
Prior research reconciled: `~/workspace/beezy/odds-provider-scan.md` (Nov 3, 2026) and
`~/workspace/beezy/propline-legitimacy.md` (Nov 3, 2026), plus
`~/workspace/beezy/soccer-vertical-scope.md` (Nov 3, 2026) and
`~/workspace/beezy/parlayapi-pitch-v3.md` (Oct 23, 2026).

Mandate this answers: beezy hunts occasional edges in soft markets. The one
proven / most-promising soft market in the repo evidence is NHL goalie saves
(detectable information beyond the market in 4 of 4 seasons, pooled ROI flattered
by a market-wide Under bias, verdict UNDETERMINED pending closing-line value —
`docs/analysis/nhl_xg_saves_goals_validation_2026-10-16.md`). Every free addition
below is therefore scored first on whether it helps saves / SOG and other thin
prop markets, not on general completeness.

Budget rule applied: reallocate current spend yes, new paid sources probably
no, FREE first.

## Answer first

1. **Evidenced current data spend is $5/mo, and even that figure is stale.**
   $5/mo is the last VERIFIED dollar price for ParlayAPI (owner pitch, Oct 23,
   2026; scan, Nov 3, 2026). The repo now runs a 100,000-credit/mo ParlayAPI
   plan (`nba/config.py`, "confirmed applied 2026-11") whose dollar price is
   **nowhere in the repo — UNVERIFIED**. The August 2026 account that hit its
   cap was a 20,000-credit "starter tier" (incident doc, Aug 27, 2026). Do not
   quote $5 as the current invoice until the 100k plan's price is confirmed
   from the actual ParlayAPI account / invoice.
2. **Everything else the models consume today is $0 as evidenced** — free
   tiers, public league APIs, public exchange market data, and free crawls.
   That includes SportsGameOdds (free Amateur tier, not its $149 paid tier),
   BettingPros (zero-credit public crawl), BestBook (no-key SSE), Kalshi and
   Novig public market data, and all league / open-data sources in §2.
3. **The $30/mo The Odds API "reliability anchor" is not current spend.**
   The scan frames $30 as a bench to switch on if ParlayAPI fails, and its
   decision rule ("ParlayAPI + The Odds API at $30 = $35/mo total") is a
   fallback, not a statement that $30 is being paid. Repo code still carries
   The Odds API on its free tier (500 credits/mo). Flagging this as a
   disagreement with the brief's starting assumption — see §4.
4. **The biggest free wins are already coded but not fully exploited:**
   NHL shift-chart / TOI data, BestBook price history, Kalshi candlestick /
   order-book banking, and the two free odds spot-checkers (PropLine free,
   OddsPapi free) that together give beezy a closing-line series — exactly
   what the saves study said it lacked to decide if the saves edge is real.

Price marking: **VERIFIED** = a source document in the repo / beezy folder
(or a provider page checked in the Nov 3, 2026 scan) with a date is cited.
**UNVERIFIED** = no such source was found; no price is invented to fill it.

---

## (a) Current-spend table

Only sources with code / jobs / docs actually consuming them in the repo are
listed as "current". Trial candidates that are not consumed are in §2.9.

| Source | Feeds what | Cost / mo | Status |
|---|---|---:|---|
| ParlayAPI | Primary live odds, all sports: NBA / NHL / NFL / MLB props + game lines; soccer EPL + UCL game lines (600 credits/mo per soccer league in the shared pool) | **$5 — VERIFIED** for the base tier as of Oct 23 / Nov 3, 2026 (pitch v3; odds scan). **Price of the current 100k-credit plan: UNVERIFIED** — see §2.1 | Paid, current primary |
| SportsGameOdds (SGO) | MLB inning markets ParlayAPI cannot express (NRFI / YRFI, 1st-inning 3-way, F5, F1H) spliced into the MLB snapshot; fallback when ParlayAPI returns empty | **$0 — VERIFIED** free Amateur tier: 2,500 objects/mo, 10 req/min (SGO deploy notes, usage confirmed May 12, 2026; odds scan Nov 3, 2026). Paid Rookie is $149/mo ($99 billed yearly) — VERIFIED, scan Nov 3, 2026 — **not** what beezy is on | Free tier, current |
| The Odds API | Legacy / secondary NBA odds code (`nba/odds/theoddsapi.py`, `nba/config.py`); bench / second source in the scan | **$0 currently — VERIFIED** free tier 500 credits/mo (`nba/config.py`). $30/mo for 20K credits — VERIFIED, scan Nov 3, 2026, provider's own pricing — is a **proposed** anchor, not evidenced as paid | Free tier, dormant / bench |
| BettingPros (public `/v3`) | Live multi-sport props filler (NFL / NHL / NBA, incl. Novig + ProphetX books ParlayAPI misses) + historical prop backfill for MLB / NHL (`Odds/bettingpros_nhl/{saves,goals,points,assists,…}`, 2022-10 → 2026-10) | **$0 — VERIFIED as zero-credit in code** (`ev/bettingpros_live.py`: "ZERO-credit live multi-sport prop feed"). No paid plan or API licence is evidenced in the repo | Free crawl, current |
| BestBook (bestbook.app) | Third live line source for NFL / NBA / NHL / CBB props + game lines; Pinnacle is in this feed | **$0 — VERIFIED in code**: cookie-only auth, no account, no key (`mlb_core/odds/bestbook.py`, probed Oct 30, 2026) | Free, current; ToS risk accepted by owner Nov 1, 2026 — §2.4 |
| Kalshi (public market data) | Sharp no-vig reference + execution venue research: game lines, props, RFQ, soccer legs; mid-price ingested as a synthetic book | **$0 for market-data reads — VERIFIED in code** (`mlb_core/odds/kalshi.py`: "Market-DATA endpoints are PUBLIC — NO auth / api key required"). Trading would need API-key + RSA signing; no data fee is evidenced | Free reads, current |
| Novig (public catalog) | Exchange reference / shadow execution: public `/v3/public/*` catalog and book; paper sandbox only in code | **$0 for public reads — VERIFIED in code** (`ev/novig/client.py`). Paper sandbox is $10,000 play money; production trading is refused in code until the owner enables it. No data subscription price is evidenced | Free reads, current (paper/shadow) |
| NHL official APIs | NHL backbone: schedule, score, boxscore, landing, play-by-play, roster, standings; shift charts + official TOI splits | **$0 — VERIFIED**: `api-web.nhle.com/v1`, no auth (probed Oct 14, 2026); `api.nhle.com/stats/rest/en`, no auth | Free, current |
| SportsBlaze (cache) | NBA backbone: seasons / teams / players / schedule / box scores | **$0 as evidenced**: `https://cache.sportsblaze.com`, no auth (`nba/config.py`, `nba/data/sportsblaze.py`). No price is stated anywhere in the repo — treat any future charge as UNVERIFIED until sourced | Free as used, current |
| ESPN site API (unofficial) | NBA injuries, rosters / crosswalk, scoreboard + summary grading; NBA shot PBP via hoopR (below); daily projections scoreboards for other sports | **$0 — VERIFIED as public, no auth** in code (e.g. `nba/data/espn_injuries.py`, observed Oct 14, 2026; `ev/grade_props.py`) | Free, current; unofficial, no SLA |
| hoopR / sportsdataverse GitHub releases | NBA ESPN box scores + play-by-play mirrored byte-for-byte (fixes SportsBlaze's missing 2026-27 season and UUID id problem) | **$0 — VERIFIED**: GitHub release parquet, no auth, no quota (`nba/data/hoopr.py`) | Free, current |
| Official NBA injury report PDFs | Historical, pre-game, status-level NBA availability (Out / Doubtful / Questionable / Probable / Available), back to 2021-10 | **$0 — VERIFIED**: public CDN `ak-static.cms.nba.com/referee/injury/`, no auth (verified Oct 16, 2026) | Free, current |
| Kaggle datasets (NBA) | `eoinamoore/historical-nba-data-and-player-box-scores` (stats.nba.com lineage) ingested; `wyattowalsh/basketball` (nbadb inactives) built against its schema | **$0 as evidenced; price UNVERIFIED in repo.** Code notes nbadb "needs Kaggle credentials and none were available" and it has **never run on real data** (`nba/data/nbadb_inactives.py`) — do not count it as a live feed | Free as used; nbadb dormant |
| nflverse + ffverse | NFL backbone: schedules (with closing spread / total / ML), players crosswalk, weekly player / team stats, rosters, injuries, depth charts, snap counts, PBP, participation, FTN charting, Next Gen Stats, PFR advanced, ff_opportunity (registered, opt-in) | **$0 — VERIFIED**: GitHub release parquet on `nflverse/nflverse-data` (+ `ffverse/ffopportunity`), mirrored byte-for-byte (`nfl/config.py`) | Free, current |
| MLB Stats API | MLB schedule, probable pitchers, box scores, rosters; **settlement source of record** (provider-independent) | **$0 — VERIFIED as public** in code: `statsapi.mlb.com/api/v1/…` (`mlb_core/data/lineups.py`, `game_result`) | Free, current |
| Baseball Savant / Statcast via pybaseball | MLB pitch / PA data (Statcast master, ~963k PA rows, 2021–present), six Savant leaderboards, swing/take values | **$0 — VERIFIED as public** in code: `baseballsavant.mlb.com` CSV / leaderboard endpoints; `pybaseball==2.2.7` in `requirements.txt` | Free, current |
| Baseball-Reference via pybaseball | Pitching stats substitute (ERA / FIP / WHIP / SO9 / BB9, pickoff / SB-allowed) — used because FanGraphs blocks cloud IPs with 403 | **$0 as evidenced** in code (`mlb_core/data/auxiliary_features.py`). Note: this is B-Ref *pages via pybaseball*, **not** Stathead (see §2.9) | Free as used, current |
| Open-Meteo | MLB game weather + NFL kickoff weather (forecast + archive) | **$0 — VERIFIED in code**: free, no key (`mlb_core/data/weather.py`; `nfl/data/weather.py`, 16-day forecast horizon, 2 s timeout, fail-neutral) | Free, current |
| RotoWire NHL lineups page | Confirmed starting goalies (+ PP units / injuries) for today / tomorrow — the single most valuable saves input the Oct 16 study named | **Price UNVERIFIED — no price in the repo.** Access is by a verbal phone agreement with the owner; the module itself notes RotoWire's terms Art. VI bar automated access without written consent and says "get it in writing" (`nhl/data/rotowire_lineups.py`) | Current, agreement at risk until written |
| Soccer Phase 1 stack (§2.8) | football-data.co.uk, Understat, ClubElo, Reep Register | **$0 — VERIFIED**: "All Phase 1 soccer sources are free; the vertical runs at $0 data spend" (`docs/DATA_LICENSES.md`, Nov 3, 2026) | Free, current |

**Evidenced monthly total: $5/mo at the last verified ParlayAPI price, with
the current 100k-credit plan's dollar price UNVERIFIED.** Every other line
above is $0 as evidenced. Infrastructure (GCP Cloud Run / GCS / Cloud SQL,
Vercel) is not data spend and is out of scope for this inventory.

---

## (b) Per-source detail — current sources

### 2.1 Odds — paid / credit-metered core

**ParlayAPI — primary, credit-shared, no historical props.**
`parlay-api.com/v1`, key in Secret Manager (`parlay-api-key` → `PARLAY_API_KEY`).
Same response shape as The Odds API except prop outcomes are `"Over <player>"`
with `description="<player>"`. Billing: props 1 credit per (event × market);
whole-slate game lines 1 credit per market; `oddsFormat=american`. Pinnacle is
included among its books (`nba/config.py`).
Current allocation of the single shared 100,000-credit pool (owner decisions
Nov 1 and Nov 3, 2026, pinned by `tests/test_parlay_budget.py`): NBA 34,400,
NHL 34,400, NFL props sweep 29,000, soccer EPL 600 + UCL 600, historical pulls
500, reserve floor 500 = 99,500 committed in the winter profile; the MLB
snapshot ceiling (19,500) is separate and paused in the offseason, resuming
only after a rebalance. NHL prop markets banked: `player_goals`,
`player_shots_on_goal`, `player_points`, `player_assists`,
`player_total_saves` — saves are "not posted until goalies confirm — often
empty early in the day, but still charged". NBA core: points / rebounds /
assists / threes / PRA. Alternate ladders are deliberately not banked (they
roughly double cost).
Limits that matter: **no historical player props** — the accumulator banks
them forward or they are gone; the historical archive window for game lines
is only ~168 h and "nearly empty" for NHL (repo analysis notes). That is why
BettingPros history and the free closing-line additions in §3 matter.
History of the cap: on Aug 27, 2026 the live account hit a 20,000-credit
starter-tier cap (`OUT_OF_USAGE_CREDITS`, resets Sep 1) while SGO was healthy
at 856 / 2,500 — the drain was two never-retired scheduler jobs outside the
ledger. Lesson kept in the repo: a shared key is only as good as every caller
writing to the same ledger.

**SportsGameOdds (SGO) — free-tier inning specialist + fallback.**
`api.sportsgameodds.com`, client `mlb_core/odds/sgo.py`. One `/v2/events`
call returns the full MLB slate with every market, billed as N objects
(one per game). Amateur tier: 10 req/min (code paces at 7 s), 2,500
entities/mo. Runners never call SGO live; they read the GCS snapshot
`Odds/sgo/latest.json`. SGO is kept because ParlayAPI has no inning markets.
Its offshore denylist excludes Pinnacle downstream in the MLB path — a
policy choice, not a data absence (SGO itself carries Pinnacle on paid
plans per the scan; free-tier sharp-book inclusion is not evidenced here).

**The Odds API — free tier in code, $30 bench in the scan.**
`api.the-odds-api.com/v4`, key in Secret Manager (`odds-api-key`).
Repo note: player props cost 1 credit **per event**, game lines 1 credit for
the **whole slate** — "be frugal" on the 500-credit free tier. Blocked on the
office LAN (gambling category); live calls only work from Cloud Run.
Scan detail (VERIFIED Nov 3, 2026, provider's own pages): free 500 credits/mo;
20K $30/mo, 100K $59/mo, 5M $119/mo, 15M $249/mo; 1 credit per region per
market per odds call, historical calls 10 credits; featured markets refresh
60 s pre / 40 s live, props 60 s, exchanges 20 s / 10 s; history (paid only)
back to Jun 2020, props from May 2023; all five scan targets covered (Kalshi,
Polymarket, Novig, Underdog, PrizePicks). REST only — no WebSocket at any
tier in the scan. External 2026 checkers add a caveat the scan does not:
its Pinnacle prices are sourced from Pinnacle's public website and "may
incur a delay" — fine for closing-line research, not for latency arb.

### 2.2 Odds — free feeds already in production

**BettingPros — zero-credit props filler + the historical store.**
Public `api.bettingpros.com/v3` offers. Live module returns 11–14 books per
NFL prop and 5–10 per NHL prop for free, including Novig and ProphetX, and
merges **under** ParlayAPI (fills missing books / points, never overrides a
ParlayAPI price). Excluded by correctness rules: DFS / pick'em books, the
BettingPros "consensus" pseudo-book, opening-line rows, Kalshi (the venue
beezy trades against is never its own reference), and Pinnacle (book id 2 —
in the live map it is deliberately absent and the repo notes BettingPros
"never quotes Pinnacle" for NHL game lines). Historical: `Odds/bettingpros_nhl/`
holds ~1,100 days (2022-10 → 2026-10) of two-sided prices from ~14 books —
saves 184k quote rows, goals 1.47M, points 1.33M, assists 1.37M — and the MLB
backfill feeds the `odds_history` Parquet store. Caveats: one snapshot per
day in the historical set (not a closing-line series — the saves study's
central limitation), the strict `pregame` flag once discarded 46% of true
closing saves rows (fixed with a 10-minute grace window, coverage 52% → 98%),
and no published API licence for this crawl is recorded in the repo — the
repo's own DATA_LICENSES convention has no BettingPros entry. Flagged, not
hidden.

**BestBook — no-key cross-book SSE, Pinnacle included, ToS undecided.**
`bestbook.app`: GET `/` sets a 24 h `bb` cookie (the only auth), GET `/events`
streams SSE snapshots + changes. Covers NFL + NBA + NHL + CBB (game lines
only for CBB; **no MLB slate observed** on probe day, Oct 30, 2026). Rows are
already cross-book merged, with per-book two-sided quotes, exchange fees and
sizes, and `yesSince` / `noSince` change timestamps. FanDuel, Pinnacle and
bet365 are polled upstream by BestBook; other venues stream. Other endpoints
exist on the same cookie (`/prices` for pregame price history until kickoff,
`/arbs`, `/outliers`, `/dfs`) — only `/prices` is wrapped in the client.
ToS: owner decision Nov 1, 2026 enabled it as an additional line source
**with no ToS / licensing review**; the repo note says it "reads a
competitor's private, cookie-authenticated SSE endpoint (not a published
API)", that the same exposure caused the repo to rule out another provider
on ToS grounds, and that this is "the owner's accepted risk, not a cleared
one" (`docs/solutions/conventions/bestbook-needs-tos-decision.md`).
Kill switches: `BESTBOOK_DISABLED=1`, or pause the `bb-live-*` schedulers.

**Kalshi — public exchange data, the no-vig reference.**
`api.elections.kalshi.com/trade-api/v2`. Market data is public with no auth
in the repo client; its mid-price is ingested as `book="kalshi"` fair
probability — "exactly the sharp reference the soft-line +EV strategy is
starved for". RFQ, game legs, game banking and SGP rho work all sit on top
of it. External docs check (Nov 2026): public market-data endpoints need no
authentication; WebSocket and trading need signed keys; read rate limits are
tiered by account. Caveat from repo incidents: Kalshi's CDN has blocked some
Cloud Run egress IPs, and its historical backfill can return stale closing
candles — verify freshness per run, do not assume.

**Novig — public catalog, paper-only execution.**
`api.novig.com` public `/v3/public/*` needs no key; trading is signed
(NOVIG-V3) and code allows only the paper sandbox (`api.paper.novig.com`,
$10,000 play money), refusing production. No idempotency on order placement
— a POST is never retried blindly. Pre-game taker fee is 0 on `WHEN_LIVE`
markets in the client's fee model. Its shadow ledger + forward-CLV gate
(`ev/novig/`) is the repo's template for promoting a (sport, stat) slice to
a 0%-fee venue only after n ≥ 250 filled shadow plans with clustered
positive CLV. That gate discipline applies directly to NHL saves.

**Pinnacle — no direct feed. Do not budget for one.**
Pinnacle's own public API closed to the general public in July 2025
(external 2026 reporting; the repo never had a direct Pinnacle client).
Beezy gets Pinnacle prices only indirectly today: inside ParlayAPI, inside
BestBook, delayed / website-sourced inside The Odds API (EU region), and as
opening / closing columns in football-data.co.uk soccer CSVs. Any vendor
selling "direct Pinnacle" at indie prices in 2026 should be treated as a
reseller until proven otherwise.

### 2.3 NHL — the saves stack (all free)

- **Official web API** `api-web.nhle.com/v1`: schedule / score / boxscore /
  landing / play-by-play / roster / standings, all 200 with no auth
  (Oct 14, 2026). **Per-IP rate limit: HTTP 429 when two jobs overlap** —
  honour `Retry-After`, run one NHL job at a time, code delay 0.25 s.
  This is the source of record for box scores, PBP and shots with x/y:
  7 seasons, 9,977 games, 1,151,495 shot attempts in the repo's masters.
- **Official stats REST** `api.nhle.com/stats/rest/en`: `shiftcharts`
  (one row per shift, `typeCode` 517) and skater `timeonice` endpoints, no
  auth, same per-IP limit. Built Nov 5, 2026 (`nhl/data/toi_splits.py`):
  per-second skater counts → EV / PP / SH TOI splits, PP-unit guess
  (PP1 share ≥ 0.5), at 1.0 s pacing. A full shift backfill is ~9,400
  requests / ~3 h (CONTEXT.md). This is the on-ice data the xG study said
  was missing for RAPM / on-ice CF% / xGF%.
- **Own xG model** `nhl/xg/` — built precisely because the named xG sites
  cannot be used commercially (next bullet). Fit on the shots beezy already
  holds: out-of-sample AUC 0.755 (attempts) vs 0.720 for distance+angle
  logistic. Derives team / goalie xG-against, finishing talent and goals
  saved above expected. Finding for saves: **xG adds nothing for saves**
  (no-xG model c +0.75 vs +0.69; goalie GSAx persistence 0.15, below raw
  save % at 0.22). Saves value lives in workload / shots-against / starter
  confirmation, not shot quality.
- **Blocked for commercial use — do not ingest:** MoneyPuck ("free to use
  for non-commercial purposes and by journalists for ad-hoc use"; other
  purposes must inquire; credit required; unapproved scraping blocked),
  Natural Stat Trick (403 to automated fetches; treat as no automated
  access), Evolving Hockey (terms bar bots / spiders, personal use only,
  no commercial use or redistribution; only statistical *models* built
  from it may be shared, with a link). Full reading:
  `docs/solutions/conventions/nhl-data-source-licensing.md` (Oct 16, 2026).
  MoneyPuck permission is available to *ask* for in writing — that is a
  decision for the owner, not a free source today.
- **RotoWire lineups** — see the spend table. One request per refresh, no
  retries, no crawl past the one page, identifiable UA, only a small derived
  cache (team → confirmed goalie name) is stored; the game model's 30-min
  runs read the cache, never the site. Only "Confirmed" goalies are used;
  "Expected" is ignored. Fail-open to the inferred starter.
- **SportsBlaze for NHL is a dead end for box scores** (teams / players 200;
  seasons / schedule / boxscores 404, Oct 14, 2026) — do not plan on it.

### 2.4 NBA — free stack, with two blocked doors

- **SportsBlaze** `cache.sportsblaze.com` (no auth, 0.4 s pacing): seasons
  2018–19 → 2025–26 confirmed; 19 box-score stat fields. Weaknesses that
  forced the hoopR mirror: no 2026-27 season, and player ids are UUIDs that
  join to neither ESPN nor the odds layer (identity bridge covers 505 / 629).
- **ESPN site API**: injuries (`/basketball/nba/injuries`, ~1.5 MB, 29 teams /
  134 entries when observed Oct 14, 2026), rosters, scoreboard, summary by
  athlete id — the crosswalk + grading source of record. ESPN ids are **not**
  NBA personIds. Fail-closed design: a failed fetch is "availability
  unknown", never "nobody is hurt".
- **hoopR / sportsdataverse**: ESPN PBP + box scores as GitHub-release
  parquet, mirrored byte-for-byte with a sha256 manifest (same contract as
  nflverse). Box scores list every inactive / DNP with a reason and carry
  the real ET tip time — the two things the props scorer otherwise has to
  reconstruct. The `pbp` dataset is defined as an "extra" that was never
  backfilled for shot charts — see §3.
- **Official injury report PDFs**: hourly stamps 2021-10 → 2025-12, 15-min
  stamps from ~Jan 2026. Missing file = 403 (S3 AccessDenied), not 404;
  HEAD is also 403 — probe with a range GET. Parsing needs `pdftotext -bbox`
  (poppler), which is **not in the current Docker image** — banking this
  from Cloud Run needs `poppler-utils` added by the image owner.
- **Blocked / do not build on:** `stats.nba.com` and `cdn.nba.com` static
  JSON return 403 / unreachable from the repo's egress (Oct 14, 2026), and
  stats.nba.com does not answer many cloud IPs including GCP. The Kaggle
  eoinamoore dataset is the workaround for historical stats.nba.com data.
  Shot-chart licensing is its own note (`nba-shot-chart-source-and-licensing.md`,
  Nov 3, 2026): the 2019–2024 shot file is stats.nba.com lineage (NBA.com
  terms question stays with the owner); 2025–26 / 2026–27 shots come from
  ESPN PBP via hoopR (same no-licence risk class as the ESPN box scores
  already served); the clean route (Sportradar / Genius / Stats Perform /
  BigDataBall) needs a contract — not free, not proposed.

### 2.5 NFL — nflverse is the free backbone

Mirrored datasets (`nfl/data/`): core — schedules (closing lines, roof /
surface / temp / wind, rest, coaches, QBs, referee, back to 1999), players
crosswalk (gsis / pfr / espn / pff), teams, officials, weekly player stats
(1999+), team stats, rosters (1920+), weekly rosters (2002+), injuries
(2009+), depth charts (2001+), snap counts (2012+); detail — PBP (1999+),
participation (2016+, FTN-supplied late — a 404 for the in-progress season
is expected), FTN charting (2022+), Next Gen Stats (passing / receiving /
rushing), PFR advanced (2018+). Extra / opt-in: contracts, draft picks,
trades, combine, and **ff_opportunity** (ffverse expected-opportunity model:
model-expected yards / TDs / fantasy points from actual opportunities —
registered in config, verified by HEAD Oct 16, 2026, but "no feature
consumes it yet"). Weather gap-fill is Open-Meteo (above). NFL live odds do
**not** come from nflverse — they come from ParlayAPI + BettingPros +
BestBook + Kalshi / Novig, same as the other sports. Data contracts
(grain / sign / coverage / reconciliation) run against the mirror because a
quiet hole upstream becomes a wrong number downstream.

### 2.6 MLB — free league data, paid nothing

Settlement and features run on the MLB Stats API (above), Statcast /
Savant via pybaseball, B-Ref via pybaseball for pitching (FanGraphs itself
blocks cloud IPs), swing/take run values from Savant, manager hook
tendencies, umpires, and Open-Meteo weather. The only odds money in MLB is
the shared ParlayAPI pool + free SGO. No Stathead, FanGraphs-direct, or
other paid baseball data source appears anywhere in the repo.

### 2.7 Soccer Phase 1 — $0 by design (EPL + UCL, game lines only)

Per `docs/DATA_LICENSES.md` (Nov 3, 2026), all with a named requirement:

| Source | Takes | Terms as recorded in the repo |
|---|---|---|
| football-data.co.uk | Season CSVs: results, shots, **Pinnacle opening / closing** 1X2 + 2.5 totals | Free for personal and commercial use per the site's terms; credit where displayed; do not redistribute raw CSVs as a dataset |
| Understat | Match-level xG from public league pages (Big 5 domestic only; **no UCL page**) | No published API licence; read at page cadence (one league page per run, cached), never bulk-scraped; every surface names the variant `understat_shot_v1` |
| ClubElo (`api.clubelo.com`) | Daily team Elo | Free public API; attribution requested; credit as the ratings prior, never presented as beezy's own output |
| Reep Register (withqwerty) | Cross-provider club identity bridge | Open-source project; credit the register; codes are an internal join key, not a displayed dataset |
| StatsBomb Open Data | **Not read by Phase 1 code** — reserved for fitting / validation | Free with attribution; commercial use of the data itself is restricted; models trained on it must not be redistributed as data; fresh licence read required before it touches a shipped model |
| API-Football (API-Sports) | Phase 2 only, gated off: fixtures, lineups, injuries, player stats | Paid terms; **$19/mo Pro — VERIFIED as "at scoping time"** in DATA_LICENSES (Nov 3, 2026); no xG product. No use until the Phase 2 gate clears |

Props are Phase 2 and have no budget in the ParlayAPI pool. The fallback
when Understat is down is the same Dixon-Coles fit on football-data results
with a shots-on-target proxy (`football_data_sot_proxy_v1`) — a weaker,
differently-labelled variant, never presented as the xG model.

### 2.8 Not current — named in the brief / scan, verified absent or trial-only

- **Stathead / Sports Reference: NOT consumed.** Zero hits for "Stathead"
  in the repo (code + docs grep, Nov 10, 2026). The B-Ref work above is
  pybaseball page data, not a Stathead subscription. External price, for
  reference only: single-sport Stathead $9/mo or $80/yr, all-sports $16/mo
  or $160/yr — VERIFIED via the Sports Reference subscription FAQ (checked
  Nov 10, 2026). Its data-use terms bar automated access that adversely
  impacts the site, bar creating a competing database / service from its
  data, and bar using its content to train / support ML prediction models
  without permission — which is exactly beezy's use. **Do not treat FBref /
  Stathead as a free source** (see §3 for the narrower FBref caveat).
- **PropLine: NOT consumed — trial candidate only.** No client, key, or job
  in the repo. Prices VERIFIED in the scan (Nov 3, 2026, provider's own
  pages): free $0, 1,000 req/day, all books + exchanges, no card; Hobby
  $9/mo; Pro $19/mo; Streaming Lite (WebSocket) $39/mo; Streaming $79/mo;
  response shape compatible with The Odds API. Legitimacy check (Nov 3,
  2026): probably legit, original collection, solo operator Andy Thompson,
  domain registered Apr 5, 2026, history only from Apr 2026, no published
  uptime, no verifiable legal entity — fragility risk, not fraud risk.
  Owner's proposed shape is feature-for-access (public data-partner credit
  for free Streaming Lite while pre-revenue), gated on trial tests — draft
  v2 unsent (`~/workspace/beezy/propline-outreach.md`).
- **Gambly + Unabated: NOT an odds feed, NOT consumed.** Free developer tier
  (instant key, deeplinks must be surfaced publicly) — VERIFIED in the scan
  (facts checked Nov 2, 2026); Enterprise is talk-to-us. It is a deeplink
  layer (pick → loaded slip), complementary to whichever odds feed wins.
  Outreach draft unsent.
- **Other scan providers — not consumed, prices for the reallocation note:**
  OddsPapi free 250 req/mo (all books, history included, no card) —
  VERIFIED, scan Nov 3, 2026; SportsGameOdds free 2,500 objects/mo (above);
  TheRundown free 20,000 data points/day (3 books, pre-match, 5-min delay,
  no props) with the $49 tier barred from public display — VERIFIED, scan;
  API-Sports free 100 req/day per sport API — VERIFIED, scan. Full detail
  is in the scan; this inventory does not duplicate its provider notes.

---

## (c) Free additions — mapped to the gap each unlocks

Ordered by expected value for soft-market hunting, saves first. "Cost" is
$0 for every row; the real cost is engineering time + the constraint listed.

| # | Free addition (status) | Gap it unlocks — which surface / stat | Access constraints / ToS caveats |
|---|---|---|---|
| F1 | **NHL shift-chart + TOI full backfill and a nightly job** — client already built (`nhl/data/toi_splits.py`), backfill not complete | **Goalie saves + SOG + points / PP points.** On-ice context the xG study lacked: opponent on-ice shot volume while a goalie is in net, PP1/PP2 unit truth (vs trailing PP-points shrinkage), skater TOI splits for SOG rate models. Directly feeds `analytic_exp_sa` (expected shots against × time-in-net × save %) with real TOI instead of inferred TOI | Official stats REST, no auth, **per-IP 429** — one job at a time, 1.0 s pacing, honour `Retry-After`. Full backfill ~9,400 requests / ~3 h. Undocumented API; no SLA |
| F2 | **Bank a real closing-line series for NHL props** from feeds already paid / free: last pre-puck ParlayAPI snapshot + BettingPros grace-window close + BestBook `/prices` history (client already wraps `/prices`; history stops at puck drop) | **The saves verdict itself.** The Oct 16 study could not apply the repo's CLV go/no-go rule because BettingPros history is one snapshot/day and its "open" rows are copies of the current quote. A banked open + close series per (goalie, line) is what turns "information beyond the market" into a promotable / killable edge, and what the Novig CLV gate (n ≥ 250, clustered CI) needs as its close input for any new slice | No new source, no new spend — a banking / scheduling job only. BestBook leg carries the §2.2 ToS caveat. ParlayAPI leg costs credits already budgeted (saves snapshots are already charged even when empty) |
| F3 | **PropLine FREE tier as a second props feed / soak test** — not yet consumed; grab the key, run the scan's truth / freshness / soak tests against ParlayAPI as control | **Thin prop markets generally (NHL saves, NBA / NFL props).** Claims all five target platforms (Kalshi, Polymarket, Novig, Underdog, PrizePicks), ~140 markets per NBA event on Novig, graded prop results, and line movement from Apr 2026 — i.e. a free check on whether ParlayAPI is missing books or points in exactly the soft markets beezy hunts, plus a graded-results grader beezy does not have to build | Free: 1,000 req/day, no card — VERIFIED, scan Nov 3, 2026. **Fragility caveat is the whole risk:** 7 months old, one operator, no uptime published. Trial first, feature / rely later; keep ParlayAPI live as fallback (legitimacy check's conditions) |
| F4 | **OddsPapi FREE tier as a sharp-book spot-checker** — not yet consumed | **Pinnacle reference without a Pinnacle contract.** 250 req/mo across all 300+ books incl. Pinnacle, with historical odds included and no 10× history multiplier — enough to spot-check, a few times a month, whether a flagged soft-book edge is real against the sharp close, and to audit ParlayAPI / PropLine timestamps for cloned / stale books | Free: 250 req/mo, no card — VERIFIED, scan Nov 3, 2026. Pre-game REST only on free; live + props are custom-plan features and free-tier prop inclusion is **unverified** in the scan. Evaluation tool, never a production feed at this volume |
| F5 | **The Odds API FREE tier, deliberately budgeted for closing / Pinnacle checks** — code already exists; the discipline is the addition | **CLV validation for game lines + a second-source bench.** 500 credits/mo ≈ 166 single-region 3-market game-line pulls, or ~50 historical calls at 10 credits — enough for a weekly closing snapshot of the slates beezy actually flagged, and to keep a warm, tested integration if ParlayAPI ever fails (the scan's $30 anchor then becomes a same-day switch, not a build) | Free tier: most books, **no history** per the scan (history is paid) — so free-tier value is live closing snapshots beezy banks itself, not backfill. Pinnacle via this route is website-sourced and may be delayed. REST only; props cost 1 credit per event, so a full prop slate burns the tier in one night — restrict it to game lines + flagged events |
| F6 | **Kalshi candlestick / order-book history banking, extended to NHL + NBA** — public API already used live; the addition is systematic historical banking (candlesticks endpoint, order-book snapshots) for the sports where it is currently NFL / MLB-heavy | **A free no-vig closing reference for thin markets.** Where soft books post a saves / SOG line that few other books quote, Kalshi's mid is often the only independent fair price. Banked Kalshi history gives the arb / middle / longshot screens (already built on the odds board) a history to measure against, instead of a single live snapshot | Market data: no auth — VERIFIED in code. WebSocket needs signed keys. Tiered read rate limits by account (external docs). CDN has blocked some Cloud Run IPs before — bank opportunistically, fail soft. Kalshi is never used as a reference for its own price in the BettingPros merge — keep that rule |
| F7 | **ESPN site API expansion to NHL + NFL availability** — ESPN is already the NBA injury / grading source; the same unofficial site API serves hockey / football scoreboard, summary, injuries and depth-chart shaped payloads | **NHL scratches / goalie availability corroboration + NFL inactives.** Saves pricing lives or dies on who actually starts; RotoWire is currently a single, verbally-agreed source. A second, independent free scratch / inactive feed (even a noisy one) is what lets the model abstain instead of pricing a backup as a starter. Same value for NFL late inactives vs nflverse's weekly injury file | Unofficial, undocumented, no SLA, no licence recorded — same risk class beezy already accepts for NBA. Id spaces differ per sport (ESPN athlete ids ≠ league ids); a missing team in a payload means "healthy" **only** if the fetch succeeded (the NBA module's fail-closed rule — copy it, do not reinvent it) |
| F8 | **nflverse `ff_opportunity` — turn on the already-registered dataset** — config entry exists, group `extra`, no consumer yet | **NFL props regression features.** Expected yards / TDs / fantasy points from each player's actual opportunities (targets, air yards, carries by field position) — the "what should he have scored" series that receiving / rushing prop models need to separate usage luck from usage change, without paying for a projections feed | Free GitHub-release parquet (ffverse), same mirror contract as nflverse. No dictionary-verified columns yet (config notes structural validation only until a first real download is inspected) — inspect before building features on it |
| F9 | **hoopR `pbp` backfill for NBA shot / play context** — dataset defined as "extra", never backfilled (`nba/data/hoopr.py`, shot-chart note Nov 3, 2026) | **NBA props shot-location context + current-season shot charts that do not go stale.** ESPN PBP carries every FGA with coordinates; the 2025-26 / 2026-27 shot artifacts already built from it go stale because no nightly job fetches the PBP file. Banking it also gives assist / passer context (63.7% of 2025-26 makes were assisted in the built artifacts) for assists / PRA models | Free GitHub-release parquet, no auth. Rows are ESPN undocumented-API data with no licence from ESPN — same accepted risk class as the ESPN box scores already served. Regular-season only in the current builder; ~0.5% of plays drop for no shooter name |
| F10 | **football-data.org v4 FREE tier as the soccer fixtures spine** — a *different* service from football-data.co.uk, which beezy already uses; not yet consumed | **Soccer Phase 1 robustness, Phase 2 readiness.** Fixtures / results / standings / scorers for exactly beezy's leagues (EPL + UCL are both in the 12 free competitions, current season included) from a token API instead of page scrapes — the standing insurance if the Understat page pull breaks mid-season, which the scope doc names as the Phase 1 fragility | Free: token required (`X-Auth-Token`), **10 req/min**, scores delayed (not real-time) — VERIFIED via provider pricing / comparison checks Nov 10, 2026. Free tier has **no lineups, no player stats, no odds** — it is a fixtures spine, not a props source. Cache aggressively; never call per page view |
| F11 | **StatsBomb Open Data — run the reserved fitting / validation experiments** — explicitly reserved in DATA_LICENSES, not yet read by any code | **Soccer model validation beezy cannot get from Understat match xG alone:** event / shot data to fit and validate shot and prop distributions before Phase 2 props are priced, so the Phase 2 gate is decided on evidence instead of on API-Football aggregates alone | Free **with attribution**; commercial use of the data itself is restricted and models trained on it must not be redistributed as data — VERIFIED in DATA_LICENSES (Nov 3, 2026). Requires the attribution notice on any surface it touches and a fresh licence read before it touches a shipped model. Research use first |
| F12 | **Understat shot / player level via page cadence (soccerdata-style) + FBref aggregates — Phase 2 props research only, with a hard ToS flag** — scope doc lists both as free Phase 2 inputs; neither is in Phase 1 code beyond match xG | **Soccer player props (anytime scorer, shots, shots on target):** per-90 player xG / shot rates are the model input ParlayAPI's soccer prop rows would be priced against. Understat player aggregates are the cleaner of the two (same source as the match xG already used, same variant discipline) | Understat: no published API licence — page cadence only, cached, never bulk-scraped (DATA_LICENSES rule). **FBref / Sports Reference: HIGH caveat** — its data-use terms bar automated access that harms the site, bar building a competing database / service, and bar ML-prediction use without permission; external reporting (Jan 2026) says its Opta-supplied advanced data was ordered removed. Treat FBref as **manual research reference only** until a licence read says otherwise — do not build a scraper on it. This row is listed so the gap is named, not so it gets built by default |

**Explicitly not proposed as free additions:** MoneyPuck, Natural Stat
Trick, Evolving Hockey (commercial use barred, §2.3); stats.nba.com direct
(403 from cloud egress); Stathead (paid + ML-use barred, §2.8); Pinnacle
direct (public API closed Jul 2025); Sportradar / Genius / Stats Perform
shot tracking (contract only). Naming them here so a future sweep does not
re-discover them as "free".

### Declared User-Agent convention (agent research calls)

For direct HTTP / API calls **the agent itself** makes to keyless public
data sources (curl, scripts, fetchers run for research — SEC EDGAR style),
the declared User-Agent is:

```
Beezy Research (beezy.fyi; research@beezy.fyi)
```

This is the agent's own contact header. It does **not** replace the
production pipeline's User-Agents, which are separate and already set in
code (e.g. NHL `beezy-fyi-data/1.0`, NFL `beezy.fyi-nfl-ingest/1.0
(+https://beezy.fyi)`, NBA hoopR `beezy.fyi-nba-ingest/1.0`, Kalshi
`beezy-kalshi/1.0`, BestBook `beezy-bestbook/1.0`, RotoWire
`beezy.fyi-lineups/1.0 (approved by RotoWire; one request per run)`), and it
does not apply to authenticated connectors or to the built-in browser,
whose UA is not ours to set. New research fetchers should use the declared
UA above; new production ingest should follow the per-sport
`beezy.fyi-<sport>-ingest/1.0 (+https://beezy.fyi)` pattern already in the
repo, so a source operator can tell research traffic from pipeline traffic.

---

## (d) Reallocation note — what current spend could move

Current spend is so small that "reallocation" mostly means credit
allocation inside ParlayAPI, not dollars between vendors.

1. **ParlayAPI credits, not dollars, are the scarce resource.** The 100k
   pool is fully committed (99.5k + 500 reserve). The Nov 3, 2026 soccer
   rebalance is the template: EPL + UCL game lines (600/mo each, a measured
   ~558/mo max) were funded by trimming NBA and NHL accumulator caps from
   35k to 34.4k each, because both pace at ~20k against the cap. Apply the
   same test quarterly: any sport pacing materially below its cap is the
   funder for the next market (e.g. a fuller NHL saves / alternate-ladder
   pull in the goalie-confirmation window, which is currently excluded
   because alternates roughly double cost).
2. **If PropLine free (F3) passes the scan's decision rule** — matches
   ParlayAPI on coverage, catches at least as many live price changes, and
   survives a one-week soak clean — then the *next* dollar decision is
   PropLine Streaming Lite at $39/mo (VERIFIED, scan) **instead of** ever
   paying ParlayAPI's $300/mo WebSocket tier (VERIFIED, scan) or The Odds
   API's $30/mo anchor for speed it cannot provide (it is REST-only).
   That is a reallocation of the *planned* speed spend, not of current
   spend: nothing today needs to be cut to fund the free trial, and the
   $39 should only be spent after the free soak, per the legitimacy
   check's "feature is the payment; do not pay it before delivery" rule
   if the feature-for-access shape is used instead of cash.
3. **If F2 + F5 + F6 are banked for a month, The Odds API $30 anchor gets
   less necessary, not more.** Its unique paid value over the free tier is
   history back to 2020 (props from 2023). If beezy's own banked closing
   snapshots cover the forward CLV need, the $30 is better held for the
   day ParlayAPI actually fails — at which point it is a same-day switch
   on an already-tested free integration (F5), not a new build.
4. **SGO costs $0 and should stay.** It is the only source of MLB inning
   markets in the stack. Its paid tiers ($149+) buy breadth beezy already
   gets from ParlayAPI + BettingPros + BestBook for free. No reallocation
   case exists until SGO's free Amateur tier (2,500 objects/mo) is actually
   exhausted — August 2026 usage was 856 / 2,500.
5. **The one unverified dollar risk to close first is ParlayAPI itself.**
   Before any reallocation maths is trusted, confirm the 100k-credit plan's
   actual monthly price from the account. If it is materially above $5,
   the inventory total changes and the PropLine / Odds API comparison in
   the Nov 3 scan (which was run against a $5 baseline) must be re-run
   against the real number. No other line in §(a) has that exposure:
   RotoWire's price is the only other UNVERIFIED item, and the fix there
   is not price discovery but getting the existing verbal agreement in
   writing, as its own module already instructs.

---

## Sources and verification dates

Repo (all read Nov 10, 2026): `nba/config.py` (ParlayAPI pool, Odds API
free tier, SportsBlaze, Kaggle), `nhl/config.py` + `nhl/data/toi_splits.py`
+ `nhl/data/rotowire_lineups.py`, `nfl/config.py`, `soccer/config.py` +
`soccer/data/ingest.py`, `mlb_core/odds/{sgo,kalshi,bestbook,bettingpros*}.py`,
`ev/{bettingpros_live,novig/client}.py`, `nba/data/{hoopr,espn_injuries,nba_injury_report,nbadb_inactives,sportsblaze}.py`,
`mlb_core/data/{statcast,savant_leaderboards,lineups,weather,auxiliary_features}.py`,
`docs/DATA_LICENSES.md` (Nov 3, 2026), `docs/solutions/conventions/nhl-data-source-licensing.md`
(Oct 16, 2026), `docs/solutions/conventions/bestbook-needs-tos-decision.md`
(Nov 1, 2026), `docs/solutions/integration-issues/{nhl-nba-data-source-availability,parlayapi-credit-exhaustion-zombie-jobs-mislabeled-sgo,nba-official-injury-report-pdf,nba-shot-chart-source-and-licensing,nhl-shiftcharts-and-official-toi-split}.md`,
`docs/analysis/nhl_xg_saves_goals_validation_2026-10-16.md`,
`handoffs/handoff_2026-06-29_parlay_primary_migration.md`,
`deploy/SGO_DEPLOY_NOTES.md`, `CONCEPTS.md`, `CONTEXT.md`, `requirements.txt`.

beezy folder: `odds-provider-scan.md` (all provider prices VERIFIED on
providers' own pages, Nov 3, 2026), `propline-legitimacy.md` (Nov 3, 2026),
`soccer-vertical-scope.md` (Nov 3, 2026), `parlayapi-pitch-v3.md` (Oct 23,
2026, owner-stated $5/mo).

External checks Nov 10, 2026 (labelled as external in the text where used):
football-data.org free tier (10 req/min, 12 competitions incl. EPL + UCL,
delayed scores, no lineups / odds on free); Sports Reference subscription
FAQ (Stathead $9/mo single-sport, $16/mo all-sports) and data-use terms;
Pinnacle public API closure (Jul 2025) and The Odds API's delayed
website-sourced Pinnacle caveat; Kalshi public market-data auth model.
Anything not listed here as a source was not used to price a line in §(a).
