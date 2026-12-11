# Argon research-papers consult: synthesis across all 71 papers (Nov 13, 2026)

**Bottom line: 71 papers judged, 1 ADOPT, 1 NEEDS-LUC, everything else REJECT or irrelevant.** The single adopt is a de-vigging improvement that fits the existing architecture. The single needs-Luc item touches the killed soccer track's border. Both came from set 2 (the journals set). The entire 46-paper Sloan set produced zero adopts. Verbatims for every chat are saved under ~/workspace/beezy/profitability/ (argon-research-papers-set1-*, argon-research-papers-set2-*); this file is the summary layer only.

## ADOPT (1)

**Prelec / power favorite-longshot-bias de-vigging transform** (Snowberg & Wolfers 2010, set 2 chunk 06).
Replace proportional overround normalization in the leave-one-out multi-book consensus fair calculator with a one-parameter Prelec/power inverse probability-weighting transform, applied on skewed markets only: alt ladders, first-scorer accumulators, lopsided player props. Fit alpha strictly out-of-sample. Also log the unreduced leg-product baseline for multi-leg combo diagnostics.
Gate before it touches the live board: a sub-one-day offline spike on already-banked closing-line captures, banked alt ladders, and first-scorer accumulators. Promote only on statistically significant paired log-loss improvement on skewed markets (p < 0.05), overall and tail-decile ECE at or below 0.015, and no degradation of soft-layer blend ROI at the 3 to 12 pp gate. No doctrine conflict; no new data spend.
Status: ruled ADOPT by Argon. Building the spike still needs Luc's go (it is new work, not yet a registry item).

## NEEDS-LUC (1)

**COD trailing-streak overreaction surprise quantile** (Wheatcroft 2020, set 2 chunk 06).
A market-anchored residual feature capturing overreaction to recent streaks, computed from a team's trailing de-vigged match probabilities (Combined Odds Distribution surprise quantile). Argon's proposed first test is on live-banked NCAAF game lines. Any soccer use requires Luc to explicitly reopen the killed soccer track.
Gate if approved: logit(p_mkt) as a fixed offset (not a free regressor), walk-forward log-loss improvement at p < 0.05, ECE at or below 0.015, positive soft-layer ROI at the pre-registered 3 to 12 pp gate.
Status: awaiting Luc's call on scope (NCAAF-only test, soccer test, or neither).

## Passive guardrails (no build, worth keeping)

- **Component rates, never ratios** (Piette et al. 2010, set 2): compound ratio features (K/BB, GB/FB) are near-pure noise next to their constituent rates and fool shrinkage estimators. Feature hygiene rule for hierarchical and residual models.
- **Teammate cannibalization** (Kuehn 2016, set 1 chunk 04): defensive rebounds, offensive rebounds, and 3-point attempts show the strongest teammate-to-teammate cannibalization. Naive proportional minute/usage scaling of rebounds and threes for a player entering a new lineup systematically overstates output in exactly beezy's two live NBA stats. Guardrail if minutes same-case tests are ever re-run.
- **Goalie saves feature notes** (Schuckers DIGR 2011, set 1 chunk 05): if saves features are ever rebuilt, make spatial features zone/manpower-conditional rather than a single global rate, and shrink small-sample goalies (DIGR's 30-shot prior is a starting point, to be re-tuned on beezy's frame).
- **No streak adjustments in saves** (Ding et al., set 2 chunk 02): the goalie hot-hand result is null, reinforcing the exclusion of hot/cold streak terms; opponent shooting talent, shot distance, shot angle, and penalty-kill strength are what move per-shot save rates.
- **Log-loss standard validated** (Wheatcroft 2021, set 2 chunk 07): log-loss (Ignorance) beats RPS and Brier at detecting true probability improvements in the small-edge regime beezy lives in. No scoring-rule change.
- **Assists ban corroborated** (Carta & Favero WINSCORE, set 2): the AST minus OAST effect is approximately zero, independent support for keeping assists banned as a fair input.
- **Soft-line gate size corroborated** (Constantinou, Fenton & Neil 2013, set 2): their Bayesian-network soccer model needed an 8 to 10 percent discrepancy plus best odds across 26 to 49 books to profit, consistent with beezy's 3 to 12 pp soft-layer gate.
- **Soccer kill reinforced** (Feng, Polson & Xu, set 2 chunk 03): closing 1X2 odds closely match empirical win frequencies across 1,520 EPL matches; no residual slope demonstrated.

## Set 1 (Sloan archive + Rosenbaum 2004): 46 papers, 0 ADOPT, 0 NEEDS-LUC

- Chat 1 (first 10 alphabetical): REJECT Alcorn (batter|pitcher)2vec embeddings, Bocskocsky hot hand (Complex Heat), Bornn ACWR (rejected on the paper's own causal-confounding proof), Clark/Dube NFL kicking models, Eager PFF WAR, Everett VAEP-Maher soccer, Franks Counterpoints spatial defense. Irrelevant: Cervone EPV, Ganeshapillai (truncated there, ruled in full in chunk 02).
- Chunk 02: REJECT Ganeshapillai (in-game pitcher-removal classifier, ruled in full), Gong positional plus-minus, Graham 2015 (Gamma-Pythagorean + genetic-programming filters), Graham 2020 (linear probability blend + GP sizing). Irrelevant: Goldsberry Dwight Effect. Skipped as already ruled: Everett, Franks.
- Chunk 03: REJECT Green & Zwiebel hot hand, Heaton 2022 form embeddings, Heaton 2023 masked-gamestate transformer (worse strikeout MSE than the sportsbooks it benchmarked).
- Chunk 04: REJECT Jenkins 2026 RL/Shapley valuation (leans on assists, contradicting the ban), Jenkins 2026 tackling causality (paid tracking), Kalman GMM lineup archetypes, Kneita pitch transformer, Kuehn event tree (model rejected; cannibalization guardrail kept above), Maheswaran rebound deconstruction, Martin arsenal clustering.
- Chunk 05: REJECT Marty Noahlytics rim-entry, Sandholtz Chuckers PLC, Oh graphical match simulator, Rosenbaum 2004 APM/SPM (foundational, adds no new evidence; on/off already failed), Maymin Q+1 foul trouble, Schuckers DIGR (rating rejected; hygiene notes kept above), Pettigrew AGV. Irrelevant: McGuire endgame game theory.
- Chunk 06: REJECT Schuckers THoR, Shah Poisson/Kelly soccer (kill upheld; evaluation flaws include reset-bankroll staking and two-sided bets), Shu arsenal/zone rating, Sill RAPM (the original Arm S ancestor; no new mechanism), Silver Singlearity, Stephanos RROE (paid optical tracking). Irrelevant: Skinner price of anarchy, Skinner underdog strategies, Tenan defender proximity, Wang HoopEval.
- Chunk 07: REJECT Whisnant Pythagorean shape factor, Williams MAYFIELD, Yu SPORTLOGiQ pace. Irrelevant: Ward training-load wearables.

## Set 2 (JQAS + Journal of Sports Analytics + canon): 25 papers, 1 ADOPT, 1 NEEDS-LUC

ADOPT and NEEDS-LUC are detailed above. The remaining 23 were REJECT or irrelevant, including: Levitt 2004 (bet-share and shading features rejected; premise flag noted that retail books shade, which beezy already handles by anchoring to sharp/exchange books), both Constantinou papers (soccer kill upheld; BN gate corroboration kept above), Deshpande & Jensen impact score (retrospective, year-over-year r = 0.242), Macdonald 2011 and 2012 NHL APM/RAPM, Devlin spectral lineups, Ding goalie hot hand (guardrail above), Entine & Small rest effects, Fearnhead & Taylor APM, Feng Skellam inversion, Gramacy gamma-lasso, Grassetti extended RAPM (modern lineup synergy variance approximately zero), Kiriazis two-stage rebounding thesis (its own Section 2.7.3 concedes parameters are not lineup-invariant), Martonosi lineup classifier, Piette point-mass pitching (guardrail above), Majumdar telemetry injuries, Wheatcroft 2021 RPS (validates log-loss), Wheatcroft 2021 GAP ratings. Irrelevant: Bruce 2016, Maddox 2022, Wolfson 2017.

## Coverage accounting

- Set 1: 46 papers. Chat 1 judged the first 10 (1 truncated, re-ruled in full in chunk 02). Chunks 02 to 07 judged the remaining 36 plus the Ganeshapillai re-rule, with 2 skips for papers already ruled. All 46 accounted for.
- Set 2: 25 papers across 7 chunks (chunk 01 plus chunks 02 to 07). All 25 accounted for.
- Known gap outside the consult: 34 identified papers were never obtained (paywalls and publisher blocks), catalogued with DOIs in the compile-2 manifest. They were not judged.
