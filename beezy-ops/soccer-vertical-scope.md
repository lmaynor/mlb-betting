# Beezy soccer vertical: scope

Written Nov 3, 2026. Scope only; nothing built or connected. Companion reads: `odds-provider-scan.md` (odds side), the nutmeg assessment in the Nov 3 chat thread.

## Recommendation

Build team-level match markets first (1X2, totals, BTTS), EPL and Champions League only, at $0 data spend, shadow-validated against closing lines before anything gets an Official label. Defer player props to a gated phase 2. Nutmeg's value to this build is real but specific: it is the definitions, identity and free-data layer, not a feed. The model itself is a Dixon-Coles scoreline engine, which is the soccer version of the score-matrix work already in the repo.

Why this order:

- The odds already flow. ParlayAPI carries soccer today: its book pages show a `soccer_other` bucket with live player-goal, goals+assists and shots-on-target rows in the last 72 hours, and Kalshi lists 1,100+ soccer markets including EPL match contracts with explicit Tie (draw) legs, exact-score and team-points contracts, and futures series for UCL, La Liga, Serie A, Bundesliga, Ligue 1 and more. Beezy's exchange-first wedge (Kalshi, Novig, Polymarket) has a soccer market to price against from day one.
- The model inputs are free for team markets. Match-level xG for the Big 5 is on Understat, historical results plus closing odds (including Pinnacle) are on football-data.co.uk, and StatsBomb open data covers model fitting and validation. Props are where the free stack runs out, which is why they are phase 2.
- Timing is good. The European season is mid-flight (November), the US-hosted World Cup this past summer pulled soccer betting into the US mainstream, and Kalshi's soccer book is still young enough that a model with a real ratings edge is not competing with a decade of entrenched soccer quant shops on that venue the way it would in the NFL.

## What nutmeg contributes, mapped to the build

| Nutmeg piece | Job in this build |
| --- | --- |
| football-docs (MCP server) | Ground truth during development: provider schemas, coordinate systems, and which xG variant a source actually publishes, looked up instead of guessed. |
| Metric cards | The contract for the model: pick ONE xG definition (recommendation: Understat's, since it is the live free source), name its variant ID in code and on the page, and validate the implementation against the card's reference code on StatsBomb open data. |
| nutmeg skills (acquire / compute) | Workflow templates for the Python jobs: how to pull each free source, how PPDA, xT and VAEP are computed if phase 2 wants them. These are Claude Code skills, so they get ported into the repo's job patterns, not run as a runtime dependency. |
| Reep Register | The identity bridge. ParlayAPI team and player names, Understat, FBref and football-data.co.uk all spell the same clubs and players differently. Reep's register (1.9M entities, 6M cross-provider bridges, downloadable CSV) is the merge table, instead of a hand-maintained alias list that rots. |
| open-football map | The licensed inventory of free datasets, so data-source choices follow the repo's licensing-doc convention from the start. |
| campos | Optional, later: React chart components if a soccer page wants shot maps or pitch visuals. Not needed for an EV feed launch. |

## Markets and phases

### Phase 1: match markets (the launch)

- Markets: 1X2 (three-way, including the Kalshi Tie contract shape), totals (2.5 core, alt lines where books post them), BTTS, double chance.
- Model: team attack and defense ratings fit on xG (Understat) with a results-based fallback (football-data.co.uk), Dixon-Coles low-score correction, full scoreline probability matrix (0 to 10 goals per side). Every match market prices off that one matrix, the same single-source-of-truth pattern as the NFL context grid.
- Priors and sanity: ClubElo ratings as a prior and an out-of-sample check; a model that disagrees wildly with Elo and the market at the same time is a bug until proven otherwise.
- Validation gate (same doctrine as the other engines): backtest against football-data.co.uk closing lines with Pinnacle close as the sharp reference. The vertical ships as unvalidated analysis in shadow until it shows closing-line value over a real sample; no Official tier at launch.
- Leagues: EPL and UCL at launch. Big 5 expansion is a config change once the pipeline holds, not a rebuild.

### Phase 2: player props (gated)

- Markets: anytime scorer, player goals, goals+assists, shots, shots on target. The odds side is already there (ParlayAPI `soccer_other` rows above), so the gate is model inputs, not prices.
- Model inputs at $19/mo: API-Football Pro (fixtures, confirmed lineups about an hour before kickoff, injuries, per-player match stats across 1,249 leagues) for expected minutes and availability, plus FBref and Understat per-90 aggregates for player rates. That is enough for honest v1 prop distributions (Poisson and negative-binomial rates per 90, adjusted for opponent and minutes).
- The real event-data wall (StatsBomb API, Opta-class feeds, SportMonks' xG add-on) is quote-priced or a paid add-on and is NOT required for v1 props. It becomes the decision only if props outgrow aggregate rates, the same earn-the-spend rule as the odds scan.

### Out of scope for v1

- In-play pricing (a different latency product entirely).
- Corners and cards (referee and game-state models, thin exchange liquidity, low US demand relative to effort).
- MLS at launch (different data quality, calendar runs opposite the European season; a natural phase 3 add when it restarts).

## Odds side

- ParlayAPI stays the feed ($5/mo, already integrated). Open item for the build's first day, run as a coverage truth test in the odds-scan style: confirm league-level mainline coverage (1X2, totals, BTTS by league and book), not just the `soccer_other` prop bucket, and confirm how Kalshi soccer contracts arrive in the feed (series tickers KXUCL, KXLALIGA etc. are futures; EPL match contracts are the phase 1 target).
- The Odds API ($30/mo, the scan's reliability anchor) covers soccer deeply as a fallback if ParlayAPI's mainline soccer coverage proves thin. Decide from the coverage test, not in advance.

## Engineering deltas in the existing stack

1. Three-way devig. The current devig path is two-way (US sports). Soccer 1X2 needs a three-way method (power or Shin) that handles the draw honestly; this is the one genuinely new piece of math on the pricing side.
2. Scoreline matrix. New, but it is the Dixon-Coles cousin of the score-matrix work shipped for NFL totals in October: one matrix, every market derived from it.
3. A soccer ratings job alongside the existing engine jobs: nightly pulls (Understat via soccerdata, football-data.co.uk CSVs, ClubElo), ratings fit, matrix generation into the same projections surfaces the other sports use.
4. Identity mapping as a build step: Reep CSV loaded once, ParlayAPI and source names resolved through it, unresolved names logged (never fuzzy-guessed silently).
5. Site surface: soccer added to the EV feed and a projections view, labelled unvalidated until the CLV gate passes, consistent with how NFL, NHL and NBA projections are framed today.

## Data stack and cost

| Source | What it gives | Cost |
| --- | --- | --- |
| football-data.co.uk | Results plus closing odds (incl. Pinnacle) for backtests, Big 5 and more, years of history | Free |
| Understat (via soccerdata) | Match and player xG, Big 5, current season | Free |
| FBref (via soccerdata) | Player and team aggregates, per-90s | Free |
| StatsBomb open data | Event data for fitting and validating shot and prop models; attribution licence | Free |
| ClubElo | Team ratings prior and sanity check | Free |
| Reep Register | Cross-provider identity mapping (CSV download) | Free |
| API-Football Pro | Fixtures, lineups, injuries, player stats (phase 2 spine; note it has no real xG product, so it is not the model input) | $19/mo when phase 2 starts |
| SportMonks xG add-on / StatsBomb API / Opta class | Live-grade event and xG data | Quote or add-on priced; deferred |

## Risks

- Exchange liquidity concentrates in big matches and futures; mid-table league matches may be priced but thin. The EV engine's liquidity blindness is a known gap in other sports too; soccer makes it worse, not better.
- Free-source fragility: Understat and FBref arrive via scraping (soccerdata abstracts it, but breakage happens). API-Football at $19/mo is the standing insurance policy if a pull breaks mid-season.
- Small edges, low scores: soccer markets are efficient at the top level and the model will mostly find its edge in totals, BTTS and exchange mispricing, not in headline 1X2. The CLV gate decides whether that is real.
- Licensing hygiene: StatsBomb open data needs attribution; each source gets a line in the repo's data-source licensing doc, same as the existing sports.

## Decisions for Luc

1. Leagues at launch: EPL + UCL (my recommendation) or straight to the Big 5.
2. Spend: $0 through phase 1 (my recommendation), with API-Football Pro ($19/mo) pre-approved as the phase 2 trigger, or buy it now as the fixtures spine from day one.
3. football-docs: connect it as an MCP source for the build (it is built for exactly this), or keep it as a reference link for now.
