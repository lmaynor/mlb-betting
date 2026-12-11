# Open-Source Review, Batch 2 — Nov 11, 2026

Six GitHub items reviewed against beezy's stack. Judging standard for correlation work: beezy's SGP pricing uses realized rho tables measured from settled Kalshi combo data (NBA same-player pts×threes 0.70, NFL rec_yds×receptions 0.78) through a Gaussian copula, with marginals from a multi-book de-vigged leave-Kalshi-out consensus (Nov 10, 2026 audit). An external method only matters if it estimates something we have not, or validates better against realized joints.

## Verdict table

| # | Item | What it actually is | Verdict |
|---|---|---|---|
| 1 | akilatrades/nfl-sgp-correlation | Single-author research study (1 commit, CI + tests, real nflverse data): NFL 2-leg SGP correlation *multipliers* measured on 14 seasons of box scores, with a genuine out-of-sample test. MIT. | **READ ONLY** (one method worth borrowing: game-environment stratification) |
| 2 | Donovan1019/kennys-sports-lab-mobile | Personal static-site research lab (2,680 commits, one-line README, ~120 JS modules). Its SGP piece is an explicitly experimental paired-game-log bootstrap that refuses to call itself betting-ready. No license. | **SKIP** |
| 3 | marcosantangelo77-sudo/Callisto PR #24 | One PR inside a 931-commit personal autonomous-agent hobby system. Adds an online *learned* correlation store (Welford, 14-day lookback) blended with seeded prior constants, behind min-observation/CI gates, feeding an existing Gaussian-copula SGP scanner. No license. | **READ ONLY** (architecture pattern only) |
| 4 | lladelfa/ParlayPal `sgp.py` | Two-day-old AI-scaffolded project (created Nov 9, 2026; 23 commits; BMad scaffolding dirs in tree). The file delegates pricing to an external hosted SGP-pricing API and falls back to hardcoded correlation constants (0.48, 0.35, −0.15…) with a crude pairwise adjustment. No license visible. | **SKIP** |
| 5 | bgoldman22-code/RRMODEL | Sprawling personal modeling dump: 5,935 commits, default branch literally named `main42`, node_modules committed, hundreds of AI-written status docs, and an extensive self-documented data-leakage postmortem trail. No license. | **SKIP** |
| 6 | Hurteau101/DifferentOdds-API-V2 | A real, working one-person odds-aggregation backend (922 commits, FastAPI/Celery/Postgres, test suite) powering api.differentodds.com — but it is a *scraping* stack (Playwright/Selenium) published without a license or any purchasable API offering. | **SKIP** as a data source; peer architecture only |

**Net: nothing here changes beezy's correlation tables, data stack, or model queue.** One method idea (item 1) and one architecture pattern (item 3) are worth filing. Detail below.

---

## 1. akilatrades/nfl-sgp-correlation — READ ONLY

**What it is.** A research study, not a product: how much does independence misprice common two-leg NFL SGPs? Data is real (nflverse schedules, closing lines, player box scores, 2012–2025, with SHA-256 retrieval records in `data/`). Tests exist and are meaningful (hand-checked odds conversions, leakage checks that lines/roles use only earlier games, bootstrap validated on simulated legs with known correlation). One commit, 0 stars — but the work itself is careful.

**Method.** Not a copula and not rho: it estimates a *lift multiplier* (realized joint hit rate ÷ joint rate under independence) per pair archetype, by game-cluster bootstrap (1,000 resamples, whole games). Headline numbers: QB 2+ pass TDs + WR1 TD multiplier 1.50 (1.44–1.58, n=5,936); QB pass yds over + WR1 rec yds over 1.33 (1.27–1.39, n=5,434); RB1 rush yds + team win 1.20; QB yds + own RB1 rush yds 0.94 (negative, play-share competition). Side/total pairs priced off real no-vig closing lines come out ≈1.00 across the board (0.95–1.03, all intervals covering 1) — game-line pairs are essentially independent, which matches our own treatment.

**Validation.** The strongest in either batch: multipliers fitted on 2012–2020 were applied unchanged to 2021–2025 and scored once. For the three strong pairs the adjusted price landed within ~1pp of the realized joint rate and improved log loss (e.g. 0.555 → 0.533 on the TD pair). Weak pairs were correctly left alone.

**Why not STEAL / why it doesn't displace our tables.**
- The pairs are *cross-player archetypes* (QB↔his WR1, RB1↔team win) and TD/yardage thresholds. Beezy's priced pairs are same-player stat pairs on Kalshi (rec_yds×receptions, pts×threes) where our rhos come from the actual traded population — his numbers measure a different population (all team-games, proxy lines) and cannot be mapped onto ours.
- His yardage "lines" are proxies (player's season-to-date average rounded down), by his own stated limitation, so the multipliers measure how legs move together, not mispricing against real prop lines.
- Two legs only; our combos run to 7.4 legs average, where a scalar lift per pair does not compose the way a copula does.

**The one borrowable method: game-environment stratification.** Before computing independence, he stratifies each leg's probability by pre-game environment (implied team total × no-vig win probability, up to 9 strata) so that "both legs likelier because the team is favored in a shootout" is not counted as correlation. His finding: stratification barely moved most pairs (the correlation is mostly in-game), but trimmed the TD pair 1.57 → 1.50. Our rho tables are measured on traded combos, where the requester *selected* the game environment — the Nov 10 audit established selection is exactly what makes our population toxic. A stratified re-measurement of our pair table (does rho survive within game-total/win-prob strata?) is a legitimate robustness check we have not run. It changes no number today; it belongs on the measurement backlog, not in the pricer.

**License:** MIT — code reuse would be permitted; there is nothing we need to reuse.

## 2. Donovan1019/kennys-sports-lab-mobile — SKIP

**What it is.** A personal research website: ~120 hand-rolled JS modules (NBA/NFL/NCAAB/NHL/UFC/WNBA props, parlays, simulators), 2,680 commits since Oct 20, 2026, a one-line README, and a `feed/` directory of odds snapshots in The Odds API's schema. No license file — no reuse rights.

**Its SGP method.** `nfl_sgp_joint_bootstrap.js` is a nonparametric paired bootstrap: it takes each leg's player's actual game logs (nflverse stats, 2025–2026 only), pairs legs by game ID, and resamples whole shared games to get a joint hit rate, preserving real game conditions without any copula or rho. As an estimator idea that is respectable. In practice it is unusable: the paired-sample floor is **5 games**, the window is two seasons of one player's logs, and the module itself returns `betting_eligible: false`, `validated_same_game: false`, and a limitations string saying it "does not establish forward-calibrated probabilities." The companion `kennys_sgp.js` is an audit UI whose entire output is "UNVERIFIED" — the author, to his credit, invents nothing anywhere in this repo.

**Verdict reasoning.** There is no data pipeline, model, or measurement here that beezy does not already do better (our settled-combo corpus is ~200k combos with measured rhos and CIs). The paired-bootstrap estimator is the kind of thing that only earns its keep with deep paired history, which this repo does not have. Nothing to take; the honesty is the only notable feature.

## 3. marcosantangelo77-sudo/Callisto, PR #24 — READ ONLY

**Context.** Callisto is a 931-commit personal autonomous-agent system (local Ollama models, an "Aluft Gianne Protocol," paper-trading signals). Buried in it is a real SGP/parlay scanner (`tools/sgp.py`, Gaussian copula + pairwise approximation). PR #24 is scoped to that subsystem; the PR description is unusually complete, and the merged tree confirms the described machinery exists (`tools/sgp_correlations.py` carries the provenance-tracked table and empirical-YAML override path on master).

**What the PR does.**
- A scheduled learning loop (hourly, 14-day lookback) refits correlation estimates from recent `game_results` + `player_stats` rows via Welford (online mean/covariance) into a `LearnedCorrelationStore` with per-sport metadata and symmetry checks.
- `get_correlation` consults the learned store behind **MIN_OBSERVATIONS and CI-width gates**, blended against the archetype table the way the existing Bayesian blend in `tools/correlation.py` works.
- Sport-specific prior fallbacks replace a flat 0.0 when a pair is missing from both table and store, and Prometheus counters record how often each source (learned/prior/fallback) served a lookup.
- 13 tests (fit on known inputs, symmetry, gates, fallback, YAML precedence); historical SGP math deliberately unchanged.

**Against our standard.** The seeded defaults in the table are *assumed constants* attributed to public research (NFL qb_pass_yds×wr_rec_yds 0.47, NBA player_pts×teammate_pts 0.15, NHL goalie_saves×opp_shots 0.80, etc.) — plausible, unmeasured against realized joints anywhere in evidence. The learned layer does not fix that: Welford over a **14-day** lookback of raw player stat lines yields a Pearson correlation of stat *volumes* on a handful of games per pair, not a correlation of leg outcomes against real lines, and no validation against realized joint hit rates is reported. Fourteen days is maybe 4–5 games for an NFL pair; the CI gates will (correctly) keep most pairs on priors, which means in practice the system mostly runs on the seeded constants. One design choice is the opposite of ours and worth naming: an unknown pair **returns 0.0 (independence) and logs** — fail-open. Our pricer fails closed, and the batch-1 write-up's author lost money learning why (silent independence fallback on uncovered legs).

**What is worth filing.** The *operational pattern*, not the numbers: a correlation store with (a) per-pair provenance (seeded vs measured vs learned, queryable per lookup), (b) sample-size/CI gates that decide whether a measured value may replace a prior, and (c) hit counters showing which source actually serves production lookups. Our rho table is static and hand-updated; if it ever becomes a living artifact (scheduled re-measurement on new settled combos), this is the right shape for the serving layer, with our measurement (settled combos, game-cluster CIs) behind it instead of a 14-day Welford window. No code reuse regardless — no license.

## 4. lladelfa/ParlayPal, `services/worker/parlaypal_worker/sgp.py` — SKIP

**Repo context.** Created Nov 9, 2026 — two days ago. 23 commits, 0 stars, and the tree still carries its AI scaffolding (`_bmad/`, `_bmad-output/`, `.agents/`, `AGENTS.md`). No license file visible in the root listing. This is a generated starter project, not a running system.

**The file, specifically.** Two paths:
1. **Primary: delegate to an external hosted SGP-pricing API** (`POST /v1/sgp/price` on a "ParlayAPI" base URL, bearer key), which returns the fair probability and a correlation audit. Whatever that service is, its correlation model is opaque and unauditable — functionally the same pattern as the FanDuel-SGP-endpoint oracle reviewed in batch 1, and strictly dominated for the same reason: we cannot see, validate, or reproduce the correlation inside it. (Note the naming collision: this is an SGP-pricing endpoint, not the odds feed beezy buys under the same name; nothing in the file shows odds coverage.)
2. **Fallback: a hardcoded heuristic matrix.** `estimate_pair_correlation` returns hand-set constants by market-key substring matching — NFL QB pass + receiver over/over = 0.48, under/under = 0.40, pass + rush = −0.15, opposing RBs = −0.25; NBA ast + pts = 0.35, pts + pts = −0.12, reb + reb = −0.18; everything else 0.00. These are assumed constants with a plausible story each and no measurement behind any of them.

**The math is also crude.** For each pair it computes the correct two-leg covariance term (rho × √(pa(1−pa) pb(1−pb))), then **averages** the deltas across pairs instead of composing them, adds the average to the independence product, and clamps the result below the smallest leg probability. For a 7-leg combo this is not an approximation of any joint distribution; it is a nudge. Notably the returned `sgp_decimal_odds` is just the product of the *offered* leg odds — the correlation work only decorates a "fair probability" field.

**Verdict.** Same failure shape as batch 1's SGP-oracle tool, plus assumed constants, plus two days old. Nothing to take. (To its credit, the fallback is at least fail-visible: responses are labeled `source="heuristic"` vs `"api"`.)

## 5. bgoldman22-code/RRMODEL — SKIP

**What it is.** Not a model repo in any reviewable sense: a 5,935-commit personal dump (created Aug 2025) whose default branch is named `main42`, which commits `node_modules/`, `.DS_Store`, files named `0` and `=`, temp files, logs, zips, and several hundred markdown documents — a large share of them AI-assistant status reports with titles like `ELITE_SYSTEM_COMPLETE.md`, `GPT_A_PLUS_UPGRADE_COMPLETE.md`, and `NBA_PRODUCTION_READY.md` (multiple, mutually contradictory "production ready" declarations). The actual README is a two-file depth-chart patch note from Sep 2025. No license.

**What it models.** Everything, diffusely: NFL (EPA-based, versions v2/v3/v4.1 in parallel directories), NBA props and totals (many versions), NHL, MLB, Bundesliga/EPL soccer, fantasy sit/start. There is no single artifact to evaluate: no canonical training script, no pinned dataset, no consolidated results table. Backtest claims live scattered across the status docs and cannot be tied to code or data.

**Backtest honesty.** The most informative documents are
...[truncated 5832 chars]