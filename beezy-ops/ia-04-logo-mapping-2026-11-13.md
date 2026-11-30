# IA-04: Card logos fixed with a (league, abbrev) mapping

**Verdict:** the logos were broken three different ways, all from the same root cause Luc named: logo lookups
keyed on the abbreviation alone, in a product where ATL is the Braves, the Hawks and the Falcons. One canonical
(league, abbrev) resolver now serves the Daily Card, Past Cards, Results, the boards and the OG cards; unknown
pairs render no logo instead of the wrong one. PR: "[IA-04] Card logos: league+abbrev mapping" (open, unmerged,
per instructions). Worktree off main `60d2f93`.

## Diagnosis: what the surfaces actually generated (pre-fix inventory)

Method: the real resolver functions, plus verbatim replicas of the two page-local maps, run over the real team
vocabularies each surface can receive (MLB codes + feed variants + full names as ledger rows carry them; the 32
NFL codes + variants; NBA/NHL from lib/sport-teams.json; the 304 unique NCAAB codes the board emits, BettingPros
anchors + Kalshi census). Local URLs checked against public/ on disk; verdicts: OK / NO_LOGO (resolver returned
nothing; the component hides it, so the team shows bare text) / WRONG_LEAGUE (a real logo file, of another
league's team) / WRONG_TEAM_FALLBACK (the OG routes' default). 736 rows generated.

### Surface 1: Daily Card enrich, app/picks/page.tsx (serves Today's Card and, via yesterday's plays, past cards)

The card's sport dispatch recognised only nhl/nba; every other league fell into a local MLB abbrev map.

| League | OK | WRONG_LEAGUE | NO_LOGO |
|---|---|---|---|
| mlb (33 codes + 2 names) | 30 | 0 | 5 |
| nfl (35) | 0 | 16 | 19 |
| nba (30) | 30 | 0 | 0 |
| nhl (32) | 32 | 0 | 0 |

- NFL wrong-league rows (the Chiefs wearing the Royals logo, and so on): ARI, ATL, BAL, CIN, CLE, DET, HOU, KC,
  MIA, MIN, PHI, PIT, SEA, SF, TB, WSH, each resolving to `/logos/<abbr>.png`, the MLB file.
- NFL no-logo rows: BUF, CAR, CHI, DAL, DEN, GB, IND, JAC, LAC, LAR, LV, NE, NO, NYG, NYJ, TEN, WAS, JAX, LA.
- MLB no-logo rows: the feed variants ATH, CHW, WAS (the files exist as oak/cws/wsh; the local map did not know
  the variants) and full team names (New York Yankees, Los Angeles Dodgers), which ledger rows can carry.

### Surface 2: OG card routes, app/api/og/games-card + props-card

Both carried an MLB-only abbrev map whose fallback for ANY unknown abbrev was `slug: "nyy"`: an unknown team was
drawn with the New York Yankees logo. Probed fallbacks (all -> `/logos/nyy.png`, WRONG_TEAM_FALLBACK): ATH, CHW,
WAS (real MLB feed variants), BUF, DEN, GB, DUKE, UNC. The routes are MLB-only today, so the live exposure is
the variants; the fallback itself was the defect, and it is gone.

### Surface 3: boards, lib/sport-assets anyTeamLogoUrl (SportLogo / Matchup on games strip, game-picks table, ev/games)

Correct for mlb/nfl/nba/nhl (all 130 pro rows OK). NCAAB fell through to the NFL branch, because the function
ended in the NFL table for any sport it did not explicitly handle:

- 8 codes returned NFL logos for college teams (WRONG_LEAGUE): DET (Detroit Mercy -> Lions), GB (Green Bay ->
  Packers), HOU (Houston -> Texans), IND (Indiana -> Colts), MIA (Miami -> Dolphins), NE (-> Patriots),
  SEA (Seattle U -> Seahawks), SF (-> 49ers), each `https://a.espncdn.com/.../teamlogos/nfl/500/<slug>.png`.
- The other 296 board codes returned NO_LOGO: no NCAAB logo source existed at all.
- Soccer: NO_LOGO, by design (no crest source wired).

### Surface 4: Results + picks tables, components/ui/matchup via lib/tokens teamLogoSrc (called with NO sport)

An MLB-nickname resolver applied to multi-sport ledger rows: 36 WRONG_LEAGUE rows (16 NFL + 10 NBA + 10 NHL
codes that exist as MLB abbrevs, e.g. an NBA Hawks row and an NHL Bruins row both resolving to MLB files),
61 NO_LOGO, and the same 3 MLB variants (ATH/CHW/WAS) missing.

### Notes on scope boundaries found while diagnosing

- app/cheat-sheet/page.tsx is a permanent-redirect stub on current main; the enrich code the brief pointed at
  lives in app/picks/page.tsx now. app/edge/page.tsx carried a third copy of the same MLB map (MLB-only board;
  same missing-variant flaw) and was migrated too.
- /picks/history (TopPicksTable) renders player headshots, not team logos; its headshot path was already
  sport-keyed. The logo-bearing past-card surfaces are the Daily Card's yesterday section (Surface 1), Results
  (Surface 4), and the OG share images (Surface 2).
- NCAAF exists in the backend (bankers) but on no frontend surface (lib/sports.ts GAME_LINES_ONLY is soccer +
  ncaab); it is not in this mapping. The resolver now fails closed for it rather than falling into the NFL table.
- edge-client's TeamSelLogo (the Edge cockpit's team selector) still uses tokens.teamLogoSrc; it is a
  scanner-side selector, not a card/history surface, and was left alone deliberately.

## The mapping

**One resolver:** `anyTeamLogoUrl(sport, team)` in lib/sport-assets.ts, dispatched explicitly by league:

| League | Source | Key |
|---|---|---|
| mlb | local files public/logos/{slug}.png | code, feed variant (ATH->oak, CHW->cws, WAS->wsh), or full team name normalised inside the branch (lib/tokens teamAbbrev) |
| nhl, nba | local files public/logos/{sport}/{code}-dark.svg | lib/sport-teams.json vocabulary (codes, names, aliases; e.g. NHL LA -> LAK) via teamLogoUrl/teamCode |
| nfl | ESPN CDN combiner /i/teamlogos/nfl/500/{slug}.png | code set + slug divergences (JAC/JAX->jax, WAS/WSH->wsh, LA/LAR->lar) |
| ncaab | ESPN CDN combiner /i/teamlogos/ncaa/500/{id}.png | generated code -> ESPN id map, below |
| soccer | none (null by design, unchanged) | |
| anything else | null | an unrecognised league no longer falls through to the NFL table |

**NCAAB vocabulary, derived from the repo, not invented:** `scripts/build_ncaab_logo_map.py` (new) joins the
repo's own tables (ev.sports.ncaa_teams: the 301-code Kalshi census with verbatim school names, and the
299-entry BettingPros->Kalshi crosswalk; ev.ncaab_board.ALIASES for BestBook spellings) to ESPN's team list by
normalised school name. A school joins only on a unique match. Result: `lib/ncaab-logos.json`, 308 entries:
301/301 census schools (290 by the name join, 11 by hand-verified overrides for ESPN naming quirks: ALBY, APP,
CCSU, LIU, MIA, NICH, SEA, SELA, SOU, ULM, UTM), 299/299 crosswalked BettingPros codes, the board alias
BTLR->Butler, and three documented code overrides (CSF/CSUF = Cal State Fullerton 2239, HPU = High Point 2272;
the schools sit outside the Kalshi census, evidence is the board docstring's code pairing plus ESPN's records).
The 46 BettingPros codes with no crosswalk entry carry no name evidence anywhere in the repo and stay unmapped
on purpose: their rows render no logo rather than a guessed school. The generator is deterministic (re-run
reproduces the committed JSON byte-for-byte) and fails loudly on an ambiguous join.

## What changed, per surface

- lib/sport-assets.ts: LogoSport gains 'ncaab'; anyTeamLogoUrl dispatches per league (above), gains MLB
  name-form normalisation, the NCAAB branch, and a fail-closed default for unrecognised leagues.
- lib/ncaab-logos.json: new, generated (above). scripts/build_ncaab_logo_map.py: new, the generator.
- app/picks/page.tsx: the local TEAM_SLUG map, logoUrl and the nhl/nba-only assetSport dispatch are deleted;
  enrich() keys logos by the pick's own sport through the canonical resolver.
- app/edge/page.tsx: local TEAM_SLUG map deleted; its MLB enrich calls the canonical resolver.
- lib/og-brand.tsx: new ogTeamLogoUrl(sport, abbrev) helper (canonical resolver, absolutised for OG rendering).
- app/api/og/games-card + props-card: the abbrev maps keep team COLORS only (slug fields and the "nyy" fallback
  deleted); logos come from ogTeamLogoUrl('mlb', ...) and the <img> renders only when it resolves.
- components/ui/matchup.tsx: optional `sport` prop; with a sport, logos resolve through the canonical mapping
  (labels stay as the row's own codes; MLB labels unchanged). Without one, the legacy MLB behaviour is kept for
  callers whose rows carry no league.
- components/picks/picks-table.tsx and app/results/results-client.tsx: both Matchup call sites now pass the
  row's own bet.sport.
- components/ui/sport-assets.tsx: SportLogo comment updated (it already routed through anyTeamLogoUrl, so the
  boards picked up NCAAB with no call-site change).
- tests/team-logo-mapping.test.ts: new, 22 tests (below).

No routes, IA structure, or gate semantics touched; tests/ia.test.ts passes unmodified.

## Post-fix inventory (same vocabularies, fixed resolvers)

| Surface | League | OK | NO_LOGO | WRONG_LEAGUE | WRONG_TEAM_FALLBACK | MISSING_FILE |
|---|---|---|---|---|---|---|
| enrich | mlb | 35 | 0 | 0 | 0 | 0 |
| enrich | nfl | 35 | 0 | 0 | 0 | 0 |
| enrich | nba | 30 | 0 | 0 | 0 | 0 |
| enrich | nhl | 32 | 0 | 0 | 0 | 0 |
| og | mlb (+5 foreign codes) | 33 | 5 (fail closed: ATH/CHW/WAS now OK; the 5 are BUF, DEN, GB, DUKE, UNC) | 0 | 0 | 0 |
| boards | mlb/nfl/nba/nhl | 130 | 0 | 0 | 0 | 0 |
| boards | ncaab | 304 | 0 | 0 | 0 | 0 |
| boards | soccer | 0 | 2 (by design) | 0 | 0 | 0 |
| matchup (sport passed) | mlb/nfl/nba/nhl | 130 | 0 | 0 | 0 | 0 |

Zero wrong-league logos, zero defaulted logos, zero 404s across the same 736 rows. Local-file existence is asserted in
the test suite for the full pro vocabularies; ESPN URLs were verified live (NFL jax/wsh/lar and 22 sampled NCAAB
ids, all HTTP 200, including the override ids 399, 112358, 2239).

## Tests

- tests/team-logo-mapping.test.ts: 22/22 pass. Collision sets (ATL, MIA x4 leagues, KC, DET x3, GB, IND x3,
  LA family, NY family), slug divergences (WAS/WSH per league, JAC/JAX, ATH/CHW, MLB full names), NCAAB
  (headline schools; BP/Kalshi/BestBook spellings agreeing: BUT/BTLR, HP/HPU, CSF/CSUF; the generated map's
  full coverage re-resolved through the resolver; UCONN/ZZZ/BUF fail closed), fail-closed rules (cross-league
  codes, unrecognised leagues, soccer, empty inputs), the shipped-file sweep, and the OG helper (absolutising,
  CDN pass-through, no Yankees fallback).
- tsc: clean.
- Affected suites: 24 suites, 388 tests, all pass -- ia, picks-wiring, daily-plays, tokens, sport-assets,
  sport-onboarding, og-games-card-access, results-filters-toggle, results-population, cheat-sheet (x3),
  edge-cockpit, game-board, game-picks, best-board, ev-games-page (x2), board-days, board-loader, multisport-hub,
  game-odds, dashboard-picks-access, team-logo-mapping.
- Full jest suite: 83/84 suites, 1,257 tests passed; the only failures were the 2 known computeMiddles
  timing-budget tests in tests/odds-screen.test.ts under VM contention, and that suite passes 56/56 standalone
  (no odds-screen logic is touched by this change).
- ESLint on touched files: 0 errors (8 warnings, all on pre-existing <img> elements in the OG routes).
