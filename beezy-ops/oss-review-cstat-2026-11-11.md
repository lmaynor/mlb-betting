# OSS review — camvassallo/cstat (Nov 11, 2026)

VERDICT: READ ONLY. No credible market beat survives the author's own audits — but the most disciplined self-correction trail in the day's sweep. Nothing to adopt for beezy (we run no NCAAB surface); method filings below.

## What it is
College basketball analytics platform: Rust workspace (ingest/core/API) + React frontend, NatStat API + Barttorvik data, KenPom-style metrics, LightGBM->ONNX game predictions, preseason projections from transfer-portal rosters, coach-above-expectation ratings. Apache-2.0, actively developed (Apr-Nov 2026), solo-scale (0 stars).

## The numbers, and why the headline dies by the author's own hand
- Honest point-in-time predict AUC 0.785 (n=44,338) vs NatStat ELO 0.722 — real, triangulated four ways in their May 29, 2026 honesty audit, which found the production 0.816 was inflated by intra-season lookahead (a full-season aggregate feature, cam_gbpm_v3). Leakage decomposed by regression (pred ~ pit_diff + leak_diff): leaky model weighted lookahead as heavily as pre-game info (3.46 vs 3.34).
- docs/model_performance.md still carries "ATS vs Vegas closing lines (honest, n=11,102): 67.7% / +29.2% ROI at -110. Internal measurement only." DO NOT QUOTE THIS AS A MARKET BEAT. Their own Nov 6, 2026 pit_feature_leak experiment refutes it: "Stored projections are not a betting record" — end-of-season team-strength features leak (ATS 54% -> 57% when swapped in); the served PIT path grades 52.0% / 54.1% ATS on 2024 / 2025; without CamPom the honest frame is 50.7% over seven seasons, with it 54.0%, "unexplained and not credible against closing lines" (their words).
- The Nov 9-10, 2026 pick-selection/strategy experiments (walk-forward, rules chosen on early seasons, judged on later) report spread +3.9% ROI / ML +4.4% with the authors' own ceiling caveat: 2016-2023 lines are mostly ESPN 'consensus' carrying ~20-40 apparently sign-flipped spreads per season that account for most of the 13+ point edge wins; only 2024-2026 are sportsbook lines; absolute profit is an upper bound. Totals edge vanished once a totals bias was fixed (earlier return was an artefact). 2027-so-far lost under every staking scheme in the Kelly study (which recommends 1/8 Kelly, 1% per-bet cap, 10% daily cap).

## Filings
1. The leakage decomposition (regress predictions on PIT-diff vs leak-diff) as a reusable audit instrument for any stored-projection claim — ours included.
2. Their dated eval_history practice: every experiment a row with SHIPPED/REJECTED and the summary JSON kept — the same shape as our profitability/ folder, independently arrived at.
3. ESPN 'consensus' line warning: sign-flipped spreads (~20-40/season) manufacture fake double-digit edges; any future NCAAB line source needs a favourite cross-check (they shipped one: line_cross_check).
4. If NCAAB ever becomes a beezy surface, this repo is the reference for honest PIT evaluation design.
