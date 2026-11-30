# GitHub Repo Scan — 2026-11-29

Four repos flagged by Luc, evaluated against Beezy's current needs:
(a) NBA live play-by-play routes around the cdn.nba.com Akamai block,
(b) historical NBA PBP / possession segmentation for the training set and the Dec 2–4 possession-level Monte Carlo engine,
(c) basketball model code,
(d) CFB/NFL dashboard pieces for the research surface.

Method: three repos cloned over HTTPS and read file-by-file; the fourth (CFB-NFL-Dashboards) read through its GitHub web pages and raw HTML because its clone kept failing and its code ships inside a split tar archive, which was not extracted. No code from any repo was executed.

**Odds/Kalshi check: none of the four repos touch Kalshi, sportsbook odds, or betting execution.** The Lakers repo mentions "betting-minded trends" in its product copy only and explicitly ships no sportsbook links and no bets.

---

## 1. TeddyMc/SportsModels.Basketball — BORROW (the design, heavily)

**What it actually is (verified from code):** A serious, single-author .NET 8 / C# project for official NBA play-by-play ingestion and conversion. It downloads raw `playbyplayv3` responses game by game, stores them byte-for-byte, then converts them into a unified, source-independent basketball event model with a full validation and diagnostics layer. It is a data-engineering project, not a model: there is no win-probability, simulation, or pricing code anywhere in it.

**Stack:** C# / .NET 8 (solutions `SportsModels.Data.Basketball` for contracts + validation, `SportsModels.Data.NbaOfficial` for acquisition/conversion, a console Host, NUnit unit tests), plus a small Python rotation viewer under `analysis/rotations/`.

**License:** None. No LICENSE file and no license declared in project files. Default copyright applies, so the code itself cannot be copied into Beezy; the designs, taxonomy, and documented decisions are what we can take.

**Activity:** Created 2026-10-17, 46 commits, actively developed through the 2025–26 season (its docs work issues #2 through #27 and handle current-season edge cases like the 2025–26 heave rule).

**Data sources (exact):**
- `https://stats.nba.com/stats/scoreboardv3?LeagueID=00&GameDate=...` — game discovery, finals only.
- `https://stats.nba.com/stats/playbyplayv3?GameID=...&StartPeriod=0&EndPeriod=0` — historical PBP. Explicitly no live polling.
- Reference endpoints it can also pull: `boxscoretraditionalv3` (plus full/range/opening variants), `boxscoresummaryv2`, `commonteamroster`, `gamerotation`.
- The league CDN feeds `https://cdn.nba.com/static/json/liveData/playbyplay/playbyplay_<gameId>.json` and `.../boxscore/boxscore_<gameId>.json` — used only as an *alternate corroboration feed* in conversion (cross-checking substitutions, lineups, minutes against the stats feed). These are the same canonical liveData URLs we already poll; there is no alternate hostname or mirror.
- Header pattern for stats.nba.com (in `NbaHttpSource.cs`): full Chrome 155 fingerprint — Windows UA, `Origin: https://www.nba.com`, `Referer: https://www.nba.com/`, `Accept-Language: en-IE,...`, `sec-ch-ua` / `Sec-Fetch-*` set. The author notes it was "reproduced successfully with curl on Windows" from their own network and warns success "does not guarantee access from every network."

**Against our needs:**
- (a) Live route: **does not solve the block.** It never fetches the CDN live in real time, names no host we don't already know, and its header set targets stats.nba.com from a residential Windows machine. Our problem is datacenter egress reputation at Akamai, not headers; nothing here changes that. Worth one cheap test anyway: stats.nba.com *times out* (rather than 403ing) from our egress, and this exact header set is the most complete public recipe for that host — if any header profile gets stats.nba.com to answer from the dev VM, it is this one. Thirty minutes, read-only, and a timeout/403 result closes the question.
- (b) Historical PBP / possession segmentation: **this is the most valuable find of the four.** The unified event taxonomy in `SportsModels.Data.Basketball/Contracts` is a worked-out answer to exactly the event model our training lane and engine need: typed events for field goals (with attempt credit split player vs team, heaves as a modifier rather than a fake missed three), free throws (one event per attempt, mandatory cause category, parent-foul link), fouls (charged participants, personal-take vs transition-take vs charge distinctions), rebounds, turnovers, substitutions, timeouts, reviews, violations, jump balls, ejections. On top of that, its conversion docs are a catalogue of the traps in raw `playbyplayv3` that silently corrupt possession segmentation: auxiliary block/steal rows that must not become second events, blank-result team heaves, free-throw results that exist only in description text, action numbers that are not unique IDs, same-clock substitution batches, and lineup reconstruction by replaying substitutions from box-score starters cross-checked against the CDN feed's final on-court flags. Reconstructed state (running score, possession, lineups/stints, foul totals) is deliberately kept as a separate validation layer over the canonical events — the same separation our engine design wants between the event stream and the simulator state.
- (c) Model code: none. Nothing to borrow or avoid on the math side.
- (d) Front end: a local rotation-heatmap viewer (Python) over the converted data — a reasonable pattern for internal lineup/stint inspection during the engine build, not a product surface.

**Verdict: BORROW.** Before the Dec 2–4 engine build, the build brief should adopt this repo's event taxonomy and its documented playbyplayv3 edge-case list as the checklist for our own parser (written fresh in our stack, not ported — both because of the license and because we're Python). The stint/lineup reconstruction approach (replay substitutions, corroborate period anchors against the alternate feed, refuse to guess on ambiguous same-clock batches) is the right template for the "starters on court" state variable the Neon design calls for. Plug-in point: the training-data lane's DATA_DICTIONARY and the engine's event schema.

---

## 2. jakesirkus/CFB-NFL-Dashboards — BORROW (dashboard design only)

**What it actually is:** A personal CFB/NFL analytics dashboard project distributed as a "build package": the visible repo tree is static HTML shells (`index.html`, `cfb.html`, `nfl.html`, plus per-section `index.html` files, served as a GitHub Pages-style site), while the scripts and data ship inside a split tar.xz archive (`dashboards-build.tar.xz.part00/part01`) with a HANDOFF.md inside. The archive was not extracted for this scan, so the generator scripts themselves were not reviewed; the dashboards' rendered content was.

**Stack:** Static single-file HTML dashboards (embedded data, no app framework visible). The NFL dashboard's metric definitions reference play-level provider fields (`tackled_for_loss`, `pass_defense_1_player_id`, `fumble_forced`, play-level EPA) — i.e., it is built on nflverse play-by-play, the same source family we already use.

**License:** None visible in the repo root.

**Activity:** Created 2026-10-23, 97 commits, 0 stars/forks. Actively iterated personal project.

**Data sources:** nflverse-style play-by-play (inferred from the dashboard's own field citations); no live endpoints, no odds.

**Against our needs:**
- (a)/(b)/(c): nothing. Football only, no NBA data, no model code visible.
- (d): the NFL team dashboard is a clean, dense team-profile layout worth borrowing as a *pattern* for the research surface: a 0–100 percentile profile of every metric against the league, EPA-per-play pass/dropback splits, efficiency and explosiveness panels, a situational panel (3rd/4th down, series conversion, sacks, turnover margin), a game log, and a stat-window selector that restates every panel for the chosen window. That is close to the shape an owner-grade team page wants. It is a static page with baked-in data, not components we can lift.

**Verdict: BORROW** the team-page layout and metric set as design reference for the research surface. Nothing to integrate; do not build on the tarball distribution.

---

## 3. cuappdev/score-backend — SKIP

**What it actually is:** Cornell AppDev's backend for their campus Score app: a Python/Flask + GraphQL (graphene) + MongoDB service with Firebase/JWT auth, Socket.IO live updates, and scrapers. It covers **Cornell college sports only** — there is no NBA or professional data anywhere in it.

**Stack:** Python, Flask, graphene GraphQL, pymongo/MongoDB, flask-socketio, APScheduler, BeautifulSoup.

**License:** None visible in the repo root.

**Activity:** Created 2024-09-03, 219 commits, 1 fork. A maintained student-team production backend.

**Data sources (exact):** Sidearm Stats sites (`sidearmstats.com`, `cornellbigred.com` and its responsive-calendar service, a Sidearm CDN host), `api.ussquash.com` live scorecards, the Cornell Daily Sun site, and the YouTube Data API. Its "live" pattern is polling Sidearm summary pages and pushing changes over websockets.

**Against our needs:** (a) no NBA endpoints of any kind; Sidearm is a college athletics platform. (b) no PBP data. (c) no models. (d) it is a backend API, not dashboard code. The only transferable idea, poll-a-summary-feed and push diffs over a websocket, is a pattern we already have in our own capture lanes.

**Verdict: SKIP.** Wrong sport, wrong level, nothing NBA-specific to take.

---

## 4. openwizdev/lakers — SKIP

**What it actually is:** A fan-project Lakers companion app that exists, so far, only as planning documents. The entire repo is a README, a glossary, agent-workflow docs, a privacy CI script, and a license — created 2026-11-28, 3 commits, self-described status: "planning. The spec and tickets are in Issues." There is no application code, no data pipeline, and no named data source ("free public sources, cached and cross-checked between two of them" is as specific as it gets).

**Stack:** None yet. **License:** Apache-2.0 (the only one of the four with a license).

**Against our needs:** nothing exists to reuse for (a), (b), or (c). For (d), its intended feature list (live game screen with an own win-probability line and "what swung it", run/clutch/injury alerts, a lineup lab) is a reasonable product-concept reference for a fan-facing live page, but it is a paragraph of intentions, not an implementation, and it is Lakers-only fan product rather than a research surface.

**Verdict: SKIP.** Check back in a few months if it ever ships code; today there is nothing to take.

---

## Bottom line

One repo of the four carries real weight for us: **SportsModels.Basketball's play-by-play event taxonomy and conversion edge-case catalogue** — the unglamorous layer our bottom-up engine stands on, worked out in unusual detail by someone who has clearly been bitten by every raw-feed trap. Adopt it as the design checklist for our own parser before the Dec 2–4 build (fresh code, our stack; the repo has no license, so no copying). Its stats.nba.com header recipe is also the one cheap test worth running against our stats.nba.com timeouts. Nothing in any of the four opens a new live NBA data route: the cdn.nba.com block remains an egress problem, solvable only by a non-datacenter exit (the VPS question already in front of Luc), not by anything in these repos.
