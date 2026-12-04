# Repo scan: kshmsh1/sports-terminal ("Arcside") — 2026-11-29

Method note: the cloned content failed an automated execution-risk check, so this scan is text-only. Files were read as plain text; nothing from the repo was run, built, installed, or executed, and no git commands were run inside the clone.

## What it actually is (verified from code, not just README)

A solo-built, NBA-first **historical stats terminal** ("Arcside"), not a live product. Verified in code:

- The read path is entirely static: a locally built SQLite warehouse (`nba_history.sqlite`) is compiled to static JSON shards under `web/data/nba_static/*`, and `WebsiteNbaApiService` delegates to that static repository (README states plainly it "is not a historical HTTP API transport").
- The live layer is a stub. `lib/services/nba_live_game_service.dart` has `todayScoreboard()` returning `const {}` with a comment that it "is snapshot-only; callers receive no mutable scoreboard overlay." There is no websocket, polling timer, or live refresh anywhere in `lib/` or the React shell.
- Product surface: NBA home/leaders, sortable stats and advanced-stats tables, canonical player/team pages, a 2026-27 trade machine with CBA salary-matching logic, front-office (contracts/cap/draft assets), research command center, plus embedded Python Lab and Excel-style workbook labs. Other leagues (NFL, NHL, MLB, etc.) are named future surfaces with no datasets.

## Stack

- Front end: Flutter/Dart (original, full app for web/desktop/mobile) plus a React + Vite + TypeScript shell in `experimental/arcside-react/` (Phase 3/4 migration in progress, pilot implementations only).
- Backend: small FastAPI + uvicorn + pydantic service (`backend/`) for mutable state (accounts, collaboration, front-office edits); not needed for the read path.
- Data tooling: a large Python `tools/` tree (ingestion, normalization, validators, warehouse builders) plus Dart validators and ~90 test files.

## License

**Proprietary, all rights reserved** ("Sports Terminal Proprietary License", Copyright 2026 Keshav Ramesh). Publicly viewable for personal/educational/evaluation reference only. Copying, modification, redistribution, derivative products, and commercial deployment are expressly prohibited without written permission. GitHub reports the license as "Other (NOASSERTION)".

This alone bars any code reuse in Beezy, which is a commercial product.

## Activity

- Created 2026-05-16; 1,965 commits on `main`; 0 stars, 0 forks, 0 releases. Actively developed through late November 2026 (docs reference a Phase 4 roadmap dated 2026-11-24). Single-author project (Keshav Ramesh).

## Data sources / endpoints (exact)

All historical/offline. No live endpoints of any kind.

- **stats.nba.com** (`https://stats.nba.com/stats/...`) — the primary modern-stats ingestion source, via nba_api-style endpoint classes driven by plan files (`tools/collect_nba_api_modern_stats.py`, `assets/data/nba/metadata/` plans). Families include `leaguegamelog`, `leaguedashplayerbiostats`, player shot locations, clutch, Synergy play types, player tracking, defense dashboards, shot dashboards, game logs, hustle. Requests use browser-captured headers including `Referer: https://www.nba.com/` (`tools/fetch_nba_com_historical_stats.py`). This is the same stats.nba.com host that times out from our egress, used here for offline historical capture, not live data.
- **cdn.nba.com staticData only**: `https://cdn.nba.com/static/json/staticData/scheduleLeagueV2.json` and `scheduleLeagueV2_1.json` (season schedule files). **No liveData endpoints anywhere in the repo** — grep for `liveData` returns zero hits. Same blocked host regardless.
- **basketball-reference.com** (`https://www.basketball-reference.com`, 48 references) — historical crawler/importer (`tools/crawl_basketball_reference.py`, `tools/sports_reference/`, `tools/import_basketball_reference*.py`), the deepest historical source (back to 1946-47).
- **spotrac.com** — trade/contract reference tooling (`tools/spotrac_trade_oracle/`).
- No ESPN endpoints. No odds providers. No Kalshi references anywhere (grep: zero hits).

## Against Beezy's current needs

**(a) NBA live play-by-play routes: nothing.** No liveData, no scoreboard feed, no ESPN PBP, no alternate league hostname. The repo's only nba.com live-adjacent asset is the staticData schedule JSON on the same Akamai-blocked cdn.nba.com. It does not touch our blocker in any way.

**(b) Live terminal / front-end architecture: patterns only, and mostly the wrong kind.** This is a historical research terminal, not a live one: no streaming, no polling, no live state store. What exists and is genuinely well thought out:
- Static-first read architecture: immutable historical base compiled once into sharded static JSON, with a planned "static base + live current-season overlay" split. That separation maps cleanly onto our subscriber research surface (precomputed historical/context data served cheaply, live layer on top).
- A command/query engine over the stats corpus (`nba_terminal_command_engine`, stats query language, research query engine in `lib/` and tests) — a reference for how a dense stats workstation can expose search/navigation.
- Heavy validator discipline: dozens of schema/record validators gating every dataset before it reaches a screen.
None of this is copyable (proprietary license), and the stack (Flutter, migrating to React/Vite) does not match ours; value is limited to design ideas we already largely follow (precompute at ingestion, index for search).

**(c) Odds / win probability / Kalshi: nothing.** Zero Kalshi references. "Betting" appears only in persona text ("betting-adjacent analyst") and a legal screen that explicitly disclaims gambling advice. Win probability appears once, in a competitive-landscape doc describing a competitor (Dunks & Threes). No odds ingestion, no WP model, no market code.

## Verdict: SKIP

- No live data route, so it cannot help the cdn.nba.com block (the key find would have been a liveData alternative; there is none).
- No odds, win-probability, or Kalshi code.
- Proprietary license prohibits copying or derivative commercial use, so even its good parts (static-first compilation, validator gates, query-engine UX) are reference-only inspiration, not reusable code.
- Its one real data asset, the stats.nba.com historical capture plans (endpoint families, variants, resumable coverage-tracked acquisition), duplicates what our training-data lane already gets from GitHub datasets / nba_api, and stats.nba.com is unreachable from our egress anyway.

Single most valuable find: none for the live port. The only transferable idea is confirmation of the static-base-plus-live-overlay split for the research front end, which is already our standing data-storage principle.
