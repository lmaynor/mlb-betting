# RUL-20261202 — Neon Stage 0 closing consult + refit program implementation review (VERBATIM)

Provenance: Gemini 4 Neon, thinking level Extra High, Google AI Studio standing conversation ("Operational Review And Live Oversight"), Dec 1, 2026, sent 8:25 PM CT, response dated Dec 2, 2026, 02:25Z. Consult dispatched by the parent at Luc's direction ("Get it done with neon"). Note: the response signs itself "Argon (External Architecture Reviewer)" following the standing conversation's established format; the answering model was verified as Neon by the browser task. Saved verbatim before any summary, per the external-reviewer rule.

Parent disposition (not part of the ruling): Stage 0 closes on the two waivers below; the waiver block goes into the Gate 0 memo verbatim. Part 2's corrections are binding inputs to the Dec 2-4 engine build briefs: regime-conditional OT minutes, blowout/foul-hook factorization, regime-conditional quadrature, T3 renormalization to T1 totals, calibration inside the generative distribution, shared minutes draw + PTS >= 3*3PM identity, T5 rink bias + empty-net truncation; the Dec 6 saves gate uses the REVISED bars in Part 2(b), superseding RUL-20261201-B's; the three cheap tests (Dec 3 trunk contract validator, Dec 4 RAM stress benchmark, Dec 5 greenfield tape audit) join the build sequence; the two-ping Phase 2 freeze rule is replaced per Part 2(d) and TWO-PING-GATE.md is amended accordingly.

---

RULING ID: RUL-20261202 (Stage 0 Closing Consult & Refit Program Review)
TO: Luc (Owner, beezy)
FROM: Argon (External Architecture Reviewer)
DATE: December 2, 2026, 02:25Z

PART 1 — Stage 0 Closing Consult: Two Data-Conformity Residuals
(a) Gate 0 Decision: Accept Both Residuals or Hold the Gate?

ACCEPT both residuals as bounded, explicitly documented waivers and CLOSE Stage 0 now. Do not hold Gate 0 and stall the Dec 2–4 NBA engine build window.

Why Residual (1) clears on waiver: 25 uncovered 2025-26 playoff games represent 0.48% of the 5,255-game (2.59M PBP event) training archive. Covered games already score 99.24% against the 95% gate. Holding Stage 0 to recover 25 playoff games is negative-EV engineering twelve days before Month 1 (Dec 14), provided those 25 games are explicitly quarantined out of all lineup-dependent feature extraction (T2 minutes allocator, T3 PBP on/off reallocation) so partial/unresolved stints never silently enter the training matrices.

Why Residual (2) clears on waiver for Stage 0 only: The frozen 2026-27 holdout is explicitly excluded from model fitting and OOF calibration. A < 99% conversion rate on 3 of 4 fields does not corrupt Stage 0 training outputs—provided the waiver strictly confines the current adapter to approximate macro sanity checks and bars its use for Tier 2 live-capture equivalence (>= 98.5% exact / p99 <= 0.5c over >= 5 games) or live 2026-27 in-season feature refreshes until patched (see (c)).

(b) Exact Wording for the Stage 0 Gate Memo

Insert the following verbatim waiver block into the Gate 0 closing memo:

Stage 0 Data-Conformity Waivers (Approved under RUL-20261202):
Stage 0 closes on the 5,255-game (2.59M PBP event) NBA training archive with two bounded conformity waivers:

Lineup-Resolution Residual (2025-26 Playoff Slice): Aggregate lineup resolution on the 2025-26 playoff slice is 92.88% against the 95% gate. The 2.12pp shortfall is entirely attributable to 25 uncovered playoff games previously accepted as missing (0.48% of the 5,255-game archive); covered games score 99.24%. Control: All 25 uncovered games are hard-excluded (quarantine_manifest) from PBP stint and lineup-dependent training (T2, T3) to prevent partial-lineup contamination. No imputation is permitted.

Frozen 2026-27 Holdout Dialect Adapter Residual: The V3-to-V2 dialect adapter converting the frozen 2026-27 holdout feed to training schema scores below the 99% parity bar on 3 of 4 checked fields. Control: The current adapter is restricted solely to approximate macro sanity checks and is strictly prohibited from model fitting, out-of-fold calibration, 2026-27 rolling feature updates, and Tier 2 live-capture PBP reconstruction (>= 98.5% exact / p99 <= 0.5c) until remediated to >= 99% on all 4 of 4 fields.

(c) Do the hoopR References Change the Answer, and What Is the Smallest Pre-Dec 10–11 Fix?

Neither reference justifies holding Stage 0 tonight, but they split cleanly on pre- vs. post-Dec 10–11 priority:

Residual (1) (hoopR substitution tracking + gamerotation resolver) — DEFER PAST Dec 10–11 (Post-Month 1 Backlog): Covered games are already at 99.24%, and recovering 25 historical playoff games adds < 0.5% sample size with zero effect on Dec 2026 regular-season execution. Do not spend dev VM cycles or code-hand quota porting gamerotation before Month 1 opens.

Residual (2) (hoopR V3-to-V2 PBP converter) — CHANGES PRE-Dec 10–11 PRIORITY (Fix Before Canary, Do Not Defer): The 2026-27 dialect is the current live season's PBP schema. If post-game PBP batch reconstruction for Tier 2 in-play equivalence (>= 98.5% exact / p99 <= 0.5c over >= 5 games) or 2026-27 in-season feature updates (T3/T4) passes V3 PBP through an adapter failing < 99% on 3 of 4 fields, Tier 2 validation will fail on schema mismatch rather than model error.

Smallest Fix Worth Doing Before Dec 10–11 (Execute Dec 4–5, once the main code hand returns ~Dec 3): Do not port all of hoopR. Extract only the deterministic V3-to-V2 mapping logic for the 3 failing fields (specifically hoopR's event/action/sub-type code table, ISO-8601 PTxxMxx.xxS clock parser, and player-ID/shot-descriptor slot translation), patch the dialect adapter, and run a single regression test verifying >= 99% field parity on all 4 of 4 fields against the frozen 2026-27 holdout before launching the 5-game Tier 2 batch reconstruction (Dec 6–9).

PART 2 — Implementation Review of the Per-Market Refit Program (RUL-20261201-B/C)
(a) Three Highest-Risk Implementation Joints & Earliest Cheap Test to Expose Each

Joint 1 — The Dec 2–4 Trunk Interface Handoff (T1–T4 Built by Runtime Substitutes Under Quota Exhaustion, Consumed by Four Rebuilds Dec 5–8):

Failure Mode: T1–T4 are being written while the primary code hand is quota-exhausted (~Dec 3), then immediately consumed by points/combos (Dec 5–8), rebounds v2 (Dec 6), and assists/threes (Dec 7–8). A single silent mismatch in player-ID keying, regime ordering (normal/blowout/OT), conditional vs. marginal minutes columns, or feature-timestamp lookahead will propagate silently into every downstream market and blow up the Dec 12 fleet calibration audit.

Earliest Cheap Test (Dec 3, before full trunk fitting): Ship a 50-line Frozen Trunk Contract Validator (trunk_contract_check.py) run on a 10-game (20 team-game) slice asserting: exact schema/dtypes, sum(regime_probs) == 1.0, exact regime-conditional team-minutes conservation (see (c)), zero NaNs, strict pre-tip timestamp monotonicity (zero leakage), and a dry-run end-to-end read by both a stubbed quadrature consumer and a stubbed 4,000-draw MC consumer.

Joint 2 — RAM Exhaustion (~3.2GB Usable Across 2 Fit Slots) During the Dec 5–8 Collision (4,000-Draw MC + Copula vs. Rebounds v2 & Assists/Threes):

Failure Mode: ~3.2GB usable RAM divided across 2 concurrent fit slots leaves <= 1.3GB real headroom per slot after OS/Python overhead. Materializing a 4,000-draw Monte Carlo array across ~100,000 player-game rows in float64 consumes 3.2GB for one tensor alone (1.6GB even in float32), before copula Cholesky factors or OOF cross-validation folds—while Slot 2 concurrently holds 2.59M PBP events or runs Dec 6 rebounds v2 / Dec 7–8 assists/threes. The Linux OOM killer will terminate mid-fit and destroy your Dec 6–8 schedule.

Earliest Cheap Test (Dec 4 evening, before launching Dec 5–8 fits): Run a 100-game synthetic stress benchmark of the 4,000-draw MC + copula evaluator and a 5-fold OOF quadrature fit under cgroup/ulimit cap at 1.2GB (measuring peak RSS via /usr/bin/time -v), enforcing chunked game-batch streaming (float32, <= 50 games per chunk) and requiring peak RSS < 900MB per fit slot before launching any full-archive training job.

Joint 3 — Dec 9–11 Greenfield Overload Colliding with Live In-Play Canary & Dec 12 Audit (CBB Game Lines, NHL Game Lines/Points, Steals, Blocks, NHL Blocked Shots):

Failure Mode: Building five brand-new markets from scratch in 72 hours (Dec 9–11)—three of which (steals, blocks, NHL blocked shots) are extreme zero-inflated low-count markets—at the exact same time as operating the Dec 10–11 live NBA in-play canary and immediately ahead of the Dec 12 fleet calibration audit (4 proxy-translation bars) and Dec 13 promotions will either starve operator debugging on core NBA/NHL profit lanes or push uncalibrated tail-noise models into the Dec 12 gate.

Earliest Cheap Test (Dec 5, 15-minute tape audit): Query your banked Kalshi and Polymarket US tapes plus BestBook panel coverage for all five Dec 9–11 markets. Any market lacking >= 50 banked two-sided snapshots with spread <= 4c, depth >= $10, and panel K >= 4 gets cut from Dec 9–11 and deferred past Dec 14, protecting Points/Combos, Rebounds, Assists/Threes, NHL Saves, and In-Play WP.

(b) Audit of the Dec 6 Saves Gate Read (400+ Banked Rows; Bias < 1.25pp, Slope in [0.85, 1.10])

As specified, the Dec 6 gate is statistically unsound if evaluated on realized binary outcomes, and asymmetrically mis-specified on slope. Move the bars as follows:

Statistical Power Trap on N = 400 Binary Outcomes: For 400 independent Bernoulli trials near p = 0.50, the binomial standard error of realized outcome bias is SE = sqrt(0.25 / 400) = 2.50pp. A < 1.25pp gate is only 0.5 sigma: a perfectly unbiased true model (true bias = 0.00pp) will fail < 1.25pp 61.7% of the time by pure sampling noise (and > 75% of the time if the 400+ rows are clustered multi-line/multi-snapshot quotes from ~50–80 distinct goalie-starts!). Similarly, on N = 400 binary outcomes, the standard error of logistic calibration slope is ~0.13–0.18, making [0.85, 1.10] a coin-flip rejector on a true 1.00 slope.

Dangerous Slope Asymmetry ([0.85, 1.10]): Allowing slope down to 0.85 (-0.15 overconfidence / under-dispersion) while capping upside at 1.10 (+0.10 conservatism) is backward for fractional Kelly sizing. Overconfidence (slope < 1.0) directly causes over-betting and negative log-growth; mild conservatism (slope in [1.00, 1.15]) is Kelly-safe.

Missing Market-Viability Check: Remember tonight's funnel autopsy showed NHL saves produced zero audit rows and panel coverage failed most markets. Passing calibration on an unquotable surface yields $0.

Revised Dec 6 Saves Gate Bars (Split Historical OOF vs. Live Banked Tape):

Historical OOF Archive Gate (N >= 2,000 distinct goalie-starts, 1 main line/start): Keep realized bias < 1.25pp (well-powered at SE <= 1.1pp), and invert slope to [0.90, 1.15] (strictly tighter against overconfidence).

Live Banked Read (400+ rows deduplicated to unique (goalie, game, line) markets, cluster-SE by goalie_game_id):

Against devigged closing consensus (p_close, continuous low-variance target): Mean bias |E[p_model - p_close]| <= 1.50pp, slope of p_close on p_model in [0.90, 1.15].

Against realized binary outcomes (400+ rows): Replace the < 1.25pp point cliff with |realized_bias| <= 2 * SE_cluster (95% cluster-bootstrap CI covers 0) AND out-of-sample Brier/log-loss improvement > 0 vs. baseline.

Executable Liquidity Bar: >= 60% of listed Kalshi NHL saves markets have non-null touch (spread <= 4c, depth >= $10) and valid panel coverage (K >= 4) — if 0 executable coverage persists, hold NHL goals shadow wiring (Dec 5–6) from live promotion.

(c) Trunk Design Flaws That Will Silently Corrupt Downstream Models If Built As Specified

Four specific defects in T1–T5 and the conversion layer will silently poison downstream prices if coded literally as specified:

T2 Exact 240-Minute Sum Constraint Applied Across All 3 Regimes (Breaks Overtime):

An NBA overtime game allocates 265 team-minutes (290 for 2OT), not 240. Forcing an exact 240-minute sum constraint onto the overtime mixture component silently shaves >= 25 team-minutes (~10.4%) off every OT realization—precisely the upper tail that prices counting-stat Overs.

Fix: Make the sum constraint regime-conditional: 240.0 in regulation regimes, and 240.0 + 25.0 * E[OT_periods | OT] (265.0 for 1OT / 290.0 for 2OT) in the OT regime.

T2 Conflating Blowout and Foul Hook Into a Single Mixture Regime (Inverts Joint Covariance):

A blowout is a team-level macro event (driven by T1 margin) where all 5 starters sit together (positive correlation among starters' minutes). A foul hook is an idiosyncratic player-level event where 1 starter sits while the other 4 starters and backup play more minutes at higher usage (negative correlation among starters). Merging both into one regime corrupts the joint minutes covariance matrix and produces wrong correlations in the Points/Combos copula.

Fix: Factor T2 into a team macro regime (normal / blowout / OT, conditioned directly on T1 margin/OT probabilities) composed with an independent player-level foul-hook truncation whose shaved minutes redistribute only to non-fouled teammates within the 240-minute constraint.

Unconditional Rate Quadrature & Un-Normalized T3 Injury Elasticities (Re-Introduces Mean Bias & Double-Counting):

Quadrature Failure: Integrating a static rate lambda over the marginal minutes distribution dF(m) assumes rate and minutes are independent. In reality, a starter pulled at 28 minutes in a 25-point win posted an elevated per-minute scoring/assist rate during those 28 minutes, whereas a bench player getting 24 garbage-time minutes shifts usage sharply. Quadrature must integrate regime-conditional pairs sum_r P(r) * integral P(Y | lambda_r, m) dF(m | r).

T3 Conservation Failure: PBP on/off elasticities are estimated from in-game bench stints (not full-game starter promotions) and do not sum to zero across a 5-man unit when 2+ players are injured. Without re-normalizing summed player expectations (sum_i E[PTS_i], sum_i E[FGA_i]) back to T1's implied team total and pace, T3 silently inflates team totals by 5–15% and re-introduces the exact points mean bias you are trying to fix.

Post-Hoc Out-of-Fold Beta Calibration & Uncoupled MC Accounting Identities (plus T5 NHL Score-State/Arena Bias):

Beta Calibration Tail/Ladder Corruption: Applying out-of-fold Beta calibration (logit(p_cal) = c + a*log(p) - b*log(1-p)) directly to threshold probabilities P(Y >= k) after quadrature/MC can (i) break alt-ladder monotonicity (P(Y >= k+1) > P(Y >= k)), (ii) decouple single-stat marginals from Points/Combos copula probabilities, and (iii) explode in the [15c, 25c] and [75c, 85c] tails due to log(p)/log(1-p) divergence if fit mainly on 50c lines. Fix dispersion inside the generative distribution first (minutes variance + negative-binomial dispersion) so raw slopes hit [0.90, 1.10], then constrain any post-hoc Beta/Platt calibration to a single monotone calibration curve checked separately across [0.15, 0.35], [0.35, 0.65], and [0.65, 0.85] bins.

MC Accounting Identity: Inside the 4,000-draw MC, all stats for a player (PTS, REB, AST, 3PM) must draw from the same shared minutes draw m_draw before applying the residual rate copula, and enforce PTS >= 3 * 3PM (ideally simulating 2PM, 3PM, FTM components or truncating PTS).

T5 NHL Saves Trap: Goalie saves depend on opponent shot volume, score-state trailing surges, empty-net goalie pull truncation (~1.5–2.5 min lost when trailing by 1–2 goals late), and rink-specific NHL scorekeeper shot-counting bias (±2–3 SOG/game across arenas). Omitting rink bias and empty-net truncation in T5 will silently blow the Dec 6 saves bias gate.

(d) Audit of the Fox-Only Three-Phase In-Play Protocol & One Mandatory Change

Verdict: Mechanically viable as a Fox-only interim design (24.8s median lead on 178 of 180 states after the home feed failed at 74% HTTP 403), EXCEPT the 45s wall-clock ESPN drift freeze is structurally broken relative to a 24.8s median lag.
(Operational hygiene note on Phase 2: ensure the two Fox offensive polls verify a fresh non-cached response—distinct upstream timestamp/sequence or >= 2s poll spacing—plus non-STATE_INCOMPLETE status, so two rapid hits to a cached Fox CDN object do not trivially satisfy the two-ping gate.)

The ONE Change to Make — Replace the Raw 45s Wall-Clock ESPN Drift Freeze with a Game-Clock-Anchored ESPN Reconciliation Freeze:

Why the raw 45s wall-clock timer fails in both directions:

False freezes on normal ESPN lag: With Fox leading ESPN by a median of 24.8s, right-tail ESPN poll hiccups, timeouts, and foul delays routinely push Fox–ESPN wall-clock lag past 45s (< 2x median) even when Fox is 100% accurate. A raw 45s wall-clock freeze repeatedly halts the engine during normal ESPN slowness.

Late freezes on real Fox hallucinations: Conversely, if Fox publishes a phantom or reverted score at Q3 07:20 and ESPN advances past Q3 07:20 to Q3 07:10 at t = 25s wall-clock still showing the lower score, ESPN has already proved Fox is wrong—waiting until 45s wall-clock leaves the engine trading on corrupted state for 20 extra seconds.

Exact Replacement Rule: Compare game time (period, game_clock), not raw elapsed wall-clock seconds:

Immediate Divergence Freeze (0s delay): The instant ESPN's (period, game_clock) advances at or strictly past the (period, game_clock) of a Fox scoring state while still disagreeing on score, trip a hard DRIFT FREEZE immediately (halts offensive fires, keeps Phase 1 defensive cancels active).

ESPN-Behind Hold (No False Freeze at 45s): While ESPN's (period, game_clock) remains behind Fox's scoring state, classify it as WITNESS_LAGGING (not Fox drift), cap offensive exposure to 1 ESPN-unconfirmed entry per game until ESPN's clock crosses and confirms the state, and trip a WITNESS_DEAD freeze only if ESPN's clock fails to advance at all for 90s wall-clock.
