# Ladders tab inventory — beezy odds screen, current main (read-only)

Tree read: `~/workspace/clean-copy-review-wt` at commit `2f7812d` (stated byte-identical to remote main head `5aa3ddd` of `lmaynor/mlb-betting`). Site root inside it: `beezy-vip/`. All paths below are repo-relative to `beezy-vip/` unless noted; line numbers are from that tree. Nothing was edited in the source trees.

**Headline finding:** There is no tab literally named "Ladder" or "Ladders" anywhere in `app/`, `components/`, or `lib/`. The word resolves to **two different, unconnected surfaces**:

1. **The ladders *tab* (props odds screen, `/ev`)** — a mode pill labelled **"Alt & Tail Ladders"**, key `longshots`. This is a player-prop alt-line scanner rendered as a flat table/cards, one row per alt line. It has no ladder chart and no per-player rung grouping.
2. **The ladder *chart* (game-lines screen, `/ev/games`)** — `LadderChart`, an SVG probability-by-line chart for **game** spread/total alternate lines. It is **not a tab**: it is embedded inside `GameDetail` and inside the Model pane of `GamePopup`.

A grep for `ladder` (case-insensitive) across `beezy-vip/app`, `beezy-vip/components`, `beezy-vip/lib` hits only: the props `longshots` mode (plus incidental "Main + Alt Ladders" filter labels and the soccer `TOTAL_LADDER` constant in `app/ev/games/soccer-games-client.tsx:20,158`), and the game-lines files `lib/game-ladder.ts`, `app/ev/games/ladder-chart.tsx`, `game-detail.tsx`, `game-popup.tsx`, `model-pane.tsx`, `book-matrix.tsx`, `best-vs-rest.tsx`, `heat-strip.tsx`, `lib/game-board.ts`, `lib/game-shop.ts`, `lib/game-lines.ts`.

---

## (a) Tab location + wiring

### A1. The actual tab: "Alt & Tail Ladders" on `/ev` (Odds Terminal, player props)

| Fact | Evidence |
|---|---|
| Route/page | `app/ev/page.tsx` — server component, `OddsPage`; fetches boards and renders `<OddsClient>` at `app/ev/page.tsx:42`. Title/metadata describe player props (`app/ev/page.tsx:14-18`). Old `?view=game_lines` deep links are redirected away to `/ev/games` at `app/ev/page.tsx:23-25`. |
| Mode type | `OddsScreenMode = 'ev' \| 'outliers' \| 'arb' \| 'middles' \| 'longshots' \| 'sgp'` — `lib/odds-screen.ts:21`; sub-filter type `LongshotSubfilter = 'all' \| 'plus_ev_over' \| 'fade_under'` — `lib/odds-screen.ts:22`. |
| Tab definition (label) | `MODES` array, `app/ev/odds-constants.ts:63-70`: `{ key: 'longshots', label: 'Alt & Tail Ladders' }` at `app/ev/odds-constants.ts:68`. Sibling modes: `+EV Scanner`, `Market Outliers`, `Arbitrage`, `Middles`, `SGP Proxies`. |
| Tab strip rendering | Not a `<Tabs>` component — a pill group built from `MODES`. Desktop: `DesktopFilterBar` in `app/ev/odds-filters.tsx:92-103` (`PillGroup label="Mode"`, `onClick={() => switchMode(m.key)}`, with a count badge per mode). Mobile: `MobileFilterBar` in `app/ev/odds-filters.tsx:14-25` (same `MODES.map`). Mobile filter sheet mirrors it: `app/ev/odds-filter-sheet.tsx:16,200-235`. |
| Host component | `OddsClient` (`app/ev/odds-client.tsx:20-22,48-52`) wires `useOddsScreen` → `DesktopFilterBar`/`MobileFilterBar` + `OddsResults`. |
| URL / state wiring | `app/ev/use-odds-screen.ts:47-55`: initial mode from `?view=` search param if it is one of the six modes, else `'ev'`. `switchMode` at `app/ev/use-odds-screen.ts:152-161` sets state and rewrites `?view=` via `history.replaceState` (deletes the param for the default `'ev'`). Deep link is therefore `/ev?view=longshots`. |
| Mode-specific filters | Desktop `app/ev/odds-filters.tsx:278-303` (only when `mode === 'longshots'`): Strategy (`All Tail Lines` / `Buy Over (+EV Milestone)` / `Lay the Longshot (Buy Under / NO)`), Min payout (`ODDS_MIN`), Min EV (`MIN_EV`), Fair source (`Multi-Book + Player Curve` vs `Exact Books Only`, toggling `useCurve`). |
| Row builder wiring | `app/ev/use-odds-screen.ts:276-280`: when `mode === 'longshots'`, `longshots = buildLongshotRows(filtered, { refs, method, bettable, minRef: LONGSHOT_MIN_REF, useCurve, sub: longSub, minEv, minOverAm: oddsMin })`, sorted by `bestEv` descending. `LONGSHOT_MIN_REF = 2` at `app/ev/odds-constants.ts:35`. Badge counts reuse the same builder at `app/ev/use-odds-screen.ts:328-330`. |
| Results dispatch | `app/ev/odds-results.tsx`: desktop table branch `mode === 'longshots'` headers at `:237-243`, rows at `:269`; mobile cards branch at `:130-139`. |

### A2. The game-lines ladder chart (not a tab) on `/ev/games`

| Fact | Evidence |
|---|---|
| Route/page | `app/ev/games/page.tsx` — `GameLinesPage`; its own view tabs are only `Board` / `All lines` (`app/ev/games/games-nav.tsx:3,13-16`). Board view renders `BestBoard` (`app/ev/games/page.tsx:66`); table view renders `GamePricesClient` (`:59`). No "ladder" tab exists in `GamesNav`. |
| Where the chart appears (1) | `GameDetail` — `app/ev/games/game-detail.tsx:57`. Board rows open `GamePopup`, not `GameDetail` (`app/ev/games/best-board.tsx:242`); `GameDetail` itself is consumed on the picks side at `app/picks/games/game-picks-table.tsx:88`, and exports the shared `Seg` control used by the popup/model pane. Inside `GameDetail`, the ladder section is gated `market !== 'ml'` at `app/ev/games/game-detail.tsx:179-189`, headed `"{sideLabel} ladder"` at `:182`, rendering `<LadderChart>` at `:187`. Its market selector is `MARKET_TABS` (Moneyline/Spread/Total) at `:19-23`, state at `:59-62`. |
| Where the chart appears (2) | `ModelPane` — the **Model tab of the game popup**. Popup tab type `PopupPane = TwoWayMarket \| 'move' \| 'analysis'` at `app/ev/games/game-popup.tsx:28` (comment: `'analysis'` is the Model tab); tab list built at `:223` (one tab per market + `Movement` + `Model`), rendered as React Aria `Tabs`/`TabList`/`TabPanel` at `:240-257`, with `ModelPane` at `:255`. `ModelPane` renders `<LadderChart>` at `app/ev/games/model-pane.tsx:125`, for `spread`/`total` only (`chartMarkets`, `:48`). |
| Chart component | `LadderChart` — `app/ev/games/ladder-chart.tsx:40`, props `{ rungs: ChartRung[], selected, onSelect, sideLabel }`; `ChartRung = { line, label, rung: LadderRung }` at `:7`. |
| Supporting components on the same ladder surface | `HeatStrip` (rungs × books grid) — `app/ev/games/heat-strip.tsx:41`; used in `GameDetail` at `game-detail.tsx:196` and in the popup's per-market "All books" expander at `game-popup.tsx:154`. `BestVsRest` (selected rung, top books) — `app/ev/games/best-vs-rest.tsx:21`; used in `GameDetail` at `game-detail.tsx:223`; its "Every book" expansion renders `BookMatrix` at `best-vs-rest.tsx:113`. `BookMatrix` itself — `app/ev/games/book-matrix.tsx:31`. |
| Core maths lib | `lib/game-ladder.ts`: header at `:1-12` ("Game-line LADDER maths (the game deep-dive on /ev/games)"); `LadderRung`/`LadderDot` at `:79-101`; `buildLadderRung` at `:113-142`; `orderRungs` at `:53-60`; `mainLineOf` at `:63-72`; `windowRungs` (default window `LADDER_WINDOW = 7`, `:145`) at `:151-159`; thin threshold `LADDER_THIN_BELOW = 3` at `:20`; suspect threshold `LADDER_SUSPECT_EV = 0.15` at `:23`. |

---

## (b) What renders today

### B1. Props "Alt & Tail Ladders" (`longshots`) — a flat scanner table, per prop line

Per entity: **one row per `BoardRow` = one player × one stat × one line** (including alt lines). Rows from all players/games are interleaved in one list, sorted by best EV (`app/ev/use-odds-screen.ts:279`). There is no grouping, chart, or curve plot.

Desktop table (`PropTableView` in `app/ev/odds-results.tsx:198-275`, longshot columns at `:237-243`; row component `LongshotTableRow`, `app/ev/odds-rows.tsx:155`):

- **PROP** cell (`PropCells`, `app/ev/odds-cells.tsx:74-99`): player headshot + name, `line + stat label`, an `[ALT]` tag when `row.is_alt` (with the modal/main line as a tooltip), then game cell: `away @ home` + start time (`row.commence`).
- **Fair anchor**: fair over / fair under as American odds (`fairText(m.fairOverProb) / fairText(m.fairUnderProb)`), with either `N BKS` (consensus) or an `Est. fair` badge when the source is the player curve, plus a tier pill showing the modal point.
- **Best action**: `SNIPE OVER <odds>` or `FADE <book/odds>` for the higher-EV side, the best book's logo/name, and `±EV%`.
- **Implied / true**: best price's implied probability % vs the fair ("true") probability %, for the best-action side.
- **One column per book** (`columns.map`, `app/ev/odds-rows.tsx`, `LongshotTableRow` tail): a `PriceCell` with that book's **over price above its under price for that single line only**, tinted when it beats fair by `CELL_EDGE` (1.5%, `app/ev/odds-constants.ts:36`), marked best for `bestOverBook`/`bestUnderBook`.
- **No-fair state**: `--` / "No fair value" when fewer than 2 reference books price the exact line and no curve covers it.

Mobile: `MobileLongshotCard` (`app/ev/odds-cards.tsx:276`) per row — player, `line + stat`, matchup, best play + book, fair (labelled `(EST. CURVE)` or `(N BKS)`), EV — and tapping inspect opens `MobileCompareSheet` (`app/ev/odds-compare-sheet.tsx:9-36,71-120`), which lists **all reporting books for that one row only** (over/under per book).

Footnote for the mode (`app/ev/odds-footnote.tsx:21-23`): "Alt lines are rungs off the player's main line. FAIR ANCHOR is the reference books' consensus (N BKS) or … a fair probability read off the player's own multi-line curve (CURVE)."

Which rows qualify (`computeLongshotMetrics`, `lib/odds-screen.ts:592-640`; return at `:623-640`): `isLongshotRow = isAltLine || bestOverAm >= LONGSHOT_MIN_AMERICAN (+200, lib/odds-screen.ts:537) || fairOverProb <= LONGSHOT_MAX_FAIR (0.333, :538)`. So the tab is **not alt-lines-only**: a main line with a +200-or-longer over, or a fair P(over) ≤ 33.3%, also appears.

### B2. Game-lines `LadderChart` — a probability-by-line SVG chart, per game × market × side

Per entity: **one game, one market (spread or total), one side** at a time.

- SVG (`app/ev/games/ladder-chart.tsx:70-118`, doc comment `:33-39`): x-axis = rung (line label per column), y-axis = probability (3 ticks, %). Two polylines are drawn from per-rung points (`curve()` at `:61-66`): **market fair** (solid grey, `rung.pMarket`) and **model projection** (dashed blue/SKY, `rung.pModel`). A **green dot** per rung marks the best bettable price's break-even probability (`rung.best.y`), with a tooltip `book, american, break-even %`.
- Under each rung: the line label and the best price's **EV vs market fair** (`data-testid="ladder-ev"`, `:110`), or `thin` for thin rungs, or a `?` suffix for suspect EV.
- Selected rung: highlighted column frame (`:80-82`) plus two gap bars (`:85-95`) — green = best price below market fair (`marketGap`), blue = best price below model (`modelGap`).
- Clicking a column selects that rung (`:111-112`).
- Windowing: `GameDetail` shows `windowRungs(...)` — 7 rungs centred on the main line — with a "Show all N lines / Show nearby lines only" toggle (`game-detail.tsx:79-81,197-201`); `ModelPane` shows only the windowed set (`model-pane.tsx:67-68`).
- Around the chart in `GameDetail`: a verdict sentence for the selected rung (`rungVerdict`, `game-detail.tsx:85,134-144`), the `HeatStrip` under the heading "Every line against every book" (`:191-196`) — a **rungs (rows) × books (columns) grid**, each cell that book's EV vs fair for that rung, green shading by size, amber for suspect, price shown instead when the rung has no fair value, best bettable price outlined (`heat-strip.tsx:35-40,67-102`) — then the selected-line strip (line, MAIN/THIN/Check/ARB badges, Model %, Model EV, ¼-Kelly stake; `game-detail.tsx:204-222`) and `BestVsRest` (`:223`): bars per book from the fair-price line for the top-3 bettable + sharp books, expanding to the full `BookMatrix` (every book: bar vs fair/model lines, active-side price / other-side price, EV chip; `book-matrix.tsx:25-30,78-108`).
- Moneyline is excluded from the chart on both hosts: `GameDetail` renders the ladder block only when `market !== 'ml'` (`game-detail.tsx:179`); `ModelPane` builds chart markets from `spread`/`total` only (`model-pane.tsx:48`). A moneyline has no ladder by construction — `orderRungs` returns ML rungs unordered (`lib/game-ladder.ts:51,55`).

---

## (c) Data consumed — endpoints and exact fields

### C1. Props tab (`longshots`)

**Feed / endpoint**

- Server fetch: `app/ev/page.tsx:26-27` — `Promise.all(SPORTS.map(s => apiGetOddsBoard(s, { limit: 3000 })))` for `SPORTS = ['nfl','nhl','nba','mlb']` (`:20`), then access-cut server-side (`limitOddsBoard`, `:34-39`).
- Fetcher: `apiGetOddsBoard` — `lib/betting-api.ts:281-287`: upstream `GET /api/public/odds/board?sport=<sport>&limit=3000` (optional `day`, `stat`), browser proxy path `/api/odds-board?…` (Next route `app/api/odds-board/route.ts:15` forwards to the same upstream). Client refresh/poll cadence is governed by `POLL_MS = 3 * 60_000` (`app/ev/odds-constants.ts:60-61`, comment: the banker rewrites boards every 30 minutes).
- **Alt rungs are consumed.** They are not a separate endpoint or a nested array: each rung is its own board row (see below).

**Board JSON (`OddsBoard`, `lib/odds-screen.ts:49-64`)**

`sport`, `status`, `stale`, `as_of` (string|null), `age_minutes` (number|null), `count`, `rows: BoardRow[]`, `books: string[]`, `offshore_books: string[]`, `stats: string[]`, `games: { game_key, start, away, home }[]`, `lines_source: string[]`, `lines_age_minutes` (number|null), `locked?`.

**Per-rung row (`BoardRow`, `lib/odds-screen.ts:25-48`) — the rung carrier**

| Field | Meaning |
|---|---|
| `key`, `game_key`, `commence` | row id; game id; game start (ISO string) |
| `away`, `home`, `team?` | matchup |
| `player`, `player_norm`, `player_id?`, `headshot_id?` | the prop's player |
| `stat` | stat/market key (label via `STAT_LABEL`) |
| **`line: number`** | **the rung itself** — this row's over/under line |
| **`books: BoardBook[]`** | per-book prices **at this row's line only** |
| **`is_alt?: boolean`** | alt-rung flag: "off the player's modal line by >= 1, or quoted only through alternate / one-sided ladder markets (ev/odds_board.py)" (`:40-41`) |
| **`modal_point?: number \| null`** | "the line most books price two-sided for this player and stat" — i.e. the main line the rungs hang off (`:42-43`) |
| **`curve_fair_over?: number \| null`** | backend-supplied "fair P(over) from the player's own multi-rung curve at this line; a fallback for lines too thin to de-vig" (`:44-45`) |
| **`curve_n?: number`** | "rungs behind the curve" (`:46-47`) |

**Per-book quote (`BoardBook`, `lib/odds-screen.ts:24`)**: exactly `{ book: string; over: number | null; under: number | null }` — American prices for the two sides. **There is no per-book line field and no per-book/per-row timestamp field anywhere in `BoardBook`/`BoardRow`.**

**Derived in the browser (`lib/odds-screen.ts`)**

- De-vig: `devigOver(over, under, method)` at `:66-82` — `method` is `'proportional' | 'power'` (`DevigMethod`, `:19`), chosen in the Reference Books picker (`app/ev/odds-filters.tsx:143-149`).
- `computeLongshotMetrics(row, opts, refSet)` at `:592-640` → `LongshotMetrics` (`:540-563`): `bestOverBook/bestOverAm`, `bestUnderBook/bestUnderAm`, `fairOverProb`, `fairUnderProb`, `fairSource: 'consensus' | 'curve' | null`, `nRef`, `overImplied`, `underImplied`, `overEvPct`, `fadeUnderEvPct`. Consensus fair = equal-weight mean of reference books' de-vigged P(over) with the judged book left out, requiring `minRef = 2`; below that, `curve_fair_over` stands in when `useCurve` is on (`:604-619`).
- `buildLongshotRows` at `:660-680` wraps each qualifying row as `LongshotRow { key, row, m, side, bestEv }` (`:642-650`) — still one item per input row, no grouping.

### C2. Game-lines ladder chart

**Feeds / endpoints**

- Server fetch (board view): `app/ev/games/page.tsx:34` — `apiGetGameOddsBoard(s)` per sport; `:61` — `apiGetGameProjections(s)` (skipped for `ncaab`), access-cut and projection-restricted to priced games at `:36-42,63-64`.
- Fetchers: `apiGetGameOddsBoard` — `lib/betting-api.ts:306-318`: upstream `GET /api/public/games/odds?sport=…`, proxy `/api/games/odds?…`. `apiGetGameProjections` — `lib/betting-api.ts:290-302`: upstream `GET /api/public/games/projections?sport=…`, proxy `/api/games/projections?…`.
- Client poll: `useGameFeeds` — `app/ev/games/use-game-feeds.ts:18-36`: every 3 minutes while visible, replaces a feed only when its `as_of` changed (`:25,31`).

**Price feed (`GameOddsFeed`, `lib/game-odds.ts:38-57`)**: `sport`, `status`, `as_of`, `age_minutes`, `stale`, `validated`, `lines_source`, `count`, `books`, `offshore_books`, `games: GameOddsGame[]`, **`rows: GameOddsRow[]`**, `history?: Record<string, MoveSeries>` (movement, not the ladder), `team_names?`, `locked?`.

**Per-rung row (`GameOddsRow`, `lib/game-odds.ts:25-36`)**: `key`, `sport`, `game_key`, `away`, `home`, `commence`, **`market: GameMarket`** (`'ml' | 'spread' | 'total' | 'btts'`, `:19`), **`line: number | null`** — "spread: the HOME line; total: the points; moneyline: null" (`:33-34`) — and **`books: GameOddsBook[]`** with `GameOddsBook = { book: string; a: number | null; b: number | null; draw?: number | null }` (`:24`; `a` = away/over, `b` = home/under). One row exists per game × market × line, so **alternate rungs are simply the non-main rows**; there is no `is_alt`/main flag in this feed — the main line is derived client-side by `mainLineOf` (line quoted by the most books; `lib/game-ladder.ts:62-72`).

**Fair value per rung (derived)**: `buildGamePriceRows` (`lib/game-odds.ts:259-285`) adapts each `GameOddsRow` to a props `BoardRow` (`toBoardRow`, `:115-133`) and runs the same `buildScreenRows` de-vig maths from `lib/odds-screen.ts`, producing per-side `pFair`, `fairAmerican`, `nRef`, `ev` on `GameSidePrice` (`lib/game-odds.ts:204-219`), with `minRef = GAME_MIN_REF = 3` (`:62-63`). `GameDetail` passes that side's `pFair` into `buildLadderRung` as `pMarket` (`game-detail.tsx:70-74`).

**Model probabilities per rung (`GameModelLadder`, `lib/game-lines.ts:45-50`)** — on `GamePricedGame.ladder?` (`:39-40`, comment: "the model's probability for EVERY alternate rung, not only the main line (backend `ladder`; absent on an older feed)"):

- `ml?: { p_home: number; p_away: number }`
- `spread?: { line: number; p_home: number; p_away: number; push?: number }[]`
- `total?: { line: number; p_over: number; p_under: number; push?: number }[]`

Carried on the projections feed `GameProjectionsFeed` (`lib/game-lines.ts:106-124`: `sport`, `status`, `engine?`, `validated?`, `label?`, `as_of`, `age_minutes`, `stale`, `count`, `rows`, `priced_games`, `games`, `markets`). Consumed by `modelSideProb` (`lib/game-board.ts:76-96`), push-normalised per rung; **fallback when `ladder` is absent**: a normal-CDF curve from `mu_margin`/`sigma_margin`/`mu_total`/`sigma_total` on the priced game (`lib/game-board.ts:81,88,94`; feed fields `lib/game-lines.ts:30-33`), and no model probability at all when neither exists (`lib/game-board.ts:6-8`).

**Rung object the chart draws (`LadderRung`, `lib/game-ladder.ts:81-101`)**: `key`, `line`, `dots: LadderDot[]` where `LadderDot = { book, american, decimal, y /* break-even prob */, best, offshore }` (`:79`), `best`, `nBooks`, `thin`, `suspect`, `pModel`, `pMarket`, `evMarket`, `evModel`, `marketGap`, `modelGap`. Built by `buildLadderRung(row, side, { pModel, pMarket, bettable })` from `row.books` (`:113-142`).

---

## (d) Game-line vs player-prop determination

**Both exist — in different screens, with no shared ladder component or data path.**

- **The tab named for ladders is player-prop.** "Alt & Tail Ladders" is a mode of the `/ev` Odds Terminal, whose page is explicitly the player-props screen (`app/ev/page.tsx:16-17`: "Every sportsbook and exchange price for NFL, NBA, NHL and MLB **player props**…"). Its rows are `BoardRow`s keyed by `player` + `stat` + `line`, its footnote says "Alt lines are rungs off the **player's** main line" (`app/ev/odds-footnote.tsx:21-22`), and its fair fallback is "the **player's** curve" (`lib/odds-screen.ts:44`, `app/ev/odds-filters.tsx:299`).
- **The chart named LadderChart is game-line only.** Its lib is titled "Game-line LADDER maths (the game deep-dive on /ev/games)" (`lib/game-ladder.ts:2`); it is typed exclusively on `GameOddsRow`/`GameMarket` (`lib/game-ladder.ts:13`, `buildLadderRung` signature `:113`), its markets are moneyline/spread/total for a game (`game-detail.tsx:19-23`), and its model input is the game projections feed's per-rung `ladder` (`lib/game-lines.ts:39-50`). No prop type (`BoardRow`, player, stat) appears anywhere in `ladder-chart.tsx`, `game-ladder.ts`, `heat-strip.tsx`, `book-matrix.tsx`, or `best-vs-rest.tsx`.
- The two share only generic maths: game price rows are adapted into the props `BoardRow` shape to reuse `buildScreenRows`/de-vig/arb from `lib/odds-screen.ts` (`lib/game-odds.ts:5-8,115-133`). Neither ladder *view* renders the other's entity.

---

## (e) Verified gaps vs what a player-prop ladder view would need

Only gaps verified in the code/data path above. A "player-prop ladder view" is taken to mean: for one player × stat, all of its rungs together — rung × book grid, fair/model probability per rung, and a probability-by-line curve.

**Verified gaps (props side):**

1. **No per-player rung grouping anywhere in the tab.** `buildLongshotRows` returns a flat `LongshotRow[]`, one item per `BoardRow` (`lib/odds-screen.ts:660-680`); `useOddsScreen` sorts that flat list by `bestEv` (`app/ev/use-odds-screen.ts:278-280`); `OddsResults` maps it flat (`app/ev/odds-results.tsx:269`, mobile `:132-138`). No code groups rows by `player`/`player_norm` + `stat` + `game_key` for display. Sibling rungs of the same prop are not shown together, adjacent, or in line order.
2. **No ladder chart / probability-by-line curve for props.** No component in the `longshots` render path draws rungs on a line axis. The only probability-by-line chart, `LadderChart`, is typed on game `LadderRung`/`GameOddsRow` (see (d)) and is never imported by any `app/ev/*` props file (imports are only in `app/ev/games/game-detail.tsx:13` and `app/ev/games/model-pane.tsx:9`).
3. **No rung × book grid for a single prop.** The props table gives books as columns **for one line at a time** (`LongshotTableRow`, `app/ev/odds-rows.tsx:155`), and the mobile compare sheet lists books **for one row** (`app/ev/odds-compare-sheet.tsx:25,71-120`). The rung × book matrix that exists for games (`HeatStrip`, `heat-strip.tsx:41`; `BookMatrix`, `book-matrix.tsx:31`) has no props equivalent and cannot take a `BoardRow`.
4. **The player curve is a single opaque scalar per row, not curve data.** The feed carries only `curve_fair_over` (one fair P(over) at that row's line) and `curve_n` (a count) per `BoardRow` (`lib/odds-screen.ts:44-47`). No array of curve points (line → probability) exists in `OddsBoard`/`BoardRow`, the client never fits or draws a curve, and the curve's shape, method, and per-rung values other than the current row's are not available to render. It is used only as a fallback fair value and labelled `Est. fair` / `(EST. CURVE)`.
5. **No model/projection probability per prop rung.** `BoardRow` has no model-probability field at all (full field list in (c) C1) — fair value in this tab is market-consensus or market-curve only. Contrast the game side, where `GameModelLadder` supplies `p_home/p_away/p_over/p_under` (+ `push`) per rung (`lib/game-lines.ts:46-50`). A prop ladder view therefore cannot draw a model curve, a model gap, or a model EV per rung from this feed.
6. **No push probability for prop rungs.** `BoardRow`/`BoardBook` carry no push field; the game model ladder does (`push?`, `lib/game-lines.ts:48-49`).
7. **No per-quote timestamps; freshness is board-level only.** `BoardBook` is `{ book, over, under }` and `BoardRow` has no timestamp field (`lib/odds-screen.ts:24-48`). The only time fields are board-level `OddsBoard.as_of`, `age_minutes`, `lines_age_minutes` (`:53,54,62`), surfaced once in the page header as "Lines N old" (`app/ev/odds-client.tsx:29-31`). Neither `LongshotTableRow` nor `MobileLongshotCard` shows any per-row or per-book quote age, so a stale single-book rung cannot be distinguished from a fresh one in this tab. (The game side has the same limitation: `GameOddsBook` has no timestamp, `lib/game-odds.ts:24`; only feed-level `as_of`/`age_minutes`, `:41-42`.)
8. **Per-book lines are not representable: the line is row-level, shared by every book.** In `BoardRow`, `line` sits on the row and `books[]` entries carry only prices (`lib/odds-screen.ts:24,38-39`). A book that quotes a player at a different line appears only as a *separate row*; within a rung there is no field for a book-specific line, and one-sided quotes are just `over: null` or `under: null` on that book.
9. **Inspect/drill-in stays on one rung.** The compare-sheet item for this mode is a single `LongshotRow` (`app/ev/odds-compare-sheet.tsx:18`; `use-odds-screen.ts:94-100`), so opening a row never shows its sibling rungs.

**Explicitly NOT gaps (verified present — do not claim these as missing):**

- **Alt-rung data exists in the feed** for props: alt rungs are separate `BoardRow`s flagged `is_alt` with `modal_point` naming the main line (`lib/odds-screen.ts:40-43`), and the game feed likewise carries every line as its own `GameOddsRow` (`lib/game-odds.ts:25-36`).
- **De-vig exists** on both sides: proportional and power de-vig of each book's two-sided price (`lib/odds-screen.ts:66-82`), leave-self-out fair values, and a viewer-selectable method (`app/ev/odds-filters.tsx:143-149`). Game `pFair` reuses the same maths (`lib/game-odds.ts:259-275`).
- **Per-book comparison per single rung exists** for props (book columns + compare sheet, item 3 above) — what is missing is comparison *across rungs* in one view.
- **A fitted/model curve exists on the game side**: `LadderChart` draws market-fair and model polylines per rung (`ladder-chart.tsx:61-66,83-84`), with the model coming from the feed's per-rung `ladder` or a normal-CDF fallback (`lib/game-board.ts:76-96`).

---

## (f) PR #247 overlap

**Yes — overlap.**

Worktree read: `~/workspace/clean-copy-apply-wt`, branch `feat/clean-copy-cuts`, HEAD `04ce13b` (commits `19ccea4`, `b6413fd`, `04ce13b` on top of `2f7812d`).

Method note: the local `main` ref in that worktree is at `2c20d87`, so `git merge-base HEAD main` = `2c20d87` and `git diff --name-only <merge-base> HEAD` lists **42 files** — that range also sweeps in the ancestor commit `2f7812d` itself. Diffing the PR's own commits only (`git diff --name-only 2f7812d HEAD`, i.e. against the review tree's head / current main content) lists **41 files**. The ladder-relevant overlap is identical under both ranges.

Files from this inventory that PR #247 also changes:

| File | In this inventory as |
|---|---|
| `beezy-vip/app/ev/games/ladder-chart.tsx` | The `LadderChart` component itself (§a A2, §b B2) |
| `beezy-vip/app/ev/games/game-detail.tsx` | Ladder host: chart + `HeatStrip` + `BestVsRest` (§a A2, §b B2) |
| `beezy-vip/app/ev/games/model-pane.tsx` | Ladder host: Model tab chart (§a A2) |
| `beezy-vip/app/ev/games/game-popup.tsx` | Popup tab strip hosting the Model/market panes (§a A2) |
| `beezy-vip/app/ev/games/best-board.tsx` | Board that opens `GamePopup` (§a A2) |
| `beezy-vip/app/ev/odds-filters.tsx` | Props tab strip (`MODES` pills) + longshots filters (§a A1) |
| `beezy-vip/app/ev/odds-results.tsx` | Props longshots results dispatch/table (§a A1, §b B1) |

Also changed by PR #247 but only a *consumer* of the game ladder, not part of either ladder surface itself: `beezy-vip/app/picks/games/game-picks-table.tsx` (renders `GameDetail`).

**Not** changed by PR #247 (verified absent from both diff ranges): all ladder data/maths libs — `beezy-vip/lib/game-ladder.ts`, `beezy-vip/lib/game-board.ts`, `beezy-vip/lib/game-lines.ts`, `beezy-vip/lib/game-odds.ts`, `beezy-vip/lib/odds-screen.ts`, `beezy-vip/lib/betting-api.ts` — and the remaining ladder components/files `beezy-vip/app/ev/games/heat-strip.tsx`, `beezy-vip/app/ev/games/book-matrix.tsx`, `beezy-vip/app/ev/games/best-vs-rest.tsx`, `beezy-vip/app/ev/odds-constants.ts` (the `MODES`/label definition), `beezy-vip/app/ev/use-odds-screen.ts`, `beezy-vip/app/ev/odds-rows.tsx`, `beezy-vip/app/ev/odds-cards.tsx`, `beezy-vip/app/ev/page.tsx`, `beezy-vip/app/ev/games/page.tsx`.
