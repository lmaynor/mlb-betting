# BNK-13 — BettingPros full-catalog odds library: inventory, design, cost case

**Status:** design only, Nov 19, 2026, at Luc's direction ("we should probably
just build a massive odds library with all markets across betting pros").
No crawl code changed, no job created, nothing scheduled. Build is Luc's call
on this memo. Registry: BNK-13 in `~/workspace/beezy/WORKSTREAMS.md`.
Companion evidence: BNK-12 spec (`canonical-odds-layer-spec-2026-11-16.md`),
RES-15 (`market-breadth-examination-2026-11-18.md`), the earned-runs revival
and its BettingPros addendum (`mlb-earned-runs-revival-2026-11-19.md`).

## The short version

BettingPros' API catalog lists **364 markets across 8 sports**. Our crawls are
configured for **69** of them, and only **57** are actually banked as daily
partitions today (6 more NBA prop markets are configured but never queued;
NCAAB/NCAAF game lines exist only as a rolling latest-price file, not a bank).
**295 catalog markets are not collected at all** — every futures market (97),
55 of the 61 period markets (NBA/NFL/NCAAF quarter and half lines, NCAAB first-half; only MLB's first-five/first-inning set is collected), all of NCAAF's
player props (22), all of WNBA (26), and NFL's own BettingPros game lines
among them. The fix is one daily banker that walks the whole live catalog
instead of a hand-kept market list, writing the same long-format daily
partitions the existing banks use. Costed honestly, it runs about **$1 a
month** in Cloud Run time — roughly 13,000 API requests a month at the same
0.8-second shared spacing the crawl already observes, and about 30 MB a month
of new storage. Earned runs, the market that started this, turns out to have
been collected all along; the gaps that matter are the ones nobody had
enumerated until now. Firecrawl does not help here (tested, §6): the public
pages render their odds grids in the browser and a plain fetch returns
navigation only, while the crawl's API route returns full odds with book
attribution. The library rides the API route.

## 1. The catalog

Enumerated live on Nov 19, 2026 from BettingPros' own API
(`GET /v3/markets?sport=…`, the same endpoint the crawl resolves its market
list from), cross-checked against the crawl code's configured market sets and
a bucket inventory of what is actually banked. Full per-market tables
(id, category/period, slug, label, collected status) are Appendix A.

| Sport | Catalog | In crawl config | Banked daily partitions | Not collected |
|---|---|---|---|---|
| MLB | 45 | 29 | 29 | 16 (all futures) |
| NBA | 69 | 14 | 8 | 55 |
| NFL | 131 | 11 | 11 | 120 |
| NHL | 21 | 9 | 9 | 12 |
| NCAAB | 16 | 3 | 0 (latest-file only) | 13 |
| NCAAF | 51 | 3 | 0 (latest-file only) | 48 |
| WNBA | 26 | 0 | 0 | 26 |
| UFC | 5 | 0 | 0 | 5 |
| **Total** | **364** | **69** | **57** | **295** |

Catalog shape, by category across all sports: 90 player props (full-game),
22 game lines (moneyline/spread/total; UFC carries moneyline only), 106 game
props (period lines, team totals, first-to-score family, inning markets), 97
futures (31 team + 66 player, season period), 49 draft specials (NBA/NFL).
Soccer, EPL, PGA, MMA, ATP and WTA return **no catalog at all** on this API
surface — BettingPros player props for soccer do not exist here, which bounds
what this library can ever supply (see §5, RES-15 P4).

Structural facts that shape the design:

- **All player props in the catalog are full-game.** There are no player
  period props on BettingPros (periods exist only as team-level game props:
  1Q/2Q/3Q/4Q/1H/2H moneyline, spread, total). The NBA player-period panel
  RES-15 could not find anywhere is not hiding on BettingPros either.
- **The book universe is 58 books** (`/v3/books`): the US sportsbooks
  (DraftKings, FanDuel, BetMGM, Caesars, bet365, Hard Rock, Fanatics,
  BetRivers, theScore Bet, PartyCasino, SugarHouse, PointsBet, Borgata,
  Bally Bet, Tipico…), the exchanges (Novig, ProphetX, Kalshi, Polymarket,
  Polymarket US), Pinnacle (listed, never quotes in this feed), and the DFS /
  pick'em set (Underdog, PrizePicks, Sleeper, Dabble…). The long format
  already banks every book and classifies at read time (`book_kind`), so
  depth is never lost at the door.
- **Typical real-book depth** (banked samples + live probes): NBA points,
  Apr 10, 2026 partition — median 4 real books per player, p90 10, max 11,
  11 real books present. NFL passing yards, Dec 28, 2025 — median 10.
  Earned runs (sibling lane's count) — up to 7 books two-sided per
  pitcher-game. A Nov 17, 2026 probe of NBA points showed 19 distinct book
  ids on the first offers page once DFS and exchanges are counted. Depth is
  a property of the market and slate, and the library banks all of it; the
  ER lesson is that any downstream gate must count depth on the panel's own
  book namespace (see §3).
- **Request shape:** one `events` call per sport-day, then `offers` pages
  capped at 10 offers per page. Measured anchors (Nov 2026 probes): NBA
  points 8 pages on a 5-game day; NHL shots 24 pages on an 11-game day;
  NFL passing yards 3 pages on a 12-game Sunday; NCAAF passing yards 7
  pages on a 117-event Saturday; NCAAB points 13 pages on a 60-event day;
  NBA 1Q total 1 page (game-level markets carry one offer per event).

**The worked example — earned runs.** BP lists it as market 290,
`earned-runs-allowed`, player-props/full-game. It has been in the MLB crawl
config's "all" group the whole time, and the bank holds it:
`Odds/bettingpros/earned_runs/`, 508 dates, Apr 1, 2024 – Jun 29, 2026,
12,038 pitcher-games, up to 7 books two-sided (sibling lane's addendum has
the full count). ER was never a collection failure on BettingPros. It was
unjudgeable because the registered screen gate counted a book set defined
on Action Network's namespace, three of whose five books never post ER in
BP's feed — a standards question, not a data gap. The library design keeps
that failure from recurring in the other direction: no future market should
be *absent* the way NCAAF props and futures are absent today, and §3 writes
the gate lesson into the panel path.

## 2. The diff: collected vs available

The 295 uncollected markets, by family:

| Family | Count | Where |
|---|---|---|
| Player futures (awards, most-X, season O/U) | 66 | NFL 27, MLB 11, NBA 11, WNBA 8, NHL 4, NCAAF 4, NCAAB 1 |
| Game props — full game (team totals, first-to-X, OT, coin toss…) | 40 | NFL 21, NBA 8, UFC 4, NHL 2, NCAAB 2, NCAAF 2, WNBA 1 (MLB's 5 are collected) |
| Period game props (1Q–4Q, 1H, 2H ML/spread/total) | 55 | NFL 18, NBA 18, NCAAF 15, NCAAB 4 (MLB's 6 F5/1st-inning are collected) |
| Player props never configured | 47 | NCAAF 22, WNBA 13, NFL 8, NBA 2, NCAAB 2 |
| Team futures (championship, conference, division, wins, playoffs) | 31 | NHL 6, MLB 5, NBA 5, NFL 5, NCAAF 5, NCAAB 4, WNBA 1 |
| Draft specials | 49 | NFL 38, NBA 11 |
| Game lines never banked | 7 | NFL 3, WNBA 3, UFC 1 |

The headline gaps, in the order they would have bitten:

1. **NCAAF player props (22 markets)** — an entire sport's prop surface
   (passing/rushing/receiving, kicking points, longest-play markets) that no
   crawl touches, on the sport with the second-largest Saturday slates.
2. **Futures (97 markets)** — the only family that can never be backfilled:
   BP keeps settled-day game boards, but a season outright not snapshotted
   during the season is gone. This is RES-15 P5's rationale, unbanked on
   every source we run.
3. **Period team markets (55)** — the 1Q/1H family RES-15 P2 went looking
   for on the OddsAccum pull. BettingPros carries them for NBA, NFL and
   NCAAF (team-level only; no player period props exist, §1).
4. **Configured but never banked (6 NBA markets)** — points-rebounds,
   points-assists, rebounds-assists, steals, blocks, double-double are in
   the crawl's NBA config but the backfill queued only 5 of 11 markets, so
   the bank has none of them. Rebounds-assists is RES-15 P1's stat: it was
   one config default away from being banked for five seasons.
5. **NFL game lines on BettingPros (3)** — the only major sport whose BP
   game lines we don't bank (NBA/NHL/MLB/NCAAB/NCAAF all have them in some
   form), so NFL has no BP closing-proxy panel at all.
6. **WNBA (26) and NCAAB props (2)** — whole surfaces absent; NCAAB points
   and rebounds price at real depth (13 offers pages on a 60-event day).

Two staleness facts the diff also exposes: the NFL/NBA/NHL history banks
stop at Oct 13–14, 2026 — the backfill jobs exist but are unscheduled, so
nothing has written a daily partition in five weeks (the hourly bp-live
crawls cover today's boards but write only a rolling latest file); and
NCAAB/NCAAF game lines are banked only in that same latest-file form by
their 20-minute bankers, with no dated partitions behind them.

## 3. The design

One new daily banker job (working name `bp-library-daily`), built from the
existing crawl modules, plus a one-off gap backfill at build time. Nothing
about the live bp-live crawls, the NCAA bankers, or any existing bank
changes.

**Collection set = the live catalog, not a hand-kept list.** The root cause
of every gap in §2 is a hand-maintained market dict (the props module's
`SPORTS` table, the MLB client's `MARKETS`, the "5 of 11 queued by default"
backfill flag). The library inverts it: each run reads `/v3/markets` per
sport and banks **every** market in the catalog, grouped by the catalog's
own category/period. The run also banks the catalog and books payloads
themselves (`Odds/bettingpros_catalog/{date}.json`) so any future diff is
auditable, and logs markets that are new in the catalog since the last run
— a new BP market starts banking the day it appears, with a line in the run
log, instead of waiting for someone to notice. Two inclusion choices are
flagged rather than silently made (§7): draft specials are in by default
under Luc's "all markets" direction, and futures snapshot weekly.

**Transport and pacing — unchanged discipline.** Same API, same client
(`bp.api_get` with its 429/5xx back-off and block circuit-breaker), same
shared spacing: the aggregate request rate never exceeds the one shared
0.8 s limiter the crawl runs behind today (PR #334's measured crawl). The
daily banker sequences sports one at a time inside one job, the way the
bp-live schedulers already stagger :05/:10/:15 so two crawls never hit
BettingPros at once. Sports with no games that day cost one `events` call
each and stop. Offseason sports are skipped by the same in-season month
tables the crawls already carry, extended to the new sports.

**Raw banking layout — the established convention, extended, per BNK-12.**
Raw banks stay exactly as they are in shape and remain the audit trail:

- Long-format daily partitions for everything:
  `Odds/bettingpros_{sport}/{market_slug}/{YYYY-MM-DD}.parquet`, one row per
  (event, player, market, line, side, book) with all 58 books kept and
  `book_kind` classified at read — the `bettingpros_props` schema, reused
  verbatim for the new prop sports (NCAAF, WNBA, NCAAB) and the newly
  configured markets.
- Game lines and game props: `Odds/bettingpros_{sport}_games/{market_slug}/
  {date}.parquet` in the `bettingpros_games` schema, extended from its
  current 3 markets to the full game-odds + game-props set (period markets
  included; the schema already carries event/side/line/book and needs no
  new columns — period lives in the market slug, exactly as the catalog
  names it). New prefixes where none exist: NFL, WNBA, UFC games; NCAAB
  and NCAAF games move from latest-file-only to also writing partitions
  (their existing bankers and latest files are untouched).
- MLB: new partitions are written **long**, from the API shape, into the
  same `Odds/bettingpros/` prefix with market slugs — the wide CSV bank
  (29 markets, 2024–2026) stays frozen as history. BNK-12 §1.3 already
  rules the wide format a lossy derivative (it drops Novig/ProphetX/Kalshi
  book ids); the library does not extend it. One naming note: long-format
  MLB slugs come from the catalog (`earned-runs-allowed`), while the wide
  bank's folders use the client's short names (`earned_runs`) — the
  library writes catalog slugs and the memo records the mapping rather
  than renaming anything already banked.
- Futures: `Odds/bettingpros_{sport}_futures/{market_slug}/{date}.parquet`,
  weekly snapshot (one dated partition per week per market), same long
  schema with player/team participants as the payload carries them.
  **Build step 0 is a probe, flagged honestly:** futures offers do not
  attach to game-day events — a probe on Nov 19 (NBA championship, game-day
  event ids) returned zero offers. The API surface for season-period
  markets (season-scoped events or a futures-specific listing) has to be
  established before this one family banks; every other family in the
  design uses the proven events→offers path and does not depend on it.
- **Completeness is explicit, never silent** (BNK-12's rule applied at the
  raw layer): a market-day with no offers writes the existing 0-row marker
  partition, so "crawled, nothing there" is distinguishable from "never
  crawled" forever. Partial payloads bank as-is; rows missing attributes
  are kept with NULLs. Nothing already banked is deleted or rewritten.

**Retention.** Raw partitions are permanent (they are the audit trail;
storage cost is §4's rounding error). The catalog snapshots keep daily
for a year, then weekly. No lifecycle deletion is proposed for odds data.

**From raw bank to a screenable panel** — the path the ER screen needed,
generalized so the next market doesn't rebuild it:

1. Read the market's partitions over the window and de-duplicate on the
   documented key (later partition wins) — `read_props` already does this;
   the games/futures readers mirror it.
2. Build the two-sided panel from `book_kind = book` rows only (consensus,
   open, DFS and exchange rows stay banked but never count as books),
   pairing over/under at the same (event, player, line, book); de-vigged
   cross-book median as consensus. **The ER gate lesson, written in:** any
   depth gate is defined on this panel's own book namespace and counted
   from the panel itself — never imported from another source's book ids —
   and the depth distribution (pitcher-games by book count, in ER's case)
   is a standard output of the panel build, reported before any gate is
   applied.
3. Settle fail-closed against the outcome masters: normalized name +
   event team pair + date, with each sport's date convention proven by the
   settle rate and the ±1-day shift test the ER lane used (a real
   convention collapses shifted joins to ~0; a wrong one doesn't).
4. Screen with the standing machinery (`scripts/discovery_screen.py`,
   unmodified, as both ER runs used it).

Every step except completeness of step 1 exists in some lane's code today.
The library's whole contribution is that step 1 is never again the thing
that's missing.

## 4. The cost case

Basis: Cloud Run Jobs list prices, us-central1 (Tier 1), read Nov 2026 —
$0.000018 per vCPU-second and $0.000002 per GiB-second, billed for the
task's whole life with a 1-minute minimum; Cloud Scheduler $0.10 per job
per month. The account's free tier is already absorbed by the existing
fleet, so nothing here is credited against it. The banker mirrors the
bp-live job config (1 vCPU / 512 Mi) — the same image family already runs
this crawl at that size.

**Incremental requests.** Model: per sport-day, 1 events call + Σ offers
pages, pages anchored to the §1 probes scaled to typical mid-season
slates. November (the full-overlap month: NBA, NHL, NFL, NCAAF, NCAAB all
in season):

| Sport | Req/day (typical) | Days | Req/month |
|---|---|---|---|
| NBA (69 markets) | ~145 | 30 | ~4,350 |
| NHL (21) | ~96 | 30 | ~2,880 |
| NCAAB (16) | ~75 | 30 | ~2,250 |
| NFL (131) | ~150 Sun, ~65 other game days | ~4.3 wks | ~1,500 |
| NCAAF (51) | ~250 Sat, ~30 weekday | ~4.3 wks | ~1,300 |
| Futures (weekly, all sports) | ~150/wk | 4.3 | ~650 |
| **Total** | | | **~12,900 / month** |

For scale: the existing hourly bp-live crawls already make roughly
100–250 requests per sport per run, ~40 runs a day across the three
sports — the library's entire month is about two days of the load
BettingPros already sees from us, at the same 0.8 s shared spacing.

**Crawl window.** A heavy day (Saturday: NCAAF + NCAAB + NBA + NHL ≈ 700
requests) is ~10 minutes of pure limiter spacing, ~20–30 minutes of wall
clock with response time — one daily job with a 1-hour task timeout
covers the worst day of the year with room to spare. No parallel bursting,
no second job, no schedule surgery: one scheduler firing in the early
morning (the banks are closed-day partitions; the AN daily bankers'
06:00 CT stagger is the pattern, and the library fires after them).

**The number.** Runtime assumption: 30 min/day average at 1 vCPU / 512 Mi
(the heavy-day bound, held all month — most days run shorter):

| Item | Math | $/month |
|---|---|---|
| CPU | 54,000 vCPU-s × $0.000018 | 0.97 |
| Memory | 54,000 s × 0.5 GiB × $0.000002 | 0.05 |
| Scheduler | 1 job | 0.10 |
| Storage growth | ~30 MB/mo × $0.020/GB-mo | < 0.01 |
| **Steady state** | | **≈ $1.10 / month** |

**Headline: about $1 a month**, against a fleet running ~$111–135/month.
Even if the runtime estimate is off by 4×, the library is under $5/month.
Storage stays a rounding error for years (~0.4 GB/yr of new partitions;
the entire existing BP bank, five seasons of history, is ~770 MB).
What is *not* incremental: bp-live keeps running unchanged for the boards;
the one-off gap backfill (§5) is a bounded number of job-hours at the same
rates — single-digit dollars, once.

## 5. Sequencing, and the RES-15 P1–P8 boundary

**Produces immediately** (in season at build time): NBA, NHL, NFL, NCAAF,
NCAAB — the first closed day after the build banks in full, including the
families in §2 that have never been banked. One bounded addition at build:
BP retains settled-day boards, so the history banks' Oct 15, 2026 → build
gap is closable with a one-off backfill run of the existing backfill jobs
(the Oct 2026 doc estimates a full five-season NBA re-crawl at ~25–35 job
hours; the five-week gap is a few hours per sport). Closing it is
recommended but is a separate line in the build, not a precondition.

**Configuration now, data later:** MLB (offseason — the ER page today
shows the stale Oct 28, 2026 World Series slate; banking starts with
spring-training slates in late Feb 2027, and the Mar 1, 2027 MLB scheduler
relaunch already on the books is the natural ride), WNBA (season opens
May 2027). **Immediate but small:** UFC (year-round, ~weekly cards, 5
markets). **Gated on the §3 probe:** futures, any season — the access
pattern is build step 0, and futures banking starts the week it lands.

**RES-15 P1–P8 — source boundaries kept exact.** Those proposals ride
OddsAccum / Action Network pulls; this library is BettingPros only. Per
proposal:

| Proposal | Relationship to this library |
|---|---|
| P1 — rebounds-assists into AN daily banking | **Separate.** P1 is an Action Network change and stands. Overlap only: the library banks BP's rebounds-assists from build day (it was configured in our crawl all along, just never queued, §2) — a second source for the same stat, not a substitute for P1's AN panel. |
| P2 — NBA 1Q/1H team markets into the OddsAccum pull | **Overlaps, does not absorb.** The library banks BP's 18 NBA period team markets — the same market family from a different source, at daily-close granularity rather than the pull's intraday snapshots. P2's decision (and its Kalshi period-leg panel) is unchanged; the library gives it a second, independent panel to check against. BP has no player period props, so that part of the period gap stays unbanked on every source. |
| P3 — power-play points into the OddsAccum NHL pull | **Separate.** BP's NHL catalog has no power-play points market (6 player props, all already collected). The library cannot supply it; P3 stands alone. |
| P4 — soccer props 14-day trial (OddsAccum soccer) | **Separate.** BP's API returns no soccer catalog at all (§1). The library contributes nothing; P4 stands alone. |
| P5 — futures into the daily odds pulls | **Banking half absorbed for the BP source; the rest separate.** The library banks BP's 97 futures markets on weekly snapshots, which is P5's "prices cannot be backfilled — bank before a model exists" argument satisfied for BettingPros. P5 as written targets the OddsAccum daily pulls; whether BP's weekly bank makes that version unnecessary is Luc's call when the §3 futures probe lands. The P_sim source stays unbuilt either way. |
| P6 — BNK-09 PBP mirror refresh | **Separate.** Outcomes infrastructure, no odds content. |
| P7 — NFL kicking-points first screen (Feb 1, 2027) | **Separate, one footnote.** BP's NFL catalog has no game kicking-points prop (its kicking entry is a season *player future*, most-kicking-points). AN remains the only price source; P7 is unchanged. (The college version does exist on BP — NCAAF market 459 — and the library banks it.) |
| P8 — MLB walk-forward prediction banks (Feb 1, 2027) | **Separate.** P8 banks model predictions over price panels that already exist; the library only extends the price side going forward (long-format MLB partitions, MLB futures). P8's build is unchanged. |

## 6. The Firecrawl test

Question: does Firecrawl get us the odds, as an alternative or supplement
to the crawl's API route? Test run Nov 19, 2026: `firecrawl-local` v0.1.0
plain fetch (its local Chrome rendering path is dead through this VM's
egress proxy — `~/workspace/firecrawl-test/RESULTS.md`), against the
crawl route's own output for the same markets.

| Route | Page / market | Result |
|---|---|---|
| Firecrawl plain fetch | `bettingpros.com/mlb/odds/player-props/earned-runs-allowed/` | 978 chars of markdown: breadcrumbs and navigation links only. **Zero odds rows, zero book names, zero prices.** |
| Firecrawl plain fetch | `bettingpros.com/nba/odds/player-props/points/` | 925 chars: same navigation shell. **Zero odds rows.** |
| Crawl route (BP API, events→offers) | NBA points, Nov 17, 2026 (5 games) | 8 offers pages of rows, each with player, line, over/under prices and book attribution (19 distinct book ids on page 1, incl. DraftKings, FanDuel, BetMGM, Caesars, bet365). |
| Crawl route (BP API) | Earned runs, banked partitions 2024–2026 | 12,038 pitcher-games with per-book lines and prices (up to 7 books two-sided) — the panel both ER screens ran on. |
| Crawl route (BP API) | NHL shots / NFL pass yards / NCAAF pass yards / NCAAB points probes | Full paginated offers with book attribution in every case (§1 anchors). |

**Verdict:** the expected finding holds, with evidence. The public odds
pages render their grids client-side, so a plain fetch — Firecrawl's or
anyone's — returns the page shell and nothing else (Luc's own ER-page
fetch saw the same). The crawl's data-endpoint route returns complete
odds with book attribution for every market tested. **The library rides
the API route. Firecrawl's role stays what its Nov 18 test proved: a
fallback for static or blocked pages (its Walmart result), not an odds
source.** Nothing in this design depends on Firecrawl.

## 7. Decisions this design does *not* make (flagged, per the BNK-12 fence)

- **BNK-12 D1 (master player identity), D2 (canonical as derived layer vs
  primary write target), D3 (translate history vs forward-only)** — all
  still Luc's, none touched. The library writes raw only, in BP's own ids
  and slugs, exactly as today's banks do. The §3 panel path is specified
  against raw (the way the ER screens actually ran); if BNK-12 is later
  built, its ingest consumes these same partitions with no re-crawl. One
  forward note, not a decision: the canonical market-vocabulary table
  (BNK-12 §2.5) will eventually need rows for the 295 new markets — the
  library banks catalog slugs in raw so that mapping can be built from
  evidence when the time comes.
- **Draft specials (49 markets): in by default** under the "all markets"
  direction. They are seasonal (NFL/NBA draft windows) and cost one
  events call a day outside them. Excluding them is a one-line policy
  change if Luc prefers.
- **Futures cadence: weekly snapshots** (design choice). Daily would cost
  ~nothing more in requests once the access pattern exists; weekly keeps
  the one unproven surface small until the §3 probe lands.
- **The depth-gate standards question ER left open** (which books count
  toward a screen gate) is *not* settled here — §3 only writes the
  mechanical rule (gates count from the panel's own namespace). The
  standards call stays where the ER memo left it: with Luc.

## Methods and sources (Nov 19, 2026)

Catalog and books: `GET api.bettingpros.com/v3/markets?sport={MLB,NBA,NFL,
NHL,NCAAB,NCAAF,WNBA,UFC}` and `/v3/books`, plus empty-catalog probes for
SOC/EPL/PGA/MMA/ATP/WTA. Collected sets read from the crawl code:
`mlb_core/odds/bettingpros_props.py` (SPORTS dict), `bettingpros_games.py`
(GAME_MARKET_SLUGS), `bettingpros.py` (wide client MARKETS), the
ncaab/ncaaf bankers, and `deploy/setup_bettingpros_*.sh`. Banked reality
from a `gcloud storage ls` inventory of the `Odds/` prefixes and partition
row/book counts read from the parquet banks. Request anchors from bounded
live probes of the events/offers endpoints (a handful of calls, declared
User-Agent `Beezy Research (beezy.fyi; research@beezy.fyi)`). Pricing from
Google Cloud's published Cloud Run pricing page. Coordination note: the
sibling earned-runs lane's per-market ER inventory is not duplicated here;
its counts are cited where used, and its findings slot into §1/§2's diff
unchanged (ER is catalog market 290, collected and banked).

## Appendix A — the full catalog, market by market

Status key: **banked** = daily partitions exist in the bucket today;
**banked\*** = written only as a rolling latest-price file (no dated
partitions); **configured-not-banked** = in the crawl config, never queued
into a bank; **no** = not collected.

#### MLB — 45 markets in catalog, 29 banked, 0 configured-not-banked, 16 not collected

| id | category / period | slug | label | collected |
|---|---|---|---|---|
| 122 | game-odds / game | moneyline | Moneyline | banked |
| 176 | game-odds / game | run-line | Run Line | banked |
| 175 | game-odds / game | total | Total Runs | banked |
| 407 | game-props / game | fifth-inning-team-total-runs | Fifth Inning Team Runs | banked |
| 369 | game-props / game | run-in-first-inning | Run in 1st Inning? | banked |
| 402 | game-props / game | second-inning-total-runs | 2nd Inning Runs | banked |
| 286 | game-props / game | team-to-score-first | First to Score | banked |
| 277 | game-props / game | team-total-runs | Team Total Runs | banked |
| 282 | game-props / inning-1 | first-inning-run-line | 1st Inning Spread | banked |
| 280 | game-props / inning-1 | first-inning-total-runs | 1st Inning Runs | banked |
| 278 | game-props / inning-1 | result-after-first-inning | 1st Inning Moneyline | banked |
| 283 | game-props / inning-5 | fifth-inning-run-line | 5th Inning Spread | banked |
| 281 | game-props / inning-5 | fifth-inning-total-runs | 5th Inning Runs | banked |
| 279 | game-props / inning-5 | result-after-fifth-inning | 5th Inning Moneyline | banked |
| 180 | player-futures / season | most-hits | Most Hits | no |
| 181 | player-futures / season | most-home-runs | Most HRs | no |
| 183 | player-futures / season | most-rbi | Most RBIs | no |
| 184 | player-futures / season | most-runs | Most Runs | no |
| 186 | player-futures / season | most-saves | Most Saves | no |
| 185 | player-futures / season | most-stolen-bases | Most Stolen Bases | no |
| 182 | player-futures / season | most-strikeouts | Most Ks | no |
| 187 | player-futures / season | most-wins | Most Wins | no |
| 177 | player-futures / season | {conference}-cy-young | Cy Young | no |
| 178 | player-futures / season | {conference}-mvp | MVP | no |
| 179 | player-futures / season | {conference}-rookie-of-the-year | ROY | no |
| 291 | player-props / game | doubles | Doubles | banked |
| 290 | player-props / game | earned-runs-allowed | Earned Runs | banked |
| 287 | player-props / game | hits | Hits | banked |
| 404 | player-props / game | hits-allowed | Hits Allowed | banked |
| 299 | player-props / game | homeruns | Home Runs | banked |
| 405 | player-props / game | outs-recorded | Outs Recorded | banked |
| 289 | player-props / game | rbi | RBI | banked |
| 288 | player-props / game | runs | Runs | banked |
| 403 | player-props / game | runs-hits-rbis | Hits + Runs + RBIs | banked |
| 295 | player-props / game | singles | Singles | banked |
| 294 | player-props / game | steals | Steals | banked |
| 285 | player-props / game | strikeouts | Strikeouts | banked |
| 293 | player-props / game | total-bases | Total Bases | banked |
| 292 | player-props / game | triples | Triples | banked |
| 408 | player-props / game | walks-allowed | Walks Allowed | banked |
| 191 | team-futures / season | make-playoffs | Make Playoffs | no |
| 192 | team-futures / season | over-under-wins | Season Wins | no |
| 188 | team-futures / season | world-series | World Series | no |
| 189 | team-futures / season | {conference}-championship | League Winner | no |
| 190 | team-futures / season | {conference}-{division}-championship | Division Winner | no |

#### NBA — 69 markets in catalog, 8 banked, 6 configured-not-banked, 55 not collected

| id | category / period | slug | label | collected |
|---|---|---|---|---|
| 127 | game-odds / game | moneyline | Moneyline | banked |
| 129 | game-odds / game | spread | Spread | banked |
| 128 | game-odds / game | total | Total Points | banked |
| 153 | game-props / 1h | first-half-over-under | 1st Half Points | no |
| 163 | game-props / 1h | first-half-spread | 1H Spread | no |
| 143 | game-props / 1h | result-after-first-half | 1st Half Moneyline | no |
| 154 | game-props / 1q | q1-over-under | 1Q Points | no |
| 164 | game-props / 1q | q1-spread | 1Q Spread | no |
| 144 | game-props / 1q | result-after-q1 | 1Q Moneyline | no |
| 247 | game-props / 2h | result-after-second-half | 2nd Half Moneyline | no |
| 158 | game-props / 2h | second-half-over-under | 2nd Half Points | no |
| 166 | game-props / 2h | second-half-spread | 2H Spread | no |
| 159 | game-props / 2q | q2-over-under | 2Q Points | no |
| 167 | game-props / 2q | q2-spread | 2Q Spread | no |
| 148 | game-props / 2q | result-after-q2 | 2Q Moneyline | no |
| 161 | game-props / 3q | q3-over-under | 3Q Points | no |
| 168 | game-props / 3q | q3-spread | 3Q Spread | no |
| 149 | game-props / 3q | result-after-q3 | 3Q Moneyline | no |
| 155 | game-props / 4q | q4-over-under | 4Q Points | no |
| 165 | game-props / 4q | q4-spread | 4Q Spread | no |
| 146 | game-props / 4q | result-after-q4 | 4Q Moneyline | no |
| 137 | game-props / game | first-to-10-points | First to 10 PTs | no |
| 138 | game-props / game | first-to-20-points | First to 20 PTs | no |
| 139 | game-props / game | first-to-25-points | First to 25 PTs | no |
| 140 | game-props / game | first-to-50-points | First to 50 PTs | no |
| 141 | game-props / game | first-to-75-points | First to 75 PTs | no |
| 150 | game-props / game | overtime | Overtime | no |
| 145 | game-props / game | team-to-score-first | First to Score | no |
| 363 | game-props / game | team-total-points | Team Total Points | no |
| 130 | player-futures / season | 6th-man | 6th Man | no |
| 364 | player-futures / season | clutch-player | Clutch Player | no |
| 133 | player-futures / season | defensive-player | Def POY | no |
| 131 | player-futures / season | improved | Most Improved | no |
| 250 | player-futures / season | most-assists | Most Assists | no |
| 251 | player-futures / season | most-blocks | Most BLKs | no |
| 248 | player-futures / season | most-points | Most PTs | no |
| 249 | player-futures / season | most-rebounds | Most Rebs | no |
| 252 | player-futures / season | most-threes | Most 3s | no |
| 132 | player-futures / season | mvp | Season MVP | no |
| 135 | player-futures / season | rookie-of-the-year | ROY | no |
| 151 | player-props / game | assists | Assists | banked |
| 152 | player-props / game | blocks | Blocks | configured-not-banked |
| 136 | player-props / game | double-double | Double-double | configured-not-banked |
| 142 | player-props / game | first-basket | First Basket | no |
| 147 | player-props / game | most-points | Most Points | no |
| 156 | player-props / game | points | Points | banked |
| 335 | player-props / game | points-assists | Pts + Ast | configured-not-banked |
| 338 | player-props / game | points-assists-rebounds | Pts + Ast + Reb | banked |
| 336 | player-props / game | points-rebounds | Pts + Reb | configured-not-banked |
| 157 | player-props / game | rebounds | Rebounds | banked |
| 337 | player-props / game | rebounds-assists | Reb + Ast  | configured-not-banked |
| 160 | player-props / game | steals | Steals | configured-not-banked |
| 162 | player-props / game | threes | 3Pts Made | banked |
| 356 | specials / draft | eighth-overall-pick | 8th Pick | no |
| 353 | specials / draft | fifth-overall-pick | 5th Pick | no |
| 134 | specials / draft | first-overall-pick | 1st Pick | no |
| 352 | specials / draft | fourth-overall-pick | 4th Pick | no |
| 357 | specials / draft | ninth-overall-pick | 9th Pick | no |
| 350 | specials / draft | second-overall-pick | 2nd Pick | no |
| 355 | specials / draft | seventh-overall-pick | 7th Pick | no |
| 354 | specials / draft | sixth-overall-pick | 6th Pick | no |
| 358 | specials / draft | tenth-overall-pick | 10th Pick | no |
| 351 | specials / draft | third-overall-pick | 3rd Pick | no |
| 359 | specials / draft | top-10-pick | Top 10 Pick | no |
| 169 | team-futures / season | championship | Championship | no |
| 172 | team-futures / season | make-playoffs | Make Playoffs | no |
| 174 | team-futures / season | over-under-wins | Season Wins | no |
| 170 | team-futures / season | {conference}-championship | Conference | no |
| 171 | team-futures / season | {conference}-{division} | Division Winner | no |

#### NFL — 131 markets in catalog, 11 banked, 0 configured-not-banked, 120 not collected

| id | category / period | slug | label | collected |
|---|---|---|---|---|
| 1 | game-odds / game | moneyline | Moneyline | no |
| 3 | game-odds / game | spread | Spread | no |
| 2 | game-odds / game | total | Total Points | no |
| 97 | game-props / 1h | first-half-over-under | 1st Half Points | no |
| 112 | game-props / 1h | first-half-spread | 1H Spread | no |
| 62 | game-props / 1h | result-after-h1 | 1st Half Moneyline | no |
| 98 | game-props / 1q | q1-over-under | 1Q Points | no |
| 113 | game-props / 1q | q1-spread | 1Q Spread | no |
| 64 | game-props / 1q | result-after-q1 | 1Q Moneyline | no |
| 79 | game-props / 2h | result-after-second-half | 2nd Half Moneyline | no |
| 108 | game-props / 2h | second-half-over-under | 2nd Half Points | no |
| 115 | game-props / 2h | second-half-spread | 2H Spread | no |
| 109 | game-props / 2q | q2-over-under | 2Q Points | no |
| 116 | game-props / 2q | q2-spread | 2Q Spread | no |
| 80 | game-props / 2q | result-after-q2 | 2Q Moneyline | no |
| 110 | game-props / 3q | q3-over-under | 3Q Points | no |
| 117 | game-props / 3q | q3-spread | 3Q Spread | no |
| 92 | game-props / 3q | result-after-q3 | 3Q Moneyline | no |
| 99 | game-props / 4q | q4-over-under | 4Q Points | no |
| 114 | game-props / 4q | q4-spread | 4Q Spread | no |
| 68 | game-props / 4q | result-after-q4 | 4Q Moneyline | no |
| 58 | game-props / game | coin-toss-outcome | Coin Toss | no |
| 59 | game-props / game | coin-toss-winner | Coin Toss Winner | no |
| 60 | game-props / game | first-challenge | First Challenge | no |
| 61 | game-props / game | first-field-goal | First FG | no |
| 65 | game-props / game | first-score | First Score | no |
| 63 | game-props / game | first-team-penalty | First Penalty | no |
| 67 | game-props / game | first-timeout | First Timeout | no |
| 307 | game-props / game | first-to-10-points | First to 10 PTs | no |
| 308 | game-props / game | first-to-15-points | First to 15 PTs | no |
| 309 | game-props / game | first-to-20-points | First to 20 PTs | no |
| 310 | game-props / game | first-to-25-points | First to 25 PTs | no |
| 69 | game-props / game | last-score | Last Score | no |
| 70 | game-props / game | last-score-first-half | 1H Last Score | no |
| 72 | game-props / game | longest-field-goal | Longest FG | no |
| 93 | game-props / game | overtime | Overtime | no |
| 94 | game-props / game | safety | Safety | no |
| 95 | game-props / game | shutout | Shutout | no |
| 96 | game-props / game | special-teams-touchdown | Special Teams TD | no |
| 90 | game-props / game | team-first-touchdown | Team First TD | no |
| 91 | game-props / game | team-last-touchdown | Team Last TD | no |
| 111 | game-props / game | total-points | Total Points | no |
| 4 | player-futures / season | comeback-player-of-the-year | Comeback POY | no |
| 6 | player-futures / season | defensive-player-of-year | Def. POY | no |
| 22 | player-futures / season | defensive-rookie-of-year | Def. ROY | no |
| 47 | player-futures / season | most-interceptions | Most INTs | no |
| 48 | player-futures / season | most-kicking-points | Most Kicking Pts | no |
| 49 | player-futures / season | most-passing-touchdowns | Most Pass TDs | no |
| 50 | player-futures / season | most-passing-yards | Most Pass YDs | no |
| 51 | player-futures / season | most-receiving-touchdowns | Most Rec TDs | no |
| 52 | player-futures / season | most-receiving-yards | Most Rec YDs | no |
| 53 | player-futures / season | most-receptions | Most Recs | no |
| 54 | player-futures / season | most-rushing-touchdowns | Most Rush TDs | no |
| 55 | player-futures / season | most-rushing-yards | Most Rush YDs | no |
| 56 | player-futures / season | most-sacks | Most Sacks | no |
| 57 | player-futures / season | most-tackles | Most Tackles | no |
| 5 | player-futures / season | mvp | Season MVP | no |
| 125 | player-futures / season | next-team | Next Team | no |
| 7 | player-futures / season | offensive-player-of-year | Off. POY | no |
| 23 | player-futures / season | offensive-rookie-of-year | Off. ROY | no |
| 77 | player-futures / season | super-bowl-mvp | Super Bowl MVP | no |
| 303 | player-futures / season | total-interceptions | O/U Interceptions | no |
| 304 | player-futures / season | total-passing-touchdowns | O/U Pass TDs | no |
| 300 | player-futures / season | total-passing-yards | O/U Pass YDs | no |
| 306 | player-futures / season | total-rec-touchdowns | O/U Rec TDs | no |
| 302 | player-futures / season | total-receiving-yards | O/U Rec YDs | no |
| 330 | player-futures / season | total-receptions | O/U Recs | no |
| 305 | player-futures / season | total-rushing-touchdowns | O/U Rush TDs | no |
| 301 | player-futures / season | total-rushing-yards | O/U Rush YDs | no |
| 66 | player-props / game | first-touchdown-scored | First TD | no |
| 101 | player-props / game | interceptions | INTs | banked |
| 71 | player-props / game | last-touchdown-scored | Last TD | no |
| 73 | player-props / game | most-passing-touchdowns | Most Pass TDs | no |
| 74 | player-props / game | most-passing-yards | Most Pass YDs | no |
| 75 | player-props / game | most-receiving-yards | Most Rec YDs | no |
| 76 | player-props / game | most-rushing-yards | Most Rush YDs | no |
| 333 | player-props / game | passing-attempts | Pass ATTs | banked |
| 100 | player-props / game | passing-completions | Pass CMPs | banked |
| 102 | player-props / game | passing-touchdowns | Pass TDs | banked |
| 103 | player-props / game | passing-yards | Pass YDs | banked |
| 105 | player-props / game | receiving-yards | Rec YDs | banked |
| 104 | player-props / game | receptions | Recs | banked |
| 106 | player-props / game | rushing-attempts | Rush ATTs | banked |
| 406 | player-props / game | rushing-receiving-yards | Rsh + Rec | banked |
| 107 | player-props / game | rushing-yards | Rush YDs | banked |
| 78 | player-props / game | touchdown-scored | Anytime TD | banked |
| 334 | player-props / game | touchdowns | TDs | no |
| 253 | player-props / game | weekly-fantasy-points | Fantasy Pts | no |
| 377 | specials / draft | fastest-40-yard-dash-defensive-backs | Fastest 40 - DB | no |
| 379 | specials / draft | fastest-40-yard-dash-overall | Fastest 40 - Overall | no |
| 375 | specials / draft | fastest-40-yard-dash-position | Fastest 40 - Position | no |
| 378 | specials / draft | fastest-40-yard-dash-running-backs | Fastest 40 - RB | no |
| 376 | specials / draft | fastest-40-yard-dash-tight-ends | Fastest 40 - TE | no |
| 380 | specials / draft | fastest-40-yard-dash-wide-receivers | Fastest 40 - WR | no |
| 366 | specials / draft | fifth-overall-pick | 5th Overall | no |
| 26 | specials / draft | first-cb-drafted | First CB Taken | no |
| 27 | specials / draft | first-def-drafted | First DEF Taken | no |
| 368 | specials / draft | first-drafted-position-by-team | Position of 1st Pick by Team | no |
| 30 | specials / draft | first-lb-drafted | First LB Taken | no |
| 31 | specials / draft | first-ol-drafted | First OL Taken | no |
| 37 | specials / draft | first-overall-pick | 1st Overall | no |
| 32 | specials / draft | first-qb-drafted | First QB Taken | no |
| 33 | specials / draft | first-rb-drafted | First RB Taken | no |
| 35 | specials / draft | first-te-drafted | First TE Taken | no |
| 36 | specials / draft | first-wr-drafted | First WR Taken | no |
| 365 | specials / draft | fourth-overall-pick | 4th Overall | no |
| 370 | specials / draft | mr-irrelevant-position | Position of Mr. Irrelevant | no |
| 8 | specials / draft | player-draft-position | Draft Position | no |
| 24 | specials / draft | player-draft-round | Draft Round | no |
| 38 | specials / draft | second-overall-pick | 2nd Overall | no |
| 44 | specials / draft | second-qb-drafted | 2nd QB Taken | no |
| 45 | specials / draft | second-wr-drafted | 2nd WR Taken | no |
| 124 | specials / draft | team-to-draft | Team to Draft | no |
| 39 | specials / draft | third-overall-pick | 3rd Overall | no |
| 367 | specials / draft | top-5-pick | Top 5 Pick | no |
| 9 | specials / draft | total-cb-drafted-in-round-1 | CB Drafted in Round 1 | no |
| 10 | specials / draft | total-db-drafted-in-round-1 | DB Drafted in Round 1 | no |
| 11 | specials / draft | total-def-drafted-in-round-1 | DEF Drafted in Round 1 | no |
| 12 | specials / draft | total-dl-drafted-in-round-1 | DL Drafted in Round 2 | no |
| 15 | specials / draft | total-off-drafted-in-round-1 | OFF Drafted in Round 5 | no |
| 16 | specials / draft | total-ol-drafted-in-round-1 | OL Drafted in Round 6 | no |
| 17 | specials / draft | total-qb-drafted-in-round-1 | QB Drafted in Round 1 | no |
| 18 | specials / draft | total-rb-drafted-in-round-1 | RB Drafted in Round 1 | no |
| 19 | specials / draft | total-s-drafted-in-round-1 | S Drafted in Round 1 | no |
| 20 | specials / draft | total-te-drafted-in-round-1 | TE Drafted in Round 1 | no |
| 21 | specials / draft | total-wr-drafted-in-round-1 | WR Drafted in Round 1 | no |
| 121 | team-futures / season | make-playoffs | Make Playoffs | no |
| 123 | team-futures / season | over-under-wins | Season Wins | no |
| 118 | team-futures / season | super-bowl | Super Bowl Winner | no |
| 119 | team-futures / season | {conference}-championship | Conference | no |
| 120 | team-futures / season | {conference}-{division} | Division Winner | no |

#### NHL — 21 markets in catalog, 9 banked, 0 configured-not-banked, 12 not collected

| id | category / period | slug | label | collected |
|---|---|---|---|---|
| 193 | game-odds / game | moneyline | Moneyline | banked |
| 195 | game-odds / game | puck-line | Puck Line | banked |
| 194 | game-odds / game | total | Total Goals | banked |
| 317 | game-props / game | team-total-goals | Team Total Goals | no |
| 316 | game-props / game | three-way-score | 3 Way | no |
| 264 | player-futures / season | calder-trophy | Calder | no |
| 263 | player-futures / season | hart-trophy | Hart | no |
| 266 | player-futures / season | norris-trophy | Norris | no |
| 265 | player-futures / season | vezina-trophy | Vezina | no |
| 320 | player-props / game | assists | Assists | banked |
| 362 | player-props / game | blocked-shots | Blocked Shots | banked |
| 318 | player-props / game | goals | Goals | banked |
| 319 | player-props / game | points | Points | banked |
| 322 | player-props / game | saves | Saves | banked |
| 321 | player-props / game | shots | Shots | banked |
| 196 | team-futures / season | championship | Stanley Cup Winner | no |
| 262 | team-futures / season | make-playoffs | Make Playoffs | no |
| 267 | team-futures / season | over-under-points | O/U Pts | no |
| 261 | team-futures / season | presidents-trophy | Presidents' | no |
| 197 | team-futures / season | {conference}-championship | Conference Winner | no |
| 260 | team-futures / season | {division}-championship | Division Winner | no |

#### NCAAB — 16 markets in catalog, 3 banked* (latest-file only, no dated partitions), 0 configured-not-banked, 13 not collected

| id | category / period | slug | label | collected |
|---|---|---|---|---|
| 224 | game-odds / game | moneyline | Moneyline | banked* |
| 226 | game-odds / game | spread | Spread | banked* |
| 225 | game-odds / game | total | Total | banked* |
| 271 | game-props / 1h | result-after-first-half | 1st Half Moneyline | no |
| 275 | game-props / 1h | result-after-first-half-3-way | Result after 1H 3-way | no |
| 272 | game-props / 2h | result-after-second-half | Result after 2H | no |
| 276 | game-props / 2h | result-after-second-half-3-way | Result after 2H 3-way | no |
| 273 | game-props / game | overtime | Overtime | no |
| 274 | game-props / game | team-total-points | Team Total Pts | no |
| 227 | player-futures / season | wooden | Wooden | no |
| 269 | player-props / game | points | Points | no |
| 270 | player-props / game | rebounds | Rebounds | no |
| 228 | team-futures / season | championship | Championship | no |
| 230 | team-futures / season | final-four | Final Four | no |
| 231 | team-futures / season | top-seed | Top Seed | no |
| 229 | team-futures / season | {conference}-championship | Conference | no |

#### NCAAF — 51 markets in catalog, 3 banked* (latest-file only, no dated partitions), 0 configured-not-banked, 48 not collected

| id | category / period | slug | label | collected |
|---|---|---|---|---|
| 198 | game-odds / game | moneyline | Moneyline | banked* |
| 200 | game-odds / game | spread | Spread | banked* |
| 199 | game-odds / game | total | Total Points | banked* |
| 209 | game-props / 1h | first-half-over-under | 1st Half Points | no |
| 213 | game-props / 1h | first-half-spread | 1H Spread | no |
| 202 | game-props / 1h | result-after-first-half | 1st Half Moneyline | no |
| 210 | game-props / 1q | q1-over-under | 1Q Points | no |
| 214 | game-props / 1q | q1-spread | 1Q Spread | no |
| 203 | game-props / 1q | result-after-q1 | 1Q Moneyline | no |
| 206 | game-props / 2h | result-after-second-half | 2nd Half Moneyline | no |
| 211 | game-props / 2h | second-half-over-under | 1st Half Points | no |
| 216 | game-props / 2h | second-half-spread | 2H Spread | no |
| 217 | game-props / 2q | q2-spread | 2Q Spread | no |
| 207 | game-props / 2q | result-after-q2 | 2Q Moneyline | no |
| 218 | game-props / 3q | q3-spread | 3Q Spread | no |
| 208 | game-props / 3q | result-after-q3 | 3Q Moneyline | no |
| 215 | game-props / 4q | q4-spread | 4Q Spread | no |
| 205 | game-props / 4q | result-after-q4 | 4Q Moneyline | no |
| 204 | game-props / game | first-team-to-score | First to Score | no |
| 212 | game-props / game | total-points | Total Points | no |
| 201 | player-futures / season | heisman | Heisman | no |
| 447 | player-futures / season | total-passing-yards | O/U Pass YDs | no |
| 449 | player-futures / season | total-receiving-yards | O/U Rec YDs | no |
| 448 | player-futures / season | total-rushing-yards | O/U Rush YDs | no |
| 456 | player-props / game | extra-points-made | XPs Made | no |
| 455 | player-props / game | field-goals-made | FGs Made | no |
| 445 | player-props / game | first-touchdown-scored | First TD | no |
| 444 | player-props / game | interceptions | INTs | no |
| 459 | player-props / game | kicking-points | Kick Pts | no |
| 457 | player-props / game | longest-field-goal | Long FG | no |
| 458 | player-props / game | longest-passing-completion | Long Cmp | no |
| 453 | player-props / game | longest-reception | Long Rec | no |
| 454 | player-props / game | longest-rush | Long Rush | no |
| 442 | player-props / game | passing-attempts | Pass ATTs | no |
| 443 | player-props / game | passing-completions | Pass CMPs | no |
| 452 | player-props / game | passing-rushing-yards | Pass+Rush | no |
| 441 | player-props / game | passing-touchdowns | Pass TDs | no |
| 440 | player-props / game | passing-yards | Pass YDs | no |
| 451 | player-props / game | receiving-touchdowns | Rec TDs | no |
| 435 | player-props / game | receiving-yards | Rec YDs | no |
| 436 | player-props / game | receptions | Recs | no |
| 438 | player-props / game | rushing-attempts | Rush ATTs | no |
| 439 | player-props / game | rushing-receiving-yards | Rsh + Rec | no |
| 450 | player-props / game | rushing-touchdowns | Rush TDs | no |
| 437 | player-props / game | rushing-yards | Rush YDs | no |
| 446 | player-props / game | touchdown-scored | Anytime TD | no |
| 219 | team-futures / season | championship | Championship | no |
| 222 | team-futures / season | make-playoffs | Make Playoffs | no |
| 223 | team-futures / season | over-under-wins | Season Wins | no |
| 220 | team-futures / season | {conference}-championship | Conference | no |
| 221 | team-futures / season | {division}-championship | Division Winner | no |

#### WNBA — 26 markets in catalog, 0 banked, 0 configured-not-banked, 26 not collected

| id | category / period | slug | label | collected |
|---|---|---|---|---|
| 371 | game-odds / game | moneyline | Moneyline | no |
| 373 | game-odds / game | spread | Spread | no |
| 372 | game-odds / game | total | Total Points | no |
| 374 | game-props / game | team-total-points | Team Total Points | no |
| 385 | player-futures / season | 6th-player | 6th Player | no |
| 383 | player-futures / season | defensive-player | Def POY | no |
| 384 | player-futures / season | improved | Most Improved | no |
| 387 | player-futures / season | most-assists | Most Assists | no |
| 386 | player-futures / season | most-points | Most Points | no |
| 389 | player-futures / season | most-rebounds | Most Rebs | no |
| 388 | player-futures / season | most-threes | Most 3s | no |
| 382 | player-futures / season | mvp | Season MVP | no |
| 391 | player-props / game | assists | Assists | no |
| 392 | player-props / game | blocks | Blocks | no |
| 434 | player-props / game | first-basket | First Basket | no |
| 393 | player-props / game | points | Points | no |
| 394 | player-props / game | points-assists | Pts + Ast | no |
| 396 | player-props / game | points-assists-rebounds | Pts + Ast + Reb | no |
| 395 | player-props / game | points-rebounds | Pts + Reb | no |
| 397 | player-props / game | rebounds | Rebounds | no |
| 398 | player-props / game | rebounds-assists | Reb + Ast | no |
| 399 | player-props / game | steals | Steals | no |
| 400 | player-props / game | steals-blocks | Stls + Blks | no |
| 390 | player-props / game | threes | 3Pts Made | no |
| 401 | player-props / game | turnovers | Turnovers | no |
| 381 | team-futures / season | championship | Championship | no |

#### UFC — 5 markets in catalog, 0 banked, 0 configured-not-banked, 5 not collected

| id | category / period | slug | label | collected |
|---|---|---|---|---|
| 237 | game-odds / game | moneyline | Moneyline | no |
| 240 | game-props / game | fight-distance | Fight Distance | no |
| 238 | game-props / game | fight-ending | Fight Ending | no |
| 239 | game-props / game | method-of-victory | Method of Victory | no |
| 241 | game-props / game | total-rounds | Total Rounds | no |
