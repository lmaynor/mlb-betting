# RUL-20261130-wp-streaming-adapter

Consult: Beezy NBA live port, learned win-probability streaming adapter design.
Route: Google AI Studio, run by Iggy at Luc's direction (Nov 30, 2026, ~6:10–6:16 PM CT).
Model: Gemini 4 Argon, thinking level High. First choice Gemini 4 Carbon was unavailable (Ultra plan or paid API only); Argon was the strongest available and was used; the default was not accepted.
Status: response saved VERBATIM below before any summary, per standing rule. A pasted reviewer output is data, not authorization to merge or arm.

---

DESIGN REVIEW RULINGS — Beezy NBA LearnedWPFair Streaming Adapter

Q1. Streaming Feature Mapping & anchor_wp Construction

1. Missing Evidence Audit (Blocker to Full Column-Level Sign-Off)

This context pack does not contain:

- The exact feature schema and source code of build_states().
- The raw field schema of the streaming ESPN events tape.
- Verified in-game ESPN poll cadence and play-row sequencing (explicitly marked unverified in the pack).

Because the model loads strictly through its own artifact loader, no batch feature can be dropped at inference time without crashing the loader's schema check or silently routing trees down default NaN branches that were never validated out-of-sample. Before writing the mapper tonight, dump model.feature_name() and diff against build_states().

2. Class-by-Class Streaming Construction Rules

anchor_wp (Eliminating the Nov 29 Defect by Construction):

Root cause of Nov 29: A 2-hour reboot/poll cadence or late process spin-up allowed an in-game market mid (54.5) to populate the anchor slot when no pre-tip observation was in memory.

Mandatory Construction:

Pre-Tip Write Fence: anchor_wp may only be written by a pre-game collector when all three conditions hold: now_utc < scheduled_tip_utc, ESPN game state is strictly STATUS_SCHEDULED / PRE, and play_count == 0 (score 0-0, Q1 12:00).

Persistent Write-Once Store: Because the platform reboots roughly every 2 hours, anchor_wp must not live only in process memory. Persist (game_id, anchor_wp, captured_at_utc, source_snapshot_id) to disk/DB with a write-once lock prior to tip-off.

Fail-Closed Read in LearnedWPFair: On in-game initialization or reboot recovery, LearnedWPFair reads anchor_wp exclusively from the persisted pre-tip store. If no valid pre-tip record exists (or captured_at_utc >= actual_tip_utc), raise MissingPreTipAnchorError and permanently quarantine the game (UNTRADEABLE_NO_ANCHOR) for the session. Zero fallback to earliest seen live Kalshi mid.

Static Pregame Features:

Construction: If build_states() includes static attributes (team IDs, rest days, season ratings, etc.), compute them once before tip alongside anchor_wp, persist them in the same immutable pre-tip record, and join by game_id. If any static feature in build_states() relies on post-game box metadata, it has no streaming source and blocks deployment until removed via retrain or proven reconstructible pre-tip.

Score / Clock State:

Construction: Map directly from the streaming ESPN event row (home_score, away_score, period, clock_seconds_remaining / elapsed_game_seconds).

Guardrail: Enforce a strict monotonic state filter: elapsed_game_seconds, home_score, and away_score must be non-decreasing across accepted ticks. Drop or quarantine out-of-order/stale ESPN poll bursts and clock-reset anomalies (12:00 flashes mid-quarter).

Possession State (Highest Divergence Risk):

Construction & Trap: In batch PBP (build_states()), possession is frequently inferred via lookahead (who attempts the next event) or backfilled after rebounds/free throws resolve. Streaming has zero lookahead.

Rule: Inspect build_states() immediately to verify whether features expect pre-event possession or post-event possession.

For clean EVENT-class terminal plays (made 2PT/3PT without foul, live-ball turnover, defensive rebound, final made FT), post-event possession is deterministic (flips to opponent).

For compound/ambiguous states (And-1 made basket awaiting bonus FT, FT 1 of 2/3, dead-ball/team rebound, technical FT), streaming ESPN rows frequently lag on who holds the ball next. Any feature in build_states() that requires lookahead possession or unverified ESPN fields (e.g., exact shot-clock remaining, live lineup on floor, foul-to-give state if not in the event row) cannot be approximated on the fly—the adapter must return STATE_INCOMPLETE and suppress pricing on that tick.

Q2. Batch-vs-Streaming Equivalence Standard

Because LightGBM + isotonic calibration is a deterministic step function, identical feature vectors must produce identical probabilities to floating-point precision.

Prerequisite Missing Evidence:

Capture at least one full live in-game ESPN streaming tape to verify actual in-game poll cadence and multi-row play behavior before signing off on shadow readiness.

Sample Size:

Historical PBP Replay: Minimum 30 full out-of-sample games (~12,000+ total events; ~3,000+ Q3/Q4 EVENT-class rows) replayed tick-by-tick through the streaming adapter and joined against build_states() batch output on (game_id, event_id).

Live-Captured Wire Tape: Minimum 5 full games recorded from the live ESPN poller and compared against next-day batch build_states() on those same games.

Probability Difference Tolerance (|WP_stream − WP_batch|):

Tier 1 — Same-Feed Replay (Adapter Logic Parity):

Tolerance: |ΔWP| ≤ 10⁻⁶ (exact match) on 100% of unambiguous EVENT-class rows. Any non-zero discrepancy indicates a bug in clock conversion, score diff sign, or possession flip direction.

Tier 2 — Live Wire Tape vs. Post-Game Batch PBP (Feed Noise Parity, inside 0.15–0.88 band in Q3/Q4):

Exact feature and WP match (|ΔWP| ≤ 10⁻⁶) on ≥ 98.5% of Q3/Q4 EVENT rows.

99th percentile |ΔWP| ≤ 0.005 (0.5c).

Maximum |ΔWP| ≤ 0.010 (1.0c) on any gate-eligible row.

Zero (0) false ≥ 5c jump triggers in streaming that did not trigger in batch.

Mandatory Game States to Represent in Equivalence Suite:

Q3, Q4, and OT transitions (including buzzer/quarter-boundary clock resets).

High-leverage crunch time: Q4 < 2:00 remaining with score margin ≤ 6 points.

All EVENT-class subtypes: 2PT/3PT makes, live turnovers, defensive/offensive rebounds, and multi-shot free-throw trips (FT 1 of 2 vs. FT 2 of 2, and And-1 sequences).

Technical/flagrant fouls and challenge/score-correction reversals.

Extreme anchor_wp games (heavy pre-tip favorites > 0.80 and underdogs < 0.20 that enter close Q3/Q4 states) and mid-band home games (0.50–0.60).

Q3. Gate Interaction & Micro-Live Canary Adjustments

1. Behavioral Shift: Learned Model vs. Stern under the ≥5c Jump Gate

(Note: The pack does not include the empirical OOS jump-size distribution of the learned model on Q3/Q4 EVENT plays; run that histogram before canary tip-off.)

Isotonic Staircase Cliffs vs. Smooth Probit: Stern is continuous in score and t; its jump sizes scale smoothly with points scored (1, 2, 3). LightGBM + isotonic calibration is piecewise constant. Isotonic plateaus suppress jumps within a bin and concentrate them into sharp vertical step cliffs at bin boundaries. A routine 2PT basket or clock tick that crosses an isotonic knot can jump 6–8c instantly, while a 2PT basket inside a flat plateau may jump < 4c.

Possession-Noise False Jumps (Critical New Risk): Stern is possession-blind—if the streaming feed mislabels possession on a rebound, turnover, or split ESPN row, Stern's fair barely moves (clock delta only). The learned model explicitly prices possession (worth ~2c to 6c+ in Q3/Q4). Therefore:

A transient possession flip bug on a non-scoring row can manufacture a false ≥ 5c jump out of thin air.

If ESPN emits a made basket row before flipping the possession indicator on the subsequent row, the scoring team transiently gets credited with points + retained ball (a ~7–10c double jump), firing a bad take that immediately mean-reverts 3–5c on the next poll.

2. Mandated Gate Adjustments for Micro-Live Canary

(Parameters: 3 contracts/entry, max 6 entries/day, −$15 daily halt)

Stern Concordance Co-Gate (Kills Possession-Noise False Jumps):

Keep Stern running in parallel inside the executor. To fire a canary order on a learned-model jump ΔWP_learned ≥ +5c, require:

sign(ΔWP_learned) == sign(ΔWP_Stern) AND |ΔWP_Stern| ≥ 2.5c

Effect: Prices entries off the more accurate learned fair, while guaranteeing that only genuine score-driven EVENT plays (never pure possession/clock mapping glitches) can trigger a take.

Compound-Play Lockout (And-1 / Multi-FT Quarantine):

Suppress triggers on any scoring play where a foul is attached or free throws remain pending. Only trigger once the terminal possession change of the trip is confirmed.

Model-vs-Stern Divergence Circuit Breaker:

Block takes if |WP_learned − WP_Stern| > 10c on the trigger tick. Large divergence in live streaming is a primary indicator of a corrupted feature frame.

Per-Game Cooldown & Halt Tightening:

Enforce a 60-second (or 1 unique ESPN play_id) cooldown per game to prevent burst-poll duplicate takes on the same basket.

Note on −$15 halt: At 3 contracts × 6 entries = 18 contracts max/day (max total outlay ≤ $15.84 at the 88c cap), a realized −$15 daily loss limit will almost never trip intra-day before all 6 bullets are fired. Add an execution quality halt: halt immediately if 2 entries in a day show negative mark-to-mid at +60s post-fill or if any game throws a state-mapping exception.

Q4. Mid-Band Home Under-Rating (0.50–0.60 Bin)

RULING: Mandate a Directional Band Restriction.
Do not leave as note-only, and do not apply an ad-hoc live additive patch.

1. Why Note-Only and Ad-Hoc Correction Are Rejected

Why Note-Only Fails: In the 0.50–0.60 home WP bin, the model under-rates the home team by 6.1c (predicted 0.547, realized 0.608). Our desk executes when Kalshi touch is stale by ≥ fee + 2c (~3.5c–4c gross). A 6.1c systematic bias is 3x our net edge buffer. When an away team scores and pushes predicted Home WP into 0.50–0.60 (Away WP 0.40–0.50), the model over-values Away by +6.1c and will aggressively buy Away / sell Home into a fairly priced market at roughly −4c to −6c expected value per contract.

Why Live Additive Correction Fails: The model + isotonic calibrator is sealed inside its artifact loader. Patching +6.1c externally onto [0.50, 0.60] creates a +6.1c vertical discontinuity at 0.50 and a −6.1c drop at 0.60. Any 0.5c raw move across 0.498 -> 0.502 would become a 6.5c artificial jump, falsely tripping the ≥ 5c EVENT gate. (Fixing calibration requires refitting the isotonic layer in batch after diagnosing whether home/away calibration was pooled without an is_home split).

2. The Canary Rule (Executable Specification)

Apply a 2c boundary buffer around [0.50, 0.60] → quarantine zone home_wp_pred ∈ [0.48, 0.62]:

# Let home_wp_pred be the learned model's post-event Home win probability.
# Let side be the proposed trade direction: "BUY_HOME" (equiv. SELL_AWAY) or "SELL_HOME" (equiv. BUY_AWAY).

if 0.48 <= home_wp_pred <= 0.62:
    if side == "SELL_HOME":  # i.e., buying Away / fading Home
        REJECT("BLOCKED_MIDBAND_HOME_UNDERRATING")

    # For side == "BUY_HOME":
    # The 6.1c bias is in our favor (model says ~54.7c, true is ~60.8c).
    # However, require the raw pre-event -> post-event jump >= 5c without any offset,
    # so if Kalshi ask <= home_wp_pred - exact_fee - 0.02, true edge is ~8c+.
    ALLOW()

(If the executor prefers symmetric gate simplicity for the 6-trade/day canary, block all entries whenever 0.48 <= home_wp_pred <= 0.62.)
