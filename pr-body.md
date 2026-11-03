## What shipped

Phase 1 of the beezy soccer vertical: EPL + Champions League, three-way markets priced from one Dixon-Coles scoreline matrix. **Everything in this PR ships UNVALIDATED (validated: false / UNVALIDATED labels everywhere) pending the Pinnacle-close backtest and the forward CLV gate. Phase 2 props are pre-wired but gated OFF.**

### Part 1 - Three-way de-vig
- `mlb_core/odds/utils.py` + `beezy-vip/lib/ev-math.ts`: `devig_three_way` / `devigThreeWay` (proportional, power, Shin) built beside the existing two-way path. Sum-to-1 within 1e-9; invalid books fail closed.

### Part 2 - Data, identity, licenses
- New `soccer/` package: `soccer/config.py` (league registry epl/ucl active, Big-5 one-line adds disabled by default; ParlayAPI / football-data / Understat / Kalshi KXEPL+KXUCL keys).
- `soccer/data/reep_register.py`: Reep-style identity bridge with the seeded club table (20 EPL clubs + UCL regulars, per-provider spellings for ParlayAPI, Understat, football-data.co.uk, ClubElo, BestBook, Kalshi). Exact-match resolution only: an unresolved club is logged and skipped, never fuzzy-guessed. Best-effort CSV merge on top of the seed.
- `soccer/data/ingest.py`: football-data.co.uk CSVs (Pinnacle open/close, Max, Avg, O/U 2.5), Understat match xG, ClubElo ratings + Elo win/draw/away prior. All IO injectable for offline tests.
- `docs/DATA_LICENSES.md`: soccer rows for every source (Understat: internal use, no odds redistribution; ClubElo: cite, no bulk redistribution; StatsBomb Open Data noted as the Phase 2 event source, not read here).

### Part 3 - Dixon-Coles engine
- `soccer/game/matrix_pricer.py`: one 11x11 matrix prices 1X2, the totals ladder (1.5/2/2.5/3/3.5/4.5 with pushes on whole lines), BTTS, double chance, draw-no-bet, and the handicap ladder.
- `soccer/game/dixon_coles.py`: attack/defense ratings fit on a composite observation (Understat xG when present, SOT proxy otherwise), 110-day half-life decay, ClubElo prior, rho by profile likelihood. Fit reads only matches before `as_of` (time-travel guard, tested).
- `soccer/game/backtest.py`: walk-forward vs Pinnacle close (Brier, log-loss, logit-blend t-stat, opening/max ROI, price CLV) with a CLI. `soccer/game/run_daily.py`: predictions payload to the storage board, Elo sanity guard (divergence from both Elo and market shrinks toward Elo and flags the game).
- `soccer/props.py`: Phase 2 scaffold. `PHASE2_ENABLED = False`; prop builds raise. The API-Football client reads `API_FOOTBALL_KEY` from the environment at call time only.

### Part 4 - Odds surfaces
- `scripts/probe_soccer_odds.py`: read-only recon probe (NOT run live in this PR - no ParlayAPI key in the build environment).
- `ev/sports/soccer.py` + registry: soccer adapter (KXEPL/KXUCL, draw is its own TIE contract, never a $0.50 fallback; spread disabled, see deviations).
- `ev/kalshi_game_legs.py`: three-way h2h priced with the new devig; `soccer_slate_rows` emits Kalshi legs with a `-TIE` contract per game (home/TIE/away), plus totals and BTTS rows; Reep resolution gates every club.
- `ev/game_odds_board.py`: soccer board rows carry the third `draw` price per book (existing sports' rows unchanged); both soccer league snapshots unioned.
- `mlb/runners/public_api.py`: `get_game_projections` accepts soccer.

### Part 5 - Frontend
- Registry onboarding per docs/ADDING_A_NEW_SPORT.md: `soccer` slug, pillar (5 game markets), five pick systems (SOCCER_1X2 / TOTAL / BTTS / DC / DNB - all game systems, nothing shelved), tokens, model specs (untrained, unvalidated), soccer emoji.
- `/ev/games?view=prices&sport=soccer`: new SOCCER (EPL / UCL) tab rendering `SoccerGamesClient` - model 1X2 vs the books' three-way consensus (per-book power de-vig computed in the browser), an expandable deep dive (1X2 per book with fairs + the Kalshi home/TIE/away contracts, totals ladder from the matrix, BTTS), and the attribution badge: Model: Dixon-Coles Bivariate Poisson / xG: understat_shot_v1 / UNVALIDATED.
- `/picks/soccer`, `/games/soccer`, `/models/soccer`, pricing and the multisport hub pick soccer up from the registries automatically.

### Part 6 - Tests
- Python: `tests/test_soccer_vertical.py`, 71 tests - devig laws for all three methods, matrix coherence (BTTS identity, double-chance/DNB identities, whole-goal pushes, negative-rho low-score inflation), Reep aliases + fail-closed, ratings recovery, zero time-travel leakage, Elo guard, ingest parsing, slate rows with TIE legs, board draw prices, Phase 2 gate, backtest smoke on synthetic CSVs. Affected-area suites: 167 passed. Full suite: 3190 passed; the 78 failures + 12 errors reproduce identically on pristine main in this environment (missing google-cloud / cryptography packages in the test venv) and are unrelated to this change.
- Frontend: `tests/soccer-devig.test.ts` - TS/Python devig parity to 1e-6, consensus helper, ASCII check on the new files. Full jest: 838 passed, 7 skipped; the one failure is the known load-sensitive odds-screen timing test, which passes standalone (54/54). `npx tsc --noEmit` clean.

## Deviations from the spec (recorded, smallest-change)
- Soccer seasonBadge ends in "+EV SCANNER" ("DIXON-COLES xG MATRIX + 3-WAY +EV SCANNER") because the hub test pins that suffix for every pillar.
- Kalshi soccer spread market is disabled in the adapter: Kalshi's soccer margin grammar is unverified (the probe script exists to confirm it). The matrix still prices the handicap ladder for books/board display.
- BTTS Kalshi rows use a placeholder `{prefix}BTTS-` ticker series; no verified Kalshi BTTS series exists yet, so those rows carry book/board fairs only and never match an RFQ leg until the probe confirms a series.
- Understat's matchesData payload carries no npxG/PPDA, so ingest returns those as None instead of scraping per-match pages.
- UCL has no per-season football-data CSV (mmz4281 covers domestic leagues), so UCL closing-odds backtests are best-effort; EPL is the backtest league.
- `docs/DATA_LICENSES.md` did not exist; created new with the soccer table (the repo's licensing convention doc lives under docs/solutions/conventions/).
- The /ev/games "all" view stays NBA + NHL; soccer renders under its own tab in both views.

## Not run
- `scripts/probe_soccer_odds.py` was not executed (no PARLAY_API_KEY in the environment; it never hardcodes one). Run it before enabling any Kalshi soccer RFQ path.
- The backtest CLI was exercised only on synthetic fixtures in tests; the real Pinnacle-close run over football-data downloads is the validation gate, still outstanding - hence UNVALIDATED everywhere.
