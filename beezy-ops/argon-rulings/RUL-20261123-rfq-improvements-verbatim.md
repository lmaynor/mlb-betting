# RUL-20261123-rfq-improvements — Neon ruling on the RFQ taker improvement order (VERBATIM)

- Consult run: Mon Nov 23, 2026, ~10:44–10:53 PM CT, orchestrated by Iggy at Luc's direction ("work with neon on the RFQ improvements overnight").
- Surface: Gemini web app (gemini.google.com/app/a12429aba4cbb5ce), signed in as lmaynor21@gmail.com (Pro). AI Studio was attempted first and is blocked on that account pending verification ("unusual account activity"); the staged AI Studio chat (Gemini 4 Neon, grounding off, all five files attached) remains open for re-run after Luc verifies.
- Model: picker label "Neon High" — the literal "Neon" option ("Deeper analysis" / "4 Neon"), thinking level High ("Extra thorough"). Confirmed selected before sending.
- Attachments (5): MASTER-PROMPT.md, packs/pack-2026-11-24.md, aistudio/rfq-improvements-brief-2026-11-23.md, rfq-review-dossier-2026-11-23.md, rfq-window2-preregistration-2026-11-19.md.
- Everything below the rule is the model's complete response, unedited.

---

1. Verdict — Ruled Improvement Order

Window 1 (the frozen 14-day live judgment window) has not begun, so no live money or live evidence is accruing yet. Under the Mission test — moving toward Luc's November 16, 2026 hurdle of at least $500/month combined net profit sustained for two consecutive months within 90 days — the single highest-priority move is getting clean live data flowing without forfeiting the zero-cost deployment exemption for the Window 2 upgrade package (locked in RUL-20261119 and the Nov 19 pre-registration).

Ruled improvement order (RES-12 Module 5 lineage; note: RES-12 is named in the brief but not listed in the truncated scoreboard of pack-2026-11-24.md):

1. Stand up the production RFQ (Request for Quote) recorder, but hold the official Window 1 Day-1 clock until Steps 2–4 merge (R-15; registry ID not in pack). Provision Luc's read-only production Kalshi keys and verify the recorder logs executable quote prices, creation timestamps, Kalshi single-leg prices, and fair-book snapshot metadata. Without live tape, zero profit can be validated.

2. Close the free PRE-LOCK governance, crash, and silent-math blockers before starting Window 1 (G-2, G-5, G-7, G-8, G-9, D-1–D-6, D-8, J-5, plus audit-originated fixes). Recompute the banked roi_no_taker (expected net return on collateral when taking the NO side of a combo) denominator; wire the calibrator, family trust ledger, and stress inputs into Ledger B-shadow (the read-only Window 2 simulation logged alongside Window 1) so Pre-registration §1 condition 2 is actually satisfied; isolate per-combo crashes; fix the silent ROI^cal ≤ 0 (calibrated return on investment) sign-inversion bug and the timing_approx cap-reservation bypass; resolve the contradiction on how the 188 banked admissions were sorted; set the Eastern Time (ET) day boundary; and ratify the KXNCAAFGAME denominator exclusion.

3. Run the pre-registered ROTTEN_LEG_V2 banked validation offline (G-4, R-11). Once stress inputs are wired from existing multi-book fair-book data, run the locked 9-day tune / 6-day holdout test on the 533 banked fires so we know before Window 1 starts whether V2 hits its 5%–25% flag band. Keep V2 shadow-only unless it clears the de-rank bar out-of-sample; never hard-block pre-Window-1.

4. Ship only the fast, high-yield covered-family pricing unlocks before opening the Window 1 clock (targeted slice of G-1 + T-3). Wire NFL game lines into the taker fair book (currently 0.0% hit rate across 117,041 leg occurrences), map the NFL PROT alt-ladder tickers (60,464 combined leg occurrences), and fix the NFL OddsAccum snapshot-timestamp collapse. Together these touch 177,505 historical leg occurrences (117,041 + 25,706 + 18,937 + 15,821) strictly inside already-covered families, changing zero locked parameters while protecting Window 1's minimum sample floors (N_eval ≥ 1,500 fully evaluated combos and N_fire ≥ 250 firing combos). Defer broad odds-banking cadence overhauls until live production recording shows whether live fair books even suffer from historical NO_SNAPSHOT gaps.

5. Open the 14-day Window 1 clock and let live tape decide. Hold all non-core pricing expansions — Luc's conservative-default doctrine (G-3, R-4, R-5), cross-venue mappers (R-8), and NCAAF opener defaults (R-9) — until Window 1 clears PASS on the covered core.

2. Audit Findings on the Dossier

What the dossier got right

Locked-parameter audit (§1.2) and core divergences (D-1 through D-9): All nine divergences flagged between the code (PRs #345, #346, #356) and the Nov 19 pre-registration are real. In particular, D-3 and D-4 are governance-critical: because fit_calibrator has no caller, FamilyTrustBook is never fed, and LegStressInputs are passed empty (stress=()), running Window 1 tomorrow would violate Pre-registration §1 condition 2 ("the full Window 2 package" shadow-logged during Window 1) and jeopardize the zero-cost ADJUST (post-hoc parameter change) budget exemption. D-5 (Empirical-Bayes weight n_f counted in evaluated rows in code vs "settled fires" in Pre-registration §6 — yielding a shrinkage weight of 250 / (250 + 100) = 0.714 vs 100 / (100 + 100) = 0.500 at the trust floor), D-7 (hard-coded Kalshi fee in calibration), D-8 (an exotic player-prop leg raising ValueError and aborting an entire day's admission run), and D-9 (V2 stressing raw true-copula edge while Blade 3 fires on +0.008-padded conservative edge) are all verified and accurately diagnosed.

Joins and timezone maps (J-1 through J-9, T-1 through T-5): The dossier cleanly traces the live data plumbing and surfaces three high-impact operational traps: bid_yes in historical grading is Last Traded Price (TRADED_YES_PRICE), not an executable RFQ quote (J-1); commence_lookup falls back to future snapshots with no time discipline and synthetic timestamps (J-5); and settlement/snapshot bucketing uses Coordinated Universal Time (UTC) dates while live operation has no defined day boundary (T-1, T-2, T-5). T-3's discovery that NFL OddsAccum raw timestamps collapsed to 1 snapshot is a major operational find.

Rationale ledger (R-1 through R-15): The separation between Luc-settled doctrine (R-4, R-6) and unratified assistant-proposed mechanics (R-5 shading formulas, R-7's 3-point NCAAF shade and 24-hour staleness cap) is disciplined and prevents assistant working papers from being misread as settled rules.

Gap diagnosis (G-1 through G-9): Identifying that covered-family misses block 63,340 combos — 62× more than sole-blocked NCAAF combos (1,024) (G-1) — and proving from the frequency table that naive raw-frequency defaults would lose money because creators heavily stack winning NCAAF favorites (0.882 selected-side hit rate) and overs (0.788 selected-side vs 0.517 raw) (G-3) are the two most valuable analytical conclusions in the dossier.

What the dossier got wrong (or contradicted itself on)

Direct internal contradiction between D-2 and §1.4 / G-6 (inherited from Pre-registration §8) on how the graded 188 admissions were generated:

In D-2, the dossier states that the harness "which produced the graded 188 and which run_day shadows — admits in time order (first-come), matching the frozen protocol".

Yet in §1.4 (and Pre-registration §8, echoed in G-6), the dossier states: "The admitted set is enriched for tiny-Ask_NO rows (11.2% vs 1.2% of evaluated) because the legacy ranking sorted by raw roi_no_taker — the ranking statistic selected the explosion".

Both statements cannot be true. By arithmetic, 1.2% of 2,068 evaluated rows is ~25 rows (0.012 × 2,068 = 24.8), and 21 of those ~25 rows ended up in the 188 admitted set — an ~84% admission rate (21 / 25), versus a 35.3% overall fire admission rate (188 / 533). Either (1) the graded 188 was actually produced by scan_combos sorting on raw roi_no_taker descending — in which case D-2 is wrong and R-12's claim that "first-come admission hurt" (+23.1% admitted vs +39.7% cap-free) actually measured raw-ROI sorting, not first-come — or (2) the graded 188 truly used first-come admission, in which case §1.4 / §8 misdiagnosed the enrichment (tiny-Ask_NO combos carry tiny dollar stakes under min($15, ask_no × 100), allowing them to squeeze into leftover cap slack after larger combos hit player/game limits). This must be verified against the Nov 18 grading run script/logs before Window 1 starts.

Overstating D-1 as purely a replay defect without checking live RFQ market mechanics: D-1 correctly flags that run_day evaluates each fire once, so a Tier B fire refused at 120 minutes before tip (T-120m) never re-competes when the Tier A cap reservation releases at 60 minutes before tip (T-60m). However, in live RFQ execution, a retail combo RFQ is ephemeral — a request refused at T-120m will expire or fill long before T-60m, so it cannot sit in a waiting queue for an hour unless Beezy is scanning resting combo orderbooks rather than live RFQs. The pre-registration's release wording itself needs a one-line pre-lock clarification (release applies to fires arriving at mins_to_tip ≤ 60, plus any still-resting book quotes if scanned).

Conflating historical banking density with live pricing density in G-1, and prioritizing G-1 above R-15/G-2: Historical NO_SNAPSHOT gaps (129,093 NBA prop leg occurrences; 101,131 NFL prop leg occurrences) reflect past batch-archiving cadence (T-3). A live taker querying live fair books will not automatically have the same NO_SNAPSHOT profile, whereas missing stores/parsers (NFL game lines, NFL PROT ladders) and broken timestamps (T-3) hit live and replay alike. Operationally, provisioning the recorder (R-15) and protecting the governance exemption (G-2) must precede broad snapshot-cadence overhauls.

Calling deploy/setup_kalshi_rfq_recorder.sh "sound" (§1.1) without auditing its logged fields: The dossier verified the script exists and GCP resources do not, but never checked whether the recorder captures executable RFQ quotes, q_kalshi (Kalshi single-leg YES prices), and fair-book stress metadata needed by Window 1 and Window 2.

Over-broad phrasing in D-4 on missing stress inputs: D-4 notes that per-leg stress inputs were never banked and that p_max (highest de-vigged consensus book probability) and q_kalshi are not on LegFairValue. It misses two practical points: (1) disp (cross-book dispersion) and updated_ts already exist on LegFairValue (§1.1, T-4) and are needlessly thrown away by stress=(); and (2) p_max requires zero new vendor feeds — it is a single extra max() computed from the exact same multi-book rows that already compute p_cons_yes and disp.

Silent-failure modes and material omissions the dossier missed

Silent ROI^cal ≤ 0 sign-inversion and negative-EV admission in S_i (missed in §1.2 / D-6): Pre-registration §3 ranks fires by S_i = ROI^cal,i × τ_fam,i / (1 + λ_leg · n_shared_leg,i + λ_game · n_game,i), and D-6 notes RoiCalibrator.predict clamps output to [−1.0, +0.50]. Because the denominator is always ≥ 1, if a combo calibrates to a negative expected return (ROI^cal < 0), adding shared-leg or same-game concentration increases the denominator, making S_i less negative (higher!) — rewarding concentrated losing combos over diversified ones. Worse, neither the pre-registration nor the dossier specifies an ROI^cal > 0 floor for Tier B, meaning a fire calibrated to lose money can still be admitted at $5 whenever caps have slack.

Silent Tier A cap-reservation bypass via timing_approx = True (missed in J-5): When commence_lookup lacks a game start time, it stamps game_start_ts = t + 3600 (mins_to_tip = 60.0). The dossier caught that this automatically passes GAME_TOO_CLOSE (≥ 900s), but missed that mins_to_tip = 60.0 also immediately satisfies Window 2's mins_to_tip ≤ 60 Tier A release gate (allowing unverified-start Tier B combos to consume 100% of Tier A's reserved caps) AND trips ROTTEN_LEG_V2's heavier mins_to_tip ≤ 120 (+0.030) staleness pad.

Silent fallback to uncapped raw roi_no_taker when calibrator=None (missed as a safety defect in D-3): Passing calibrator=None does not raise an error or apply the R_max = 2.00 / +50% safety clamps; it silently feeds raw roi_no_taker (the denominator-explosion poison) straight into S_i.

Unverified binding point of the 0.50× cold-start sizing haircut (missed in §1.2): Pre-registration §6 applies a 0.50× cold-start haircut to ROI^cal "when used for capital sizing (rank order for §3 admission is computed on the un-haircutted value)". Yet Pre-registration §4 defines flat dollar caps ($5 Tier B / $10 Tier A, max 40 contracts) with no ROI^cal-proportional sizing formula. The dossier verified 0.50× exists in Window2Config, but never checked whether it halves dollar caps, shifts Tier A's +12% gate to +24%, or is completely dead code.

Undocumented HOT_SCRATCH data join (missed in §2): §1.1 lists HOT_SCRATCH as a Blade 3 gate in ev/combo_taker_scanner.py, yet §2 (Joins map) documents no injury or scratch feed supplying it. If unwired, it is a third silently unexercised Blade 3 gate alongside GAME_TOO_CLOSE and COMBO_TOO_NEW.

Multi-game combo mins_to_tip and cross-day pool assignment (missed in T-1–T-5): Pre-registration §3 refers to "the combo's game" (singular), but 2–4 leg combos span multiple games and occasionally multiple days. Neither the pre-registration nor the dossier defines which leg's tip time controls the T-60m release and 15-minute start gate, or which day's $600 daily pool absorbs a multi-day combo.

Mixed-family accrual attribution and settlement-lag rules in FamilyTrustBook (missed in J-9): When a mixed-family combo (e.g., NBA_PROP + GAME_LINE) settles, the dossier does not check whether add_fire / add_evaluated credits every constituent family or only the weakest-link family, nor whether live accrual enforces strict settled-only lag (preventing same-day unsettled leakage).

Window 1 stake collateral formula omitting fee (missed in §1.1 / §1.4): §1.1 reports Window 1 admission sizing as stake = min($15, ask_no × 100), whereas Pre-registration §4 defines collateral as contracts × (Ask_NO + Fee_taker). That can overshoot the $15 per-combo collateral cap by up to 7% (≤ $1.05) on Window 1 fires.

Empirical-Bayes minimum-row threshold under D-5 (missed nuance in D-5): Counting n_f in evaluated rows with min_rows = 30 allows a family to fit its own 3-parameter ridge regression after 30 evaluated combos — which, at the banked fire rate of 533 / 2,068 = 25.8%, corresponds to only ~8 fires (0.258 × 30 = 7.7). That is far noisier than 30 fires.

3. Rulings on the Three Open Questions

(c)(1) The KXNCAAFGAME denominator question (G-5, R-10)

Ruling: Keep the exclusion of KXNCAAFGAME (and KXNBA1Q) as the Window 1 judgment denominator rule, and obtain Luc's explicit pre-start ratification so it is no longer an unratified default.

Reasoning (Mission Test): The taker stack has zero banked point-in-time NCAAF pricing history (J-7), and it is late November (Nov 23–24, 2026) — the NCAAF regular season is nearly over, leaving only conference championships and thin December bowl games. Forcing KXNCAAFGAME into the denominator now either depresses coverage metrics with unpriced legs or forces a rushed, unvalidated default-pricing build (G-3) right into an adverse-selection trap (88.2% favorite ML / 78.8% over hit rates), delaying Window 1 and risking negative-EV fires. Keeping it excluded for Window 1 does not overturn Luc's Nov 18 long-term pricing doctrine (R-4, R-6); it simply ensures Window 1 cleanly tests the covered core (NBA/NHL/NFL) first.

Effect on coverage gate and N_eval accounting:

Keeping the exclusion (chosen): KXNCAAFGAME and KXNBA1Q combos remain tagged denominator_excluded, omitted from the coverage-rate denominator and from Window 1's primary N_eval (floor ≥ 1,500) and N_fire (floor ≥ 250) pass/fail ledgers, and reported in their own audit slice. Coverage cleanly tracks covered-family pricing health, and N_eval reflects only families with validated fair books.

Reversing the exclusion pre-Window-1: Every KXNCAAFGAME combo enters the denominator as UNPRICED_LEG (historically 1,024 sole-blocked + up to 10,197 combination-blocked combos), dragging down measured coverage unless Beezy pauses Window 1 to build and validate live NCAAF pricing or conservative defaults — which would also split N_eval into an assumed-leg sub-class (R-13) that cannot rescue an unproven core.

What would change my mind: Dossier J-7 notes that the live fair book already prices NCAAF game lines from BettingPros ladders (the historical gap was banking, not live pricing). If a pre-Window-1 recorder smoke test shows KXNCAAFGAME exceeds 15% of live RFQ flow AND the live fair book prices those legs directly with multi-book consensus (no defaults needed), I would include KXNCAAFGAME as a normal GAME_LINE family rather than excluding it.

(c)(2) The shelved cross-venue mapper — ProphetX / Polymarket (R-8, J-7)

Ruling: Leave shelved. Keep the three reopen conditions from RUL-20261119 (R-8), with one targeted tightening to condition (b):

Kalshi RFQ Window 1 OR Novig AUT-01 clears a live PASS bar;

BNK-12 (canonical odds/entity normalization layer) has its core canonical ticker/entity mapping schema merged on main (full downstream outcome_master tables need not block once the entity key schema is merged, preventing another LAD-05/RES-09/DEC-09-style name-collision hack); and

Luc holds live API keys/certification for Polymarket US or ProphetX.

Reasoning (Mission Test): Fails the mission test today. Covered-family misses are 62× larger than the largest missing family (G-1), Kalshi RFQ execution has zero live validated profit yet, and Luc does not hold live keys/certification for those venues (R-8). Building cross-venue plumbing now spends engineering time away from the Feb 14, 2027 $500/month hurdle.

What would change my mind: If Window 1 clears PASS, AND live production tape proves a single high-volume market class (>15% of live Kalshi RFQ volume) has no sportsbook panel but is cleanly priced via public read-only Polymarket/ProphetX quotes (in which case verified read-only quote access could substitute for trading keys in condition (c) once (a) and (b) clear).

(c)(3) The shelved NCAAF opener defaults (R-9, R-6)

Ruling: Leave shelved until August 2027 preseason, AND strike the December-bowl early-reopen trigger.

Reasoning (Mission Test) and audit of the reopen conditions:

Can the December-bowl condition even be measured before the production recorder exists? No. Public settled API pulls show only post-settlement traded combos, not live RFQ flow. Without the production recorder (R-15), live KXNCAAFGAME RFQ share cannot be measured at all.

Even after the recorder launches, the trigger is structurally unworkable: By the time December bowl tape accumulates enough volume to prove ≥ 20% share AND an offline n_books ≥ 4 stale-opener validation completes, bowl season will be over. Worse, December bowl games are dominated by player opt-outs and transfer-portal absences — precisely the regime where "lines move ≤ 3–4 points" (R-6) breaks down violently.

Better path exists: Because the live fair book already prices NCAAF game lines from BettingPros ladders (J-7), the right August 2027 upgrade is banking live multi-book NCAAF snapshots — not building fragile stale-opener defaults exposed to creator selection bias (G-3).

Amended reopen conditions: Reopen in August 2027 only if: (a) Kalshi RFQ Window 1/2 is live and profitable; (b) live multi-book NCAAF snapshot banking (n_books ≥ 4) is built first; and (c) opener defaults are added only if live multi-book coverage still leaves ≥ 10% of NCAAF combos unpriced AND Luc explicitly ratifies a conservative shading formula (replacing unratified R-7).

What would change my mind: Only if the production recorder launches immediately, December tape unexpectedly shows KXNCAAFGAME > 25% of live RFQ volume while BettingPros live ladders fail to price them, AND an opt-out-aware shading rule is ratified by Luc and validated out-of-sample — even then, engineering should target the 2027 season rather than mid-December patching.

4. Ruling on the roi_no_taker Audit (RUL-20261119 Q5)

Verdict: The Nov 19 audit (§1.4 of dossier; §8 of pre-registration) is SUFFICIENT to close the Q5 audit demand, subject to one mandatory mechanical pre-fit cleanup (G-9).

Why Q5 is closed: The audit reproduced all 2,068 banked roi_no_taker values with 0 mismatches, verified the scanner fee formula matches mlb/execution/kalshi/fees.py within ≤ $0.0001 rounding, isolated the sole bug (net_edge / ask_no instead of net_edge / (ask_no + fee_taker)), pinned the fix on main with a green regression test (test_roi_denominator_includes_fee), and proved the 8.44 (8.4382) admitted mean was honest right-tail skew (21 of 188 rows with Ask_NO < 0.106 averaged 72.64 and contributed 8.11 of 8.44, or 96%; excluding them, the mean is 0.3649). No live fire ever ran on the buggy formula, and grading profit (pnl_per_contract) never depended on roi_no_taker.

Is the residual definition mismatch (G-9) material to the first calibration fit?

Small in magnitude, but non-uniform and strictly avoidable — therefore mandatory to fix before fitting. The pre-fix inflation factor is 1 + 0.07 × (1 − Ask_NO): it inflates claimed ROI by 6.65% at Ask_NO = 0.05 (1.0665×), 3.50% at Ask_NO = 0.50 (1.035×), and 0.70% at Ask_NO = 0.90 (1.007×). Because the distortion varies with Ask_NO right across the x_0.030 = ln(1.030) hinge, fitting on pre-fix values and predicting on post-fix live fires injects avoidable slope bias and leaves a dirty provenance record.

Exact pre-fit procedure required:

Recompute roi_claimed = net_cons_edge / (ask_no + fee_taker) (using canonical taker_fee) from the banked inputs across all 2,068 evaluated rows, storing it alongside the archived pre-fix value.

Fit the cold-start RoiCalibrator exclusively on those 2,068 recomputed rows using the locked §6 estimator (after closing D-5's n_f unit ambiguity).

Log how many of the 533 banked fires cross the 0.030 Blade 3 threshold under the corrected denominator for clean baseline bookkeeping (the calibration fit population remains all 2,068 evaluated rows).

Separately verify the D-2 vs §1.4 admission-order contradiction on the 188 admitted rows (does not reopen Q5, since Q5 fits on all 2,068 evaluated rows, but is required to trust the banked Ledger B baseline).

5. Mandatory Classification Table

Every recommended, originated, and rejected change is listed below as exactly one of PRE-LOCK (free before Window 1 starts), POST-START (consumes 1 ADJUST slot if modifying locked rules mid-window, or held for Window 2), or REJECTED (unnecessary under the Mission test). Priority within PRE-LOCK is noted as [MUST] (hard blocker before Window 1 Day 1) or [SHOULD] (high-leverage pre-start cleanup).

| # | Change (Dossier / Registry Ref) | Classification | Rationale & Governance Impact |
|---|---|---|---|
| 1 | Provision Luc's read-only production Kalshi keys, stand up production RFQ recorder, and audit its logged payload for executable quotes, q_kalshi, creation timestamps, and snapshot metadata (R-15; registry ID not in pack) | PRE-LOCK [MUST] | Zero live tape or profit exists without it; verify schema before Day 1 so Window 1 tape feeds V2 and fill-realism checks (0 ADJUST slots). |
| 2 | Wire fit_calibrator and FamilyTrustBook accrual into Ledger B-shadow, define settled-only lag + mixed-family accrual attribution, and fail loudly if calibrator=None (G-2, D-3, J-9; audit-originated fail-loudly & accrual rules) | PRE-LOCK [MUST] | Required to satisfy Pre-registration §1 condition 2 ("full Window 2 package" shadow-logged); eliminates silent fallback to uncapped raw roi_no_taker. |
| 3 | Recompute banked roi_claimed across all 2,068 evaluated rows using the corrected collateral denominator (Ask_NO + Fee_taker) before fitting the cold-start calibrator (G-9, §1.4) | PRE-LOCK [MUST] | Mechanical hygiene on existing disk inputs so cold-start fit and live prediction use the identical formula; changes 0 locked parameters. |
| 4 | Resolve Empirical-Bayes n_f count-basis ambiguity between fit_calibrator (evaluated rows) and Pre-registration §6 ("settled fires") (D-5) | PRE-LOCK [MUST] | Material weight shift (0.714 vs 0.500 at trust floor, and ~8 vs 30 fires at min_rows = 30); align n_f and k_0 to one unit pre-start (either count fires for w_f, or set k_0 = 250 / min_rows = 75 evaluated rows matching §7's 250 eval ≈ 100 fires). |
| 5 | Guard S_i against ROI^cal ≤ 0 sign-inversion and negative-EV Tier B admission (Audit-originated; adjacent to D-6) | PRE-LOCK [MUST] | Prevents concentration penalties from ranking concentrated losing combos higher than diversified ones, and blocks combos calibrated to negative ROI from entering Tier B. |
| 6 | Isolate per-combo exceptions in Window2Admission.run_day so unknown-sport player legs fail closed per combo instead of aborting the day (G-8, D-8) | PRE-LOCK [MUST] | Parameter-free crash fix; soccer/NCAAF/MLB player props in live Kalshi flow will otherwise kill entire days of shadow/live admission. |
| 7 | Fix timing_approx = True (game_start_ts = t + 3600) silently bypassing Tier A reservation (mins_to_tip ≤ 60) and tripping V2's ≤ 120m staleness branch; remove future-snapshot fallback in commence_lookup (Audit-originated; J-5) | PRE-LOCK [MUST] | Prevents missing start times from raiding 100% of Tier A's reserved caps and eliminates look-ahead in replay. |
| 8 | Define live taker day boundary as ET calendar day and specify earliest-leg mins_to_tip + pool-day assignment for multi-game/multi-day combos (G-7, T-1, T-5; audit-originated multi-game rule) | PRE-LOCK [MUST] | One-line protocol lock; prevents retrofitting UTC vs ET splits across G ≥ 10, G_f ≥ 7, and ≤ 25%/day floors after Window 1 starts. |
| 9 | Verify which admission order produced the 188 banked rows (D-2 vs §1.4 contradiction) and remove/isolate raw-ROI sorting from Window 1 scan_combos (G-6, D-2) | PRE-LOCK [MUST] | Guarantees frozen Window 1 Ledger B runs true first-come admission and confirms the banked Ledger B baseline isn't mislabeled. |
| 10 | Obtain Luc's explicit sign-off ratifying KXNCAAFGAME (and KXNBA1Q) denominator exclusion for Window 1 (G-5, R-10) | PRE-LOCK [MUST] | Zero engineering cost; prevents an ADJUST-grade accounting dispute once Window 1 opens. |
| 11 | Wire LegStressInputs into the shadow path using existing disp + updated_ts, plus p_max emitted from multi-book fair construction and q_kalshi from the live recorder (G-2, D-4, T-4) | PRE-LOCK [MUST] | Enables ROTTEN_LEG_V2 Condition A in Window 1 shadow logging without any new data vendor. |
| 12 | Run pre-registered ROTTEN_LEG_V2 banked validation (9-day tune / 6-day holdout on 533 banked fires) once p_max/disp/age_sec are populated (G-4, R-11) | PRE-LOCK [SHOULD] | Cheap offline script; verifies the 5%–25% flag band before Window 1 and settles whether V2 earns its 0.50× de-rank for Window 2. |
| 13 | Clarify Tier B T-60m release wording for ephemeral RFQs vs resting combo books (G-6, D-1) | PRE-LOCK [SHOULD] | One-sentence pre-registration clarification aligning single-pass run_day with ephemeral live RFQ reality so Ledger B-shadow matches live behavior. |
| 14 | Audit and fix three undocumented wiring seams: binding point of 0.50× cold-start haircut, Window 1 stake fee-inclusion (min($15, ask_no × 100)), and HOT_SCRATCH data feed (Audit-originated; §1.1, §1.2, §2) | PRE-LOCK [SHOULD] | Small code inspection; confirms whether 0.50× and HOT_SCRATCH are active or dead code and keeps Window 1 collateral strictly ≤ $15. |
| 15 | Targeted covered-family live pricing unlocks: wire NFL game lines into taker fair book, map NFL PROT alt-ladders into PropFairIndex, and fix NFL OddsAccum timestamp collapse (Subset of G-1, T-3) | PRE-LOCK [SHOULD] | Unlocks 177,505 historical covered-family leg occurrences with 0 locked-parameter changes, directly safeguarding Window 1's N_eval / N_fire floors and live profit capacity. |
| 16 | Document output_floor (or supersede with Item #5's ROI^cal > 0 guard) and specify whether V2 stresses raw or +0.008-padded edge (D-6, D-9) | PRE-LOCK [SHOULD] | Two-line cleanup while the pre-registration can still be tidied at zero governance cost. |
| 17 | Broad odds snapshot-cadence overhaul across NBA/NHL/NFL (Remainder of G-1) | POST-START | Wait for Window 2 (do not spend an ADJUST slot or mutate mid-window). Live production recording will show whether live fair books even have a NO_SNAPSHOT problem; keep aligned with BNK-12 and GCP cost trims (OPS-13, OPS-15). |
| 18 | Promote ROTTEN_LEG_V2 to a hard block on Ledger A (G-4, R-11) | POST-START | Consumes 1 ADJUST slot; NOT worth a slot now. Wait for Window 1 live tape; only spend a slot if Window 1 ends in ADJUST and V2 clears < +0.010/contract flagged mean on both full bank and holdout. |
| 19 | Build Luc's conservative-default pricing doctrine for unpriced sports legs + assumed-leg grading slice, with Luc-ratified shading mechanics (G-3, R-4, R-5, R-7, R-13) | POST-START | Wait for Window 2 (not worth an ADJUST slot or pre-Window-1 delay). Naive defaults lose money to creator selection bias; prove core covered-family profitability in Window 1 first, then design Luc-ratified shading. |
| 20 | Convert Window2Config caps from frozen Python dataclass to external config file (Minor note in §1.3) | REJECTED | Frozen dataclass under PR review enforces pre-registration discipline better than unversioned config edits; zero profit impact. |
| 21 | Add venue-branched fee logic inside fit_calibrator for non-Kalshi venues (D-7) | REJECTED | Unnecessary while the calibration population is 100% Kalshi; revisit only if Novig or another venue enters combo calibration. |
| 22 | Build cross-venue market mapper for ProphetX / Polymarket (R-8, J-7) | REJECTED | Keep shelved under amended R-8 reopen conditions; fails Mission test today (covered-family misses are 62× larger and live keys do not exist). |
| 23 | Build NCAAF opener-line defaults wiring and retain December-bowl early-reopen trigger (R-9, R-6, J-7) | REJECTED | Keep shelved until August 2027 and strike the unmeasurable December-bowl trigger; bowl opt-outs break stale openers and live BettingPros ladders already price NCAAF game lines. |

6. Missing Information ("Not in Pack")

The following items were not present in pack-2026-11-24.md, the dossier, the pre-registration, or the brief, and were reasoned around without inventing facts:

Registry IDs omitted from the truncated scoreboard in pack-2026-11-24.md: RES-12 (referenced in the brief), AUT-12 (referenced in dossier §1.1), and any dedicated registry IDs for the production Kalshi RFQ recorder (R-15) or NFL game-line / PROT banking tasks — not in pack.

Exact admission code path/log that produced the Nov 18 graded 188 admissions: not in pack — needed to resolve the direct contradiction between D-2 (claims first-come time order) and §1.4 / Pre-registration §8 (claims raw-roi_no_taker sorting drove the 11.2% tiny-Ask_NO enrichment).

Code implementation of the 0.50× cold-start sizing haircut inside ev/combo_taker_window2.py: not in pack — confirmed as a config field in §1.2, but whether it modifies dollar caps, Tier A qualification, or is unused is not documented.

Data source and active status of the HOT_SCRATCH Blade 3 gate (ev/combo_taker_scanner.py): not in pack — named in §1.1, absent from the §2 Joins map.

Logged field schema of deploy/setup_kalshi_rfq_recorder.sh and the recorder job: not in pack — cannot verify from the dossier alone whether it logs executable RFQ quotes, q_kalshi, and snapshot metadata.

Live fair-book pricing hit rate (and live BettingPros NCAAF game-line coverage): not in pack — all coverage figures (1.9% full-combo pricing; 63,340 covered-family blocks) are from historical banked snapshots, not live real-time fair-book queries.

Whether Window 1 ComboLiabilityGuard includes fee_taker in its $15/$75/$150 cap tracking: not in pack — §1.1 shows stake = min($15, ask_no × 100) without noting fee inclusion.

Current live Kalshi bankroll allocation: not in pack (pack-2026-11-24.md does not state a live dollar balance; Pre-registration §4 uses a $1,000 basis for the $600 daily pool).
