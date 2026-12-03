# DIG REPORT — jacknola/sports-data-platform (RES-29)

Crawled Dec 2, 2026 at Luc's order. Shallow clone at `~/workspace/beezy/crawl-sports-data-platform/clone/` (549 files, ~31 MB). This dig was read-only text inspection: no repo code was executed, no tests were run, no repo scripts were imported. Activity in the repo runs through late Feb 2026 (handover notes dated Feb 24, plans dated Feb 25–27, 2026).

## Verdict first

**Nothing to take.** This is a broad, shallow, AI-agent-built personal betting platform (NBA + NCAAB props and game lines) whose data spine is The Odds API, which is off our table by Luc's standing ruling. Its sharp-money percentages are partly hard-coded simulations, its fitted models ship without a single graded result, and its own most recent work plan (Feb 27, 2026) documents ten confirmed bugs in which the headline outputs were broken defaults: 50/50 win probabilities, 0 projected spreads, negative-edge props exported as picks, and "recycled history." On every axis it claims (devigged fair vs a retail book, calibration tracking, CLV, Kelly sizing, walk-forward backtesting), our stack already does the same thing with banked tapes, paired grading, and a kill ledger. There is no dataset in the repo we cannot get from its original public source, and no model artifact with evidence behind it.

**License:** no LICENSE file ships anywhere in the repo. The README footer asserts "MIT" but no license text exists and GitHub detects no license, so the repo is treated as all-rights-reserved. Per the standing precedent (Sandyyy123), concepts were assessed and **no code or data was incorporated**.

**Security note for the parent:** the shipped `.env.example` files carry non-empty values for roughly a dozen API keys (The Odds API, BallDontLie, SportsGameOdds, OpenAI, Gemini, HuggingFace, Telegram, Supabase, and others). The values were redacted by my tooling and were not read or recorded. If they are real keys, they are public and should be considered compromised. A Supabase project URL is also hard-coded in the source. No values are reproduced in this report.

## What it is

A quantitative betting platform for one operator: find +EV NBA/NCAAB player props and game lines by devigging a sharp book (Pinnacle) against a retail book (FanDuel), size with fractional Kelly, export daily slates to Google Sheets, send Telegram reports three times a day, and track bets for calibration. The repo is as much an AI-agent workspace as an application: it carries scaffolding for Claude, Cursor, Warp, Gemini, and opencode (`.claude/`, `.cursor/`, `.github/copilot`, `.opencode/`, `conductor/`, `openspec/`, `.sisyphus/` plans), and its AGENTS.md is a running handover log between agents.

### Architecture inventory

- **Backend:** FastAPI (Python), ~90 service modules under `backend/app/services/`, routers for props, bets, parlays, predictions, DvP, historical, live props, CBB sharp, Google Sheets, and agents. SQLAlchemy over PostgreSQL/Supabase with automatic SQLite fallback.
- **Async:** Celery + Redis. Beat schedule: FanDuel odds refresh every 4 hours, plus daily sheet/report jobs at fixed hours.
- **Agent layer:** an `OrchestratorAgent` coordinating Odds, Analysis, Expert, DvP (NBA), NCAABDvP, and RAG agents over a shared memory module. The ExpertAgent uses OpenAI sequential-thinking and MCP servers; two MCP servers ship in-repo (`mcp-servers/core/betting-analysis`, `mcp-servers/core/sheets-reporting`).
- **Vector store:** Qdrant holds embeddings of historical player-prop contexts; the prop inference service answers a new prop by k-nearest-neighbour lookup over similar historical contexts (with a `date_limit` guard against leakage), scaled by a fitted StandardScaler.
- **Models:** a Bayesian posterior service (prior from the devigged sharp probability, then hand-set multiplicative adjustments for injury, pace, usage, weather, home advantage, recent form, conference spread, plus a Monte Carlo block), XGBoost game predictors for NBA and NCAAB, a Random Forest, an Elo service, rolling stats with a Kalman filter, an EV calculator over L5/L10/L20 game logs, a line-movement analyzer, a sharp-money tracker, a parlay engine (SGP + cross-game, team-diversity caps, −200 leg floor), and a multivariate Kelly optimizer (convex optimization over correlated positions).
- **Frontend:** React 18 + TypeScript + Vite + Tailwind dashboard (dashboard, analysis, bets, parlays, college basketball, agents, settings pages).
- **Tests:** 45 test files, 619 test functions in the tree. AGENTS.md claims "262/262 passing" as of Feb 24, 2026; that claim is the project's own and was not re-run here (read-only dig).

## Data sources (every source it calls)

| Source | What it supplies | Cost / access | Status vs our stack |
|---|---|---|---|
| The Odds API (`api.the-odds-api.com/v4`) | Primary odds: props + game lines, all books incl. Pinnacle/FanDuel | Paid (~$30/mo for 20K calls, per their plan doc) | **OFF OUR TABLE** (Luc's standing ruling) |
| odds-api.io (`api.odds-api.io/v3`) | Fallback bulk odds (uses its "value-bets" endpoint as a bulk fetcher, DraftKings only) | Paid | Off table (paid) |
| SportsGameOdds (`api.sportsgameodds.com/v1`) | Second fallback: live odds + claimed public betting percentages | Paid | Off table (paid) |
| BallDontLie (`balldontlie.io`) | NBA stats (API key in env) | Keyed | **OFF OUR TABLE** (standing ruling) |
| ESPN (`site.api.espn.com`) | Scoreboards, events, scores | Free | Already in our stack |
| ESPN web (espn.com BPI pages) | NCAAB team stats, scraped with httpx + HTML parsing | Free scrape | New route, free; we already bank Torvik for CBB priors |
| nba_api / stats.nba.com (`www.nba.com`, `stats.nba.com`) | NBA player/team stats, game logs, advanced stats; historical backfill | Free | Already in our stack |
| Basketball-Reference (via the shipped Advanced.csv) | Season-level player advanced stats | Free scrape (third-party copy) | Available from source; see dataset note |
| Supabase / PostgreSQL | Operational + analytical store (bets, game logs, historical lines/props) | Hosted | Their infra, not a data source for us |
| Google Sheets / Slides APIs | Daily exports and reporting | Free tier | Already used in our stack |
| Telegram Bot API, Slack webhooks | Reports/alerts | Free | Reporting only |
| OpenAI API | ExpertAgent sequential reasoning | Paid | Their agent layer only |
| Gemini API, Hugging Face API | Agent assistance; HF for sentiment per AGENTS.md | Keyed | Their agent layer only |
| Qdrant, Redis | Vector store, cache/broker | Self-hosted | Infra |

### The odds mechanism, read rather than believed

- "Live odds" means a Celery job that pulls The Odds API **every 4 hours** into Redis; request-time reads hit a 300-second in-memory TTL cache and a 1-hour persistent cache. Nothing streams. Line-movement and CLV features are computed from these snapshots as banked in the DB (`historical_game_line`, open-line cache).
- Devigging is a two-way proportional normalization of an over/under (or two-sided) pair (`_devig_american` in `sports_api.py`). There is no multi-book panel, no POWER devig, no dispersion gate: the fair is one sharp book's pair, the price is one retail book.
- Fallback chain on Odds API failure: odds-api.io, then SportsGameOdds, then stale cache.
- **Public betting percentages are partly fake.** `sharp_money_tracker.py` contains hard-coded `"_mock_public"` dictionaries labelled "Simulated public betting percentages" (fixed splits such as 72/28, 38/62, 80/20) used in its NCAAB paths. The RLM signal (which needs ticket% vs money%) can therefore run on invented splits whenever the paid SGO percentages are absent.

## Datasets shipped in the repo

Only one data file ships; everything else historical lives in the operator's database, which is not in the repo.

### Advanced.csv (root, 4.5 MB)

- **What it is:** the standard Basketball-Reference "Advanced" per-season player table, as circulated on Kaggle. Not odds, not game-level: one row per player per season per team stint.
- **Schema (30 columns):** `season, lg, player, player_id` (Basketball-Reference ID), `age, team, pos, g, gs, mp, per, ts_percent, x3p_ar, f_tr, orb_percent, drb_percent, trb_percent, ast_percent, stl_percent, blk_percent, tov_percent, usg_percent, ows, dws, ws, ws_48, obpm, dbpm, bpm, vorp`.
- **Coverage:** 33,278 data rows; seasons **1947–2026** (Basketball-Reference ending-year convention, so 2026 is the in-progress 2025-26 season); 5,396 distinct players; leagues NBA 31,058 rows, ABA 1,638, BAA 582.
- **Value to us:** low. Season aggregates do not feed game-level prop models, and the same table is a free scrape from Basketball-Reference/Kaggle if a season-level prior (PER/BPM/VORP) is ever wanted. Not taken (license, and no need).

### Model artifacts (files exist; evidence does not)

Trained artifacts ship: XGBoost models `backend/nba_model.json` and `backend/ncaab_model.json` (~3 MB each), `models/rf/nba_model.pkl` (8.5 MB), `models/nba_ml/moneyline_model.pkl`, `models/elo/nba_elo.pkl`, `models/prop_scaler.joblib`, and under `backend/models/`: prop pts model, NBA moneyline and under/over models, an NCAAB moneyline model. No training data, training logs, or out-of-sample grades ship with any of them.

## Claims vs evidence

| Claim (README / AGENTS.md) | Evidence in repo | Verdict |
|---|---|---|
| Identifies +EV wagers vs the market | EV pipeline code exists end to end | Code exists; no graded output ships |
| CLV tracking; "CLV > 0 consistently = profitable" | Bet-tracker schema stores `win_probability` and CLV fields | Schema only; **zero settled-bet exports, equity curves, or CLV reports in the repo** |
| Walk-forward backtester for props | `backend/app/scripts/backtest.py` exists, day-by-day with a `date_limit` leakage guard | Script only. It requires the operator's populated Postgres + Qdrant, and its own docstring states that when real book lines are absent it **falls back to a season-average proxy line** — the backtest can "run" without ever seeing a real price. No output artifact ships |
| Bayesian vs Random Forest baseline comparison with Brier/ROI/CLV | `conductor/archive/baseline_comparison_20260224/` | An unbuilt **specification**: success criteria are unchecked boxes; the comparison was planned, not run |
| 262/262 tests passing (Feb 24, 2026) | 45 test files / 619 test functions present | Plausible as a unit-test claim; not re-run (read-only dig). Unit tests cover services, not betting outcomes |
| Sharp money detection (RLM, steam) | `sharp_money_tracker.py`, line-movement analyzer | Detection code exists, but NCAAB public splits are hard-coded mocks (above); steam's own rule (act only if execution latency < 3 s) cannot be met by a 4-hour snapshot feed |
| Models produce real outputs in the daily sheets | `.sisyphus/plans/model-fixes.md` (Feb 27, 2026): "Fix 10 confirmed bugs… broken defaults (50/50 win %, 0 proj spread, empty AdjOE/BPI, no picks, negative-edge props, recycled history)" | The project's own latest plan says the headline outputs were substantially broken defaults as of its last activity |

Net: the repo demonstrates a working software pipeline and **no betting evidence at all**. There is not one banked, graded, out-of-sample result anywhere in it.

## Concepts assessed (nothing incorporated)

- **kNN-over-history prop inference (Qdrant):** a similarity baseline is a legitimate model family, but ours would have to enter through the same per-market ladder and paired bars as everything else, and this implementation's own backtest path tolerates proxy lines. Not worth a lane on this evidence.
- **Multivariate Kelly over correlated positions:** we already size correlated same-day exposure as one combined bet under the log-growth approach (Nov 29 doctrine). Same destination, reached independently; no code taken.
- **Sharp-vs-retail devig framing:** matches our panel-fair design in spirit, but theirs is thinner (one sharp book, two-way devig, one retail price, 4-hour snapshots) than the POWER-devig, K≥3-book panel we already run.
- **Agent/MCP scaffolding and Sheets/Telegram reporting:** dev tooling and presentation, not betting IP; our stack has its own.

## Bottom line

Assessed in full, nothing taken, by license and by merit. If Luc ever wants the one genuinely public asset behind it, the Advanced table is a Basketball-Reference scrape available from the source. The repo's lasting value to us is as a reference specimen of the genre our Dec 12 honesty gate exists to catch: a complete-looking platform whose every performance claim is a plan, a schema, or a default.
