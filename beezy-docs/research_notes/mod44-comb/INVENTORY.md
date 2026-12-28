# Inventory: MOD-44 comb (NHL player power-play points), 2026-12-27

Read-only through the shared throttled helper (comb_gh.py). No clone, no code run, no owner contact. Stars, license (API field), and last-push are as the API reported on 2026-12-27.

## Query record

Repo searches (14 of 14 budget):

| # | Query | Result |
|---|---|---|
| 1 | nhl power play points | 1 repo (vineetsagar23/Game-On-NHL-Players-Stats-Dashboard) |
| 2 | nhl powerplay points prediction | empty |
| 3 | nhl player props brier | empty |
| 4 | nhl player props calibration | LeSingh1/edge-nhl |
| 5 | nhl points model walk-forward | empty |
| 6 | nhl negative binomial player | empty |
| 7 | nhl player props model | LeSingh1/edge-nhl, mgiancola9/nhl-props, 7dhbgcyzyc-cyber/propedge-model, eembach/nhl-prop-model-go, api-evangelist/wager-api |
| 8 | nhl points prop | Kalaganoff/Nhl-props-beta |
| 9 | nhl power play model | BenettDervishaj22/NHL-Power-Play-Goals-Project, TproProgramming/NHL_Powerplay_Betting_Model, hatchey/NHL-Big-Data-Cup-2026, tarapanic/NHL-live-win-probability-simulator, TrentRice/pwhl-breakeven-breakaway |
| 10 | hockey player props prediction | empty |
| 11 | nhl skater points prediction | empty |
| 12 | nhl props clv | nicrocc6/NHL-SOG-Model |
| 13 | hockey points poisson | empty |
| 14 | nhl player points log loss | empty |

Code searches (4 of 4 budget; 2 returned, 2 refused by rate limit):

| # | Query | Result |
|---|---|---|
| C1 | power_play_points nhl | sportsdataverse wrappers and docs, forfexes/prop-hunter (two NHL files); no model |
| C2 | powerplay points negative binomial | unrelated noise (mamedev, tidy-tuesday hockey-goals, ftc-pitstop, griffinmacnaughtan/powerplai PROMPT.md, others) |
| C3 | nhl points over under brier | HTTP 429, no result |
| C4 | nhl ppp prop | HTTP 429, no result |

Further calls: metadata, README, and tree reads for the nine repos below; one results file (nicrocc6 `results/SUMMARY.md`); metadata and README for griffinmacnaughtan/powerplai.

## Repos seen

| Repo | Stars | License (API) | Last push | Depth | Verdict and reason |
|---|---|---|---|---|---|
| nicrocc6/NHL-SOG-Model | 0 | none | 2026-12-27 | in depth | Process borrow. SOG, not PPP. Walk-forward backtest vs naive and structural baselines, forward graded vs FanDuel closing no-vig with CLV, pre-registered keep-or-kill rule; its own scorecard shows a log-loss tie with the closing line. Pick rule blends with market (doctrine flag). Unlicensed, ideas only. |
| TproProgramming/NHL_Powerplay_Betting_Model | 0 | none | 2026-03-02 | in depth | Team PP goals Poisson CLI (opponent penalties per 60 x blended PP%/PK-fail). No evaluation. Naive baseline idea only. |
| eembach/nhl-prop-model-go | 0 | none (README says MIT, no LICENSE file in tree) | 2026-02-02 | in depth | Heuristic stack with a PP Points scenario and guardrails; no reported results; uses MoneyPuck (ruled out for us). Pass. |
| mgiancola9/nhl-props | 1 | none | 2026-09-11 | in depth | Warehouse plus calibrated XGBoost incl. has_point, Kalshi/Polymarket EV; README shows no results; MoneyPuck. Pass. |
| LeSingh1/edge-nhl | 0 | MIT | 2026-06-07 | in depth | Metrics (92.3% accuracy, Brier 0.060) computed on 15.2M synthesized lines from the same game logs; flattering by construction; nothing to adapt. Pass. |
| BenettDervishaj22/NHL-Power-Play-Goals-Project | 1 | none | 2025-12-08 | in depth | Class project, partial 2023-24 season, shot-level PP goal classification, figures only. Pass. |
| hatchey/NHL-Big-Data-Cup-2026 | 1 | none | 2026-04-03 | in depth | PP tactics via Markov chains on tracking data; no betting; data we do not have. Pass. |
| forfexes/prop-hunter | 0 | none | 2026-12-28 (API) | in depth | Multi-sport price-consensus pick pipeline; market-derived probabilities (doctrine reject); no evaluation. Pass. |
| 7dhbgcyzyc-cyber/propedge-model | 0 | none | 2026-12-27 | in depth | Feed dashboard, empty projections file, states it is not a validated model. Pass. |
| griffinmacnaughtan/powerplai | 0 | none (README badge says MIT; API null) | 2026-10-06 | README only | LLM-copilot platform with a 6-factor weighted scoring model, MoneyPuck data; no betting evaluation. Reject. |
| Kalaganoff/Nhl-props-beta | 0 | none | 2026-01-12 | metadata | French-language manual projection app; no evaluation signal in description. Reject on description. |
| vineetsagar23/Game-On-NHL-Players-Stats-Dashboard | 1 | none | 2023-03-18 | metadata | Power BI stats dashboard; stale. Reject. |
| tarapanic/NHL-live-win-probability-simulator | 0 | none | 2026-03-15 | metadata | Live win-probability simulator; not a prop or PP model. Reject. |
| TrentRice/pwhl-breakeven-breakaway | 0 | MIT | 2026-11-29 | metadata | PWHL overtime-rule decision model; wrong league and question. Reject. |
| api-evangelist/wager-api | 0 | none | 2026-11-01 | metadata | Third-party API profile; not a model. Reject. |
| sportsdataverse/fastRhockey, sportsdataverse-py, sportsdataverse-js | n/a | not checked | n/a | code-search hits only | Data wrappers (NHL API player logs, PP point fields); a data-source pointer, not a model; not graded. |
| jhrcook/tidy-tuesday, nesetkab/ftc-pitstop, mamedev/*, and other C2 noise | n/a | n/a | n/a | code-search hits only | Unrelated to the market. |

## Observations for future sweeps

- The word set that actually finds NHL prop repos is "nhl player props model" and "nhl props clv"; the market name "power play points" finds almost nothing. A future sweep should lead with those two and add "special teams" or "PP1" variants, plus retry the two rate-limited code searches.
- Two of the NHL prop repos depend on MoneyPuck data; the nicrocc6 README says it dropped MoneyPuck because MoneyPuck asks regular users to hold a license, which matches our own ruling.
