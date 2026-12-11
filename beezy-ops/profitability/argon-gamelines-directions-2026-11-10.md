# Argon direction consult: GAME LINES (Nov 10, 2026, Argon High, Beezy fyi notebook)

Source packet: ~/workspace/beezy/profitability/pack-2-gamelines.md
Session: New chat in "Beezy.FYI" notebook, mode confirmed "Argon High", signed in as Luc Maynor. No usage limit hit. Chat: gemini.google.com/app/1eb601584def0c99

## Headline ruling
All standalone closing-line game-line betting across NBA, NFL, and NHL is halted. Large model-vs-market disagreements reflect model noise, not edge. Only three workstreams remain: NHL early-market opening movement, an offline NFL totals bug repair, and a mandatory pre-2027 MLB closing-line audit.

## Directions

Direction 1: Universal disagreement-gate removal and NBA game-line shutdown
- NBA game lines: clean stop, NO forward test. Pre-registered eval: 0 of 15 cells positive, n=2,416-2,641 per market held-out 2024-25 + 2025-26, best cell total/SD gate -0.0176 log-loss gain, 95% upper bound +0.0006 below +0.001 break-even. A +3% ROI forward test would need 16-67 seasons.
- Step 1: Keep NBA game-line systems permanently blocked in ev/daily_card.py, clamp blend weights to zero across all runners.
- Step 2: Delete EDGE and COMBO gates from mlb_core/eval/gating.py, prohibit positive scoring on raw model-vs-market divergence. EDGE degraded NBA to -0.0668 ML / -0.0955 spread / -0.1034 total.
- Step 3: Future offline gating only via SD rating-uncertainty gate paired with market-anchored logit shrinkage.

Direction 2: NHL early-market open-to-close CLV logger and calibration gate
- NHL closing lines: lost all 21 season x market cells, ML -0.0284 (z -8.6), puck line -0.0315 (z -10.0), total -0.0178 (z -6.9), n~6,394-6,740, blend c within 1.3 se of 0.
- Opening lead: engine lean predicts same-book open-to-close movement, CLV vs blind +0.88% ML (z +10.7), +0.51% puck line (z +6.6), +0.56% total (z +7.8), but historical opening ROI -1.6% to -3.5%, sub-1% movement cannot clear vig alone. Viable only with calibrated lean confirming early soft-book / exchange outlier.
- Missing: historical 2021-2026 opening ROI restricted to early quotes where soft book/exchange beat multi-book opener by >=2.0% EV.
- Steps: (1) Patch ARI team-code gap (~301 Coyotes games). (2) Fit out-of-sample temperature scaling to cut ECE 0.054-0.083 toward market ~0.012. (3) Wire free pre-game confirmed goalie check. (4) Shadow logger: zero-stake timestamped picks >=6h pre-drop when opener >=2.5% EV over >=4 opening books and agrees with calibrated lean. (5) Capture target book close and de-vigged consensus 15 min pre-drop.

Direction 3: NFL Kalman offense/defense split and offline totals retest
- NFL: INCONCLUSIVE (0 of 14 cells positive, max-T min p 0.991, ungated LL gain -0.0326 to -0.0418) only due to small gates (79-268 games, need 50-280 seasons for +3% ROI). Do NOT freeze a forward gate. Live NFL game-line betting stopped.
- Totals bias: +2.4540 re-run unchanged and byte-identical post PR #183 because seconds_per_play is dead, never read by TeamRollingProfile/Kalman, and margin-only symmetric (+1,+1,-1,-1) loadings lock Off = Def, forcing constant 47.00 total for all 1,359 games. Pooled bias is 47.00 minus mean close 44.55.
- Steps: (1) Update nfl/game/kalman_ratings.py to observe home/away points as 2D vector so Off/Def identify separately. (2) Pass seconds_per_play through TeamRollingProfile, wire pace and weather into NFLGameEngine.compute_means. (3) Offline replay nfl.game.market_eval and gated_eval on 2018-2025 nflverse mirror (dev 2021-2023, held-out 2024-2025).
- Missing: post-fix total bias, total RMSE, paired LL gain, blend c.

Direction 4: MLB game-line closing-line harness and pre-2027 quarantine
- No closing-line evaluation exists for MLB game lines. Mandatory prerequisite before spring 2027 pricing.
- Steps: (1) Quarantine: remove MLB full-game, F5, NRFI from hardcoded 68 validated allowlist in ev/daily_card.py until eval completes. (2) Build mlb/game/market_eval.py and mlb/game/gated_eval.py wrapping mlb_core/eval/market_scoring.py against 2022-2026 BettingPros/SGO closes. (3) Walk-forward replay dev 2022-2024, held-out 2025-2026, garble check, across ML, run line, total, F5, NRFI.
- Missing: per-season/pooled n, LL gain, ECE, RMSE, blend c, median/best ROI vs control, gated p-values.

## Pre-registered success tests
- D1: Nov 12, 2026, verify 0 NBA game-line and 0 EDGE-gated plays emit to Official Card (unit tests + dry-run logs).
- D2: Judge Jan 15, 2027 or n=200 early NHL paper picks: promote only if mean same-book CLV >= +1.5% (t >= 2.5) AND ROI at logged opens > +1.0%, else kill NHL game engine permanently.
- D3: Judge Nov 17, 2026 on 2024-2025 held-out n=541: keep frozen unless absolute total bias < 0.50 pts, blend c z > 1.645, and SD-gated or ungated LL gain > +0.0010 with Holm p < 0.05.
- D4: Judge Feb 15, 2027 on 2025-2026 holdout: re-admit a market only if garble clean, LL gain >= +0.0010 (Holm p < 0.05), blend z > 1.645, control-subtracted median ROI > +1.0%.

## Kills
- NBA game lines, all markets, no forward test.
- NHL closing-line betting, all mid-day/pre-drop.
- NFL live game-line betting and forward gating.
- EDGE and COMBO disagreement gates across all sports.

## EV ranking (Argon)
D4 MLB audit highest (NRFI/F5 most plausible soft game-line markets, prevents unmeasured bleed in spring 2027), then D2 NHL early-market, then D1 gate/NBA shutdown (defensive), then D3 NFL totals fix lowest direct EV (liquid market, but removes 47.00 bug corrupting downstream features).

## Unmeasurable / mis-measured
- NFL totals was a hardcoded constant, not a forecast.
- NFL single-book nflverse closes: no CLV, no shopping control; settle with multi-book BettingPros snapshots.
- NHL historical replay lacked confirmed goalies.
- NHL opening movement scored unconditionally into full vig, not conditioned on dislocations/low-vig exchanges.
- MLB game systems completely unmeasured despite 68 cut in code.
