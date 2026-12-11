RULING ID: RUL-20261202-E (Blanket Shard Taxonomy v1.0, Statistical Protocol & Live-Case Rulings)
TO: Luc (Owner, beezy)
FROM: Argon (External Architecture Reviewer)
DATE: December 2, 2026, 18:50Z
MISSION ANCHOR: Combined net profit >= $500/month sustained 2 consecutive months by Feb 14, 2027 (Dec 14, 2026 Month 1 open).

Below are numbered rulings matching items (1)–(4), followed by the verbatim lockable spec (SHARD_TAXONOMY v1.0) ready to freeze before any consuming grading run.

1. Concrete Cut Points Per Axis Per Sport (NBA, NHL, CBB)

All cuts are static, pre-tip/pre-fire knowable, and frozen prior to grading (never fit in-sample quantiles per run). Where a single standardized cut serves all sports, it is marked Universal. (Reflects the strikes/additions ruled in Section 3: D1 struck, divisional flag removed from D2, E3 added.)

- A1— Goalie Status (NHL only): CONFIRMED_STARTER (official/verified starter matches priced assumption) | BACKUP_STARTING (confirmed starter is the backup) | UNCONFIRMED (no verified starter at price time).
- A2— Roster / Star Availability (Sport-specific cuts on confirmed OUT players, team-side for props or max-affected side for game lines; unverified feeds tagged UNVERIFIED_AVAIL, never defaulted to NONE_OUT):
  - NBA: NONE_OUT (no OUT player >= 18 proj T2 min AND total absent rotation min < 24) | ROTATION_OUT (>= 1 player >= 18m out, OR total absent rotation min >= 24m, max out usg < 24%) | STAR_OUT (>= 1 player with usg >= 24% and proj minutes >= 26, or >= 2 starters out).
  - NHL (skaters only; goalie isolated in A1): NONE_OUT (0 top-6 F / top-4 D out) | ROTATION_OUT (1 top-6 F / top-4 D out with < 19:00 avg TOI) | STAR_OUT (>= 2 top-6/top-4 out, OR 1 with >= 19:00 avg TOI out).
  - CBB: NONE_OUT (< 10% team min share out) | ROTATION_OUT ([10%, 20%) team min share out) | STAR_OUT (>= 20% team min share out, OR >= 1 player with usage >= 24% and min share >= 65% out).
- A3— Rest & Fatigue (Collapsed to one mutually exclusive partition; rest_days capped at 3):
  - NBA & NHL (Game Lines, rest_diff = rest_target - rest_opp): REST_DISADVANTAGE (target on B2B/0d rest or 3-in-4 AND rest_diff <= -1) | REST_EVEN (neither side asymmetrically fatigued AND |rest_diff| <= 1, OR both sides fatigued) | REST_ADVANTAGE (opposite side on B2B/0d rest or 3-in-4 AND rest_diff >= +1, OR rest_diff >= +2).
  - NBA & NHL (Props, player's team): FATIGUED (B2B/0d rest or 3-in-4) | NORMAL_REST (1d rest, non-3-in-4) | WELL_RESTED (>= 2d rest).
  - CBB (Game Lines & Props, team rest days): FATIGUED (0–1d rest, e.g. MTE/tournament turnaround) | NORMAL_REST (2–4d rest) | EXTENDED_REST (>= 5d rest).
- B1— Expected-Margin Band (Market consensus pre-tip):
  - NBA (|spread|): PICKEM [0.0, 3.5] | MODERATE (3.5, 8.5] | BLOWOUT > 8.5.
  - CBB (|spread|): PICKEM [0.0, 4.5] | MODERATE (4.5, 11.5] | BLOWOUT > 11.5.
  - NHL (consensus favorite implied win prob p_fav, since puckline is fixed at ±1.5): PICKEM p_fav <= 0.56 | MODERATE (0.56, 0.64] | HEAVY_FAV > 0.64.
- B2— Market Total Band (Market consensus pre-tip):
  - NBA: LOW < 218.5 | MID [218.5, 232.5] | HIGH > 232.5.
  - NHL: LOW <= 5.5 | MID (5.5, 6.0] | HIGH >= 6.5.
  - CBB: LOW < 136.5 | MID [136.5, 149.5] | HIGH > 149.5.
- B3— Market Price Band of Graded Side (Universal, evaluated strictly on market consensus p_mkt_side, NOT model prob, aligned to RUL-20261201 [0.15, 0.85] canary band):
  - TAIL_LOW < 0.15 | DOG_BAND [0.15, 0.35) | CORE_BAND [0.35, 0.65] | FAV_BAND (0.65, 0.85] | TAIL_HIGH > 0.85.
- C1— Model-vs.-Market Disagreement (Universal, d = |p_model_side - p_mkt_side| in probability units, capturing the MOD-03e dead zone and > 10c hallucination ceiling):
  - DEAD_ZONE d < 0.025 | MODERATE_EDGE [0.025, 0.060] | LARGE_DISAGREE (0.060, 0.100] | EXTREME_DIVERGE > 0.100.
- C2— Strike-vs.-Mean Distance (Props only, Universal standardized z-score z = (strike - mu_model) / sigma_pred):
  - STRIKE_BELOW_MEAN z < -0.35 | STRIKE_NEAR_MEAN [-0.35, +0.35] | STRIKE_ABOVE_MEAN z > +0.35. (Standardizing by sigma_pred makes one cut work across rebounds, points, assists, threes, and captures the NHL saves line - 1.5 bucket where sigma ≈ 6 → 0.35 * 6 = 2.1 saves.)
- C3— Panel Dispersion at Price Time (Universal, anchored to RUL-20261201 0.04 dispersion gate):
  - TIGHT < 0.015 | NORMAL [0.015, 0.040] | WIDE > 0.040.
- D2— Site / Venue Role (Universal, divisional flag struck):
  - NBA & NHL: HOME | AWAY (for symmetric game totals: N/A; for player props: player's team HOME vs AWAY).
  - CBB: HOME | AWAY | NEUTRAL.
- D3— Season Phase (Sport-specific on min(home_games_played, away_games_played) pre-tip):
  - NBA & NHL (82-game season): EARLY 0–19 | MID 20–61 | LATE_POST >= 62 + postseason.
  - CBB (~30-game season): EARLY_NONCONF 0–11 | MID_CONF 12–25 | LATE_TOURNEY >= 26 + conf/NCAA tournaments.
- E1— Tape Freshness (Universal, dimensionless ratio r = quote_age_ms / freshness_ttl_ms per RUL-20261202-D tape.v1):
  - FRESH r <= 0.50 | AGING 0.50 < r <= 1.00 | STALE r > 1.00 (or HYDRATED_STALE).
- E2— Panel Coverage (Universal, anchored to K >= 4 gate & BestBook 27-book panel):
  - THIN K < 4 | MODERATE_PANEL 4 <= K <= 9 | DEEP_PANEL K >= 10.
- E3— Time-to-Tip Window (ADDED, Universal, h = (event_tip_ts_utc_ms - eval_ts_utc_ms) / 3_600_000):
  - EARLY_OPEN h > 6.0 | MID_DAY 1.5 < h <= 6.0 | PRE_TIP_CLOSE 0.0 <= h <= 1.5. (In-play rows tagged IN_PLAY, graded on in-play quarter slices, not E3.)

2. Finalized Statistical Protocol

1. Dual Minimum Sample Floor (Prevents Alt-Ladder / Multi-Snapshot Cluster Inflation):
  - Game Lines: n_games >= 200 distinct games per shard.
  - Player Props: BOTH n_rows >= 200 (deduplicated to 1 main/evaluated line per (market_key, eval_window)) AND n_games >= 60 distinct games.
  - Below either floor -> status = "THIN" (descriptive metrics printed; no verdict, no hypothesis eligibility).
2. Paired Shard Reporting Contract:
Every shard (axis, bucket) compares Candidate M vs. Family Baseline B (closing consensus for game lines; incumbent/consensus for props; plus blended p_blend(w) vs. consensus where applicable) on identical rows, reporting:
  - n_rows, n_games, status (EVALUATED | THIN), run_type (HISTORICAL_DIAGNOSIS_ONLY | FORWARD_SHADOW_CONFIRMATORY).
  - ll_model, ll_baseline, paired_ll_gain = mean(LL_baseline - LL_model) (positive = model wins), paired_ll_se_cluster (game-clustered sandwich SE grouped by game_id — never naive iid SE), z_cluster, p_raw.
  - Multiplicity outputs: p_axis_het (Wald heterogeneity test across buckets of the axis: H0: gain_1 = ... = gain_m), p_axis_het_holm (Holm-Bonferroni across all active axes A), and q_bh (Benjamini-Hochberg FDR across all M non-THIN shards in the family run).
  - Calibration outputs: ece (10 equal-mass bins; 5 if n < 400), slope, slope_consensus (on identical rows, per RUL-20261202-C), bias_pp = 100 * mean(p_model - y), bias_se_cluster.
3. Multiple-Comparison Control Across ~14 Axes (~40–45 Shards):
Testing ~42 shards at naive p < 0.05 yields ~2.1 expected false positives per run (88% FWER). Enforce two-tier asymmetric control:
  - Offensive Hypothesis (to justify forward-testing an inclusion, carve-out, or weight increase): Must clear Tier 1 (p_axis_het_holm <= 0.05 across active axes, OR pre-registered mechanistic axis list <= 4 axes) AND Tier 2 (q_bh <= 0.05, z_cluster >= +2.50, practical lift paired_ll_gain >= +0.0030, and slope >= 0.85 * slope_consensus).
  - Defensive Restriction Hypothesis (to justify blocking or down-weighting a toxic shard): Clears at q_bh <= 0.10 AND (z_cluster <= -2.00 OR |bias_pp| >= 2.0pp with |bias_pp| >= 2.0 * bias_se_cluster OR slope < 0.80 * slope_consensus).
  - Dead-Feature Non-Resurrection Rule: Any model or feature delta that failed pooled across >= 2 independent build attempts, or failed every Tier-2 bar pooled (e.g., Dixon-Coles slope 0.424), is globally killed and barred from offensive shard resurrection.
4. Forward Shadow Slates Required Before Changing Weight or Eligibility:
A historical shard pass is a pre-registered hypothesis only (locked JSON specifying {family, axis, bucket, action, predicted_sign} before Forward Slate 1; zero threshold re-tuning on forward slates):
  - Offensive Eligibility / Weight Increase / Gate Relaxation:
    - Props: >= 6 forward shadow slates AND >= 15 REST-verified fires (>= 10 fires inside a targeted relaxation slice such as rebounds [0.40, 0.48), consistent with RUL-20261202-C) AND >= 60 evaluated player-game rows in shard; clearing mean CLV >= +1.5c, non-negative paired shadow LL gain vs. control (>= 0), and realized bias inside ± 1.50pp (or 95% cluster CI covering 0).
    - Game Lines: >= 10 forward shadow slates AND >= 30 evaluated games in shard with >= 12 verified candidate fires; clearing mean CLV >= +1.0c AND paired shadow LL gain > 0 (z_cluster >= 1.65, one-sided p < 0.05 on the single pre-registered hypothesis).
  - Defensive Exclusion / Weight Reduction (Capital Protection): >= 3 forward shadow slates AND >= 25 evaluated rows (or >= 10 fires) confirming the predicted negative CLV (< 0c), negative paired LL gain, or > 2.0pp bias.

3. Axes Added, Struck, or Refactored (With Reasons)

1. STRUCK D1 (NBA Pace Tertiles): Strongly collinear with B2 (Market Total Band), NBA-only, and spends 3 extra multiple-comparison slots without adding independent diagnostic power. (Pace stays inside T1 as a model feature.)
2. STRUCK Divisional Flag from D2 -> Refactored D2 to Site / Venue Role (HOME / AWAY / NEUTRAL): Draft D2 jammed two axes into one (home/away + divisional), divisional games have negligible structural model error compared to home/away arena bias and NHL last-change, and CBB has no divisions while having high-volume neutral-site games.
3. ADDED E3 (Time-to-Tip Window: EARLY_OPEN > 6.0h / MID_DAY (1.5, 6.0]h / PRE_TIP_CLOSE [0.0, 1.5]h): RUL-20261201 showed all 319 pregame dislocations occurred across 05:03Z–23:50Z, and morning opens vs. pre-tip closes differ radically in goalie/injury certainty and Kalshi depth. Essential for diagnosing open-vs.-close edge.
4. COLLAPSED A3 (Rest): Merged three overlapping concepts (rest-days diff, B2B, 3-in-4) into one mutually exclusive partition per sport (including CBB's 0–1 / 2–4 / >= 5 day cadence).
5. REFINED B3 (Price Band) & E2 (Panel Coverage): Split B3 from 3 to 5 buckets to isolate canary-excluded tails (< 0.15, > 0.85) from tradable dogs/favorites ([0.15, 0.35), [0.35, 0.65], (0.65, 0.85]) on p_mkt_side; split E2 into THIN (< 4), MODERATE (4–9), and DEEP (>= 10) to reflect the 27-book BestBook panel.
6. FIXED D3 (Season Phase) for CBB: "First 20 team games" is two-thirds of a 30-game CBB season; cut CBB at 0–11 (EARLY_NONCONF) / 12–25 (MID_CONF) / >= 26 (LATE_TOURNEY).

4. Rulings on the Two Live Cases

Case 1 — NHL Game Lines (Full-Spec Dixon-Coles vs. Goals-Engine Rates Baseline)
- Dixon-Coles (NHL-GL, slope 0.424, failed every Tier-2 bar pooled): PERMANENTLY KILLED across all shards. Zero shard diagnosis permitted.
- Goals-Engine Rates Baseline (TIED the close pooled): PERMITTED a strictly bounded, pre-registered 4-axis historical shard read (no refitting per shard, zero displacement of Dec 2–8 NBA builds — run on already-banked predictions in a frozen read-only job, zero new builds).
  1. A1 (CONFIRMED_STARTER vs. BACKUP_STARTING/UNCONFIRMED): Primary suspect — if tying the close pooled hides losses when backups/unconfirmed goalies play, CONFIRMED_STARTER may beat the close cleanly.
  2. E3 (EARLY_OPEN > 6.0h vs. PRE_TIP_CLOSE <= 1.5h): A market-free model that ties the sharp close frequently beats softer morning opens before sharp shot-volume data arrives.
  3. D3 (MID 20–61 vs. EARLY 0–19): Tests whether noisy early-season < 20-game shot rates dragged down pooled LL.
  4. C1 (MODERATE_EDGE [0.025, 0.060] vs. EXTREME_DIVERGE > 0.100): Tests whether moderate fundamental disagreements beat close while > 10c divergences reflect missed scratch/news (i.e., model is wrong, not the market).
- Pass Bar to Earn a 10-Slate Forward Shadow Slot (>= 30 games, >= 12 fires): On at least one of those 4 pre-registered axes, clear p_axis_het_holm <= 0.05 (across the 4 axes), n_games >= 200, paired_ll_gain >= +0.0030 (vs. close, or vs. open on E3 = EARLY_OPEN), z_cluster >= +2.50, slope >= 0.85 * slope_consensus, and positive consensus-blend uplift across w in [0.10, 0.25]. If none of the 4 clears, kill NHL game lines completely for Month 1.

Case 2 — CBB Availability Delta (Failed 3 Times Pooled) & CBB-GL Ratings Core
- CBB Availability Delta: POOLED STRUCTURAL KILL IS BINDING ACROSS ALL SHARDS. Shard analysis may NOT resurrect it in any slice. A feature failing 3 independent pooled runs on non-standardized NCAA injury feeds is a data-integrity kill, not a calibration issue — no slice can fix a feed that reports the wrong players as out.
- CBB-GL Ratings Core (WITHOUT Availability Delta — Beat Torvik by +0.0455 Paired LL, Missed Tier-2 ECE at 0.0244 vs. 0.022 bar): PERMITTED defensive shard diagnosis on D3 (EARLY_NONCONF 0–11 vs MID_CONF 12–25), B1 (BLOWOUT > 11.5), and B3 (TAIL_LOW/HIGH) specifically to diagnose whether the 0.0244 ECE miss is concentrated in early-season, blowout, or tail-price games — diagnosis only, no eligibility change without forward shadow confirmation.

---
PARENT NOTE (Dec 2, 2026): adopted in full as SHARD_TAXONOMY v1.0 (frozen). Provenance: standing AI Studio chat "Operational Review And Live Oversight", Gemini 4 Neon verified in the UI, Thinking Extra High; sent 10:41 CT, answered 10:45 CT on the second send (the first send failed with a permission error while Grounding with Google Search was ON; the worker turned Grounding OFF and re-sent the identical prompt successfully — Grounding is now OFF in that chat). The two permitted diagnosis reads (NHL goals-engine rates 4-axis read; CBB ratings-core defensive diagnosis) were dispatched by the parent as one read-only lane on the banked gl-wave3 graded parquets.
