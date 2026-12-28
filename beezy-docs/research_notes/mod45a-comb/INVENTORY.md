# INVENTORY - MOD-45a comb (2026-12-27)

All searches ran through the shared throttled GitHub helper (repo search returns the top 20 by GitHub's own ranking; stars, license (API SPDX field) and last push as reported). "Depth" = inspected in depth (see REPORT.md). "Desc only" = judged from the one-line description and not opened. Some "pushed" dates read 2026-12-28, one day past today's date on my clock (API in UTC); treated as same-day activity.

## Query record

Repo searches (12 of 14 budget):
1. `anytime touchdown brier` - 0 results
2. `anytime td prediction` - 2 results
3. `nfl touchdown scorer model` - 1 result
4. `nfl anytime touchdown` - 4 results
5. `nfl player props model` - 20 results (top-20 cap)
6. `prop odds outlier` - 0 results
7. `line shopping` - 20 results, essentially all LINE-messenger / e-commerce noise; one betting repo
8. `nfl touchdown log loss` - 0 results
9. `devig consensus` - 1 result (soccer)
10. `closing line value nfl` - 1 result
11. `sportsbook odds discrepancy` - 6 results
12. `prop line mispricing` - 1 result

Code searches (2 of 4 budget):
1. `anytime_td brier` - 10 results (listed below)
2. `median implied probability books` - 10 results, all unrelated noise (options-implied probability, NLP tools, dotfiles); nothing relevant

Non-search reads: repo metadata on 13 repos; README text on 9; file trees on 5 (CHZN1, td-edge-analytics, nishmeh, TransferSportal, closingline); files: CHZN1 `grading/grade_predictions.py` (head), TransferSportal `ceo/CLV_LOG.md` (head), wubrg/fantasy_sports `edge/model/analysis/td_split_gate.py` (head), benyetra/YetAI `backend/docs/NFL_ANYTIME_TD.md` (head), seidcubro/priorline README (extended) and `docs/MODEL.md` (head).

## Repos inspected in depth

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| anthonygombos7-stack/NFL-TD-Model | 0 | NOASSERTION | 2026-12-28 | Process borrow (B1, B3); not a model | Vegas implied points as a feature; tracked record with closing price and paper rows; threshold moved mid-season; claims unverified |
| TransferSportal/TransferSportal | 0 | none | 2026-12-28 | Pass | README 404; weekly-lock claim only; no market evaluation seen; multi-sport tout-style |
| CHZN1/nfl-anytime-td-model | 0 | MIT | 2026-10-03 | Pass | Clean holdout discipline, but ROC/PR-AUC only, no log loss, no market baseline |
| seidcubro/priorline | 2 | NOASSERTION | 2026-12-27 | Process borrow (B4, B5); not a model | Self-critical record, freshness audit, SE-gated challenger rule; market enters price calibration |
| zacarywebb/nfl-betting-model | 0 | MIT | 2026-09-18 | Pass (pointer to MOD-45 comb) | Yardage props, market-anchored sim, calibration gating; not ATTD |
| GinoMariello/nfl-prop-model | 0 | NOASSERTION (README: PolyForm Noncommercial) | 2026-12-03 | Pass | Yardage/reception props; two-week forward sample; ideas only |
| chrisx262/closingline | 1 | none | 2026-12-28 | Process borrow (B2, B6); no model | CLV leaderboard harness; immutability and live/backtest separation rules |
| nishmeh/nfl-touchdown-prediction-ml | 1 | none by API (README: MIT) | 2026-01-10 | Reject | Scaffold; prediction-market features; "expected accuracy" with no evaluation |
| mleopold2/td-edge-analytics | 0 | none | 2026-12-23 | Reject | Two-line README, three files |
| wubrg/fantasy_sports | 2 | none | 2026-12-28 | Pass (pointer to MOD-45 comb) | Documents combined ATTD resolution problem (zeros ~72%) and rush/rec split test; verdict section not read |

## Repos seen but not opened (desc only)

From `nfl anytime touchdown` / `nfl touchdown scorer model`:
- RyanSavoia/NFL-anytime-TD-team-analysis, 0 stars, none, 2025-10-02: team TD projections; desc only; stale.

From `nfl player props model` (top 20):
- kylewish19/wshl-x-nfl-player-props-model, 0, none, 2026-12-28: desc only; no evaluation signal in description
- coverend401/NFL-player-props-model, 0, none, 2026-12-28: desc only
- AndrewAOh/nfl-prop-model, 0, none, 2026-10-22: "player prop modeling and evaluation"; desc only; worth a look in the MOD-45 or props combs
- Algovisiontrading/nfl-props-ev, 0, none, 2026-11-14: EV dashboard, "model estimates, not bets"; desc only
- tylerippolito1104/nfl-prop-model, 0, none, 2026-10-07: R; desc only
- Nicowirz/nfl-props, 1, none, 2026-09-25: desc only
- LeSingh1/edge-nfl, 1, MIT, 2026-06-07: isotonic calibration + EV; desc only; stale
- KevinBrumaghin/HitRateBets, 0, none, 2026-01-02: desc only; hit-rate framing
- tecmosuperhawk/twin-parlay-football-ratings, 0, MIT, 2026-11-25: CFB projections + NFL props; desc only
- hatpat10/__nfl-betting-model-v1, 1, none, 2025-10-29: desc only; stale
- 7dhbgcyzyc-cyber/propedge-model, 0, none, 2026-12-27: NBA/NFL/NHL projections dashboard; desc only
- gsterk23/nfl-prop-predictor, 0, none, 2026-06-17: XGBoost + normal distribution; desc only
- notsmrt/NFL-prop-model, 0, none, 2026-11-16: desc only
- khadile/key-number, 0, none, 2026-12-27: game lines, props, live; desc only
- gridiron-numbers/gridiron-numbers.github.io, 0, none, 2026-12-28: dashboard with prop results; desc only
- ZekeRomero/SPORTSEDGEPRO, 0, none, 2026-12-19: rule-based confidence model; reject on description (not a probability model)
- maxlakin2003/nflinjuriesproject, 0, none, 2026-09-16: injury-aware props pipeline, XGBoost delta-from-baseline; desc only; relevant to the injury-screen lane, not opened

From `closing line value nfl` / `sportsbook odds discrepancy` / `prop line mispricing` / `devig consensus`:
- elthinshorde6389/betflow-sports-betting-signals, 67, NOASSERTION, 2026-12-27: signals product; reject on description (tout)
- andrewkorot/sports-odds-discrepancy-alert-scanner, 1, none, 2026-08-06: Kalshi vs Polymarket asks scanner; not NFL props books; desc only
- Tsilis13/odds-scrape-and-compare, 0, none, 2026-09-27: basketball prop scraping/comparison; scrapers raise ToS questions we do not need; desc only
- B00m3r0302/ArbitrageEdge, 0, MIT, 2026-06-23: arbitrage finder; not the card's mechanism; desc only
- cmui4/EdgeFinder, 0, none, 2026-03-06: NBA moneyline comparison; desc only
- robgoldstein13/splitline-app, 0, none, 2026-12-03: odds comparison tool; desc only
- andreweyang18/trapbet, 0, none, 2026-11-02: DFS lines vs a "fair line"; desc only
- lawoflarge/soccer-odds-2026, 0, none, 2026-12-27: devig + Poisson market-consensus soccer; not NFL; market as the model; reject

From `line shopping`: lgrossman105/final-project-sports-betting-line-shopper (2 stars, none, 2025-12-20, a class project; desc only). The other 19 results were unrelated (LINE messenger, e-commerce, cooking CLIs) and are not listed.

From code search `anytime_td brier` (repo and path only; none opened except where noted above):
- flychico/lydiaslab: scripts/grade-nfl-props.js
- Alphakiller1/nfl-model: research/props_model/compare.py (metadata read: 1 star, none, 2026-12-07; "market-anchored NFL forecasts with an explicit promotion/authority gate"; market-anchored, doctrine-incompatible as a model; the promotion-gate idea is worth a look in the MOD-45 comb)
- ethanlee1276/App: engine/calibrate.py, engine/cfbtdfit.py, web/js/simgame.js
- joeyhoworkojr-del/B.A.F..D.G: backend/tools/backtest.py
- wubrg/fantasy_sports: edge/model/analysis/td_split_gate.py (opened, see above)
- benyetra/YetAI: backend/docs/NFL_ANYTIME_TD.md (opened head: hierarchical lambda to Poisson, NegBin for RBs, nflverse features, game-line implied totals as an input, availability multipliers; 1 star, none, 2026-12-20; a doc-level read, no evaluation seen; market as an input)
- kevk2005/nflsim: nfl-sim/src/nflsim/backtest.py
- dkaps6/imtiredofthis: scripts/validate_anytime_td_model_status_v1.py (metadata: 1 star, none, 2026-12-28)

## Notes for a future sweep

- The ATTD field is under four months old; re-sweep in the offseason and early next season.
- Untested leads: AndrewAOh/nfl-prop-model, maxlakin2003/nflinjuriesproject, Alphakiller1/nfl-model, dkaps6/imtiredofthis (validate_anytime_td_model_status script), ethanlee1276/App (calibrate.py).
- Second code search returned only noise; code search for the cross-book median mechanism found no public implementation.
