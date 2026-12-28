# Inventory, MOD-30 comb (NHL player blocked shots), 2026-12-27

Helper: shared throttled cached GitHub helper (GET only). Stars and last push as returned by the helper on 2026-12-27/28.

## Query record

Repo searches (14 of 14 budget):
| # | Query | Results |
|--:|---|---|
| 1 | nhl blocked shots | 0 |
| 2 | nhl blocked shots prediction | 0 |
| 3 | nhl shot blocks model | 0 |
| 4 | nhl blocks brier | 0 |
| 5 | nhl blocked shots log loss | 0 |
| 6 | hockey blocked shots prop | 0 |
| 7 | nhl player props calibration | 1 (edge-nhl) |
| 8 | nhl props walk-forward | 1 (wbp318/cfb_soccer_nhl_2026_2027) |
| 9 | hockey blocked shots | 2 (Hockey-Shotblocks-Model-G598; danderfer/Comp_Sci_Sem_2, unrelated) |
| 10 | nhl player props | 20 |
| 11 | nhl blocks | 4 (all irrelevant except kellytodhunter/nhl-player-value) |
| 12 | nhl prop calibration | 1 (edge-nhl) |
| 13 | nhl poisson player | 1 (wbp318/cfb_soccer_nhl_2026_2027) |
| 14 | nhl props brier | 0 |

Code searches (4 of 4 budget):
| # | Query | Notes |
|--:|---|---|
| 1 | blocked_shots nhl poisson | 20 hits; surfaced nhl-betting-lab, Props-ai, SportsPredictor, betdesk and others |
| 2 | blocked shots negative binomial nhl | 20 hits; Props-ai-like and NB-shape repos |
| 3 | blocked shots nhl brier | 20 hits; surfaced micahp/legendarypicks, others |
| 4 | nhl blocks over under calibration | noise (word lists, papers); unusable |

Note: lmaynor/mlb-betting (our own repo) appeared in code searches 1 and 2; excluded.

## Repos inspected in depth (10) and light skim (1)

| Repo | Stars | License | Last push | Verdict | Reason |
|---|--:|---|---|---|---|
| cooperross399/nhl-betting-lab | 0 | none | 2026-12-27 | process borrow, no model borrow | Serious self-grading prop lab incl. blocked_shots; pre-registered forward test, matched placebo, retractions; claims only; no license |
| thomascp2/SportsPredictor | 1 | none ("Private Project") | 2026-08-08 | pass | Accuracy headline; own post-mortem refutes prior ML numbers; no blocks |
| LeSingh1/edge-nhl | 0 | MIT | 2026-06-07 | reject | Synthesized lines, 92% accuracy, no market baseline |
| FatFockFrank888/nhl-propsbot | 0 | none | 2026-12-05 | pass | SOG only; blends market into model (doctrine-incompatible); CLV tracked |
| eembach/nhl-prop-model-go | 0 | none | 2026-02-02 | pass | ZINB for blocks with arena bias, no results shown; MoneyPuck data (ruled out) |
| mgiancola9/nhl-props | 1 | none | 2026-09-11 | pass | XGBoost goals/assists/points/SOG, MoneyPuck (ruled out); no blocks |
| jayyjayyyy/Props-ai | 0 | none | 2026-12-27 | pass | App-first; NB shape script incl. blocked_shots; market-blended |
| dragonpharaoh7/Hockey-Shotblocks-Model-G598 | 0 | none | 2026-12-15 | reject | NCAA hockey, notebook groundwork, no model |
| micahp/legendarypicks | 2 | none | 2026-12-28 | pass | NHL game lines; good decision register; no blocks |
| jmattingly30/betdesk | 0 | none | 2026-12-28 | pass | Bet desk app; no blocks model in tree |
| 7dhbgcyzyc-cyber/propedge-model | 0 | none | 2026-12-27 | reject (light skim) | NBA/NFL dashboard, projections left blank |

## Other repos seen in search results, not inspected

| Repo | Stars | License | Last push | Verdict | Reason |
|---|--:|---|---|---|---|
| WFord26/BetTrack | 21 | MIT | 2026-09-17 | skip | MCP server for odds/props data; not a model |
| realMerijen777/nhl-player-props | 0 | none | 2026-12-27 | skip | No description or README read |
| eookodik/NHL-Player-Props | 0 | none | 2026-12-28 | skip | No description |
| Ecolwell99/NHL-Player-Props (+ -Tool, -Tool-DEV-) | 0 | none | 2026-05/10 | skip | No description |
| jviola1019/nhl-props | 0 | MIT | 2026-12-23 | skip | Live monitor UI (README one line) |
| nuahs3k/nhl-props-ai | 1 | none | 2025-10-09 | skip | Stale; SOG-flavored |
| tommyydeanss/gameday-edge | 0 | none | 2026-12-28 | skip | Edge board; no evidence shown |
| Niloc17/prop-scout | 0 | none | 2026-05-31 | skip | Multi-sport props app |
| Kalaganoff/Nhl-props-beta | 0 | none | 2026-01-12 | skip | Manual projection app |
| areeshprabhu/prop-tracker-showcase | 0 | none | 2026-12-21 | skip | Showcase app |
| proplineapi/propline-python | 1 | MIT | 2026-12-26 | skip | SDK for a props odds API |
| slamfuture17-pixel/edgeline-fair | 0 | none | 2026-10-04 | skip | AI picks PWA |
| Blackeinsteinine/simforge-dfs | 0 | none | 2026-12-23 | skip | DFS app |
| wbp318/cfb_soccer_nhl_2026_2027 | 0 | NOASSERTION | 2026-10-04 | skip | CFB/soccer/NHL mixed |
| kellytodhunter/nhl-player-value | 1 | none | 2026-07-08 | skip | Salary value analysis (points, blocks, saves per $1M); no model |
| tommyfeeley/njd-higher-or-lower | 0 | none | 2025-08-25 | skip | Game |
| danderfer/Comp_Sci_Sem_2 | 242 | none | 2023-04-03 | skip | Unrelated (bee script) |
| cyril0124/NHL2, azariel/NHLBoardsAdsBlock | 2, 1 | none, GPL-3.0 | 2024 | skip | Unrelated (cache RTL, stream ad blocker) |
| Code-search names not opened: rikko1012/grader, anthony-mccrovitz/Overlay, FHFHockey-dev/fhfhockey.com, Clownworldenjoyer76/test_repo, lucasbhatia/SlipEdge, bgoldman22-code/RRMODEL, ehlersio/eyewall-pipeline, Eric-DuBose/fineprintsports, mytesting254/WNBAStats, NamanVasani/National-Hockey-League, tjolmo/bardown-iq, sportsdataverse/sportsdataverse-py | n/a | n/a | n/a | not inspected | Depth budget; appeared for general NHL modeling terms, none surfaced as blocks-specific |
