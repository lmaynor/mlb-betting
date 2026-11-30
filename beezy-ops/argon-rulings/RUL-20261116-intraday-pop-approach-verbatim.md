# RUL-20261116-intraday-pop-approach — Argon ruling, VERBATIM

Consult: intraday distribution-pop approach bake-out (RES-11) + AUT-01 criterion 7 + Dec 15 NBA gate replacement + discovery-freeze scope.
Packet: ~/workspace/beezy/argon-packets/intraday-pop-approach-2026-11-16.md
Conversation: https://gemini.google.com/app/3419d07fb329a6d5
Obtained: 2026-11-16 via the Gemini web UI (Beezy fyi notebook), saved verbatim before any summary, per standing protocol.

---

MAIN ASK: RES-11 Intraday Distribution-Pop Screen Specification

RES-11 tests whether frozen pre-game production distributions (NBA Form A: points, rebounds, threes; NHL trained: SOG, saves) can identify stale or mispriced soft-book intraday quotes before the market converges, without falling into LAD-05's winner's-curse trap (where the gated tail slice sits 6–16pp below predicted exceedance) or buying unpriced injury/lineup news.

1. Anomaly Definition

Core Signal (pop_delta): For a given (game_id, player_id, stat, line, side) at snapshot timestamp t, evaluate each eligible bettable book b independently:

Δ_pop(b,t) = P_dist(side) − q_book(b,side,t)

where P_dist(side) is the frozen pre-game distribution probability (using the skewed threes+non-three marginal for NBA points) and q_book(b,side,t) = 1/decimal_odds(b,side,t) is the raw vig-inclusive implied probability of the bettable price (not de-vigged, because you pay the vig when executing).

Why Each Book Separately (Not Softest-Only, Not Consensus-Only):

Evaluate each book separately so the replay and shadow retain the full book-level distribution of soft outliers and can enforce venue-specific freshness and hold rules.

Deduplicate execution/shadow triggers per (game_id, player_id, stat, line, side) to the first qualifying sighting (t_0) per book (with a 30-minute re-arm cooldown only if the book reprices back inside threshold and pops again) so multi-snapshot persistence doesn't inflate sample counts.

Delta Grid & Upper Cap (Winner's-Curse Ceiling):

Sweep δ ∈ {0.030, 0.045, 0.060, 0.080} (3.0pp to 8.0pp), with 0.045 (4.5pp) as the primary pre-registered operating point.

Hard Upper Cap (pop_delta <= 0.120): Any divergence > 12.0pp is automatically rejected as stale-feed/injury news or model tail error (consistent with the standing MAX_BLEND_EV = 0.10 / 3–12pp soft-layer cap).

Minimum Quote Freshness & Book Eligibility:

Target book quote age: age_sec(b, t) <= 300s (5 minutes) at snapshot t.

Odds & line hygiene: Bettable American odds in [-250, +300] (q_book in [0.250, 0.714], excluding extreme longshots where tail calibration breaks), and two-way quote required on the target book (or ≥ 3 two-sided peer books at the exact same line) with target book two-way hold ≤ 7.5% (except two-sided FanDuel/Hard Rock alt ladders where hold ≤ 9.5% and Power "log" de-vig is logged for peer comparison).

First-sighting vs. Any-snapshot: Evaluate on any intraday snapshot t within [T-14h, T-30m], recording the first qualifying sighting (t_0) per (book, game_id, player_id, stat, line, side) as the trigger timestamp (because soft books post and reprice at staggered times through the day, whereas T-14h opener-only would miss midday soft postings).

2. Context Guards (News vs. Error Filtering)

Guard / Rule / Condition / Action / Rationale

G1. Time-to-Tip Cutoff — mins_to_start < 30 (NBA & NHL) or mins_to_start > 840 (14h) — HARD VETO — Blocks late NBA scratch window and NHL warm-up line rushes (T-35m to T-15m).

G2. Injury / Availability State — Player is Out / Doubtful / IR, OR any rotation teammate (≥ 15 mpg NBA / top-6 skater or starting goalie NHL) on either team had an official status change (GTD, Questionable, Out, Available) within the last 20 minutes or remains unresolved Questionable/GTD inside T-90m — HARD VETO — Frozen pre-game distributions lack live teammate usage redistribution; 20m lockout lets ≥ 4 books reprice post-news.

G3. NHL Starting Goalie Gate — For nhl:saves (and skater props when opposing starter flips), starting goalie unconfirmed or confirmed starter differs from P_dist's assumed goalie — HARD VETO — Goalie confirmation is the primary step-function shock in NHL props.

G4. Surrounding Line-Move Velocity — Leave-target-out consensus probability on the same (player, stat, line, side) moved against P_dist by ≥ 2.0pp over [t - 30m, t], OR moved toward P_dist by ≥ 3.5pp in < 15m (active steam wave) — HARD VETO — Adverse consensus move = stale model facing breaking news; violent steam wave = high pickoff / unfilled chase risk.

G5. Cross-Book Dispersion — Among ≥ 3 active peer books at the exact line (with peer age ≤ 25m), cross-book implied probability dispersion disp > 0.060 (> 0.045 if exactly 3 peers) — HARD VETO — Wide peer dispersion indicates unsettled news repricing across books rather than a single soft outlier.

G6. Stale-Opener Flag — Target book quote_ts unmoved since open while consensus main line shifted ≥ 1.5 units (pts/reb/SOG/saves) or ≥ 0.5 threes — FLAG (replay) / HARD VETO (shadow) — Fading unmoved openers historically loses (-6.9% ROI); log in replay to confirm on NBA/NHL, hard-veto in forward shadow.

G7. Intraday Window Tag — opener (22:30–01:30 CT / 09:00–13:00 CT) vs. midday (13:00–T-90m) vs. late (T-90m–T-30m) — FLAG — Stratifies where soft-line persistence vs. news pickoff concentrates without fragmenting the primary gate.

3. Judgment Metrics, Numeric Bars, and Two-Stage Schedule

Adopt the amended AUT-01 retention-and-drift framework, paired with a realized calibration check so a pop cannot pass on phantom closing drift if the fired slice still loses on outcome:

Co-Primary Metrics (all game-day-clustered 95% CIs on G−1 df):

Gross Dislocation Retention (R_ret):

R_ret = [1/N Σ (P_cons,close(i) / q_book(i)(t_0) − 1)] / [1/N Σ (P_cons,t_0(i) / q_book(i)(t_0) − 1)]

(Note: where P_cons,t_0 is unavailable because t_0 is an early opener before 3 peers post, evaluate retention on the peer-anchored subset AND report raw closing price-ratio CLV 1/N Σ (P_cons,close / q_book(t_0) − 1) across all triggers.)

Realized Flat-Stake ROI (ROI_flat): Settled return at the fired book's t_0 decimal odds (minus 0.37% execution drag for exchange venues; 0% drag for retail sportsbooks).

Fill-Selection / Post-Sighting Drift Diagnostic (Delta_drift): ΔP_cons,close − t_0 = 1/N Σ 100(P_cons,close(i) − P_cons,t_0(i)) in percentage points (and in forward shadow, FILLED - ALL_GATE_PASS drift differential where fill availability at t_0 + 1 snapshot is observed).

Two-Stage Schedule & Pre-Registered Pass Bars:

Stage 1: Offline Replay — Nov 17–21, 2026 (5 days; zero new spend, banked OddsAccum + AUT-01 + PRD-04 intraday snapshots) — Pooled: N ≥ 600 triggers across G ≥ 12 game days. Per-slice floor: n ≥ 100 per (sport, stat) across G ≥ 8 days (NHL saves evaluated separately if n < 100).

1. Closing Price-Ratio CLV: Mean ≥ +1.50% AND 95% lo CI > +0.50%
2. Dislocation Retention (R_ret): ≥ 0.55 (on peer-anchored subset, n ≥ 250)
3. Post-Sighting Consensus Drift: ≥ −0.50pp
4. Settled Flat ROI: ≥ +2.0% AND 95% lo CI > −1.0%
5. Winner's-Curse Calibration Floor: Realized win rate minus P_dist ≥ −3.0pp (and ≥ −1.5pp vs. P_cons,close)

Stage 2: Forward Live Shadow — Nov 22 – Dec 13, 2026 (21 days; read-only shadow logger, $0 stake, untouched AUT-01 & PRD-04 jobs) — Pooled: N ≥ 400 settled shadow triggers across G ≥ 14 game days. Per-slice floor: n ≥ 75 per passing (sport, stat) slice.

1. Closing Price-Ratio CLV: Mean ≥ +1.50% AND 95% lo CI > +0.50%
2. Dislocation Retention (R_ret): ≥ 0.50
3. Drift & Fill-Selection: All-trigger drift ≥ −0.50pp; next-snapshot-available (FILLED) drift ≥ −1.00pp with fill-selection gap ≥ −0.75pp
4. Settled Flat ROI: Mean ≥ +1.5% AND 95% lo CI > 0.0%
5. Winner's-Curse Calibration Floor: Realized win rate minus P_dist ≥ −3.0pp

4. Winner's-Curse Control (Preventing LAD-05's 6–16pp Tail Failure)

LAD-05 proved that when P_dist diverges sharply from a converged market, the model is usually wrong. RES-11 neutralizes winner's curse through four structural locks:

Market-Anchored Peer Corroboration (Mandatory): A soft book's price is only a pop if at least 2 peer books (or ≥ 1 sharp book in {Pinnacle, Novig, ProphetX}) already sit at least 1.5pp closer to P_dist than the target soft book (P_peer,med − q_book ≥ 0.015). If P_dist is out on an island while all active books agree with the target price, P_dist is wrong—block the trigger.

Upper Divergence Cap (pop_delta <= 0.120) + Model-vs-Peer Gap Cap (P_dist - P_peer_med <= 0.060): Prevents extreme model overconfidence from firing when a book is only slightly off consensus.

Two-Snapshot Persistence Filter (Tested in Replay, Binding if Fill-Selection Gap > 0.75pp): Require the target book's soft price to survive across two consecutive snapshots (≥ 5m apart) without an adverse consensus move ≥ 1.0pp. In Stage 1 replay, evaluate both 1-snapshot (t_0) and 2-snapshot (t_1) triggers; promote the 2-snapshot rule to mandatory if it eliminates phantom transient scrapes while retaining ≥ 60% of volume.

Explicit Fired-Slice Calibration Gate: Require ȳ_fired − P̄_dist,fired ≥ −3.0pp in both stages—directly rejecting any slice that reproduces LAD-05's -6pp to -16pp overconfidence signature.

5. Relation to Running Programs & Isolation Boundaries

Strict Isolation Through Dec 1 & Dec 16: RES-11 runs as a standalone, zero-stake shadow detector and watch/alert research feed (res11_intraday_pops table). It must not write to bets, alter AUT-01 runner thresholds/logs (Nov 16–30 window, scored Dec 1), or inject rows into PRD-04 Daily Card officials (day-8 read Nov 24, day-30 Dec 16).

Downstream Routing Only After Stage 2 Pass (Earliest Dec 14):

Exchange triggers (Novig / Kalshi): Route as an additive candidate stream into AUT-01 Phase 1/2 (AUTOPILOT_ELIGIBLE).

Retail soft-book triggers (FanDuel, DraftKings, Hard Rock, BetMGM, Caesars): Surface in /ev Scanner (Market Outliers / Intraday Pops view) and optionally as a gated PRD-04 signal source only after passing PRD-04's own 7-day shadow bar.

6. Pre-Registered Kill Criteria

Kill Stage 1 (Offline Replay, Nov 21) Immediately If:

Pooled triggers fail to reach N = 600 across G ≥ 12 days at δ = 0.030 (insufficient intraday pop supply); OR

Across every δ ∈ {0.030, 0.045, 0.060, 0.080}, pooled closing price-ratio CLV is < +1.00%, OR dislocation retention R_ret < 0.45, OR settled flat ROI is ≤ 0.0%; OR

Fired-slice realized win rate trails P_dist by > 4.0pp (LAD-05 winner's-curse failure reproduced despite peer corroboration).

Kill Stage 2 (Forward Live Shadow, Dec 13) Permanently If:

Pooled closing price-ratio CLV is < +1.00% (or 95% lo CI < 0.00%); OR

Dislocation retention R_ret < 0.45 or post-sighting all-trigger consensus drift < −0.75pp; OR

Next-snapshot-available (FILLED) settled ROI is ≤ 0.0% at N ≥ 400 triggers.

Slice-level kill: Any individual (sport, stat) slice with n ≥ 100 shadow triggers that posts negative ROI AND CLV < +0.50% is permanently excluded even if the pooled screen passes.

SECONDARY ITEM A: AUT-01 Criterion 7 Ruling

Ruling: Confirm Criterion 7 (Moved-Quote Same-Book) remains DIAGNOSTIC-ONLY for the Nov 16–30 live shadow window; do not attach a pass/fail gate for Dec 1 scoring.

Why: In the Nov 1–15 post-regime coded evaluation, Novig's T-15m quote move rate was 67% (n = 126 moved quotes out of 281 fills), where moved-quote same-book net CLV passed pooled (+1.62%) but split by sport (SOG passed; threes and rebounds missed the CI floor on tiny sub-samples of n ≈ 35–45). Criteria 1–6 already bind both Same-Book Net CLV (>= +0.50%, lo CI >= 0.00% across all fills) and Dislocation Retention (>= 0.50). Adding a seventh pass bar on a conditioned subset (|Delta P_novig| >= 0.5pp) with ~40–50 fills per market would create redundant false-fail noise on Dec 1 without adding protection beyond Criterion 3 and Criterion 6.

Dec 1 Scoring Rule: Score Nov 16–30 strictly on Criteria 1–6 as merged in PR #317. Log Criterion 7 (mean, game-clustered 95% CI, and n pooled and by slice) in the Dec 1 report as an explanatory diagnostic alongside the fill-selection differential (ΔP̄_cons,fill − ΔP̄_cons,all).

SECONDARY ITEM B: Replacement Judgment for Dec 15 NBA Gate (NBA-05)

Ruling: Replace the impossible n = 75 per-market Dec 15 gate with a Pooled Calibration-and-Edge Read (Dec 15) + Immediate Rebounds Gate Redesign.

The current production gate fires ~0.41 times per game day (9 / 22), making n = 75 per market (~330–410 game days) structurally unattainable on any single-season horizon. Meanwhile, the underlying forward-fit blend is healthy (points c = +0.005, rebounds c = +0.117, threes c = +0.198, beating market log-loss), proving the failure is the joint-disagreement gate construction, not the blend probability itself.

Dec 15 Replacement Judgment (Fixed Time-Boxed Read, Oct 21 – Dec 14, 2026, ~52 Game Days):

Do NOT use sequential alpha-spending (unnecessary overhead for a low-frequency gate) and do NOT pretend n ~ 10 per market can pass a market-level ROI bar.

Tier 1 — Unconditional Blend Health Gate (All Priced Forward Rows, N ≥ 5,000 across ≥ 45 game days): Must pass all three to keep the NBA blend active in production:

Paired out-of-sample log-loss improvement over de-vigged consensus ΔLL < 0 with game-clustered p < 0.05 pooled (and ΔLL ≤ 0 in at least points and threes).

Overall blend calibration ECE ≤ 0.015 (and top-decile signed bias within ± 2.0pp).

Forward-fit blend weights c remain positive (c > 0) on rebounds and threes.

Tier 2 — Pooled Gated Slice Read (points + threes only, excluding rebounds pending redesign):

Pool points and threes gated plays through Dec 14 (expected n ≈ 15–20 at current cadence).

Explicit Insufficient-n Verdict Rule: If pooled gated n < 30 on Dec 15, issue an automatic INSUFFICIENT_N (HOLD / DO NOT PROMOTE) verdict rather than a false kill or premature promotion, and trigger a gate-cadence redesign (testing a lower blend-edge floor of 2.0% + sharp-book agreement in place of raw standalone model_edge > 0 confluence). If n ≥ 30, require pooled closing CLV ≥ +1.0% and flat ROI > 0.0%.

Disposition of nba:rebounds (Judge on Historical Record Now -> Freeze Gate & Redesign):

Judge rebounds on the 2022–2025 historical record NOW: KILL the current nba:rebounds joint-disagreement gate immediately (do not wait until Dec 15 to accumulate ~9 more plays against a -30.0% [-47.5, -16.5], n = 106 historical failure).

Keep nba:rebounds calibrated blend probabilities active on the research/display board (c remains positive and log-loss beats market), freeze its official/gated firing (stake = 0), and assign a dedicated offline spike (using the 2022–2025 walk-forward set + Oct 21–Nov 15 holdout) to redesign the rebounds gate—specifically replacing standalone p_model - p_mkt > 0 confluence with p_blend - p_mkt >= 0.025 plus sharp-book confirmation (p_sharp_ref > p_target_book), subject to a fresh pre-registered bar before re-enabling.

SECONDARY ITEM C: Scope of the 90-Day Discovery Freeze (If Triggered on Nov 24)

Ruling: If the 90-day model discovery freeze triggers on Nov 24 (RES-09 = 0/84 passing cells AND RES-01 fails), RES-10 and RES-11 are EXPLICITLY EXEMPT (OUTSIDE THE FREEZE).

Exact Boundary Definition:

FROZEN for 90 Days (Nov 24, 2026 – Feb 22, 2027): All new predictive model discovery, feature engineering, new sport/stat residual fitting, and new c-weight estimation (building new P_model or P_blend estimators across new (league, stat) cells, including reopening killed sports or fitting new ML/regression models).

EXEMPT / ACTIVE (100% Quant Allocation):

Price-Dislocation & Execution Screens (RES-10, RES-11, P4 consensus-outlier harvesting, AUT-01): Any screen, replay, or execution rule that compares existing frozen production distributions (NBA Form A, NHL trained) or multi-book market consensus against live/intraday book quotes to harvest mispriced lines.

Standing Maintenance & Already-Scheduled Gates: Bug fixes, calibration monitoring (ECE circuit breakers), and already-registered scheduled evaluations (AUT-01 Dec 1, NBA-05 Dec 15, PRD-04 Dec 16, NHL Saves Dec 21).

Operational Rule for Nov 24: Even if RES-01 fails on Nov 24, RES-11 proceeds uninterrupted into Stage 2 forward shadow (assuming Stage 1 replay passes on Nov 21), and freed model-discovery engineering capacity reallocates directly to RES-11, P4 outlier harvesting, and AUT-01 execution infrastructure.
