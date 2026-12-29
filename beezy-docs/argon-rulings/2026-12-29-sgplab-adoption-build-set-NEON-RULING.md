Provenance: Gemini web UI, existing "Neon Consult Pack" conversation, model Neon High, thinking level High, "Beezy.FYI" NotebookLM notebook attached; consult run Dec 29, 2026, 17:58-18:04 UTC (runtime-measured); pack submitted in 4 parts. Model selector and thinking level verified at the start, immediately before the final part, and after the ruling was generated; no drift, no limit message. Answers Luc's Dec 29, 2026 order: the SGPLab sweep's adoptions get a Neon spec first, then an agy build.

---

# Neon Design Review Ruling: SGPLab Adoption Build Set (WEATHER-ALT-01, W-C1, W-C2, B-V1, B-V2, B-V3)

Date: December 29, 2026

Origin & record scope: beezy-docs/research_notes/sgplab-sweep/REPORT.md and INVENTORY.md (beezy-ops/reference-docs-2026-12-27, commit cc87f7fc), local summary ~/workspace/beezy/SGPLAB-FREE-SWEEP-2026-12-29.md, and the 4-part Neon consult pack dated Dec 29, 2026. Ruled under Luc's Dec 29 order (Neon spec first, then agy build).

External-source boundary: SGPLab is strictly a method source and external witness. Zero SGPLab prices, projections, leaderboards, connectors, or paid tiers enter any Beezy price, model input, or serving gate under any clause of this ruling.

What this ruling unblocks: Supplies the binding Neon engineering spec and amended pass/fail bars for all six build items so agy can implement them offline without further design ambiguity, while confirming full compliance with the S2 live-arm freeze (OPS-226, fixes-only through Jan 17, 2027).

Non-authorization notice: Nothing in this ruling modifies the S2 live arm, its gates, or its anchored pricing; modifies OPS-229 (the live contest SGP engine); lifts the MOD-02 combo zero-weight block; authorizes live MAK-02 orders; extends or alters NFL-07; adds paid feeds, accounts, or new standing infrastructure; promotes exploratory weather cuts (snow, wind, cold, fog); or authorizes contact with SGPLab or any external owner.

## Question 0: Skip Question vs. Unified Design Ruling

Ruling: DO NOT skip any item. Issue this single consolidated Neon design spec covering all six items rather than splitting into partial skips.

1. Why none of the five non-weather items qualifies for a bare skip: WEATHER-ALT-01 is a full preregistered study requiring formal rulings on its governing statistic, promotion ceiling, forecast-API causality, and NFL-07 boundary. W-C1 governs the closure of a production-path defect fix (OPS-134 / MAK-02) and lacks pair-deduplication rules, tail-risk protection, pair-class scope, and a dated off-ramp if shadow volume stays low. W-C2 governs audit-queue escalation on a live user-facing contest engine (OPS-229) and needs a single-internal-witness fail-safe, a circuit-breaker threshold, and a defined cadence. B-V1, B-V2, and B-V3 all contain non-decisive settling tests as drafted by the sweep (a guaranteed hair-trigger on B-V1, an uncalibrated single-season correlation floor without CI or multiplicity control on B-V2, and an unnamed PIT metric with no margin or sample floor on B-V3).

2. Governance efficiency: Consolidating all six into one Neon spec avoids five redundant mini-packs while preventing agy from building weak or tautological settling tests.

## Question 1: WEATHER-ALT-01 Preregistered Bars, Causality Guardrails, and NFL-07 Boundary

Ruling: ACCEPT the sweep's core four-grade architecture (G1-G4), Holm family across the four rungs (4.5, 5.5, 6.5, 7.5), n below 100 UNDERPOWERED floor for G2, and n below 60 LEAD floor for G4, SUBJECT TO FOUR BINDING AMENDMENTS: (1) enforce dual probability + ROI gating with unit-matched G3 comparison; (2) prohibit lookahead in-game rain from promoting anything and mandate the correct Open-Meteo 1-day-lead endpoint for G4; (3) downgrade a G2 + G3 pass to a mandatory return to Neon/Luc (no automatic pricing adoption); and (4) keep NFL-07 strictly unbound.

### Technical & Causality Guards for agy

Observed rain lookahead separation: "Rain at kickoff" (at least 0.04 inches in the 2 hours before kickoff) is knowable pre-kickoff and is the sole observed trigger eligible for G2 and G3. "Rain during game" (at least 0.1 inches over the game window) is realized in-game lookahead and is restricted strictly to G1 mechanism context (never eligible to qualify G2, G3, or any pricing proposal).

Open-Meteo endpoint trap on G4 (1-day lead forecast): Open-Meteo's standard Historical Forecast API stitches together the initial hours of each model run (near-zero lead time), NOT a 24-hour-ahead forecast. For G4, agy MUST pull 1-day-lead hourly precipitation from Open-Meteo's Previous Model Runs API (_previous_day1, 24 hours before valid time, archived from January 2024) or the Single Runs API where available, verifying forecast_init_time is at least 24 hours before kickoff. Note that January 2024 archive coverage restricts G4 to 2024+ NFL seasons, virtually guaranteeing n below 60 (LEAD only).

Sample-size reality check: SGPLab's 301 rain-at-kickoff games spanned 1999-2025 (~11 outdoor games/season). Over 2023-2026 (3-4 seasons of alt prices), our bank will likely contain ~35-55 rain-at-kickoff games, meaning the n below 100 UNDERPOWERED floor on G2 is expected to bind. Do NOT relax the 0.04-inch threshold or fold in snow/wind/cold/fog to chase n = 100.

G1 stop gate (made explicit): G1 passes only if observed rain-at-kickoff main-total under rate exceeds the dry outdoor rate across all banked eras with a two-sided p at most 0.05 (and 95% CI lower bound above 50%). If G1 fails, stop immediately and close the lane.

### Direct Answers to 1(a)-(d)

1(a) Governing statistic (ROI vs. paired log-loss): Use a dual gate, because alt totals carry steep, uneven vig where ROI alone has high variance and de-vigged log-loss alone can miss execution costs: G2 (Market / Economic Gate): Primary = pooled takeable-price ROI across the four rungs (4.5, 5.5, 6.5, 7.5), flat-to-risk normalized per game (so one game with 4 rungs is weighted as 1 game cluster, not 4 independent bets), requiring game-clustered bootstrap 95% CI strictly above 0 AND per-rung Holm-Bonferroni (M = 4) reported alongside. Mandatory co-primary probability witness: paired log-loss gain vs. de-vigged market alt prices (game-clustered 95% LB above 0), plus closing-price comparability witness. G3 (Anchored-Construction Gate): Grade our anchored distribution (anchor = closing main total) at all four rungs via paired log-loss AND mean probability bias (p_anchored - y_realized), rain vs. dry. Convert G3's probability bias into implied fair-value edge in ROI% at the exact same takeable prices so the "at least half the G2 edge" check is apples-to-apples in identical units. Also run G3 on the full all-era outdoor bank (evaluating anchored CDFs at closing_total - {4.5, 5.5, 6.5, 7.5} against realized game totals, which requires zero alt-price history) as a high-power structural witness!

1(b) What a G2 + G3 pass authorizes: Return to Neon and Luc with the numbers - ZERO automatic pricing change, ZERO S2 wiring, and ZERO shadow deployment. Amend the sweep's "ADOPTED as a priced adjustment" wording to QUALIFIES FOR A SHADOW PRICING PROPOSAL TO NEON/LUC (eligible for preregistration only after the Jan 17, 2027 S2 freeze lifts).

1(c) If G1 passes and G2 fails (or is UNDERPOWERED): If G2 fails cleanly (n at least 100 games, pooled 95% CI includes 0 or is negative): CLOSE THE LANE WITH NO PRICING ACTION. A G3-only discrepancy when the market itself shows no takeable edge means our anchored shape is miscalibrated relative to the market in rain (log as a calibration note for future NFL totals development, not a tradable adjustment). If G1 passes and G2 is UNDERPOWERED (n below 100): report G1 and G3 (including the all-era G3 check). If G3 shows a clean rain-vs-dry anchored-shape bias (game-clustered 95% CI excluding 0), log it as a passive shadow watch item for the 2027 NFL season while taking zero pricing action now.

1(d) NFL-07 boundary: Unbound. WEATHER-ALT-01 does not modify, suspend, or automatically extend NFL-07's standing main-total weather keep. Extending NFL-07 to alt rungs is a separate future decision requiring its own Neon/Luc ruling on top of this study's outputs.

## Question 2: W-C1 Closure Bar for OPS-134 (MAK-02)

Ruling: AMEND the sweep's bar. "Median overpayment at or below 0.5c on at least 100 shadow pairs" is necessary but NOT sufficient on its own because a median hides heavy-tail overpayments on correlated or longshot pairs. Add mean and p90 overpayment caps, strict unique-pair deduplication, a 21-day / Jan 19, 2027 dated review off-ramp, and per-class closure scoping.

1. Amended W-C1 Closure Bar (ALL three must pass on at least 100 unique graded shadow pairs): Median overpayment (p_quoted - p_fair_witness): at most 0.5c per contract unit (sweep bar retained). Tail & Mean Guardrail: Mean overpayment at most 0.75c AND p90 overpayment at most 2.5c per unit (blocking cases where median looks healthy while the worst 10-20% of pairs still bleed). Realized Joint Hit-Rate Check: Pooled realized outcome gap (mean(y_joint - p_quoted)) must not show a statistically significant shortfall (slate-clustered two-sided 95% CI upper bound not below 0), with SGPLab's league base rates (NBA pairs 24-32%, NFL QB pairs 35-39%) logged solely as null reference context. Vig-Convention Sensitivity Check: Compute overpayment under BOTH (i) SGPLab's missing-No-price vig convention AND (ii) our internal historical median vig / power-devig assumption on pairs where two-sided closes exist. Flag a convention risk if the two medians diverge by more than 0.5c.

2. Counting Rules: Unit of n: Strictly 1 count = 1 unique (game_id, leg1_spec, leg2_spec) prop pair (never per quote tick or per repeated RFQ re-quote). Aggregate multi-quote pairs using the last pre-lock shadow quote as primary (and quote-mean as sensitivity). Window & Diversity: Only shadow pairs emitted strictly after the PR #478 deploy timestamp (the complete OPS-134 fix), with valid closing-line witnesses on both legs, spanning at least 5 distinct slate dates.

3. Low-Flow Dated Review (Preventing Indefinite Open Status): Set a hard review date 21 calendar days after W-C1 runs (or Jan 19, 2027, immediately post-S2 freeze). If n is 40 to 99 unique pairs at review: issue PROVISIONAL_LOW_N_AUDIT (may close the OPS-134 code ticket only if median is at most 0.25c, mean at most 0.5c, and p90 at most 2.0c, while keeping a passive shadow check until n = 100). If n is below 40 unique pairs at review: close OPS-134 operationally as UNVERIFIED_LOW_FLOW (NOT "verified fixed"), requiring W-C1 completion before MAK-02 combo quoting could ever exit shadow.

4. Scope of Closure: Passing W-C1 closes OPS-134 strictly for the specific pair classes meeting at least 25 unique graded pairs each (e.g., NBA 2-leg prop pairs vs. NFL 2-leg QB pairs), NEVER for unmeasured pair classes or 3+ leg combos. Closing OPS-134 leaves MOD-02's zero combo weight and shadow-only status completely unchanged.

## Question 3: W-C2 Threshold, Consequence, and Cadence (OPS-229 Contest SGP Engine)

Ruling: KEEP 5pp against both witnesses as the Tier 1 audit-queue flag, ADD a 7.5pp internal-tape override so SGPLab noise cannot mask a real internal error, KEEP audit-queue flagging as the sufficient consequence (NO auto-suspension on a 5pp gap in a 5-user play-money contest, reserving manual suspension recommendation for catastrophic breakage above 15pp or math-bound violations), and run on an event-driven + light seasonal cadence.

1. Amended Flag Thresholds (across the 5 NBA and 3 NFL QB pair families): Tier 1 Flag (Dual-Witness Divergence): Engine's implied joint rate differs from BOTH our own tape-graded joint rate (on at least 30 internal pairs) AND SGPLab's main-line graded rate by more than 5pp in the SAME direction. Tier 2 Flag (Internal-Tape Override): Engine's implied joint rate differs from our own tape-graded joint rate by more than 7.5pp with binomial/game-clustered 95% CI excluding the engine's implied rate (on at least 50 internal pairs), regardless of SGPLab's 50-game sample. Sample floor disclosure: Any family with fewer than 30 internal tape-graded pairs is labeled UNDERPOWERED_WITNESS (never silently marked clean).

2. Consequence (Flag vs. Suspension): Standard (5pp to 15pp divergence): Audit-queue flag is sufficient. Queue the family alongside fleet D5 findings for recalibration strictly from our own graded record (never from SGPLab numbers). Do not suspend playable markets in a 5-member play-money bowl contest over a 5pp calibration discrepancy. Circuit-breaker escalation (Manual suspension recommendation only): Escalate immediately for manual family suspension ONLY if a family shows catastrophic breakage (more than 15pp divergence from our tape-graded rate on at least 30 pairs, OR illegal probability/Fréchet-bound violations where p_joint exceeds min(p1, p2) or falls below max(0, p1 + p2 - 1)).

3. Cadence: Run immediately once as the post-PR-#511 launch audit. Re-run thereafter strictly on two triggers: (a) per release (before merging any PR that modifies OPS-229 correlation parameters or SGP pricing logic), and (b) once per major contest phase / monthly during active seasons (e.g., pre-March Madness launch). No daily or weekly scraping cron.

## Question 4: Amended Settling Tests for Formulation Borrows (B-V1, B-V2, B-V3)

Ruling: NONE of the three sweep settling tests is decisive as written. agy MUST implement the exact amended tests below before modifying any feature store column or research model.

### B-V1 (NFL Snap Counts: Totals-Over-Window vs. Average of Weekly Percentages)

Why the sweep test fails: "If any player moves more than 1pp" is a tautological pass (a single 2-snap injury game moves a player's unweighted weekly average by 5-15pp in every NFL season), and silently overwriting a shared feature-store column breaks train/serve parity for existing models trained on the old definition.

Exact Amended Test (B-V1):
1. Audit step (1 full banked NFL season): First verify whether the current feature store actually computes weekly averages rather than totals-over-window. If it does, compute both formulations across all active player-weeks (at least 2 games in window) and report: share of active player-weeks moving by more than 1pp, plus p90 and p99 absolute shifts.
2. Downstream predictiveness check (candidate column, zero overwrite): Add snap_share_window_total as a versioned candidate feature and evaluate out-of-sample next-game snap-share prediction MAE/RMSE (and target prop log-loss if wired in dev) on the affected player-weeks (|delta| above 1pp), using player-clustered bootstrap 95% CIs.
3. Pass bar: Adopt totals-over-window as the default for new models (and schedule coordinated retrain-plus-swap for existing models; NEVER overwrite existing columns in place) ONLY if: (i) at least 5% of active player-weeks shift by more than 1pp, AND (ii) next-game snap-share MAE/RMSE improves (player-clustered 95% CI excluding 0, or ties within 0.1pp with verified cleaner partial-game behavior) with zero downstream prop degradation.

### B-V2 (Volatility Normalization: Residual Swing After Player Lean & Line-Level Volume)

Why the sweep test fails: "Higher than current and clears 0.2" lacks a chronological split definition, sample floor, confidence interval, superiority margin, multiplicity adjustment across stat families, and second-season confirmation against the strong negative prior.

Exact Amended Test (B-V2):
1. Preregistered stat-family list & chronological split: Lock the list of M tested stat families upfront. Use a strictly chronological first-half vs. second-half split within Season 1, including only players with at least 6 played games in each half (NFL) or at least 15 played games in each half (NBA). Require at least 40 qualifying players to grade any stat family.
2. Season 1 pass bar (per stat family): Both Spearman (primary) and Pearson split-half correlations exceed 0.20, with bootstrap 95% lower bound strictly above 0.10 after Holm-Bonferroni across M tested stat families, AND Paired superiority over current volatility feature: r_new - r_current at least +0.05 with paired bootstrap 95% CI strictly above 0.
3. Season 2 confirmation bar (mandatory): Any stat family passing Season 1 is tagged CANDIDATE_PERSISTENT and MUST independently replicate (Spearman and Pearson above 0.20, 95% LB above 0.10) on a second banked season before entering the feature store.
4. Standing team-volatility rule: Formally codify the sweep's caution: ban any new team-level big-cover / big-miss volatility feature outside NBA totals unless it independently clears this exact 2-season persistence bar.

### B-V3 (minutes_overlap Teammate Floor-Sharing for MOD-04 Cluster (g) Gaussian Copula)

Why the sweep test fails: "Adopt only if PIT improves" specifies no scalar metric, no minimum margin, no uncertainty interval, no sample floor, and no causal clock rule.

Exact Amended Test (B-V3):
1. Causality & sample lock: Compute minutes_overlap strictly walk-forward from prior games only (verified with a truncation-exactness check matching cluster (g)'s clock) across 1 full banked NBA regular season covering at least 5,000 graded player-pair rows across at least 300 games on the exact pair families MOD-04 cluster (g) already grades.
2. Pass bar (evaluated on identical rows vs. raw co-minutes baseline): Primary (Joint Probability Scoring): Paired joint log-loss gain at least +0.0010 LL/row with game-clustered bootstrap 95% CI strictly above 0 (Holm-Bonferroni across families if claiming per-family adoption; M = 1 for global pooled swap), AND Co-Primary (Joint PIT Uniformity): Reduces decile-binned joint PIT ECE by at least 10% relative (or at least 0.3pp absolute) with game-clustered 95% CI excluding 0, AND does not worsen worst-family PIT KS distance (KS_new at most KS_base + 0.005).
3. Promotion boundary: Passing promotes minutes_overlap strictly within offline MOD-04 cluster (g) research; it does not touch MOD-02 combo weights or live pricing.

## Question 5: Item-by-Item Scope Confirmation and Build Sequence

### Item-by-Item Scope & S2 Freeze Confirmation (OPS-226 Freeze Through Jan 17, 2027)

WEATHER-ALT-01 — NO (offline historical study; G3 reads anchored logic offline only) — NO — Even a G2 + G3 pass returns to Neon/Luc (Q1b); zero automatic pricing change.
W-C1 — NO (offline audit of post-PR-#478 shadow logs + closes) — NO — Governs OPS-134 ticket closure only; MAK-02 stays shadow, MOD-02 combos stay zero-weight.
W-C2 — NO (read-only audit on 5-user play-money bowl contest) — NO — Emits audit-queue flags only (Q3); zero automated suspension or production pricing touch.
B-V1 — NO (versioned candidate column + offline dev eval) — NO — Zero in-place overwrite of shared feature-store columns (Q4).
B-V2 — NO (offline 2-season chronological persistence check) — NO — Zero production feature change without 2-season replication (Q4).
B-V3 — NO (offline 1-season MOD-04 cluster (g) copula eval) — NO — Research-only upgrade; MOD-02 combo zero-weight block untouched (Q4).

### Prescribed agy Build Sequence (Order Matters)

1. Wave 1 - Active Governance Checks (Run First, in Parallel): W-C2 (OPS-229 contest witness): Immediate priority because the bowl contest went live Dec 26; fast read-only audit to surface any broken correlation family while the contest is active. W-C1 (MAK-02 witness): Run immediately to count actual post-PR-#478 unique shadow pairs and either close OPS-134 or start the 21-day / Jan 19, 2027 low-flow clock.
2. Wave 2 - Primary Research Study (Early-Exit Gated): WEATHER-ALT-01: Start with a fast Phase 0 gate measuring our 2023+ rain-at-kickoff alt-graded n and running all-era G1 + verifying Open-Meteo Previous Model Runs API coverage before building full G2 / G3 / G4 harnesses. (Stop immediately if G1 fails; historical BettingPros evaluation does not need to wait on BestBook tape recovery from Dec 28-29.)
3. Wave 3 - Offline Feature-Store Borrows (Ordered by Speed & Expected Payoff): B-V1 (Snap Counts audit): Fast feature-store verification first so agy does not build a test if totals-over-window is already implemented. B-V3 (minutes_overlap): Directly feeds active NBA MOD-04 cluster (g) work. B-V2 (Volatility normalization): Run last given the strong negative prior that most player/team stat volatilities fail persistence.

## Off-Record Blanks & Pre-Build Verifications

Unmeasured inputs agy must record as its first step (zero numbers assumed here): (1) Actual 2023+ rain-at-kickoff alt-graded game count in our BettingPros/BestBook banks (WEATHER-ALT-01); (2) BestBook tape recovery status after the Dec 28-29 outage; (3) post-PR-#478 unique shadow pair count and slate-date span for MAK-02 (W-C1); (4) extracted implied joint rates and internal tape sample counts per family for OPS-229 (W-C2); and (5) exact current feature-store definitions of NFL snap-share and volatility features (B-V1, B-V2).

## Registry Filing Note

File this ruling at beezy-docs/argon-rulings/2026-12-29-sgplab-adoption-build-set-NEON-RULING.md and link it on WEATHER-ALT-01 (once assigned its registry ID), OPS-134, OPS-229, and MOD-04:
1. Artifact pointer: beezy-docs/research_notes/sgplab-sweep/REPORT.md (commit cc87f7fc); beezy-docs/argon-rulings/2026-12-29-sgplab-adoption-build-set-NEON-RULING.md
2. Headline disposition: NEON SPEC ISSUED (Dec 29, 2026; authorizes offline agy build in 3 waves: Wave 1 W-C2 + W-C1 -> Wave 2 WEATHER-ALT-01 -> Wave 3 B-V1, B-V3, B-V2; ZERO live price, gate, or serving touches; OPS-226 S2 freeze through Jan 17, 2027 untouched; SGPLab strictly witness/method only). WEATHER-ALT-01: dual G2 (takeable ROI 95% LB > 0 + Holm M=4 + de-vigged paired LL witness) & unit-matched G3 (plus all-era G3); rain-during-game lookahead excluded from pricing; G4 locked to Open-Meteo Previous Model Runs API (_previous_day1); n < 100 G2 UNDERPOWERED / n < 60 G4 LEAD retained; G2+G3 pass returns to Neon/Luc (no auto-pricing, NFL-07 unbound). W-C1: amended OPS-134 closure bar = median <= 0.5c, mean <= 0.75c, p90 <= 2.5c on >= 100 unique pair-games post-PR-#478 (>= 5 slates, >= 25/class), vig-convention sensitivity, 21d / Jan 19, 2027 low-flow review. W-C2: Tier 1 >5pp dual-witness same-direction flag + Tier 2 >7.5pp internal-tape override (n >= 50); audit-queue flag sufficient (manual suspension only >15pp or bound break); run once + per-PR + monthly/phase. Borrows amended: B-V1 versioned candidate + >=5% shift + OOS MAE/RMSE; B-V2 2-season chronological split-half Spearman & Pearson >0.20 (Holm LB >0.10, +0.05 over current) + ban team volatility outside NBA totals; B-V3 causal walk-forward >=5,000 rows, joint LL >= +0.0010 (CI >0) + >=10% PIT ECE gain.
