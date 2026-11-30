# OSS Review — callancapitolo17/NFLWork (Nov 11, 2026)

Luc's question: "Anything good here?" Reviewed against beezy's stack, same standard as the two earlier batches today. Evidence from the repo itself (README, REVIEW.md, `Answer Keys/Tools.R`, `NFL Answer Key/All_Quarters_Backtest.R`, `props.R`, `parlay.R`, `hoop88_correlation/`), fetched Nov 11, 2026. Read-only; nothing cloned, author not contacted.

## Verdict: READ ONLY — one method worth filing, nothing to take for the NFL rebuild

| | |
|---|---|
| What it is | A real, actively maintained one-person betting operation (3,014 commits since Oct 2024, 1 star): offshore odds scrapers → DuckDB → R "Answer Key" pricing models → dashboards → automated placement and P&L/CLV tracking. NFL is one vertical of six-plus (CBB, MLB, CFB, EPL, March Madness, Kalshi bots). |
| Core NFL method | **Balanced historical matching.** No regression, no ML, no team ratings. |
| NFL player props | **None.** Its "props" are game/team counting stats (total TDs, FG attempts) read off the same matched sample. Zero player-level modeling. |
| Validation | Real backtest machinery (leave-one-out, log loss vs market, per-market calibration) but **no committed results anywhere**. The beat-the-market claim is unverifiable from the artifacts. |
| License | **None** (no LICENSE file; all rights reserved by default). Ideas only, no code reuse regardless. |

## What it actually does (NFL)

The pipeline (`Answer Keys/run.py nfl`): offshore scrapers (Wagerzon, Hoop88, BFA) plus The Odds API feed per-book DuckDBs; `NFLPrepare.R` builds a sharpness-weighted consensus (Pinnacle and Bookmaker weighted 1.1, others 1.0) and generates samples; `NFLCombine.R` prices markets off the samples and flags +EV bets at quarter-Kelly.

The model, in `Tools.R` (`run_answer_key_sample`, ~21k historical games, 1999–2019 betting history + 2020+ nflverse play-by-play):

1. **mean_match** — select ~5–10% of historical games whose spread/total means match the target game's consensus spread/total, distance-weighted by empirical dispersions.
2. **balance_sample** — swap games in and out until the sample's realized cover rate and over rate match the target game's own de-vigged consensus cover/over probabilities (tolerance ~0.2% of N, per a cited "Feustel" spec; Rcpp-accelerated, with a low-confidence flag when the sample collapses in a sparse region).
3. **Price everything empirically** — quarter/half moneylines (2-way and 3-way), spreads, totals, team totals, and game-level props are simple frequencies over the balanced sample of real games. Parlays (`parlay.R`) are priced by evaluating all legs jointly over the same sample, so correlation is inherent in actual joint outcomes; no copula, no independence assumption.

The structural fact that decides its value: **the sample is balanced to the market's own full-game prices, so the model cannot disagree with the market on the parent markets by construction.** Its only independent content is the conditional distribution of *derivatives* given the parents. That is a coherent niche: books typically derive quarter/half prices by formula from full-game lines, and this prices them from the empirical joint distribution instead. It is the same philosophical family as beezy's consensus-anchored pricing, arrived at independently.

Supporting pieces: probit (additive z-shift) de-vig for 2-way and 3-way markets in `Tools.R`; a fail-closed `.drop_past_games()` gate and a written incident ledger in `REVIEW.md` (a stale two-month-old slate reached the odds screen on 2026-09-01; timezone and canonical-name failures documented with dates). The self-review culture is genuinely good, the best documented in any repo reviewed today.

## Validation honesty, against beezy's bar

What exists: `All_Quarters_Backtest.R` runs leave-one-out over every game with derivative closing odds (a `nfl_derivative_closing_odds` table built from The Odds API historical endpoint), and reports, per market: model log loss vs de-vigged best-price book log loss, calibration error for both, and ROI under an EV>0 filter. That is the right scorecard, the same shape as beezy's (log loss vs market, calibration, ROI, per-market n).

What keeps it from counting as evidence:

1. **No results are committed.** The backtest prints to console; no output file, table, or CLV summary exists in the repo. There is no number to check.
2. **No temporal holdout.** The training pool is all of history (1999–2025) for every test game, including games played *after* the test game, and the dispersion parameters are computed on a table that includes the test games. Leave-one-out across time is milder leakage for a distribution-matching method than for a fitted model, but by beezy's standard (clean temporal holdout, the Nov 24 design) it does not pass.
3. **The benchmark is best-available price** (max odds across books, then de-vigged), which is the shopper's benchmark, not a single book's close; fair for ROI, slightly flattering as a log-loss opponent.

Net: an honest harness with no published output. It proves he measures the right things; it does not prove the derivative edge exists.

## What it has that beezy lacks

- **NFL derivative (quarter/half) pricing.** Beezy prices no NFL period markets at all. His empirical-joint method is the cheapest credible way to price them, and the historical derivative closing-odds archive (Odds API historical endpoint → DuckDB table) is a small, replicable dataset design.
- **Offshore book coverage** (Wagerzon, Hoop88, BFA, Bet105, Bookmaker) via hand-built scrapers. Beezy's consensus is built from ParlayAPI/BettingPros/BestBook; offshore derivative prices are a genuinely different price source. Not adoptable as code (unlicensed, account/cookie-based scraping, his books are his accounts), only as a coverage observation.
- **Nothing for player props.** No nflverse player-level pipeline beyond game PBP aggregates, no snap/opportunity data (no ff_opportunity), no inactives feed, no weather. Argon's D3 rebuild inputs (ff_opportunity, ESPN inactives, Open-Meteo) are absent in full.
- **Correlation:** the resampled-joint approach for game/period markets is elegant and already implicit in beezy's settled-combo rho measurement philosophy (measure joints from real outcomes, don't assume them). His other correlation tool, `hoop88_correlation/`, is the book-SGP-oracle pattern from batches 1 and 2 (Pikkit SGP prices treated as truth vs a book that multiplies legs independently) — dominated, not a measurement.

## Why not STEAL

The one candidate, the balanced-matching derivative pricer, is (a) unlicensed, (b) R/DuckDB code welded to his scraper estate and local paths, and (c) aimed at a surface beezy does not trade and Argon has not opened. The method itself is a paragraph, reimplementable from scratch in beezy's stack if the surface is ever opened; nothing needs to come from this repo to do it.

## Closing line for the NFL rebuild

**Nothing here changes Pack 4 D3 or the Nov 24, 2026 holdout plan.** D3 is a player-prop rebuild (opportunity-compound features, inactives, weather, market-anchored residuals) and NFLWork contains no player-prop modeling of any kind. The holdout's question — do the rebuilt hierarchical props beat the de-vigged market on a clean temporal split — is untouched by a market-anchored derivative sampler. One filing only: if NFL period derivatives are ever proposed as a new surface (they sit outside the killed full-game-lines vertical, since books price them by formula), the balanced-historical-matching method plus a derivative closing-odds archive is the design to start from, and his backtest scorecard is the grading template — with a temporal holdout substituted for his leave-one-out.
