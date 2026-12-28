# Inventory: MOD-23 comb (CBB player props), 2026-12-27

## Query record

Repo searches (14), in order run (GitHub repo search ANDs terms; results through the shared cached helper):

| # | Query | Result |
|---|---|---|
| 1 | ncaab player props | 3 repos (Risky-Scout/NCAAB-Pricing-Model, jaack4/evbet, jasonostrander78/big-os-pro-picks) |
| 2 | college basketball player points | 1 repo, irrelevant (C coursework) |
| 3 | cbb player props | 1 repo (Risky-Scout/cbb-originator) |
| 4 | ncaab brier | none |
| 5 | college basketball brier | none |
| 6 | ncaab calibration | 1 (ChristianVerdin/ncaab-analytics-case-studies) |
| 7 | ncaab walk-forward | 1 (quadm-research/ncaab-model-validation) |
| 8 | college basketball minutes projection | none |
| 9 | ncaab rebounds model | none |
| 10 | college basketball player prop | 1 (fetchthebrand/ProfitPilot-Sports-AI) |
| 11 | ncaab player props log loss | none |
| 12 | ncaa player props calibration | 1 (LeSingh1/edge-ncaaf) |
| 13 | cbb rebounds model | 1 (notsolomonpark/CBB-Rebounds-Model-v1) |
| 14 | college basketball props | 2 (KevinAdkins/GroupiesBet, fetchthebrand/ProfitPilot-Sports-AI) |

Code searches (3):

| # | Query | Result |
|---|---|---|
| C1 | ncaab player props brier | ~20 hits, mostly dashboards and unrelated; led to Props-ai, ethanlee1276/App (docs/CBB_PARITY.md), Christbey/picksports |
| C2 | negative binomial college basketball points | noise (word lists, a basketball bibliography, juicedlines basketball README) |
| C3 | cbb minutes rates player props | noise (unrelated text files) |

## Repos inspected in depth (10)

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| Risky-Scout/cbb-originator | 0 | none | 2026-12-27 | Borrow ideas (peer) | CBB props with minutes, NegBin counts, joint sim, frozen lockbox, hash ledger; no market comparison; PTS bias RED in own registry; shadow only |
| quadm-research/ncaab-model-validation | 0 | MIT | 2026-08-05 | Method reference | Team margin walk-forward with clustered bootstrap; no props, no market |
| ChristianVerdin/ncaab-analytics-case-studies | 0 | MIT | 2026-11-10 | Method reference | Team-level; market beat a good ratings model by 0.0056 Brier; no props |
| ethanlee1276/App | 1 | none | 2026-12-28 (API) | Ideas only | Minutes-first projection and fitted variance law on CBB box scores; claims, self-baseline, in-sample constants |
| jaack4/evbet | 0 | MIT | 2026-12-02 | Reject | Infers true mean from sharp books (market is the model); no evaluation |
| notsolomonpark/CBB-Rebounds-Model-v1 | 0 | MIT | 2025-01-03 | Reject | 4 KB stub: README line plus app.R; double-Poisson ORB/DRB idea unevidenced |
| Risky-Scout/NCAAB-Pricing-Model | 0 | none | 2026-07-31 | Reject | Empty repository (409) |
| jasonostrander78/big-os-pro-picks | 0 | none | 2026-12-09 | Reject | OVER-only picks dashboard, no model or metrics |
| jayyjayyyy/Props-ai | 0 | none | 2026-12-27 | Reject | Market-priced prop board with rule gates; no evaluation numbers |
| Christbey/picksports | 0 | none | 2026-12-26 | Process idea only | Append-only prop grading receipts (PHP); not a model |

## Repos seen in results, not inspected (rejects by title/description)

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| LeSingh1/edge-ncaaf | 0 | MIT | 2026-06-07 | Reject | NCAAF (football), wrong sport |
| fetchthebrand/ProfitPilot-Sports-AI | 0 | none | 2026-12-06 | Reject | Multi-sport research dashboard, no evaluation vocabulary |
| KevinAdkins/GroupiesBet | 0 | none | 2025-12-06 | Reject | Discord bot, team and live props |
| swift816/C-Programming-Scoring-System | 0 | none | 2023-04-19 | Reject | College C coursework |
| big-main/chalkpicks-pro | n/a | n/a | n/a | Reject | Plan doc for a props engine, code hit only |
| cameronlaxton/SportsAssistantK7 | n/a | n/a | n/a | Reject | Simulation toolkit, code hit only, not CBB-specific |
| palsk1/poly-paper-bot, ai-automation-tools/edge-radar, JacobiusMakes/parlayapi-notebooks, grantalope/sharksnip-open-sports-mcp, sharadrpatel/paperedge, nickcall2003/Line-Logic, troxgb/-carolina-odds-edge, DanielTomaro13/sportsdata-agents, rp8g7mjrr5-design/pickslix | n/a | n/a | n/a | Reject | Odds-scanner, bot or assistant projects; code-search hits only, market-driven |
| cmohalloran11-cell/juicedlines, Anihs-Canvas/DEV-DOCs | n/a | n/a | n/a | Reject | Basketball hits from code search, not read, no evaluation signal |
| Remaining C1-C3 hits (unrelated text files and word lists) | n/a | n/a | n/a | Reject | Noise |
