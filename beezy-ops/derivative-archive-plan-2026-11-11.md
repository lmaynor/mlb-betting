# NFL period-derivative closing archive: feed verification and banking design (Nov 11, 2026)

Workstream B (re-run, narrowed). Design and verification only: nothing provisioned, deployed, or built.
Repo evidence is from main @ `3429be50` (worktree `~/workspace/mlb-betting-fix`). Live ParlayAPI
evidence was fetched Nov 11, 2026 from the keyless endpoints (`GET /v1/markets`, `GET /v1/meta/markets`,
`GET /v1/meta/credit-costs`, `GET /v1/bookmakers`, `GET /v1/historical/coverage`, the public sandbox
mirror, and `/openapi.json`). Credits spent on verification: **0** (every call above is on the API's
free list or the sandbox; the keyed calls that remain are itemized in the build list, not run here).

## 1. Coverage verdict, per derivative market (the headline)

The answer differs by route, and the distinction is the finding. ParlayAPI's **standard slate route**
(the only route our client, `nba/odds/parlayapi.py`, has ever called) serves exactly three game-line
keys. Derivatives live on two other surfaces our stack has never touched: a dedicated
**period-markets service** (live + historical) and, for first-half and team totals, the **per-sport
props route**. ParlayAPI's own two catalogs disagree with each other in places; where they do, that
is stated rather than smoothed over.

| Derivative market | Standard slate `/odds` | Props route `/props?markets=` | Period-markets service | Verdict |
|---|---|---|---|---|
| 1H ML / spread / total | No | **Yes**: `h2h_1st_half`, `spreads_1st_half`, `totals_1st_half` defined in the period family, served via `/props?markets=` (and via the period service) | Yes (period=`1H`) | **EXISTS, two routes** |
| Q1 ML | No | **Yes**: `h2h_1st_quarter` (catalog description says "basketball"; the key is sport-generic in the family listing) | Yes (period=`Q1`) | **EXISTS** |
| Q1 spread / total | No | No keys defined (`spreads_1st_quarter` / `totals_1st_quarter` do not appear in `/v1/meta/markets`) | Yes by parameter (period=`Q1`, market=`spread`/`total`) | **EXISTS, period service only** |
| Q2 / Q3 / Q4 ML / spread / total | No | No keys defined | Period parameter accepts `Q2`/`Q3`/`Q4`; the free sandbox mirror returned rows for all of them (synthetic data, Pinnacle-shaped) | **ROUTE EXISTS, pregame availability UNVERIFIED** (see below) |
| 2H (all) | No | No keys | Period parameter accepts `2H` | **Live-only in practice**: books post 2H at halftime, so a pregame closing archive for 2H is empty by construction. Excluded from the archive design except as an `intra` by-product if a crawl ever sees it |
| Team totals, full game | No (absent from `/v1/markets` `game_lines`: exactly `h2h`, `spreads`, `totals`) | **Yes**: `team_totals` is in the game_line family of `/v1/meta/markets`, served via `/props?markets=team_totals` | n/a (full game) | **EXISTS as a key; NFL route availability unverified** (the two catalogs disagree: one lists it, one omits it) |
| Team totals by period | No | No keys defined (`team_totals_q1` etc. appear in neither catalog fetched) | Not a market filter value (spread/total/h2h only) | **NOT FOUND** on ParlayAPI |
| Alternate period lines | No | No alt keys defined for any period market | n/a | **No alt keys.** The `/v1/markets` note says alt variants are requested with an `_alternate` suffix "where available"; no period alt is catalogued. The working alt mechanism is BestBook's full ladders (Section 3) |

What the period-markets service is, from the OpenAPI spec fetched Nov 11:

- `GET /v1/sports/{sport_key}/live/period_markets` — 2 credits per call. Parameters: `period`
  (FT / 1H / 2H / Q1 / Q2 / Q3 / Q4 / OT or `all`), `market` (spread / total / h2h), optional
  `match_id`, optional `source` (book filter). Key-gated (a keyless call returns 401 MISSING_KEY).
- `GET /v1/sports/{sport_key}/live/period_markets/sources` — 1 credit. Lists the books with period
  data for the sport. **This one call settles the per-market book count; it is step 0 of the build.**
- `GET /v1/historical/sports/{sport_key}/period_markets` — 5 credits per call, same period/market
  filters plus date range and team filters. A historical period archive exists as an endpoint; its
  NFL depth is unproven (next paragraph).
- Sandbox mirror (`/v1/sandbox/sports/americanfootball_nfl/live/period_markets`, free, fetched
  Nov 11): returned period keys FT, 1H, Q1, Q2, Q3, Q4 crossed with spread/total/h2h. Sandbox data
  is synthetic, so this proves the route's shape and period vocabulary, not live pregame coverage.
  In particular it does **not** prove that books post Q2–Q4 lines pregame; at most books they post
  them live, quarter by quarter. Whether any pregame Q2–Q4 market exists to close is an empirical
  question the sources call plus one game-week of banking will answer honestly, either way.

Historical depth caution: the free `GET /v1/historical/coverage?sport_key=americanfootball_nfl`
shows ParlayAPI's NFL historical store is reference data, not a period archive: 19,695 rows from 9
sources, of which the odds sources are `opening_line` (5,431 rows, 2006+), `sbr_close` (3,990,
2007–Jan 2022), and `closing_line` (3,281, 2014+), all full-game. Nothing in the coverage rollup
evidences banked period markets. The 5-credit historical period endpoint may still return rows for
recent dates, so the build list includes one bounded probe (a few dates × periods, capped around
50–100 credits from the existing 500/month historical budget). It is a test, never an assumption.
For calibration: NFLWork's derivative closing archive was built from The Odds API's historical
endpoint, a different vendor; its existence proves the data exists in the market, not that
ParlayAPI holds it.

Adjacent find, out of scope: ParlayAPI's live catalog carries NFL period *player* props
(`player_pass_yds_1st_quarter`, `player_pass_yds_1st_half`, `player_reception_yds_1st_half`,
`player_fantasy_points_1st_quarter`, and siblings; 34 NFL prop keys total). Props, not game
derivatives; not part of this archive.

### Book counts

- **Period service:** not obtainable keyless. The sources endpoint (1 credit) is the instrument;
  until it is run, any number would be a guess. Expectation, labelled as such: a pyramid with 1H
  deepest, team totals next, Q1 thinner, Q2–Q4 pregame thinnest or empty.
- **Props route (`team_totals`, `*_1st_half`):** per-sport props calls are 3 credits per call for
  the whole sport (`GET /v1/sports/{sport_key}/props`, per `/v1/meta/credit-costs`); carrier counts
  per key come back in the response itself once called. Not run here (key-gated).
- **The book universe** (`GET /v1/bookmakers`, free, fetched Nov 11): 36 books, including the US
  retail set (DraftKings, FanDuel, BetMGM, Caesars, Fanatics, bet365, BetRivers, Bovada, HardRock,
  Parx, Unibet), exchanges (Novig, ProphetX, Kalshi, Polymarket), and `pinnacle_delayed`. The
  universe is not the constraint; per-market carriage is.
- **BestBook (the second source, Section 3):** the Nov 1, 2026 probe counted 17 venues (NBA) and
  18 venues (NHL) across full-game ladders. The NFL derivative-row venue count has never been
  counted, because the parser drops those rows before anyone sees them. The step-0 enumeration
  produces it.

## 2. Current state: what our banking captures for NFL game markets today

Audited from deploy scripts and runners on main @ `3429be50`:

1. **There is no NFL game-lines banker.** `deploy/setup_odds_banking.sh` provisions ParlayAPI
   accumulator jobs for NBA and NHL (props 10 checkpoints/day, game lines 6/day) and soccer
   EPL/UCL game lines (6/day). NFL is absent, and `nba/config.py` says why in the budget table:
   `ODDS_BANK_DEFAULT_BUDGET["americanfootball_nfl"] = 0`, commented "accumulator ledger only
   (no NFL banker job exists); manual probes use the 500 test budget." The shared 100k pool is
   fully committed: NBA 34,400 + NHL 34,400 + NFL props sweep 29,000 + soccer 1,200 + historical
   500 + reserve floor 500.
2. **Full-game NFL lines enter the system three ways, none of them a banked snapshot series.**
   (a) The NFL props sweep (`ev/sweep_nfl_props.py`) calls `get_slate(SPORT, markets=["h2h"])` for
   event discovery (1 credit) and buys 10 prop markets per event; spreads and totals are not even
   requested, and what the sweep banks is prop payloads under `EVSweep/nfl_props/raw/`.
   (b) The historical closer (`nba/odds/parlay_historical.py`) pulls closing odds at 10 credits per
   call with `GAME_MARKETS = "h2h,spreads,totals"` (Pinnacle anchor): full game only.
   (c) nflverse schedules carry one closing spread/total/ML per game (book undocumented).
   `nfl/game/run_daily.py` calls `read_banked_game_lines("americanfootball_nfl", ...)` (the local
   variable holding the sport key is misnamed `PARLAY_API_KEY`, cosmetic), but with no NFL banker
   there is no `OddsAccum/americanfootball_nfl/latest_game_lines.json` for it to read.
3. **Derivatives specifically: zero, from every source we run.** No job requests a period key, a
   period-service route, or `team_totals`; no schema in the repo has a period field for game lines;
   and the one feed that already carries derivative rows discards them (next point).
4. **BestBook already fetches the derivatives and the parser throws them away.** The `bb-live-nfl`
   crawl (`mlb/runners/bestbook_live_props --sport nfl`, `deploy/setup_bestbook_live.sh`; hourly at
   :20, Sundays every 30 min 06:00–12:00 CT; live since Nov 1, free, no ParlayAPI credits) pulls a
   full per-game snapshot for every NFL game in a 7-day window. Those snapshots carry a `lines`
   section with period markets and team totals. `ev/bestbook_game_lines.py` states the discard in
   its own docstring: "Period markets (1h / 1p ...), team totals, three-way and 'wins by' families
   are ignored: only full game." Only a processed `latest.json` is persisted; the raw snapshots are
   never written, so every derivative quote the crawl has seen since Nov 1 is already lost.
5. **The pattern to extend exists.** The accumulator (`nba/odds/accumulator.py`, kind
   `game_lines`) writes raw payloads to `OddsAccum/{sport}/raw/{date}/game_lines_{HHMM}.json`, a
   flattened CSV beside it, and a `latest_game_lines.json` pointer; `nba/odds/extract.py`'s
   `flatten_game_lines` is market-agnostic below the key (one row per event/book/market/outcome).
   Argon's data-methods D1 (the prop CLV banker: T-15 closing snapshots banked into a unified
   closing table) extends the same idea. The archive below mirrors that layout and naming.

## 3. Archive design

### Source strategy (two-source, by design)

- **Primary: BestBook derivative capture.** Zero ParlayAPI credits, zero extra requests: the crawl
  already fetches the snapshots. The work is a parser extension plus a write. This is the only
  source that can start this week without a budget decision, and its full ladders are the alt-line
  mechanism (there are no alt keys to buy).
- **Sharp leg: ParlayAPI period service, game days only.** BestBook's venue set is retail-heavy;
  the sandbox sample suggests the period service carries Pinnacle-shaped data, and a closing
  archive without the sharp book's closes is missing its anchor. Add period-service calls at the
  T-75 and T-15 windows on game days (Thu/Sun/Mon), sourced from the sources-endpoint book list.
  Sizing depends on a per-call semantics the keyless docs do not fully pin down, so both readings
  are budgeted below and the sources/coverage call in step 0 decides which is real.
- **Validation: The Odds API free tier**, a small weekly sample (a few games × the core keys) to
  cross-check period labels and prices against an independent taxonomy. Optional; first thing cut.
- **Not used:** BettingPros (our integration resolves full-game markets and player props there;
  no evidence it carries NFL period game markets), nflverse (no derivative fields exist).

### Schema (one row per book quote)

Daily CSV per snapshot, Parquet roll-up later only if volume justifies it. Raw rows are also
written unmodified (JSON) before normalization, mirroring the accumulator's raw-plus-CSV split.

| Field | Notes |
|---|---|
| `event_id` | BestBook game key; plus the ParlayAPI event id and the nflverse `game_id` when resolvable. Store all three; never overwrite one with another |
| `sport` | `americanfootball_nfl` (long form, to match OddsAccum prefixes) |
| `commence_time` | ISO UTC |
| `snapshot_ts` | ISO UTC, when the snapshot was fetched |
| `mins_to_kickoff` | Derived at write time; every snapshot class is recomputable from it |
| `snapshot_class` | `open` / `t60` / `t15` / `close` / `intra` (bands below) |
| `market` | `h2h` / `spreads` / `totals` / `team_totals` |
| `period` | `full` / `q1` / `q2` / `q3` / `q4` / `h1` / `h2` |
| `period_scope` | `standalone` (that quarter only) vs `cumulative` (1H = Q1+Q2). 1H/2H are cumulative by definition, quarters standalone. Stored explicitly because feeds mix these silently |
| `team_scope` | `game`, or the team code for team totals |
| `book` | Canonical book key (same canonicalization the BestBook normalizer already emits) |
| `book_kind` | `book` / `exchange`. BestBook mixes both; exchange placeholder sides (1c/99c) are filtered by the same 0.03–0.97 probability band `bestbook_game_lines` already applies |
| `line` | Rung: spread handicap from the HOME team's perspective (the convention `bestbook_game_lines` already uses), total points, or team-total points; null for ML |
| `price_a` / `price_b` | American: totals/team totals a = Over, b = Under; ML/spread a = away, b = home |
| `n_outcomes` | 2 or 3. Quarter and half ML is priced 3-way (draw) at some books and 2-way at others; the two shapes are never silently merged |
| `source` | `bestbook` / `parlayapi_period` / `parlayapi_props` / `theoddsapi` |
| `raw_family` | The feed's own family label, verbatim. The audit trail that makes label-mapping bugs fixable instead of silent |

### Storage (consistent with existing GCS banking)

Bucket: the existing `MLB_GCS_BUCKET` (Secret Manager `mlb-gcs-bucket`), project
`concrete-crow-445205-m4`, region us-central1. Prefixes mirror OddsAccum:

- Raw per snapshot: `OddsAccum/americanfootball_nfl/raw/{ET date}/derivatives_{HHMM}.json`
- Normalized per snapshot: `OddsAccum/americanfootball_nfl/{ET date}/derivatives_{HHMM}.csv`
- Pointer: `OddsAccum/americanfootball_nfl/latest_derivatives.json` (same shape as
  `latest_game_lines.json`)
- Close roll-up: `OddsAccum/americanfootball_nfl/derivatives_daily/{ET date}.csv`, only
  `close`-class rows, derivable at query time at this volume; the roll-up file is a convenience,
  not a v1 requirement.

Size: a Sunday slate is ~13 games; even at 30 market-period combinations × 12 books × 2 sides per
game, a snapshot is ~10k rows (a few MB of CSV worst case) and the crawl fires ~25 times a game
week. A full season including playoffs is well under 1 GB. Retention: keep everything, raw and
normalized, through the 2026 season plus playoffs, then reassess with measurement results in hand.
**No lifecycle deletion rule in v1**; the archive's entire value is that it cannot be recreated.

### Snapshot cadence and classes

Cadence is inherited from `bb-live-nfl` (hourly at :20 Mon–Sat; Sundays every 30 min 06:00–12:00 CT
plus hourly otherwise; 7 ET day crawl window, so a game accumulates snapshots up to a week out).
Classes are assigned from `mins_to_kickoff` at write time, one primary class per row by precedence
close > t15 > t60 > open:

- `open`: the first banked snapshot for the event.
- `t60`: 45–75 minutes before kickoff.
- `t15`: 5–25 minutes before kickoff.
- `close`: the last snapshot at or before kickoff (minimum non-negative `mins_to_kickoff`).
- `intra`: everything else (mid-week snapshots; they are the open-to-close path).

Known cadence gap, stated plainly: for prime-time single games (Thu/Mon, kickoffs ~:15–:20 ET),
the hourly :20 crawl often leaves the last pre-kick snapshot at T-55 or worse, so their `close` is
really a T-60. Sundays are fine (the 11:50 CT firing is ~T-10 for the early window). The fix is
scheduler-only and still zero ParlayAPI credits (BestBook is free): add a :50 firing on Mon and Thu
evenings in `deploy/setup_bestbook_live.sh`. It is step 2, not part of the minimal version, and
the class bands stay honest about the gap until it lands. The ParlayAPI sharp leg (T-75/T-15
windows) covers prime-time closes properly from its first day, which is part of why it is in the
design at all.

### Credit budget

Pool context: the 100k/month pool is fully committed (NBA 34,400 + NHL 34,400 + NFL sweep 29,000
+ soccer 1,200 + historical 500 + 500 reserve floor), and Argon's reallocation ruling caps the
accumulators where they are. Two of the three design components need no pool decision at all.

| Item | Cost |
|---|---|
| BestBook derivative capture (primary) | **0 ParlayAPI credits, 0 extra requests** |
| Step-0 keyed verification calls (sources list 1 cr; one props-route sample 3 cr; period-service samples) | One-time, single digits to ~25 credits, from the 500 test budget |
| ParlayAPI historical period probe (bounded) | ~50–100 credits one-time, from the existing 500/month historical budget, hard-capped in the probe script |
| ParlayAPI period service, game-day T-75/T-15 windows | **Depends on per-call semantics, decided by step 0.** If priced per sport per call (the credit table's fixed 2 credits with no per-event multiplier): ~2 calls/window × 2 windows × ~3 game days/week ≈ 12–36 credits/week, ~150/month. If priced per event: ~13 games × 2 windows × 2 credits ≈ 52 credits per Sunday, ~900/month across the week shape. Either way it needs a **new budget line carved from the NFL sweep's 29,000** (the sweep is the only NFL spender; the accumulator caps do not move). The 150/month reading is absorbable silently; the 900/month reading is a real allocation call for Luc |
| The Odds API validation sample (optional) | ~14 credits/week on the free tier (~60/month of 500), first thing cut |
| Hypothetical standard-route banking (if ParlayAPI ever adds period keys to `/odds`) | 1 credit per market per slate call; noted only so nobody budgets for a fiction today |

## 4. Build-ready task list

### Step 0: probe (half a day, no production change, do first)

1. **Enumerate what BestBook actually sends for NFL.** Run one `bb-live-nfl` crawl locally (the
   runner writes to a local `--out` path; bucket untouched) on a Sunday before kickoff. From the
   in-memory snapshots, dump distinct `family` values among `section == "lines"` rows with
   per-family row counts and distinct venue counts. This yields the exact NFL period label set
   (the `|1h`, `|1q`, team-total token shapes) instead of inferring them from NBA/NHL examples.
   Touch points: a throwaway script over `ev/bestbook_events.crawl_sport` internals or
   `mlb_core/odds/bestbook.fetch_game_snapshot`. No repo change.
2. **Keyed ParlayAPI verification (single-digit credits).** (a) `live/period_markets/sources` for
   `americanfootball_nfl` (1 credit): the per-sport book list. (b) One live period-markets call
   with `period=all` inside a game window (2 credits): settles per-call pricing semantics and
   which periods carry pregame rows. (c) One props-route sample including `team_totals` and
   `h2h_1st_half` (3 credits): settles the catalog disagreement on team totals.
3. **Bounded historical probe (~50–100 credits, hard cap).** `historical/.../period_markets` for
   two or three recent completed NFL dates × periods {1H, Q1}. Record rows per period. Whatever it
   returns, the forward design below stands; a non-empty result only changes how much history the
   first measurement can use.
4. **Odds API label cross-check (optional, free tier).** One game, core keys, compare key names
   and outcome shapes against the step-0.1 enumeration; pins the canonical mapping table.

### Step 1: minimal deployable version (starts banking closes the week it lands)

No new job, no new scheduler, no new credits.

1. `ev/bestbook_game_lines.py`: add a sibling parser `derivative_quotes(rows)` beside
   `game_line_quotes`, reusing `_handicap`, `_side_price`, the exchange placeholder band, and the
   home-perspective line convention. Map raw families to (`market`, `period`, `period_scope`,
   `team_scope`) from the step-0 enumeration; unknown families are skipped and **counted**, never
   guessed. The existing full-game function stays byte-for-byte untouched.
2. `ev/bestbook_events.py` (the crawl's write path): after the existing `latest.json` write, also
   write the raw snapshot (or at minimum its `lines` section) and the normalized derivative CSV to
   the Section-3 prefixes, plus the `latest_derivatives.json` pointer. Raw-first ordering: if the
   parser throws, the raw file must already exist.
3. Tests: extend the existing bestbook game-lines tests with derivative fixtures taken from the
   step-0 enumeration (one fixture per period family, one 3-way ML case, one team-total case, one
   exchange-placeholder case). Unknown-family skip counting gets its own test.
4. Deploy: image rebuild via the existing feeds-image path, then re-run
   `deploy/setup_bestbook_live.sh` with its existing `CONFIRM_IMAGE_HAS_LIVE_LINES=1` gate. No
   scheduler changes in step 1.

### Step 2: cadence fix and the sharp leg (separate approval, after step 0 reports)

1. `deploy/setup_bestbook_live.sh`: add the :50 Mon/Thu-evening firing for `bb-live-nfl` so
   prime-time closes are true closes.
2. Period-service client: add `get_period_markets(sport, period, market)` and
   `get_period_sources(sport)` to `nba/odds/parlayapi.py` (same header auth, same credit-header
   logging), called from the NFL sweep cycle only inside T-75/T-15 windows on game days, metered
   through `nba/odds/credit_ledger.py` under a new budget key in `nba/config.py` carved from the
   NFL sweep line (with the matching constant in the deploy script, per the repo's pinned-budget
   test discipline). Rows land in the same schema with `source = parlayapi_period`.
3. Daily close roll-up writer (small post-day step or query-time derivation; query-time is fine at
   this volume).

### The measurement spike query (specified now, run later)

Question: do derivative closes lag their parents? Inputs: `close`-class derivative rows joined to
the same book's full-game close at the same snapshot (BestBook full-game rows from the same crawl;
ParlayAPI full-game closes from the historical closer). Parent-implied derivative fair comes from
the balanced-matching design filed in `~/workspace/beezy/oss-review-nflwork-2026-11-11.md`
(historical games matched on consensus spread/total, realized quarter/half/team-total
distributions read off the matched set). Per (period, market, book): de-vigged derivative close vs
parent-implied fair; lag = share of closes off by more than 0.5 points (spreads/totals) or 2pp
implied probability (ML), plus mean signed deviation, split by book class (sharp vs retail vs
exchange) and with prime-time rows flagged by `mins_to_kickoff` so a T-60 masquerading as a close
cannot contaminate the read. Minimum viable sample: one full week of Sundays for 1H and team
totals; quarters report whatever coverage the archive honestly shows.

## 5. Risks and gaps

- **Period label semantics (the top risk).** Three distinct traps. (a) Standalone vs cumulative:
  a "Q2" line can mean Q2-only scoring or the first-half cumulative at some books; the schema
  stores `period_scope` explicitly, but the mapping is only as good as the step-0 enumeration, and
  a book that silently mixes the two inside one family label will corrupt rows until a price-shape
  audit (Q2 standalone lines cluster near a quarter's scoring, cumulative near a half's) catches
  it. (b) Halves and overtime: 1H never includes OT, but some books settle 2H including OT and
  others regulation-only; 2H is out of the pregame archive anyway, but the `period_scope` field
  must not be read as a settlement rule. (c) BestBook's tokens (`|1h`, `|1p`) were documented from
  NBA/NHL probes; NFL token shapes are unverified until step 0. Mitigation for all three: store
  `raw_family` verbatim forever, so any mapping fix is a re-derivation, not a data loss.
- **Thin book coverage, especially Q2–Q4 pregame.** The archive may discover that several families
  effectively do not exist pregame (books post them live only). That is a finding, not a failure,
  but the balanced-matching application needs 1H, Q1, and team totals at minimum; if team totals
  also prove thin on BestBook, the props-route leg (`team_totals` via ParlayAPI) moves from
  optional to required, at the 3-credit-per-call price.
- **3-way vs 2-way ML shapes.** Quarter/half ML with a draw price and without are different
  markets. `n_outcomes` carries the distinction; any consumer that ignores it will misprice.
  Pushes on integer spreads/totals are the same trap one level down.
- **Bye weeks and calendar shape.** NFL volume is Thu/Sun/Mon-shaped with six bye weeks thinning
  Sundays, plus international morning games, Thanksgiving, Christmas-week Saturday slates, and
  flexed kickoffs. All window logic (snapshot classes, the ParlayAPI T-windows) must key off
  `commence_time` per event, never off weekday assumptions, or the archive will silently misclass
  exactly the unusual slates. Playoff weeks (2–4 games) produce thin but high-value archives; the
  retention rule treats them identically.
- **BestBook dependency.** The primary source is a free, cookie-authenticated third-party stream
  with an open ToS/licensing question already on file in the repo
  (`docs/solutions/conventions/bestbook-needs-tos-decision.md`) and a kill switch
  (`BESTBOOK_DISABLED=1`). If it is ever switched off, the archive stops; the ParlayAPI sharp leg
  is the partial hedge, and it does not carry ladders. This plan does not resolve that question;
  it inherits it, and the raw-verbatim storage means a replacement source can be mapped into the
  same schema later.
- **Catalog drift at ParlayAPI.** Its two catalogs already disagree (team totals listed in one,
  absent in the other; a "basketball" description on a generic quarter key). The step-0 keyed
  calls, not the catalogs, are the ground truth, and the archive's `source`/`raw_family` fields
  keep any future drift visible.
