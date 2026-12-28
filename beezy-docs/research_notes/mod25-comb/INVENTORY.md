# Inventory - MOD-25 comb (mod-cbb-props-v2), 2026-12-27

Read-only, through the shared throttled helper. Stars, license (API field; null = none = default copyright) and last push are as returned at comb time. Owners not contacted.

## Query record

Repo searches (13 of 14 budget):
1. "ncaab player props" -> Risky-Scout/NCAAB-Pricing-Model, jaack4/evbet, jasonostrander78/big-os-pro-picks
2. "college basketball player props" -> fetchthebrand/ProfitPilot-Sports-AI
3. "ncaab rebounds model" -> none
4. "cbb player points model" -> none
5. "college basketball brier calibration" -> none
6. "ncaab prop walk-forward" -> none
7. "ncaab log loss" -> none
8. "college basketball over under props" -> none
9. "ncaa player prop prediction" -> BelNaruto/basketball-api-nba
10. "cbb betting lab" -> cooperross399/cbb-betting-lab, cooperross399/betting-lab-shared
11. "ncaab player model" -> Risky-Scout/NCAAB-Pricing-Model
12. "college basketball projections" -> octonion/basketball-m, siddharth-kumar94/NCAA_basketball_projections, adamking103/HerfLabSimulator, steele-bo/ncaa-basketball-rankings, ethanlhodges/hodges-index, timurd01-alt/Matchday, nbetts2020/UCSD-MBB-PROJECTIONS, cdav23/bracket-watch-data, comceleney/fantasy-models (list truncated by the helper's output limit after the ninth)
13. "hoopr player minutes model" -> none

Code searches (3 of 4 budget):
1. "ncaab player props brier" -> big-main/chalkpicks-pro, cameronlaxton/SportsAssistantK7, Christbey/picksports, palsk1/poly-paper-bot, ai-automation-tools/edge-radar, JacobiusMakes/parlayapi-notebooks, grantalope/sharksnip-open-sports-mcp, sharadrpatel/paperedge, jayyjayyyy/Props-ai, ethanlee1276/App, nickcall2003/Line-Logic, troxgb/-carolina-odds-edge, DanielTomaro13/sportsdata-agents, rp8g7mjrr5-design/pickslix, and noise hits (tech234a/annotation-urls, AndrewSB/TwitterPMI, unimaginative-artist/SOMA, Risky-Scout/Risky-Scout.github.io)
2. "college basketball player prop walk-forward" -> cmohalloran11-cell/juicedlines, ethanlee1276/App, cooperross399/cbb-betting-lab, sportsdataverse/sportsdataverse-py
3. "player_rebounds ncaab de-vig" -> none

Note: the market's own vocabulary "ncaab" and "cbb" is also an abbreviation owned by other repos; the long form "college basketball" surfaced mostly team-rating sites.

## Repos seen

| Repo | Stars | License | Last push | Depth | Verdict | Reason |
|---|---|---|---|---|---|---|
| cooperross399/cbb-betting-lab | 0 | none | 2026-12-28 | CLAUDE.md, docs listing, status and claim docs, 2 docstrings, one results report | BORROW process, no model | Same architecture as ours; reports its model loses to de-vigged price (2024 only); strong harness discipline; no license, ideas only |
| ethanlee1276/App | 1 | none | 2026-12-28 | CBB_LAB, CBB_PARITY, METHODS, AUDIT docs (partial) | BORROW ideas (B6, B7, B8) | Real CBB lab on 5 seasons, but synthetic lines, no market comparison, level excluded, market blended downstream; no license |
| cmohalloran11-cell/juicedlines | 0 | none | 2026-12-28 | basketball README | PASS | WNBA/Summer League core; no college; no market comparison |
| jaack4/evbet | 0 | MIT | 2026-12-02 | README | PASS | Probability built from devigged sharp books (market input); no evaluation shown |
| big-main/chalkpicks-pro | 2 | MIT | 2026-12-28 | plan doc | REJECT | Own plan says the prop parser returns generated props; no CBB props |
| Risky-Scout/NCAAB-Pricing-Model | 0 | none | 2026-07-31 | metadata (size 0), README 404 | REJECT | Empty repo, description only |
| jayyjayyyy/Props-ai | 0 | none | 2026-12-27 | README | PASS | Consumer app with five gates; no CBB props evaluation seen |
| Christbey/picksports | 0 | none | 2026-12-26 | README | PASS | Laravel app; no CBB props evaluation seen |
| nbetts2020/UCSD-MBB-PROJECTIONS | 0 | none | 2024-06-07 | README | REJECT | Season-to-season stat line neural nets; no game props, no market |
| steele-bo/ncaa-basketball-rankings | 0 | none | 2026-12-27 | README | REJECT | Team ratings and a tracked pick record; no props |
| fetchthebrand/ProfitPilot-Sports-AI | 0 | none | 2026-12-06 | README | REJECT | Multi-sport dashboard, one-line README, no evaluation |
| jasonostrander78/big-os-pro-picks | 0 | none | 2026-12-09 | README 404 | REJECT | OVER-only picks dashboard per description; nothing to read |
| BelNaruto/basketball-api-nba | 1 | MIT | 2026-10-16 | metadata | REJECT | Data API wrapper; no model |
| cooperross399/betting-lab-shared | 0 | none | 2026-12-10 | metadata | REJECT | Shared page files and logos for the labs |
| octonion/basketball-m | 35 | none | 2023-03-15 | metadata | REJECT | Team power rankings, stale (2023) |
| siddharth-kumar94/NCAA_basketball_projections | 0 | none | 2019-09-30 | metadata | REJECT | NBA-translation player ratings, stale |
| adamking103/HerfLabSimulator | 0 | none | 2026-01-13 | metadata | REJECT | Team-level simulator |
| ethanlhodges/hodges-index | 0 | none | 2026-12-27 | metadata | REJECT | Team tempo-free ratings |
| timurd01-alt/Matchday | 0 | NOASSERTION | 2026-12-28 | metadata | REJECT | Personal ratings hub |
| cdav23/bracket-watch-data | 0 | none | 2026-12-28 | metadata | REJECT | Bracket data feed |
| comceleney/fantasy-models | 1 | n/a | n/a | not opened | REJECT | Fantasy models, off topic by name |
| sportsdataverse/sportsdataverse-py | n/a | n/a | n/a | code-hit only | NOTE | Data library (hoopR family); relevant only as a data source, not a model |
| cameronlaxton/SportsAssistantK7, palsk1/poly-paper-bot, ai-automation-tools/edge-radar, JacobiusMakes/parlayapi-notebooks, grantalope/sharksnip-open-sports-mcp, sharadrpatel/paperedge, nickcall2003/Line-Logic, troxgb/-carolina-odds-edge, DanielTomaro13/sportsdata-agents, rp8g7mjrr5-design/pickslix | n/a | n/a | n/a | code-hit only, not opened | NOT INSPECTED | Generic prop apps or notebooks surfaced by a metric word; no CBB props evaluation evident from the path alone |

## Evidence handles for the two repos graded in depth

- cooperross399/cbb-betting-lab: `CLAUDE.md`; `docs/project_status.md`; `docs/what_we_can_and_cannot_claim.md`; `data/outputs/cbb_prop_grading.md`; `src/cbb_betting_lab/reports/prop_grading.py`; `src/cbb_betting_lab/models/player_rates.py`. No README (404), no license file.
- ethanlee1276/App: `docs/CBB_LAB.md`, `docs/CBB_PARITY.md`, `docs/METHODS_2026-12.md`, `docs/AUDIT_2026-12_REPORT.md`; README. No LICENSE (404).
