# RUL-20261129-nba-data-layer-conformity

Source: Gemini web app chat "NFL In-Play Trading Desk Rules" (https://gemini.google.com/app/78d55e6e4be3451d), Neon High, conformity review submitted 2026-11-29 ~6:01 PM CT at Luc's direction ("Did Argon agree with the architecture and modeling techniques? Did you analyze?"). Verbatim response below; the browser lane confirms no cell or clause rendered incompletely.

---

Verdict: CONFORM WITH FIXES.

The core data backbone (shufinskiy/nba_data v3 + cdnnba corroboration, 5,255 games, 1,045,567 possessions, 99.5% segmentation agreement, zero-lookahead team fundamentals, and the three self-caught builder fixes) is solid and ready for the Dec 2 engine build once five narrow, time-boxed items (~3 hours total) are cleared. All six owner-accepted gaps are respected and excluded from blockers.

1. Overall Conformity Verdict and Fix Classification

Build-Blocking Fixes (must clear before Dec 2 training starts):

1. Run the 22-check validator on 2023-24 and 2024-25. You reported FAIL = 0 only on the two gated seasons (2025-26 and 2022-23), leaving two-thirds of the training split unverified. Require FAIL = 0 across all 4 seasons (2022-23 through 2025-26) before fitting a single model parameter.

2. Verify in_bonus covers both the final-2:00 rule and the OT threshold. Confirm the bonus flag is not solely penalty_fouls_period >= 4 (see Section 2).

3. Confirm or materialize timeouts_remaining (home and away). This variable was required in Part 2 §3 for final-2:00 clock stoppage and advance probability, and is absent from the as-built summary.

4. Verify zero-lookahead weighting on player impact priors (RAPM/BPM). Confirm team-game player aggregates weight only by pre-tip active/starting rosters or prior-season minute shares, never by realized in-game minutes played.

5. Quarantine the ramirobentes stint table (321,604 rows). Do not bank it for Phase 2 rotation modeling. A source that failed lineup adjudication at 14% to 17% possession-level agreement has corrupted stints. Generate your stint table directly from your own 99.1%+ verified lineup table when Phase 2 starts.

Non-Blocking Fixes (handle during Dec 2 to Dec 4 build or pre-shadow):

Audit the 80 team-games off by 1 point (0.76% of team-games). Verify they are benign single-point event discrepancies (e.g., an unlogged technical FT or score revision) and confirm zero possessions carry negative or corrupted poss_points.

Decouple post-FT possession retention from ft_kind. Because and-1 vs. single-FT conflation in ft_kind is owner-accepted, verify the possession simulator determines whether the shooting team retains the ball strictly from the associated foul type (technical, flagrant, clear_path) rather than ft_kind.

Tag end-of-period heaves. Keep the 1,094 fixed 2025-26 heave rows in the possession table, and add a boolean is_heave tag (including equivalent pre-2025-26 shots with sec_rem_period <= 3 and distance >= 40 ft) so desperation buzzers do not subtly drag down normal half-court 3PA efficiency priors.

Materialize deterministic shot_clock_rem resets (24s on new possession, 14s on OREB or non-shooting foul reset) in the state table if not already present.

2. T-11 Penalty-Set Ruling

Verdict: STANDS, with two required bonus-rule checks.

Your measurement settles T-11 cleanly and matches NBA Rule 12B Section VIII: offensive fouls and double-personal fouls count toward individual PF and ESPN box-score PF, not toward the team-foul penalty counter. The empirical step from 1% to 6% up to 98% at penalty count 4 (5th penalty foul puts the opponent in the bonus) confirms you isolated the exact causal mechanism.

Check two edge cases in the stored in_bonus flag before Dec 2:

Final-2:00 rule: The residual 1% to 6% bonus-FT rate observed below penalty count 4 is almost certainly the final-2:00 penalty rule firing (a team enters the bonus on its 2nd penalty foul inside the final 2:00 of any quarter or OT, regardless of total period fouls). Verify your counter tracks penalty_fouls_last_2min so in_bonus reflects both triggers (penalty_fouls_period >= 4 entering the play, OR sec_rem_period <= 120 and penalty_fouls_last_2min >= 1 entering the play).

Overtime threshold: Overtime resets the team penalty counter to 0 and enters the bonus one foul earlier, on the 4th penalty foul (entering count 3) or the 2nd foul inside the final 2:00 of OT. Confirm the simulator enforces 4 in OT rather than 5.

3. Lineup Method Divergence

Verdict: SATISFIES DESIGN INTENT (APPROVED).

Per-period inference plus clock-ordered substitutions corroborated by cdnnba split sub rows (99.07% / 99.29% resolved, 0.23% sub-in unresolved, 99.84% starting-five agreement) is strictly better than naive box-seeded Q1 forward replay. Forward replay propagates any single missed substitution across the rest of the game; per-period inference contains errors to a single quarter and beats the checklist resolution gate.

Confirm two operational boundaries:

Historical reconstruction vs. live forward state: Using within-period PBP events to reconstruct who was on court in historical training data is valid ground-truth recovery, not target leakage. Confirm the live production state tracker does not depend on backward inference, and updates on_court strictly forward from live cdn.nba.com tipoff starters and real-time substitution events.

Unresolved row fallback: Tag the remaining 0.71% to 0.93% unresolved possessions with lineup_resolved = False and fall back to team-average starter counts / neutral lineup priors during training so they never inject NaNs or zero-starter artifacts into the simulator.

4. ramirobentes 2026-27 Holdout

Verdict: APPROVED FOR MACRO GAME-STATE CALIBRATION ONLY; MUST BE REPLACED BY RAW cdn.nba.com CAPTURE FOR KALSHI WITNESS JOINS.

Split the 2026-27 holdout into its two distinct jobs rather than forcing a third-party harmonized dialect to do both:

Job 1: Frozen 2026-27 macro calibration holdout (286 games, Oct 20 to Nov 28, 2026) — APPROVED WITH TWO GUARDS. It preserves an untouched current-season regime check without blocking Dec 2.

Strip its attached lineups completely. Because ramirobentes lineups failed adjudication at 14% to 17%, never pass its lineup columns into starters_on_court on holdout. Either run your own per-period lineup inference on its sub events (and verify >= 98% resolution) or evaluate the 286-game holdout on lineup-neutral game state (score, clock, possession, bonus, timeouts, pre-tip team priors).

Validate the dialect adapter on 2025-26 first. Run ramirobentes's 2025-26 PBP through your holdout adapter and verify >= 99.0% agreement on possession points, duration, bonus state, and score against your shufinskiy v3 2025-26 table before touching 2026-27. That guarantees any holdout discrepancy is model drift, not dialect translation error.

Job 2: Live-feed and Kalshi 30-second delta-alignment witness (beta in [0.80, 1.15], R^2 >= 0.65) — REBUILD FROM OWN RAW cdn.nba.com CAPTURE. Do not join a harmonized cross-feed dialect against live Kalshi order books. You need native cdn.nba.com JSON events stamped with cloud_ingest_utc from your Stage 0 Chicago home poller so the witness grades the exact schema and latency profile your live executor will trade. Archive those raw daily cdn.nba.com JSONs starting tonight so your ongoing 2026-27 live holdout is 100% first-party and license-clean.

5. Pre-Dec 2 Action Checklist

Complete items 1 through 5 before kicking off the Dec 2 engine build (~3 hours on Dec 1):

1. Run the 22-check validator on 2023-24 and 2024-25; require FAIL = 0 across all 4 training/OOS seasons.

2. Audit in_bonus logic on the 1% to 6% below-4-foul bonus FTs; verify both the final-2:00 rule (2nd penalty foul) and the OT 4th-foul limit are coded cleanly.

3. Add or verify timeouts_remaining per team-event (7/game, cap 4 entering Q4, cap 2 at Q4 3:00, 2 per OT) and log a quick spot-check across 10 games against box/PBP timeout counts.

4. Verify RAPM/BPM aggregation code uses zero realized in-game minutes and explicitly delete or quarantine the 321,604-row ramirobentes stint table so Phase 2 cannot accidentally ingest it.

5. Validate the ramirobentes dialect adapter on 2025-26 (stripping its attached lineups) while confirming your Stage 0 home-poller archive is saving raw cdn.nba.com game JSONs for the Kalshi delta-alignment witness.
