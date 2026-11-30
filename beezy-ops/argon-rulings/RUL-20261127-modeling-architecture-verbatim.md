# RUL-20261127-modeling-architecture (Argon / Neon High, Gemini web UI, Beezy.FYI notebook)
# Consult submitted 2026-11-27 11:25 PM CT; response completed 11:34 PM CT.
# Chat: https://gemini.google.com/app/790dd209cd2811e9
# Packet: ~/workspace/beezy/modeling-architecture-packet-2026-11-27.md
# Verbatim response begins below the line.
---

Build an Architecture A-led Hybrid: a two-head market-relative fair-value and winner's-curse residual stack, keeping existing box-score/workload models strictly orthogonal as a regularized offset. Reject standalone Architecture B and reject naive Pure A.

Why standalone B is rejected: The repository already ran a clean test of B on this library's core in PR #185 (Nov 5, 2026). Direct market-residual outcome models across 362,777 NBA props posted a held-out log-loss gain of -0.00055 nats (ridge) / -0.00053 (GBDT), half of which was stationary consensus Over-bias (-0.00029 calibration-only), yielding +0.0% ROI ([-2.7%, +2.4%], n = 5,131) at median book prices; 33,434 NFL props showed zero signal (z = 0.0 / -0.5). Feeding book offsets and dispersion into box-score outcome models also breaks the independence required by the standing conjunction gate (model EV collapses into price beats consensus) and breaks under book-roster drift (3 independent books in 2021 vs 14 in 2026; sharp exchanges absent before 2025).

Why naive Pure A is rejected: These parquets are daily per-book snapshots, not intraday tick series. You cannot train a valid "intraday deviation predicts closing position" model on single daily closing snapshots; doing so chases unexecutable stale-quote artifacts (the exact artifact that gave a no-model best-price rule a phantom +14.5% ROI on NBA 2025 daily snapshots).

Why the A-led Hybrid wins before the Feb 14, 2027 hurdle: Joining 20.8M rows of daily per-book quotes to realized outcomes identifies two things that trace directly to revenue inside the 11-week window:

Head 1 (Market-Relative True Fair — Architecture A core): Learns per-family independent-book sharpness weights and de-vigged consensus calibration to emit P_fair^panel, directly reducing fair-value error and pickoff risk in the live Kalshi RFQ pricer (especially across multi-leg combos, where 0.5–1.0pp per-leg error compounds across 2–4 legs).

Head 2 (Price-Basis / Winner's-Curse Residual — Narrow Outcome Hybrid): Anchored on leave-book-out P_fair,LBO^panel as a fixed offset, predicts realized binary outcomes conditioned on a target book offering a better price/line, explicitly quantifying the winner's-curse haircut and cursed-cell penalties for the recreational-book conjunction gate while ingesting the served box-score model's log-odds delta solely as a shrunk orthogonal feature where a live model exists.

1. First-Build Scope & Permanent Exclusions

Exact First Build

Families: NHL Shots on Goal (SOG), NHL Assists (using the adopted Nov 25 split), NBA Rebounds, and NBA Points. All four are in-season through Feb 14, have working in-repo box-score outcome joins, have deep multi-year panels, and cover the highest daily Kalshi RFQ leg volume plus active recreational taking. Keep NHL Saves strictly as an untouched diagnostic annex until its Dec 21 (n >= 400) promotion decision clears.

Target Variable & Dual Heads: Binary prop win Y = I(stat_actual > line) on main-line-or-easier two-sided quotes only.

Head 1 fits at the (event_id, player_id, market, modal_line) level to produce calibrated P_fair^panel.

Head 2 fits at the (event_id, player_id, market, line, book_parent_id, side) level for every main-line-or-easier quote beating leave-book-out P_fair,LBO^panel by ≥ 0.5pp, predicting Y_side ∈ {0,1} with fixed base offset z_0 = logit(P_fair,LBO^panel) so the learner models only the residual Δz = f_θ(X).

Label Construction & Outcome Join:

Join strictly on BettingPros player_id mapped via deterministic crosswalk (NBA/players_xwalk.csv, NHL/players_master.csv, settled ledgers) plus game_date (±1-day UTC/ET alignment verified against event_id schedule). Never join on BettingPros team.

Enforce a fail-closed join coverage bar of >= 95% on core NBA/NHL main lines before any training run starts.

Exclude exact pushes (actual == line) from binary log-loss (retain separately for push-adjusted ROI), void DNPs per house rules, drop manifest exclusions (odds < -100,000, broken two-way hold > 12%, placeholder caps <= -5000 or >= +10000), and enforce the pre-game timestamp grace cap (5 min post-scheduled tip/puck-drop for NBA/NHL).

Feature List (Strictly Derivable from Daily Per-Book Snapshots; Computed Leave-Book-Out for Head 2):

Book-Panel Fair & Sharpness: Power/Shin de-vigged log-odds z_b per deduplicated parent_book_id, n_indep_books at exact line, n_indep_books_adjacent, sharp_tier_lean (sharp-group weighted log-odds minus soft-book median, era-masked when sharp books are absent), and log(n_indep_books).

Snapshot Microstructure & Dispersion: prob_dispersion_iqr and prob_dispersion_sd across independent books, line_split_width and frac_books_shifted_line (half-point/full-point splits across books), line_b - modal_line (bounded to main-line-or-easier), side_is_over, book_hold_b, and panel_median_hold.

Price-Basis & Selection-Rank (Head 2 only): raw_price_edge_lbo (P_fair,LBO^panel − q_b,implied), gap_vs_second_best_book (separates isolated single-book stale traps from multi-book soft clusters), is_best_price_flag, book_price_rank, and hierarchically shrunk book_parent_id × side random effects. If is_open rows are confirmed populated in the 24-col schema, add unmoved_from_open_flag and consensus_open_to_snap_delta as staleness-trap indicators only.

Orthogonal Model Offset (Head 2 only, where served): Out-of-sample served_model_delta_z = logit(p_model, served) − logit(P_fair,LBO^panel) plus its sign-agreement interaction with sharp_tier_lean.

Model Class:

Head 1: Time-decayed Simplex-Constrained L2-Regularized Log-Odds Pooling (w_b,f ≥ 0, Σ_b∈S_i w_b,f = 1 renormalized analytically over the active independent books S_i present on row i) followed by a heavily regularized logistic calibration layer (a_f, b_f) shrunk toward (0,1). Handles 2-book vs 14-book eras cleanly with zero NaN-tree artifacts and sub-millisecond inference for live Kalshi RFQs.

Head 2: Offset L2-Penalized Hierarchical Logistic Regression (Ridge GLM with fixed offset = logit(P_fair_LBO)) as the default production model, benchmarked against a monotone-constrained shallow LightGBM (max_depth=3, min_child_samples=500, base_margin = logit(P_fair_LBO)). Ship the GLM unless the shallow GBDT clears held-out paired log-loss by >= +0.0010 nats (z >= 2.0, date-clustered) while staying inside the [0.75, 1.33] calibration slope band.

What to Build NEVER

Standalone GBDT outcome models mixing box scores and BettingPros panel features to replace served prop engines (falsified in PR #185; destroys conjunction orthogonality and fails under book-roster drift).

Intraday CLV or line-movement targets trained on daily BettingPros snapshots (daily files lack live decision-time trajectories and overfit stale-quote artifacts).

Standalone game-line taker models for NBA, NHL, or NFL (0/15 positive gated NBA cells; NHL z = -6.9 to -10.0; NFL -0.033 to -0.042 nats).

Harder-than-main alternate rungs, one-sided milestones, and Novig × NHL SOG taker lanes (standing ban + LAD-05 confirmed -2.5% to -5.7% winner's-curse loss).

Revivals of Nov 25 killed taker families (NBA assists, NBA combos, NBA threes, NHL goals as a taker, NHL alpha(x)).

Multi-season training on manifest-defective series (4 empty series, coin-toss, 49 draft-special folders, pre-2026 NHL blocked shots, NFL leader props, 2026-only NCAAF props).

2. Walk-Forward Design & Pre-Registered Pass/Kill Bars

Split Scheme & Anti-Leakage Protocol

Strict Expanding-Window Chronological Folds (Fail-Closed): Enforce assert max(train_date) < min(val_date) and max(val_date) < min(test_date), plus a deterministic future-garble test proving that garbling all rows on/after day t yields bit-identical predictions on day t.

Fold 1: Fit 2021-22..2022-23 (NBA) / 2022-23 (NHL) → tune shrinkage & decay half-life on 2023-24 → OOS grade on 2024-25.

Fold 2 (Primary Historical OOS): Fit through 2024-25 → tune on rolling prior 60 days / 2024-25 → OOS grade on full 2025-26.

Fold 3 (Current-Season Untouched Lockbox): Fit through 2026-11-15 → score once untouched on 2026-11-16..2026-11-26 (aligning with the standing Nov 2–15 fit / Nov 16–25+ untouched grade discipline).

Mandatory Matched Controls: Every offline walk-forward report must score two controls on the exact same sample/bet count: (1) a matched-count no-model line-shopping control (exposes phantom snapshot ROI), and (2) a calibration-only baseline (intercept + slope on unweighted consensus, isolating stationary Over-bias from true book-weighting signal).

Independent Re-Run: Freeze git SHA, exclusion/repair manifest SHA, and fold boundaries; coder-reported metrics are advisory until reproduced independently from GCS parquets and settled ledgers.

Era Handling & Independent-Book Depth Floor

Parent-Book Deduplication: Collapse shared-feed skins (BetMGM skins, BetRivers/Kambi skins, and any pair with > 90% identical line/price incidence) into a single parent_book_id before computing n_indep_books or consensus.

Time Decay & Cold-Start Books: Fit Head 1 and Head 2 with exponential sample-weight decay (180–365 day half-life tuned on validation folds) so the 14-book 2025–26 market dominates over 2–3 book early eras. Newly entering sharp venues (e.g., Novig/ProphetX from 2025) initialize at the pooled peer prior weight and unlock book-specific weights strictly online once n >= 500 graded OOS rows accrue. Always report 2025-26 and 2026-11+ isolated from pooled multi-year averages so early-era edge cannot mask modern decay.

Depth Floors (Era-Aware):

Head 1 Training: n_indep_books >= 2 two-sided parent books, weighted by (n_indep_books - 1) × time decay.

Head 1 Serving & Primary Grading (RFQ & Taker Anchor): n_indep_books >= 4, subject to the standing thin-anchor dispersion guardrail: disp <= 0.045 when n_indep_books == 4 and disp <= 0.060 when n_indep_books >= 5. Historical n_indep_books == 3 rows (2021–23) are evaluated only in a separate diagnostic stratum and excluded from the promotion denominator.

Head 2 Taker Evaluation: n_indep_books_LBO >= 3 (>= 4 independent books total including target book).

Pre-Registered Pass / Kill Bars

Because daily snapshots cannot verify intraday quote fillability or post-entry pickoff, the first build must clear Stage 1 (Offline BettingPros Gate) before entering shadow and Stage 2 (14-Day Live Intraday Shadow Gate) before any RFQ pricer weight switches or dollar stakes change. All 95% CIs use game-day-clustered Student-t on G−1 degrees of freedom.

Stage 1 — Head 1 (Offline Fair Value, 2025-26 OOS): Minimum n >= 2,000 rows, G >= 60 game days (plus n >= 200, G >= 8 on Nov 16–26 lockbox). Calibration bar: Slope ∈ [0.75, 1.33]; ECE <= 0.015. Edge vs Closing Consensus / Controls: Paired log-loss gain >= +0.0015 nats (z >= 2.0) vs unweighted consensus AND >= +0.0005 nats (z >= 1.65) vs calibration-only baseline. Hard Kill Bar (Any 1 Kills Family): Slope outside [0.75, 1.33], ECE > 0.015, or log-loss gain vs calibration-only z < 1.0.

Stage 1 — Head 2 (Offline Taker / Conjunction, 2025-26 OOS): Minimum n >= 300 gated plays, G >= 40 days (n >= 500 pooled OOS); fire rate >= 5 plays/week/family. Calibration bar: Slope ∈ [0.75, 1.33] on gated slice; realized win rate minus predicted >= -1.5pp. Edge vs Closing Consensus / Controls: Incremental ROI >= +1.5% (95% lo CI > 0.0%) over matched-count no-model line-shopping control; realized conjunction ROI >= +3.0%. Hard Kill Bar: Negative incremental ROI vs matched-count shopping control, or realized-minus-predicted < -2.5pp.

Stage 2 — RFQ Pricer Shadow (14d Live Tape): Minimum n >= 500 scored RFQ legs, G >= 10 game days. Calibration bar: T-15m closing log-loss strictly lower than current unweighted RFQ consensus. Edge vs Closing Consensus / Controls: Simulated combo/single markout gain >= +0.5c/contract; adverse pickoff drift <= +1.50pp. Hard Kill Bar: Pickoff drift > +2.00pp or worse T-15m log-loss than current RFQ consensus.

Stage 2 — Recreational Taker Shadow (14d Live Intraday): Minimum n >= 100 shadow triggers, G >= 10 game days. Calibration bar: Realized win rate minus predicted >= -1.5pp. Edge vs Closing Consensus / Controls: Closing consensus CLV >= +1.50% (lo CI > +0.50%), retention R_ret >= 0.50, post-sighting drift >= -0.50pp. Hard Kill Bar: Closing CLV < +0.50%, drift < -0.50pp, or R_ret < 0.40.

3. Post-Build Sequencing & Pivot Triggers

The binding constraint is >= $500/month net profit sustained for two consecutive months by Feb 14, 2027 — meaning profitable live execution must be running by mid-December. Sequence strictly by speed-to-live-dollars:

Build 1 (Nov 28 – Dec 10): Head 1 + Head 2 on NHL SOG, NHL Assists, NBA Rebounds, NBA Points. Immediate upgrades to live Kalshi RFQ leg pricing and the active winter conjunction gate. Do not touch NHL Saves (349/400 toward Dec 21) or Turnovers (probed through Dec 3; kill cleanly on Dec 3 if still unposted).

Build 2 (Dec 11 – Dec 24): NCAAB Game Lines (games 18-col schema) — Head 1 RFQ Fair Value ONLY. NCAAB is the largest untouched pool (4.97M rows), runs at peak daily volume Nov–March, needs only a clean game-score outcome join (no player crosswalk bottleneck), and carries active retail Kalshi single/combo RFQ flow in a thinner market than NBA/NFL. Do not build an NCAAB box-score outcome model or standalone game-line taker; ship Head 1 sharp-weighted fair value directly into the RFQ pricer (testing Head 2 recreational price-basis screening only if Head 1 beats unweighted consensus by >= +0.0020 nats).

Build 3 (Dec 26 – Jan 8, 2027): Post-Dec-21 NHL Saves Integration + NFL Late-Season/Playoff Core Props (rush_yds, receptions, rec_yds). If NHL Saves clears n >= 400 on Dec 21, wire it into Head 1/Head 2 to repair its historical ECE/intercept drift. For NFL (~993 daily files), apply Head 1 + Head 2 strictly via player_id joins (eliminating the legacy ~31% name-resolution drop) ahead of peak-liquidity January playoff Kalshi RFQ combos.

Build 4 (Jan 9 – Jan 25, 2027): Empirical Cross-Leg Correlation Matrix from the Joint Daily Library (Kalshi SGP/Combo Copula Upgrade) → MLB Pre-Opening Day Prep (Post-Feb 14). Because event_id links player props and game lines across 5 years, joining outcomes lets you estimate empirical leg-to-leg correlation matrices (e.g., game total/spread vs player SOG/rebounds/points) directly for the Kalshi combo pricer — targeting the highest-margin moat in Kalshi RFQ market-making. Defer MLB historical library builds until after the Feb 14 cashflow hurdle clears.

Evidence That Changes the Order:

Build 1 Head 1 fails to beat calibration-only on NBA/NHL props (z < 1.65): Stop prop book-weighting research immediately and pull Build 2 (NCAAB Head 1) and Build 4 (Empirical SGP/Combo Correlation Matrix) forward to Dec 11 — proving NBA/NHL main-line consensus is already near-optimal and that the library's highest RFQ ROI lies in thinner college markets and combo correlation math.

Build 1 Head 2 clears Stage 1 and early Stage 2 with >= +2.5% incremental ROI net of the matched-count shopping control: Pull NFL Playoff Props (Build 3) ahead of NCAAB so it deploys before Weeks 17–18 and Wild Card weekend.

Live Kalshi RFQ tape shows NCAAB represents < 10% of daily RFQ flow or maker fees compress NCAAB combo margins below +1.0c/contract: Skip Build 2 entirely and move directly to Build 3 (NFL Playoff Props) and Build 4 (Combo Correlation).

NHL Saves fails its Dec 21 gate or stays above ECE = 0.015: Do not spend Week 5 attempting to rescue saves through Head 2; archive as research-only and allocate full bandwidth to RFQ combo pricing.

4. Reassessment of the Hazard List and Killed List

Hazard List Adjustments

NHL Blocked Shots (pre-2026 empty markers) — Keep out of multi-season training, but do NOT classify as dead: Pre-2026 is rightly no-panel. However, blocked shots shares the exact workload-vs-lazy-line structure as NHL saves (driven by PK/defensive-zone TOI and opponent shot-attempt pace). Keep the daily banker accruing 2026 rows (n_indep_books >= 4) as a zero-effort forward queue for Q1 2027 screening once n >= 400 rows accumulate.

team column (current team, not point-in-time) — Upgrade from "no join key" to "hard schema drop on read": Keying outcome joins on player_id fixes label leakage, but leaving team in the dataframe risks silent feature leakage (future trades leaking into historical opponent/pace/teammate-grouping features). Drop BettingPros team unconditionally inside the canonical parquet loader and source point-in-time team/opponent solely from in-repo game logs.

Book-skin duplication (noted for fall 2021) — Extend across all eras (2021–2026): Shared-feed/Kambi/white-label clones (BetRivers/SugarHouse/Parx/Unibet, BetMGM/Borgata, Penn/theScore/ESPN BET) still corrupt unweighted book counts after 2021. Build a correlation-audited parent_book_id deduplication table across all 7 sports and all eras (> 90% identical quote pairs collapsed) so n_indep_books is honest in 2026, not just 2021.

Two missing read-layer guards to add to the manifest: (1) Explicitly separate or filter is_open rows if present inside daily parquets so opening lines never mix into daily closing consensus, and (2) apply deterministic book settlement-rule flags (OT inclusion, DNP void rules) during outcome joins so rule-divergent books never corrupt consensus probabilities.

NCAAF 2026-only props & NFL leader props (8–56% coverage) — No change; keep excluded. NCAAF regular season ends this weekend (zero Feb 14 money path), and sparse leader props carry severe posting-selection bias.

Killed List Adjustments

NHL Goals — Keep permanently dead as a recreational taker family; explicitly RETAIN for Head 1 Kalshi RFQ fair-value pricing: NHL goals carries a 0.37 live blend weight because the model holds real probability signal, but sportsbook vig absorbs it for a taker (ROI5 = -0.2%). That exact profile is valuable on the maker side of Kalshi RFQ Anytime Goalscorer singles and multi-leg combos, where you earn spread instead of paying retail vig. Keep it hard-blocked from recreational taking, but include it in Head 1 RFQ leg calibration.

NBA Threes — Keep dead for recreational taking; allow strictly in Head 1 RFQ leg calibration only if RFQ tape demands NBA 3PT pricing: NBA-05 proved the production taker gate barely fires (0 fires across 22 forward days) and Nov 25 walk-forward killed it as a taker lane. Never re-open it for taking; treat it solely as an optional Head 1 fair-value leg for Kalshi combos.

NBA Assists, NBA Combos, NHL alpha(x), Novig × NHL SOG taker lane, and harder-than-main alternate rungs — Keep permanently dead with zero exceptions: The prior bettor study on assists (+7.29% at his prices vs -1.88% at closing consensus) proves projection edge is dead and only price basis mattered — which Head 1/Head 2 already captures generically without reviving an assists model. NBA combos (PRA c = +0.02, forward ROI -26.5%), NHL alpha(x), Novig × NHL SOG, and harder-than-main alt rungs all represent settled negative-EV failure modes.

Lock the parent_book_id deduplication table and canonical player_id outcome join for NHL SOG, NHL Assists, NBA Rebounds, and NBA Points first, verify >= 95% join coverage and zero is_open contamination, and run Stage 1 offline walk-forward on Fold 2 (2025-26) before touching a single line of live RFQ or taker code.
