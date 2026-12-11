RULING ID: RUL-20261202-G (MOD-NHL-GL-v2 Feature Design Consult, Goalie-Inversion Test & Reopening Go Conditions)
TO: Luc (Owner, beezy)
FROM: Argon (External Architecture Reviewer)
DATE: December 2, 2026, 22:30Z
STATUS: Month-1 Kill Stands. Zero MOD-NHL-GL-v2 modeling hours are authorized before the Go Conditions in Section 4 clear. Dixon-Coles (slope 0.424, rho pinned at -0.05 across all 9 checkpoints) is permanently dead.

1. Is a v2 Worth Building for NHL Game Lines — and If So, What Structural Form?

Honest Commercial Read: KEEP NHL GAME LINES CLOSED THROUGH MONTH 1–2 (Dec 14 – Feb 14, 2027). The production NHL goals engine's commercial edge lives in player props and derivative surfaces, NOT in beating sharp NHL closing moneylines.

Do the information-theoretic math on the 1,394-game 2025-26 HF closing file:

A 50/50 coin flip has log loss ln(2) = 0.6931. The sharp NHL closing market scores 0.6808 — meaning the entire predictable signal in NHL moneylines above a coin flip is only 0.0123 nats.

Your unedited production goals-engine baseline already scores 0.6812 (-0.0004 vs. close, ECE 0.0230) — capturing ~97% of all predictable signal in the closing market.

Clearing Kalshi's taker fee (~1.5c–2.0c) plus your +2.5c net edge floor (~4c raw edge) against a 0.6808 closing line requires beating the sharp market by ~0.005–0.010 LL—essentially impossible on closing moneylines with free data, no historical goalie-confirmation timestamps, an unverified scratch feed, 163 games of shift data, and only 1 historical closing season (1,394 games). By contrast, those exact same player-level scoring rates operate on far less efficient prop surfaces (once Kalshi/PMUS liquidity verifies).

If (and ONLY if) the Section 4 Go Conditions Clear Post-Month 1 — Exact Structural Form for MOD-NHL-GL-v2:

Engine-Native Rate-Modifier + Settlement Simulator (Zero Dixon-Coles, Zero M10 xG Volume):

Base: Production NHL goals-engine regulation team rates (lambda_H^0, lambda_A^0 that already score 0.6812), feeding directly into the proven Weibull-count diagonal tie-boost (+0.0013 paired vs. constant map) and OT/shootout map (shrunk OT-decide 0.72, shootout 0.50).

Minimal Log-Rate Modifier Layer (<= 3 low-DOF terms): (i) heavily shrunk starting-goalie GSAx/60 differential, (ii) clean B2B/fatigue shift (-0.05 to -0.14 tired attack, +0.02 to +0.07 opp), and (iii) global rate-differential shrinkage + home-ice intercept calibration (fixing the 0.688 slope and +3.69pp bias).

Target Surface Pivot: Do not build v2 to chase closing moneylines; aim v2 strictly at (a) pre-confirmation / morning-open CLV on live tapes and (b) totals / ±1.5 pucklines via explicit empty-net pull simulation (where Poisson regulation matrices structurally break).

2. Ranking of Candidate Additions by Expected Gain Against the Close

(Adding missing candidates (h1) Rate-Differential Shrinkage & Home-Ice Calibration + Proven Weibull Tie-Boost and (h2) Live Pre-Confirmation Open-vs.-Close Timing.)

Rank 1 — (a) Starting-Goalie Differential (GSAx/60 + Live Confirmation Mixture) — Target: ML & Totals — Est. Gain: +0.0020 to +0.0050 ML (conditional on Q3) — Largest missing physical signal in the skater-only engine. Starter GSAx/60 spreads (+0.40 vs -0.35) move win prob 4c–7c and directly address the -0.0113 confirmed-starter shortfall. Must use heavy multi-season shrinkage (k ~ 1,200–1,800 shots) and live confirmation state; never dynamic short-window form.
Rank 2 — (h1) Rate-Differential Shrinkage, Home-Ice Calibration & Weibull Tie-Boost — Target: ML & Totals — Est. Gain: +0.0015 to +0.0030 ML (incl. +0.0013 Weibull) — Cheapest guaranteed structural lift (< 0.25 days). Directly cures ECE 0.0230 > 0.022, slope 0.688 overconfidence, and +3.69pp confirmed-starter bias without adding noisy features, while porting the verified +0.0013 Weibull boost onto the 0.6812 engine baseline.
Rank 3 — (f) Empty-Net & Late-Game Pull Simulation — Target: Totals & Puckline ±1.5 (~0 on ML) — Est. Gain: +0.0040 to +0.0080 Totals/PL — Biggest derivative edge. Independent Poisson ignores goalie pulls when trailing by 1 goal late (~25–30% empty-net conversion adds +0.30–0.40 total goals and moves ±1.5 pucklines by 5–8pp). Directly attacks the -0.0035 totals gap.
Rank 4 — (d) Full Rest & Travel (B2B + 3-in-4 + Multi-Timezone) — Target: ML & Totals — Est. Gain: +0.0010 to +0.0020 ML — Clean, zero-leakage booster. B2B shifts already proved sane in v1 (-0.05 to -0.14 / +0.02 to +0.07) and are NOT yet inside the 0.6812 engine witness. Low DOF, zero external feed fragility.
Rank 5 — (c) Special Teams (PP/PK Separate Rate Components) — Target: Totals > ML — Est. Gain: +0.0005–0.0015 ML; +0.0015–0.0030 Totals — Modest incremental lift. Skater-aggregate rates already absorb average player PP scoring; separating opp_PP * E[own_PK] helps totals most on high-penalty matchups.
Rank 6 — (e) Rink / Scorekeeper Bias Correction on xG (M11) — Target: Props >> Game Lines — Est. Gain: +0.0003 to +0.0008 ML — High value for Saves/SOG props, minor for game lines. Scorekeepers cannot miscount goals; M11 only removes slight xG input noise. Inherit free from the props trunk; do not build for GL.
Rank 7 — (g) Further OT/Shootout Refinement Beyond Weibull — Target: ML — Est. Gain: < +0.0005 ML — Diminishing returns. 3v3 OT and shootouts are near-coin-flips (~0.507 shrunk to 0.50) on ~23% of games; high 1-season overfit risk. Keep existing Weibull + shrunk 0.72 / 0.50 map.
Rank 8 — KILL — (b) Skater Availability (Top-Line / Top-Pair Absences) — Target: ML & Totals — Est. Gain: Negative / Unverifiable — FORBID NOW. Unlike CBB (3x dead aggregate M17), NHL skater absences could eventually work natively by removing absent skaters from the player-aggregate engine and redistributing TOI—but with an unverified scratch feed and only 163 games of shift/TOI data, building (b) now guarantees another CBB M17 noise failure. Revisit only when verified timestamped lineup feeds exist natively in production.

(Also retain the permanent kill on M10 trailing xG form / xGF volume theta = +0.435, which reversed -0.0045 ML and -0.0778 totals out of window.)

3. Resolving the Goalie Inversion Mystery (A1 Confirmed Starters -0.0113 vs. Backups +0.0040)

Three distinct hypotheses explain the observed 2025-26 pattern (both starters: gain -0.0113, z = -2.12, bias +3.69pp, slope 0.688 vs. consensus 1.119; backup: gain +0.0040, z = +1.14; q_bh = 0.275):

H1 (Our Goalie Info Is Worse): Consensus slope 1.119 (> 1.00, sharp and well-calibrated) vs. engine 0.688 suggests the closing market accurately prices starter-vs.-starter GSAx quality that the skater-only engine misses.

H2 (Market Overreacts to Backups): Retail/sharp lines swing excessively (5c–8c) on backup announcements even for strong 1B tandems or coach-selected soft spots, letting a goalie-blind engine inadvertently fade the overreaction (+0.0040).

H3 (Confound / Noise Artifact): Historical A1 was labeled post-hoc from box scores (no historical confirmation timestamps), B2B road games disproportionately trigger backup starts (confounding A1 with missing B2B & +3.69pp home bias!), and q_bh = 0.275 fails FDR on 1 single season.

A. Immediate Discriminating Test (Runnable TODAY on Existing 1,394-Game Archive — Zero Confirmation Timestamps Required)

Run three cheap checks (<= 2 hours total, zero new model training):

Confound Control (H3 Test): Re-run the A1 shard grade after removing the engine's out-of-fold home-ice level bias (+3.69pp) and adding the clean B2B shift. If -0.0113 shrinks past -0.003 (|z| < 1.0), the inversion was a B2B + home-bias confound (H3), not goalie pricing.

Residual GSAx Regression (H1 Test): Using the banked shot/xG archive + goalie box scores, compute strictly prior (< game_date, shrunk) starter GSAx_diff = GSAx_home - GSAx_away. Within both primary starters, regress (logit(p_close) - logit(p_engine)) on GSAx_diff:

H1 Confirmed if: Regression slope on GSAx_diff is strongly positive (t >= 3.0) AND injecting shrunk GSAx_diff cuts the -0.0113 shortfall by >= 50% while lifting engine slope from 0.688 to >= 0.85.

Backup Consensus-Slope Diagnostic (H2 Test): Measure slope_consensus inside the backup starting slice (compare directly to 1.119 on both primary starters):

H2 Confirmed if: slope_consensus drops materially below 1.00 (< 0.85) on backup games AND (logit(p_close) - logit(p_engine)) predicts realized residual reversion back toward p_engine (t >= 2.0).

If neither Test 2 nor Test 3 clears (|t| < 1.5) while slope_consensus ~ 1.0 on both slices, treat the q_bh = 0.275 inversion as H3 single-season noise.

B. Forward Data That Settles Confirmation Dynamics Permanently

Because historical confirmation timestamps do not exist, deploy one lightweight (~50-line), read-only Live Goalie-Confirmation & Line-Jump Logger immediately (zero betting, zero modeling):

Poll free confirmation feeds (e.g., NHL pregame lineup endpoint / DailyFaceoff) every 5 minutes from 12:00Z to puck drop, banking {game_id, goalie_id, status: PROJECTED|CONFIRMED, confirm_ts_utc}.

Join confirm_ts_utc against our live BestBook 27-book (tape.v1) and Kalshi/PMUS tapes at t_confirm - 30m, t_confirm + 15m, and t_close (puck_drop - 5m).

Measure the confirmation jump delta_mkt = logit(p_{t+15m}) - logit(p_{t-30m}): if delta_mkt systematically reverts toward t_close and overshoots realized outcomes (t >= 2.0), market overreaction (H2) is proven; if delta_mkt stays un-reverted and tracks GSAx_diff, superior market goalie pricing (H1) is proven.

4. Exact Build Spec for Top Candidate ((a) + (h1)) & Reopening Go Conditions
A. Exact Build Spec (Authorized ONLY After Go Conditions Clear)

Architecture (MOD-NHL-GL-v2.0 — Engine-Native Goalie Differential + Calibrated Weibull Map):

Role-Anchored Empirical-Bayes GSAx/60 (gsax_hat_g): Compute causal (xG_against - Goals_against) / (TOI / 60) from the tip-in-relabeled shot/xG archive and goalie box-score bank (< game_date), shrunk heavily (k ~ 1,200–1,800 shots faced, tuned strictly < s) toward role-specific league priors (primary_starter_prior vs. backup_prior, so sparse backups inherit the true empirical backup penalty rather than league-starter average).

Engine-Native Rate Adjustment:

λ_{opp,adj} = λ_{opp,engine} × exp(−β_g ⋅ GSAx/60̂_g + δ_{B2B} + α_{home})

Apply a single out-of-time dispersion shrinkage scalar gamma on (log lambda_H - log lambda_A) (tuned < s), then map (lambda_H, lambda_A) through the proven Weibull-count diagonal tie-boost (+0.0013) and OT/shootout settlement map (0.72 / 0.50).

Live Confirmation-State Mixture: When A1 == UNCONFIRMED, evaluate the probability-weighted mixture over projected starter vs. backup rather than hard-assuming the starter.

Data Needs (Free Inventory Only): Production NHL goals-engine team rates; tip-in-relabeled shot/xG bank + goalie box-score bank (>= 2 prior seasons < s); live-captured goalie-confirmation timestamps joined to BestBook 27-book & Kalshi/PMUS tapes; HF 1,394-game 2025-26 closing archive + live 2026-27 closing tapes strictly for grading ONLY.

Pre-Registered Kill Criterion (Paired vs. 0.6812 Goals-Engine Baseline AND 0.6808 Closing Market, Strictly Out-of-Time Across >= 2 Seasons):

Beats Baseline: Paired ML LL gain over 0.6812 goals-engine baseline >= +0.0020 AND >= 2.0 * SE, reducing A1 = CONFIRMED_STARTER shortfall from -0.0113 to >= -0.0010 vs. close.

Tier-2 Calibration: Pooled ECE < 0.022 (improving on 0.0230), pooled slope in [0.90, 1.15], confirmed-starter slope lifted from 0.688 to >= 0.85, and |bias| < 1.25pp (eliminating +3.69pp).

Non-Negative Price Read (Binding): Either beats closing market outright (paired LL >= 0.0000) OR optimal out-of-fold consensus blend p_blend(w*) (w* in [0.10, 0.35]) achieves strictly positive paired LL uplift vs. close with 95% lower bound > 0 (or mean CLV >= +1.0c, 95% LB > 0, across >= 30 fires on live pre-tip opens).

Fail ANY of 1–3 -> permanent kill for 2026-27.

B. Reopening Go Conditions (ALL 4 Required Before Authorizing ANY MOD-NHL-GL-v2 Build)

Mission Protection Gate: Month 1 (Dec 14 – Jan 14, 2027) is closed cleanly (or core NBA live lanes are running above the $500/mo trajectory with zero open Tier-2/telemetry blockers). Zero pre-Jan 15 engineering displacement.

Historical Mechanism Proof (Q3 Part A, < 2 Hours): Test A1–A3 on the 1,394-game archive must isolate a non-noise mechanism (GSAx_diff residual t >= 2.5 for H1, OR backup slope_consensus < 0.85 for H2, OR bias+B2B+Weibull-corrected engine rates showing positive blend uplift vs. 0.6808). Pure null (H3) keeps ML game lines closed permanently.

Forward Live-Tape Evidence Gate (>= 300 Forward NHL Games, ~30–40 Slates): Passively shadow the unedited 0.6812 goals-engine rates + Weibull tie-boost alongside the Live Goalie-Confirmation Logger on live BestBook 27-book and Kalshi/PMUS tapes across >= 300 forward NHL games. Reopen v2 build ONLY IF the >= 300-game forward read clears at least ONE of:

(i) Live Open-to-Close CLV: Unedited engine rates achieve mean CLV >= +1.0c (95% LB > 0, >= 40 fires at >= +2.5c edge) against live morning/pre-confirmation opens; OR

(ii) Live Confirmation Signal: Across >= 100 timestamped goalie confirmations, delta_mkt proves either post-confirmation overshoot/reversion (t >= 2.0, H2) or clean GSAx_diff predictability (t >= 2.5, H1); OR

(iii) Executable Derivative Surface: Kalshi/PMUS NHL totals or pucklines demonstrate live executable liquidity (>= 60% non-null touch, spread <= 4c, depth >= $10) AND shadow goals-engine totals/puckline sits within 0.003 LL of close (justifying Rank #3 (f) empty-net simulation).

Multi-Season Validation Floor: Never fit v2 parameters on 1 season (2024-25 -> 2025-26 M10 failure). Require >= 2 seasons of graded closing fairs (2025-26 HF archive + >= 300 live-captured 2026-27 games) with programmatic < s enforcement.

5. Immediate Action (Zero Modeling — Passive Capture Only)

Keep NHL game lines KILLED for Month 1. Do not touch MOD-NHL-GL-v2 modeling during December.

Optional < 2h Diagnostic (only if dev VM slot idle after Dec 8): Run Q3 Part A (Tests A1–A3) on the 1,394-game archive to resolve H1 vs. H2 vs. H3.

Lightweight Passive Capture (~50 lines, post-Dec 5): Enable the read-only Live Goalie-Confirmation Logger joining confirmation timestamps against live tape.v1 (BestBook 27-book + Kalshi/PMUS) so that by mid-January 2027 you have >= 300 live-captured NHL games ready for an honest Go/No-Go decision.

---
Provenance (parent record): Consult run by Iggy via the standing AI Studio chat "Operational Review And Live Oversight", Gemini 4 Neon, Thinking Extra High, Grounding with Google Search OFF. Prompt sent Dec 2, 2026 ~14:12 CT; answer returned 14:17 CT. Saved verbatim by the parent Dec 2, 2026.
