# Argon minutes-program consult — VERBATIM response

Session: new chat in the "Beezy fyi" Gemini notebook, packet
`~/workspace/beezy/argon-packets/minutes-program-consult-2026-11-11.md` attached.
Ran Wed Nov 11, 2026 11:57 PM CST – Thu Nov 12, 2026 12:01 AM CST (runtime-measured).
Saved verbatim before any summary, per the standing rule.

---

Factual Discrepancies & Unsupported Claims in the Packet (Flagged Before Ruling)

1. Missed ≥ 4 Sample-Size Discrepancy (227 vs. 364): Section 2's verdict table reports the missed ≥ 4 injury cohort as n = 227 across 2024-25 and 2025-26, whereas the calibration-by-band table immediately below it lists n = 222 for missed 4–9 and n = 142 for missed 10+, summing to n = 364. Even if the 137-case gap represents dressed Questionable/Probable players returning from non-injury absences (or game-2+ designations), a 38% denominator swing within the same section means n = 227 cannot stand unverified as the sole cohort denominator.

2. Naive-Floor Claim in Missed 0–1 (6.7% Cut): The packet claims the pooled 6.7% MAE cut fails only because missed 0–1 cases (1,287/1,947 = 66%) sit at the naive predictor's floor. Arithmetic decomposition of the printed numbers disproves that Arm S is neutral outside missed ≥ 4:

- Total absolute error saved across all 1,947 pooled cases: 1,947 × (5.1027 − 4.7609) ≈ 665.5 player-minutes.
- Total absolute error saved inside the n = 227 missed ≥ 4 injury cohort: 227 × (6.72 − 4.96) = 399.5 player-minutes.
- Remaining 1,720 cases (1,287 missed 0–1, 296 missed 2–3, and 137 non-injury/other missed ≥ 4): naive total error is 1,947 × 5.1027 − 227 × 6.72 = 8,410.0 min (naive MAE 4.89 min), and Arm S saves only 266.0 min across all 1,720 rows — a 3.16% MAE cut (0.155 min/case), alongside a calibration inversion in missed 0 vs. missed 1 (predicting 0.997 vs. realized 0.978 at 0 missed, and 0.957 vs. realized 0.980 at 1 missed). The 4.89 min naive error is normal rotation-minute variance, not a zero-error floor; Arm S simply has near-zero signal on dressed Q/P players with 0–3 missed games.

3. Parent-Company Crawler-Posture Claim: Section 3 notes Luc's basis that RotoWire and NBC Sports / Rotoworld sit under the same parent company. That is factually false: RotoWire is owned by GDC America / Gambling.com Group, whereas NBC Sports / Rotoworld is owned by NBCUniversal (Comcast) — they share no parent company, terms of service, or legal licensing posture.

4. Pull Population vs. Graded Population Mismatch: Section 3 states the rebuilt team-calendar pull population is 1,318 cases over 417 players (presumably across the 5-season span), whereas Arm S trained on 3,172 dev cases and was judged on 1,947 test cases (5,119 total). Because the team-calendar builder captures returns after ≥2 missed games (1,318 across 5 seasons ≈ 264/season), it omits the 1,287 missed 0–1 designation-only cases in test alone.

Q1. Arm T's Kill Bar

Ruling: STANDS UNCHANGED IN NUMERIC THRESHOLDS; SCOPE LOCKED TO THE SURVIVING COHORT (MISSED ≥ 4 INJURY RETURNS, TEST n = 227).

Numeric Specs:

Relative MAE Reduction vs. Cohort Arm S-Alone: ≥10.0% relative reduction on the identical non-abstaining test cases. Given Arm S's cohort MAE of 4.96 min, Arm T's band-mapped MAE (and Arm S+T) must reach ≤4.46 min (if coverage is 100%, or ≤0.90 × MAE_S-same-cases).

Absolute MAE Reduction vs. Cohort Arm S-Alone: ≥0.40 min on the same cases.

Distribution Prong: Arm T's 4-band log-loss ([out, heavy_restriction, light_restriction, full_workload]) on test seasons (2024-25 + 2025-26) must strictly beat the dev-season (2021-22 → 2023-24) empirical base-rate log-loss by ≥0.010 nats (p < 0.05 on a date-clustered paired test).

Minimum Evaluated Sample & Abstention Cap: n ≥ 150 non-abstaining test cases within the missed ≥ 4 cohort (out of n = 227 injury returns, requiring an abstention rate ≤33.9%; if grouped over all n = 364 missed ≥ 4 cases, abstention rate must remain ≤20.0%).

Comparator: Cohort Arm S-alone (4.96 min MAE on the n = 227 missed ≥ 4 injury cohort), never the naive predictor (6.72 min) and never pooled Arm S (4.76 min).

Basis: Re-basing Arm T against the naive predictor after Arm S passed the missed ≥ 4 cohort by 26.2% would credit Arm T for structured games-missed signal that pure code already captures for free. Conversely, grading Arm T on the failed 0–3 missed pool is moot because the NBC case-set builder (1,318 cases across 5 seasons) does not even pull 0–1 missed cases, and Q2 kills the 0–3 missed structured screen. If Arm T fails on Rotoworld prose, the text layer dies for the NBC/Rotoworld surface as registered; we do not lower a pre-registered bar to compensate for an unforced corpus switch.

Q2. Structured Screen Scope & Forward Prop Arm Case Definition

Ruling: (a) SPECIALIST INSTRUMENT ONLY (missed_games >= 4 AND injury-classified absence); KILLED ON missed_games <= 3 AND KILLED ON DESIGNATION-ONLY (missed == 0) CASES.

Numeric Specs for Structured Screen Scope:

Eligible Structured Population: Rotation players (baseline_mpg ≥ 15.0 over prior 8 games) returning from ≥4 consecutive missed team games with an official injury-classified absence (missed_games >= 4).

Hard-Excluded Population: All cases with missed_games in {0, 1, 2, 3} and all non-injury absences (rest, personal, suspension, illness without 4+ game absence). In these bands, Arm S is permanently off (emits None / abstains).

Merge Prerequisite: The run-time indexed designation-selection monkeypatch must be committed to the repository with a deterministic 100% equivalence test over all 1,947 test cases before the specialist screen is used in any forward runner.

Consequence for Forward Prop Arm Case Definition & Bars:

Prop Arm Case Definition (Narrowed to Match Q2a): Rotation players with baseline_mpg ≥ 18.0 (matching the Section 1 book test specification) AND missed_games ≥ 4 returning from an injury-classified absence, evaluated at the first intraday odds snapshot at or after T-60 decision time. Players with 0–3 missed games are hard-excluded from the prop screen.

Trigger Threshold: Unchanged at implied_minutes_ratio − predicted_minutes_ratio ≥ +0.120 at named soft books (BetRivers, Caesars, theScore, BetMGM; Novig/ProphetX where listed), with Points graded in a separate ledger from Rebounds/Assists/PRA.

Prop Promote / Kill Bars (Throughput-Adjusted for Specialist Flow): Because restricting to missed_games >= 4 cuts eligible case flow to ~115 injury returns per season (~38 bet triggers/season at the 33% book under-adjustment rate), n = 200–300 would take 5–8 years. The quality bars (ROI and CLV) stand unchanged, with an added early-kill gate so a bad specialist screen cannot linger:

Promote Bar: n ≥ 200 screened bets (or n ≥ 100 across two full seasons) with flat-stake ROI ≥ +3.0% (95% date-clustered CI lower bound > 0.0%) AND mean CLV ≥ +1.5% vs. de-vigged T-15 close.

Kill Bar: Kill immediately at n = 50 screened bets if mean CLV ≤ −0.5% or ROI ≤ −8.0%; kill at n = 150 if mean CLV ≤ 0.0%; kill at n = 300 (or end of 2026-27 season with n ≥ 75) if the 95% ROI CI includes 0.0%.

Q3. Was the Pooled MAE Bar the Right Test?

Ruling: YES, FOR A POOLED INSTRUMENT; THE RECORDED POOLED VERDICT STANDS AS FAIL (6.7% vs. 10.0% BAR), AND THE BAR IS NOT AMENDED.

Application to Printed Numbers (Zero Re-Runs):

Pooled Full-Population Arm S (n = 1,947): FAIL (6.7% observed vs. ≥10.0% required; 2024-25: 5.8% on n = 1,113; 2025-26: 7.8% on n = 834). Verdict stands in the permanent ledger as FAIL.

Specialist Cohort Arm S (missed_games >= 4 injury returns, n = 227): PASS (26.2% observed vs. ≥15.0% required; 2024-25: 22.1% on n = 126; 2025-26: 30.3% on n = 101; max band calibration error 0.045 ≤ 0.050).

Provenance Discount: Zero numeric discount is applied to the 6.7% or 26.2% figures because the 400/400 pre-run equivalence check (0 mismatches including None rows) is sufficient for consult grading, subject to committing the index in code.

Handling of the UNMEASURED Cohort MAE Table (Section 2):

Cost to Produce: ~7 CPU-minutes for one re-run of the indexed harness with prediction export enabled, plus committing the index PR.

Action Conditioned on Each Possible Result: Do not condition Q1–Q3 on running it. We already know from arithmetic decomposition that the non-missed-≥4 pool (n = 1,720) achieved only a 3.16% combined MAE reduction, and even if all 266.0 minutes of non-cohort savings occurred inside the n = 296 missed 2–3 band (with 0.0 min saved in missed 0–1), the maximum arithmetic ceiling for missed 2–3 is a ∼16.5% cut on a band whose mean haircut is only 6.2% (0.938 ratio) — already fully priced into book openers. However, when you commit the index PR, export the per-case prediction frame to verify the n = 227 vs. n = 364 denominator split:

If the remaining 137 missed ≥ 4 cases (non-injury / Q-P cohort) show MAE reduction ≥15.0% and calibration |diff| ≤ 0.050, they may merge into the Q2a specialist cohort (n = 364).

If they show MAE reduction <15.0% or calibration |diff| > 0.050, they remain excluded and the specialist gate stays strictly missed_games >= 4 AND injury_absence == True (n = 227).

Q4. NBC Corpus Input Contract for Arm T

Ruling: (b) SUBJECT ITEMS PLUS HARD-FILTERED TEAMMATE MENTIONS (SEPARATE STRUCTURED FIELDS, CAPPED AT 5 SUBJECT + 2 MENTION ITEMS), AND HARD-EXCLUDE ALL IDENTICAL-TIMESTAMP MIGRATION STRATA.

Numeric Specs for Loader & Classifier Input Contract:

Primary Input (subject_blurbs): Include up to the 5 most recent deduplicated items where the case player is the headline/subject (is_subject == True), published within [decision_report_ts - 14 days, decision_report_ts].

Secondary Input (mention_blurbs): Because beat writers frequently put coach quotes about a returning starter inside a backup's rotation blurb, mention items (is_subject == False) are admissible ONLY under a strict sentence-level relevance filter:

Extract only sentences from the mention blurb that explicitly contain the case player's last name AND at least one workload/availability token (minute, limit, restriction, cap, burst, stint, ramp, start, bench, available, questionable, probable, out, G League, practice, shootaround, conditioning, back-to-back).

Drop the mention blurb entirely if no sentence matches both conditions.

Cap admissible mention excerpts at the 2 most recent items within [decision_report_ts - 72 hours, decision_report_ts], passed in a separate JSON/prompt field (teammate_mention_excerpts) with an explicit header instructing the classifier that these are secondary mentions and carry ≤0.25× the weight of subject_blurbs when conflicting.

Zero-Subject Rule: If a case has 0 subject_blurbs in the 14-day pre-return window, Arm T must ABSTAIN (fail-closed). Mention items alone may never drive a restriction-band prediction.

Migration-Stratum Rule: HARD-EXCLUDE FROM BOTH FIT AND TEST. Any archive stratum where ≥3 items on a player's feed share an identical minute-level timestamp (or any item dated on or before 2018-09-15T23:59:59Z, or any item where published_ts precedes the player's NBA debut / absence start) has untrusted publication provenance and violates the published_ts <= decision_report_ts leakage guard. Hard-drop all such items before calibration fitting and test evaluation; if dropping them leaves a dev case with 0 valid subject_blurbs, drop that case as an abstention.

Q5. Confirm or Amend on the New Corpus

Ruling: CONFIRM ALL THREE WITH EXPLICIT LEAKAGE AND FALLBACK AMENDMENTS.

Numeric Specs:

Season Split — CONFIRMED: Fit on dev seasons 2021-22, 2022-23, 2023-24; judge once on test seasons 2024-25 and 2025-26 (pooled and per-season reported), identical to Arm S.

Decision Time & Timestamp Freezing — CONFIRMED WITH FALLBACK AMENDMENT: Decision time is the last official NBA injury report published at least 60 minutes before scheduled tip (report_ts_et <= tip_ts_et - 60m). All structured and prose inputs are frozen at decision_report_ts (published_ts <= decision_report_ts to the minute). Amendment: If the T-60 report stamp is one of the 103 unbanked/failed stamps and the loader falls back to the previous official stamp for that game, decision_report_ts for prose slicing MUST also roll back to that exact fallback stamp's report_ts_et (and must sit within [tip_ts_et - 360m, tip_ts_et - 60m], else the case is excluded) so structured and text arms observe the exact same information timestamp.

Run-Time Cleansing & Garble Audit — CONFIRMED WITH AUDIT SPEC: Banked raw files under NBA/news/nbcsports_archive/ are immutable. Upfront cleansing (HTML stripping, rotoworld fantasy-blurb boilerplate removal, mention sentence extraction) executes strictly as a deterministic run-time view. The runner must log raw_token_count, cleansed_token_count, n_subject_items, and n_mention_items per case, and must strip any retrospectively edited post-game text if updated_ts > decision_report_ts.

Q6 (Rider). B1 Projected-Margin Re-Run on Newly Banked Designation Class

Ruling: CLOSED FILE ON RETURN POPULATION; ONE ISOLATED DIAGNOSTIC RUN AUTHORIZED ON THE NEWLY BANKED DESIGNATION-ONLY CLASS (missed_games == 0) UNDER A STRICTER NON-DEGRADATION + HOLM BAR.

Numeric Specs:

Return Population (missed_games >= 2, n = 395): PERMANENTLY KILLED. B1 worsened the target blowout bucket (|spread| >= 9.5) by −0.228 min against a required +0.350 min bar in both test seasons. Banking the official-report backfill does not alter those 395 return cases; re-pooling a killed cohort with a newly banked cohort to dilute a −0.228 min bucket failure is post-hoc sample shopping and is barred.

Newly Banked Designation-Only Class (missed_games in {0, 1}, Questionable/Probable dressed): Because this class was 100% excluded from PR #237 due to unbanked data and has zero overlap with the 395 graded return cases, you may run the exact frozen PR #237 CLI once on the pure excluded class alone (and reported alongside the widened pool for bookkeeping only).

Verdict Standard for the Excluded Class (All Four Prongs Required to Pass):

Blowout Bucket (|spread| >= 9.5): MAE improvement vs. Arm S baseline ≥ +0.350 min at n ≥ 150 test cases in that bucket, and positive (>0.0 min) in both 2024-25 and 2025-26 individually.

Competitive Bucket (|spread| < 9.5): Non-degradation required — MAE change ≥ 0.000 min (cannot improve blowouts by breaking normal games).

Overall Excluded-Class MAE Improvement: ≥ +0.150 min with date-clustered one-sided z ≥ 1.96.

Parent-Arm Viability Gate (The Binding Catch): Even if B1 passes all three delta bars above, a +0.15 to +0.35 min improvement on top of a base arm that only cuts naive MAE by 3.16% in missed < 4 will still leave the combined missed < 4 structured model below the ≥10.0% MAE reduction bar vs. naive. Therefore, B1 only ships into production if the resulting B1-augmented model on the excluded class also clears ≥10.0% total MAE reduction vs. naive; otherwise, log the run artifact and close B1 permanently.

Argon
