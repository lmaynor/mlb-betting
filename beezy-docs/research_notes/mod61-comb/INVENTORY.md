# Inventory, MOD-61 comb (2026-12-27)

Via the shared throttled helper (`comb_gh.py`). Stars, license and push dates are the API values at read time. "None" license means default copyright, ideas only.

## Query record

Repo searches (14, the full budget):

1. nfl rushing attempts model: 2+ repos (AdityaPGuru/nfl-projections, gtpash/mix-data-nfl-rush)
2. nfl receptions prediction: 1 repo (bernpb/Fantasy_Football_Prediction)
3. nfl player props brier: 0
4. nfl props log loss: 0
5. nfl receptions calibration: 0
6. nfl carries prediction: 1 repo (brianwright2/NFL_score_prediction)
7. nfl rushing props walk-forward: 0
8. nfl receiving props model: 1 repo (kingyoyo/nfl-prop)
9. nfl targets share model: 1 repo (nikhilchandrashaker/NFL_CPR)
10. nfl prop bets CLV: 1 repo (hudsondavis13/hjd-predictor)
11. nfl negative binomial props: 0
12. nfl snap share projection: 0
13. nfl player props machine learning: 4 repos (already seen)
14. nfl player props prediction: 14 repos (the productive query)

Code searches:

1. rushing_attempts nfl brier: hits in thizzmasta510/nfl-prop-app, Mustafa-ibrar-prog/model-room, Chrishamie141/nbastat, jmjohnson3/jmjohnson3, sportsdataverse/sportsdataverse-py
2. receptions negative binomial nfl: hits in bgoldman22-code/RRMODEL, NickAltstein/Propstein (generated pages), iamjpescobar/honestygfymodel, capturedeveloper/tradedesk
3. target_share log_loss nfl: file hits in sportsdataverse/sportsdataverse-py, travist6983/proplab, dmboynton56/sports-edge (anytime TD metrics), iamjpescobar/honestygfymodel, Chrishamie141/nbastat, niksmdmarketing/NFLFutures, Cbosugobux/NFL_Props, bgoldman22-code/RRMODEL, seidcubro/priorline (training/eval.py), jgmotta731/NFL_Stat_Pred, AllanWessels/NFL, austi20/nfl-prop-predictor, Brandon-Kimberly/any-given-stat. None opened; names only.
4. nfl player props calibration walk-forward: submitted but never returned while this worker was writing (helper queued behind other workers); treated as not run, no result.

Unread code-search hits worth a later look if the lane reopens: seidcubro/priorline (training/eval.py) and austi20/nfl-prop-predictor (VERSIONS.md).

## Repos inspected in depth (10)

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| Mustafa-ibrar-prog/model-room | 1 | none | 2026-12-28 | Ideas only (B1, B3) | Closest architecture; frozen 2023-25 test; baseline is recent hit rate, no market price; failed opportunity candidate published |
| MirageGiri/SportsProps | 2 | none | 2026-08-26 | Ideas only (B3) | Walk-forward PIT and coverage per season; game model reads the spread (blend_market.py); no prop market grade |
| AdityaPGuru/nfl-projections | 0 | none | 2026-11-13 | Method only (B2) | Noise-ceiling check; Vegas spread/total as inputs (incompatible); no carries, TE receptions only |
| rahulrajadm/nfl-bet | 0 | MIT | 2026-09-10 | Pass | No metrics seen; Poisson receptions; live-odds edge |
| thizzmasta510/nfl-prop-app | 0 | NOASSERTION | 2026-12-28 | Pass (not fully read) | Spreadsheet port and CLV tracker; backtest files unread |
| hudsondavis13/hjd-predictor | 0 | none | 2026-12-03 | Pass | Honest game-level Elo vs closing line; no props graded |
| bernpb/Fantasy_Football_Prediction | 1 | MIT | 2021-12-14 | Pass | Bootcamp fantasy SVR, no market comparison |
| kingyoyo/nfl-prop | 0 | none | 2025-05-12 | Reject | Empty repo |
| zkaner/nfl-intel | 0 | MIT | 2025-10-07 | Reject | Only LICENSE and one-line README |
| vemana05/sports-prop-prediction-engine | 1 | none | 2026-11-13 | Undetermined | README 404; tree shows market-comparison modules; unread |

## Repos seen only (search or code hit, not inspected)

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| gtpash/mix-data-nfl-rush | 0 | none | 2020-01-21 | Reject | Rush-success classification, not attempts count |
| brianwright2/NFL_score_prediction | 0 | none | 2018-12-14 | Reject | Course project, game score |
| nikhilchandrashaker/NFL_CPR | 0 | none | 2026-11-01 | Reject | Catch point rate for QBs, passing |
| dylanrivas505/CS491-nfl-player-prop-prediction | 0 | none | 2025-12-03 | Reject | Class project, RL |
| KevinBrumaghin/HitRateBets | 0 | none | 2026-01-02 | Reject | Hit-rate site |
| diegovizc05/AceParlayAssistant | 0 | none | 2026-12-08 | Reject | App, no evaluation seen in description |
| buildingbridgeskj-cyber/dion-nfl-picks | 0 | none | 2026-11-01 | Reject | Picks dump |
| hatpat10/__nfl-betting-model-v1 | 1 | none | 2025-10-29 | Reject | Description only; no evaluation signal |
| slamfuture17-pixel/edgeline-fair | 0 | none | 2026-10-04 | Reject | Multi-sport PWA product |
| wolffx242/WolfSportsAI | 0 | none | 2026-09-09 | Reject | Odds platform |
| justinj8/ai_football_predictor | 0 | none | 2026-05-12 | Reject | Recommender, no evaluation signal |
| JeremyHam/sports-predict | 1 | MIT | 2026-08-17 | Reject | Generic ML project |
| Chrishamie141/nbastat | - | - | - | Not inspected | Code-search hit on NFL prop research files; NBA-named repo; candidate for a later look |
| jmjohnson3/jmjohnson3 | - | - | - | Not inspected | Single script NFL_SPORTSBETTING.py |
| bgoldman22-code/RRMODEL | - | - | - | Not inspected | Receiving "elite engine" pricing files; candidate for a later look |
| NickAltstein/Propstein | - | - | - | Not inspected | Generated per-player receptions pages |
| iamjpescobar/honestygfymodel | - | - | - | Not inspected | nfl_prop_odds.py |
| capturedeveloper/tradedesk | - | - | - | Not inspected | sim.js hit, unrelated |
| sportsdataverse/sportsdataverse-py | - | - | - | Reject | Data library changelog hit |
