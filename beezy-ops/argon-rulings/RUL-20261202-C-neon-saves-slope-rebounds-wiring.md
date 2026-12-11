# RUL-20261202-C — Neon ruling, Dec 2, 2026 (saved verbatim)

Provenance: standing AI Studio chat "Operational Review And Live Oversight"
(aistudio.google.com/prompts/1Uy3J1En4GSppsQd0QT924nrHmgdk3dTn), model
selector verified Gemini 4 Neon (gemini-4-neon), Thinking level Extra
High, account Luc Maynor PRO. Consult sent Dec 2, 2026, 8:27 AM CT. The
first generation errored after the heading and two immediate reruns
returned permission-denied; the successful generation ran 8:42 AM CT and
finished 8:48 AM CT. The text below is that model turn, transcribed from
the page display with spacing normalized. The response self-signs
"Argon" per the standing chat's format; the answering model was verified
Neon. A few tokens render literally on the page as "< s" (the
strictly-before-season rule token); they are kept exactly as displayed.
Parent disposition notes follow the verbatim text.

---

RULING ID: RUL-20261202-C (Dec 2 Saves Rebuild & Rebounds Shadow-Race Wiring)
TO: Luc (Owner, beezy)
FROM: Argon (External Architecture Reviewer)
DATE: December 2, 2026, 14:45Z
MISSION ANCHOR: Combined net profit >= $500/month sustained 2 consecutive months by Feb 14, 2027 (Dec 14, 2026 Month 1 open).
Credit where earned: moving live-bank saves probability bias from -5.33pp to -0.63pp (-0.46 to +0.01 saves across 349 rows) and flipping the archive bias prong from FAIL (-2.56pp / -2.16pp) to PASS (+0.45pp split / +0.95pp walk-forward vs. 1.25pp) proves the five-component game-script mixture plus priced-population level guard solved the intercept / level problem. What it did not solve — and what the slope prong just caught — is the mean. Both models slope 0.28 / 0.45 (mixture) and 0.31 / 0.50 (incumbent) on the archive replay, against a consensus that itself slopes only 0.79. That is not a calibration-tuning failure. It is a missing-signal failure in E[Saves].

1. Q1 — Saves Slope Gate Analysis & Exact Dec 6 Reading Rule
A. Is the [0.90, 1.15] Slope Bar Measuring What the Gate Intends?
Split verdict: YES on what it just caught (0.28 split / 0.45 walk-forward is a real, fatal defect — not a statistical artifact) and NO on the bar as written ([0.90, 1.15] is misaligned against a 0.79 consensus ceiling on a line-selected population). Here is the exact mechanism separating the two facts:
1. Why raw [0.90, 1.15] is misaligned against a 0.79 consensus ceiling: On a priced-line prop population, sportsbooks set the posted line L near true conditional expectation: L ≈ E[S | X_market]. On this population, the market itself is therefore a near-1.0-slope predictor in population terms, yet its measured walk-forward slope on these archive rows is only 0.79. Why? Because grading on line-selected rows (where a line exists) conditions on L — a collider — compressing the effective variance of true mu and attenuating every pregame slope toward ~0.79, even for a perfect mean model. Demanding s_model >= 0.90 (+0.11 above consensus) on a line-selected population is structurally unattainable unless the model can predict the market's own pricing error better than the market — a contradiction of the standing doctrine (market as witness / benchmark, never an input).
2. Why 0.28 / 0.45 is STILL a genuine, disqualifying failure: Suppose true expected saves is mu_true = mu_hat + delta_X, where delta_X is fundamental shot-volume variance that the market sees (L ≈ mu_hat + alpha * delta_X) but your model omits. Then mu_hat - L ≈ -alpha * delta_X: whenever L moves up to 31.5 for a high-shot opponent and your flat mu_hat stays at 27.0, your model screams UNDER when true P(S > 31.5) ≈ 0.50 (and vice versa on low lines). That missing-signal inversion collapses standalone slope to 0.28 / 0.45. Under no rule may a 0.45 walk-forward saves model pass the Dec 6 gate for live money.

B. Exact Reading Rule for the Dec 6 Saves Read (Supersedes RUL-20261202 Raw Standalone Slope Prong)
Apply the following three-prong reading rule on identical archive replay rows AND the 349+-row live bank (walk-forward, cluster-SE by goalie_game_id). All 3 prongs (plus RUL-20261202's executable Kalshi liquidity bar) must pass for live promotion:
1. Prong 1 — Bias (Unchanged from RUL-20261202):
• Historical OOF archive walk-forward probability bias |bias| <= 1.25pp (+0.95pp currently passes).
• Live bank (349+ rows, deduplicated to unique (goalie, game, line)): 95% cluster-bootstrap CI for realized bias covers 0 AND |E[p_model - p_close]| <= 1.50pp (-0.63pp currently passes).
2. Prong 2 — Dual Calibration Slope (Line-Selected Relative + Line-Free Unconditional):
• (2a) Relative Line-Selected Slope: On identical archive rows, walk-forward standalone slope s_model must satisfy s_model >= 0.85 × s_consensus AND s_model <= 1.15. At s_consensus = 0.79, the hard floor is s_model >= 0.67. (Current mixture at 0.45 walk-forward FAILS 0.67 cleanly.)
• (2b) Line-Free Count Calibration (Mean-Tracking Check): Regress realized official box saves S on standardized mu_hat (or logit p_model) on archive replay rows (no line conditioning): slope beta(S ~ mu_hat) must land in [0.85, 1.15], verifying the bottom-up mean is neither flat nor over-dispersed on its own scale.
3. Prong 3 — Doctrine Blend Gate (What Actually Feeds Fractional Kelly):
• Evaluate the out-of-fold probability blend p_blend(w) = w * p_model + (1 - w) * p_consensus (or log-odds equivalent) across the pre-registered grid w in [0.10, 0.35] on identical archive rows:
■ p_blend must show strictly positive paired log-loss uplift over pure p_consensus across w in [0.10, 0.25], with optimal w* >= 0.15 achieving paired gain >= 0.0010 AND >= 1.5 * SE_cluster, AND
■ Blended calibration slope must not degrade: slope(p_blend(w*)) >= s_consensus (>= 0.79 on these rows — moving calibration toward 1.00, never dragging it down).

2. Q2 — Saves Mean v2 Design, Ranking, Prohibitions, and Kill Bar
In NHL saves, E[Saves] = E[SOG_faced] * E[SV%]. Predictable cross-game variance in SOG_faced is ±4 to ±7 shots/game (~85–90% of why L moves from 22.5 to 32.5), whereas true goalie SV% skill (SD ≈ 0.008–0.012) moves expected saves by only ±0.25–0.35 saves/game. Mean v2 must therefore attack E[SOG_faced] directly while leaving the proven five-component game-script distribution untouched.
A. Ranking of Directions on the Table (Plus Mandatory Prohibitions)
1. Rank 1 (BUILD FIRST — Primary Engine of Mean v2): Walk-Forward Expected Shots Faced (Opponent Shot Volume + Own Defensive Suppression)
• Design: Log-linear / Ridge walk-forward rate model for expected regulation+OT SOG_faced, fed into the existing five-component mixture (no market line input):
■ 5v5 shot generation & suppression: Opponent SOG_for/60 blended with unblocked shot attempts (Fenwick_for/60, which stabilizes ~3x faster than SOG/60) and own team SOG_against/60 suppression (walk-forward, rink-adjusted). Expected effect: ±3–5 shots/game.
■ Special-teams shot delta: opp_PP_SOG/60 * E[own_PK_min] (penalty-prone teams facing high-volume PPs shift SOG_faced by +2 to +4 shots) minus own_PP_SOG/60 * E[opp_PK_min].
■ Venue & Home/Away offset: Walk-forward arena scorekeeper shot-counting bias (±2–3 SOG/rink) plus home/away split.
■ Bottom-up game-script / score-state prior: Expected team-strength margin from your bottom-up NHL game engine (underdogs trail more and face +1.5 to +2.5 extra shots; favorites lead and face fewer).
• Multiply E[SOG_faced] by a heavily shrunk multi-season (< s) career/prior goalie SV% (tightly bounded near [0.895, 0.918]).
2. Rank 2 (BUILD SECOND — Low-DOF, Zero-Leakage Booster): Rest and Travel
• Design: Apply own_B2B, opp_B2B, own_3in4, and road_trip_game >= 3 as <= 4 low-DOF covariates on team shot volume/suppression (not goalie SV%). A tired defending team on a B2B concedes +1.5–2.5 extra shots and takes more stick penalties (compounding the special-teams delta). Cheap, pregame-only, and orthogonal to Rank 1.
3. Rank 3 (CONDITIONAL — HYGIENE ONLY, DO NOT FIT PREGAME EXPOSURE ON BANK): Shift-Derived Starter Exposure
• Ruling: 163 bank games is far too small to fit a pregame starter hook/pull exposure model without overfitting and violating the < s rule — and you cannot fit it on bank games alone.
• Permitted use ONLY: Use the 163-game shift data strictly as a deterministic denominator & QA check (separating exact goalie_on_ice_TOI and empty-net shots against so team empty-net shots don't corrupt E[SOG_faced], and validating hook/pull rates as a realized exposure audit — never as a fitted pregame feature).
4. Rank 4 — FORBIDDEN FOR MEAN v2: Goalie Form State (M8 Closed-Form Player State Applied to Goalies)
• Explicit Prohibition: FORBID adding dynamic in-season M8 goalie form state to Mean v2 (and FORBID fitting any learned starter-exposure weights on the 163 bank games, and FORBID any market line L or market-implied shot input).
• Why: Rolling goalie SV% form is overwhelmingly noise (~10–15% signal), contributes < 0.3 saves of real signal per game, and — per RUL-20261202-B Section 3, Weakest Slot #4 — was already deferred past Dec 14 as the lowest EV/day candidate. Adding it now would inject between-row variance (Item 2 failure mode) exactly when Mean v2 must reduce it. Revisit only post-Month 1 if Rank 1 + Rank 2 leave a residual form signal >= 2.0 * SE_cluster on out-of-time data.
B. Paired Test & Kill Bar for Mean v2 (M_v2 vs. Current Mean M_v1)
Run M_v2 (Mean v2 + identical five-component mixture + priced-population level guard) paired against M_v1 (current mean + identical mixture + guard) on both the archive replay and the 349-row live bank under identical walk-forward protocols (hyperparameters < s, cluster-SE by goalie_game_id). Pass ALL 5 bars or KILL Mean v2:
1. Mean Movement With Reality & Line: Corr(mu_v2, L) - Corr(mu_v1, L) >= +0.15 on archive replay, AND count RMSE on official box saves S drops by >= 0.10 saves (R^2(S, mu_v2) - R^2(S, mu_v1) >= +0.03).
2. Paired Log-Loss Lift: Archive walk-forward paired log-loss gain (LL_v1 - LL_v2) >= 0.0050 AND >= 2.0 * SE_cluster, with non-negative (>= 0) paired log-loss gain on the 349-row live bank.
3. Slope Recovery (Prong 2 of Q1): Archive walk-forward standalone slope rises from 0.45 to >= 0.67 (>= 0.85 * 0.79) and <= 1.15, with line-free OLS slope beta(S ~ mu_v2) in [0.85, 1.15].
4. Bias Preservation (Prong 1 of Q1): Archive walk-forward probability bias stays <= 1.25pp and live-bank probability bias stays within ± 1.50pp (95% cluster-bootstrap CI covers 0).
5. Consensus Blend Uplift (Prong 3 of Q1): p_blend(w) using M_v2 beats pure p_consensus on paired archive walk-forward log-loss across w in [0.10, 0.25], with optimal w* >= 0.15 achieving paired gain >= 0.0010 AND >= 1.5 * SE_cluster.

3. Q3 — Rebounds Wiring During the Dec 7–12 Shadow Race & 0.48 Over Wall
1. Desk Wiring Decision: KEEP IT OFFLINE (Parallel Shadow Only) Until Dec 13.
• Do NOT feed the bottom-up rebounds probabilities into the live props desk's blend during Dec 7–12 (nor into any verified paper slate).
• Why:
1. Feeding the challenger into the live props desk destroys the unconfounded control arm of the Dec 7–12 shadow race and invalidates continuity of the desk's verified paper slates (Nov 30–Dec 13).
2. Clearing offline Tier-2 OOF folds (ECE 0.0146, slope 0.890, bias -0.32pp) validates the statistical model, not live production feature extraction (T1/T2 real-time injury/lineup sync, book-touch hydration, midnight slate cutoff). A live wiring failure (silent NaN, stale T2 minutes, wrong book touch) would be scored as a model failure.
3. At micro-canary stakes ($5/mkt, $15/night), the 6-day dollar opportunity cost of waiting until Dec 13 is negligible against the cost of a confounded race.
2. Weight Cap (For Parallel Shadow Scoring During Dec 7–12 AND Live Cutover on Dec 13):
• Anchor the shadow challenger blend to the verified consensus optimum (0.22 to 0.24), NOT the incumbent-only optimum (0.56).
• Primary Shadow Challenger (Challenger_B1/B2) weight: w = 0.23, with a hard promotion cap of w_cap = 0.25 against market consensus (standing doctrine: heavy blend to market before log-growth Kelly sizing).
3. The 0.48 Over Wall: HOLD LOCKED ON LIVE DESK; RE-READ ONLY AT THE Dec 13 READ.
• Do not touch or relax the p_blend < 0.48 Over wall before Dec 13. Because the live props desk remains on the incumbent panel (which carries +1.26pp Over bias in [0.40, 0.48)) — removing 0.48 early would immediately re-expose live capital to the exact bias RUL-20261130 shut down.
• Instead, run two parallel shadow arms on identical live snapshots and REST-rechecked touches during Dec 7–12 (using the post-price-verdict arm structure from RUL-20261202-B Section 4):
■ Challenger_B1: Bottom-up blend (w = 0.23 vs. consensus) WITH p_blend < 0.48 Over wall active.
■ Challenger_B2: Bottom-up blend (w = 0.23 vs. consensus) WITH Over wall lowered to 0.40 (isolating the [0.40, 0.48) slice where bottom-up offline bias is -0.32pp).
• Exact Dec 13 Promotion & Wall-Relaxation Decision Rules:
■ Promote bottom-up into live props desk (w = 0.23, cap 0.25) on Dec 13 if: across Dec 7–12 (6 slates), Challenger_B1 logs >= 99% clean live feature hydration (zero NaN / null silent aborts), beats or matches incumbent on paired shadow log-loss / Brier, and achieves mean CLV >= +1.5c (and >= incumbent mean CLV) across >= 15 REST-verified fires.
■ Relax Over wall from 0.48 to 0.40 on Dec 13 ONLY IF: the [0.40, 0.48) slice inside Challenger_B2 produces >= 10 distinct REST-verified candidate fires across Dec 7–12 with mean CLV >= +1.5c AND realized Over bias inside ± 1.50pp (95% cluster CI covers 0). If < 10 fires occur in [0.40, 0.48), promote the blend (w = 0.23) on Dec 13 while holding the 0.48 wall until 15 combined shadow/live fires in [0.40, 0.48) clear the bar.

4. Ordered Next-Steps List
1. Immediate (Dec 2–3, Saves Mean v2): Freeze the five-component mixture + priced-population level guard (distribution solved). Build Saves Mean v2 using Rank 1 (opp 5v5 SOG/Fenwick + own suppression + PP/PK + rink bias + bottom-up score-state x shrunk < s goalie SV% prior) + Rank 2 (rest/travel on team shot volume). Do not wire M8 goalie form state or 163-game bank exposure fits.
2. Dec 3–5 (Saves Validation): Grade Mean v2 paired against current Mean v1 on identical archive replay rows and the 349-row pinned bank under the 5-part Q2 kill bar and 3-prong Q1 reading rule (s_model >= 0.67, line-free OLS slope [0.85, 1.15], positive consensus blend uplift with slope(p_blend(w*)) >= 0.79).
3. Dec 6 (Saves Gate Read): Apply the Q1 3-prong reading rule + RUL-20261202 Kalshi liquidity bar (>= 60% non-null touch, spread <= 4c, depth >= $10, K >= 4). If Mean v2 fails s_model >= 0.67 or liquidity remains dead, hold NHL saves in shadow and do not let it displace NBA MOD-03e (Dec 5–8).
4. Dec 2–6 (Rebounds Wiring Prep): Keep the live / verified props desk on the incumbent panel (0.48 Over wall locked) to finish its RUL-20261130–RUL-20261202-A verified run (Dec 5–6), then stand up parallel shadow mode (Challenger_B1 at w = 0.23 with 0.48 wall; Challenger_B2 at w = 0.23 with 0.40 wall; plus w = 0.35 sensitivity arm) so all 6 slates (Dec 7–12) record paired REST-rechecked depth and CLV on identical timestamps.
5. Dec 13 (Rebounds Read & Cutover): Execute the clean cutover to w = 0.23 (w_cap = 0.25) and evaluate the 0.48 -> 0.40 Over wall decision strictly by the Dec 13 rule (>= 10 fires + mean CLV >= +1.5c + bias within ± 1.50pp).

--- END OF VERBATIM TEXT ---

## Parent disposition (Dec 2, 2026)

- Q1 reading rule ADOPTED for the Dec 6 saves read: it supersedes the
  RUL-20261202 raw standalone slope prong. Bias prong currently passes;
  the live questions are the relative slope floor (0.67) and the blend
  gate, both of which turn on Mean v2.
- Q2 design ADOPTED as the Saves Mean v2 build spec (Rank 1 + Rank 2;
  shifts as hygiene/QA only; goalie form state and any market-line input
  forbidden). Build queued as the next NHL lane; grading Dec 3-5 under
  the 5-part kill bar.
- Q3 ADOPTED in full: the desk stays on the incumbent panel with the
  wall locked at 0.48; parallel shadow arms B1 (w = 0.23, wall 0.48) and
  B2 (w = 0.23, wall 0.40) plus a w = 0.35 sensitivity arm stand up in
  the Dec 2-6 prep window so all six Dec 7-12 slates record paired,
  REST-rechecked depth and CLV; the Dec 13 promotion and wall rules are
  as written in the ruling.
- No conflict with any owner directive in this ruling; nothing in it
  requires Luc's separate disposition.
