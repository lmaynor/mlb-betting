# MOD-04 — State-of-the-Art Model Builds: Phase 4 Plan (agy lane)

- **Program:** MOD-04, Phase 4 of the MOD-01 operationalization program.
- **Design authority:** RUL-20261124-sota-models (Neon High, Gemini web app, Nov 24, 2026, 11:32–11:42 PM CT; chat https://gemini.google.com/app/a55c72685153ba50; verbatim: [argon-rulings/RUL-20261124-sota-models-verbatim.md](sandbox://workspace/beezy/argon-rulings/RUL-20261124-sota-models-verbatim.md)).
- **Reconciled against:** [fringe-model-verification-2026-11-24.md](sandbox://workspace/beezy/fringe-model-verification-2026-11-24.md) (landed after the consult pack was assembled; the ruling's repeated "not in pack" flags are resolved in §3 below) and the MOD-02 ship state (PR #370, image `mlb-betting-feeds:mod02-20261124`).
- **Status:** PLAN ONLY. No build is authorized by the ruling, and none has been started under this plan. Execution begins on Luc's ratification (see §1).

---

## 1. Decisions for Luc (morning review)

The ruling's own closing line: *"No build is authorized by this ruling; the next action is for Luc to ratify MOD-04 and authorize the agy build plan starting strictly with Cluster (a) (NBA steals and blocks) plus the 7-day Cluster (f) venue probe in parallel."*

Luc's standing Nov 24 orders — "Stop cutting corners with the models and get them operational… Spare no expense, get this all done" and "I want state of the art. We have frontier AI to help us" — arguably cover MOD-04 already. The plan nevertheless presents ratification as the explicit decision, because the ruling names it and because MOD-04 commits a multi-week build sequence with a program-wide stop rule.

**Decision 1 — Ratify MOD-04 as Phase 4 of MOD-01**, on the ruling's terms: fringe-first sequence, universal engineering standards (§4), per-cluster pre-registered holdout gates (§5), and the program-wide stop rule (§6) binding.

**Decision 2 — Authorize starting Cluster (a)** (NBA steals + blocks proof-of-concept, NHL blocked shots immediately behind) **and the 7-day turnovers venue probe in parallel**, via the agy lane, merges/deploys of gate-passing changes under the standing operationalization order.

**Decision 3 — Second-cluster priority (only matters after (a) ships):** the ruling's default post-fringe order is (b) → (d) → (c) → (g), with Cluster (e) NFL inserted as soon as MOD-03's outcome-matching fix ships. The stop rule (§6) names the second evaluated cluster as (b) by default, or (e) receptions/anytime-TD *if Luc prioritizes NFL directly after MOD-03*. Default if no call: (b).

Everything below is ready to execute on Decision 1 + 2.

---

## 2. Sequence (one line)

**(a) defensive fringe PoC first** (NBA steals + blocks → NHL blocked shots) **with the 7-day turnovers venue probe in parallel** → **(e) NFL** the moment MOD-03's outcome-matching fix ships (hard-gated until then) → **(f) turnovers model** only if the probe unlocks it → then post-fringe order **(b) volume counting** → **(d) scoring** → **(c) playmaking** → **(g) combos/DD-TD**, every cluster behind its own pre-registered all-rows holdout gate, and the whole program behind the stop rule in §6.

---

## 3. Reconciliation — fringe verification vs the pack the ruling was based on

The ruling repeatedly flagged the fringe audit as "not in pack." It exists now ([fringe-model-verification-2026-11-24.md](sandbox://workspace/beezy/fringe-model-verification-2026-11-24.md), verified against serving code at PR #369 `ee51f49` and the deployed blend table). Findings that change or sharpen the ruling's premises:

1. **Steals/blocks serving weights — ruling's numbers confirmed, with a timing note.** The fringe memo verifies deployed c = 0.00 for both steals and blocks in the PR #369 image, and explicitly notes the blocks → 0.03 move was a Phase 2 worktree commit *not yet deployed* at its snapshot. MOD-02 has since shipped (PR #370, image `mod02-20261124`): blocks now serves c = 0.03, NHL SOG 0.30 → 0.29, NHL trained points 0.175 → 0.43 — exactly the "current" values the ruling cites. No contradiction; the memo is the pre-MOD-02 snapshot, the ruling's figures are the post-MOD-02 state. Steals remains c = 0.00.
2. **Row counts differ by population, not by error.** The ruling's n (steals 996, blocks 544, NHL blocked shots 242) are the audit's head-to-head subset. The fringe memo's graded counts on the full priced-board population are larger: steals 1,042 graded / 1,408 priced; blocks 823 / 1,187; NHL blocked shots 253 / 256. Direction of every conclusion is unchanged; the memo's counts are the ones to use for banking-rate arithmetic (steals ≈ 45 priced rows/day, blocks ≈ 39/day, NHL blocked shots ≈ 11/day — the ruling's 28-day / ~48-day gate timing holds).
3. **Steals/blocks were never fitted against any market line.** BettingPros history carries no steals or blocks lines at all; their historical blend weights were hand-set priors (0.05, zeroed Nov 15), never measurements. This *strengthens* the ruling's Cluster (a) premise — there is no fitted baseline to beat, only the market and the shared `hier_v1` engine — and it means Cluster (a)'s GBDT is greenfield: `nba/props/train.py` XGBoost covers only {points, rebounds, assists, threes, pra}. There is no existing steals/blocks model artifact to benchmark against.
4. **The ruling's open venue-panel item is half-answered.** Board archives prove recreational panels exist for steals (1,408 priced rows), blocks (1,187), and NHL blocked shots (256) across Nov 2–24. What the memo does *not* verify is exchange panel coverage (Novig / ProphetX / Kalshi) for the maker-quoting use the ruling cites under MAK-01/NOV-03. That check stays open as a Cluster (a) pre-build item (§5a, item A0).
5. **NFL: the memo is bleaker than the pack.** Served NFL fringe is the generic EWM estimator only — the hierarchical pricer exists in code but the D3 gate drops *all* hierarchical NFL rows from live serving, and only {pass_tds, rec_yds, rush_yds} ever cleared the evidence allowlist. Anytime TD: 1,165 priced rows, ~55% unmatchable to outcomes (inactives indistinguishable from zero-stat games). Receptions: 296 graded (283 of 579 priced rows unmatchable). This confirms the ruling's hard gate on MOD-03 and adds one plan consequence: Cluster (e) item E0 includes lifting/validating the D3 serving path for gate-passed families, not just the matching fix.
6. **Turnovers: stronger than "zero panels."** NBA turnovers are absent from `PROJECT_STATS` entirely — we do not price them, no engine exists, zero rows of any kind. The probe (§5f) is therefore purely a venue check; if it unlocks, the build includes first-time board pricing, not just a model.
7. **DD/TD panel question answered.** Served DD/TD price rows banked: **zero**. A research frame exists (12,818 player-games with frozen distributions + outcomes) and `ev/sgp_book_pricer.py` already prices DD/TD as a copula-linked construct off component marginals (RES-12 Run 1 correlations) — research only, never on the daily board. Consequence for Cluster (g): the DD/TD holdout gate cannot be pre-registered against served rows until DD/TD board banking exists; that banking is a (g) pre-build item (§5g, item G0). PR/PA/PRA/RA do have served rows (1,541–1,826 graded each) and gate normally.
8. **Orphan the ruling does not cover:** NHL power-play points sits in `PROJECT_STATS` at c = 0.00 with **zero lined rows ever banked** (outcomes banked, prices not). It belongs to no cluster (a)–(g). Plan disposition: no build; it stays a banking gap under the RES-15 NEEDS-BANKING disposition (proposal P3, Dec 1). Flagged here so it is a decision, not an oversight.
9. **NHL goals baseline for Cluster (d):** the fringe memo confirms goals is the one fringe family with a dedicated trained model serving (XGBoost + NegBin, trained rows c = 0.37, board rows 0.03) — Cluster (d) is an upgrade of a real artifact, not a first build.

---

## 4. Universal engineering standards (all clusters, from the ruling)

These are build requirements, not aspirations; every cluster's agy brief carries them verbatim.

- **U1 — Leak prevention by construction.** Two physical stores: a Pre-Game Feature Store built only by a pure function `build_pregame_features(target_date, cutoff_utc)` that cannot read any box-score row with `game_date >= target_date` or any lineup/injury snapshot timestamped after `cutoff_utc`; a separate Label Store joined only inside training and grading. Hard runtime schema gate blocking any column matching `*_post`, `actual_*`, `outcome_*` from a feature matrix. Automated CI time-travel test: deleting all future box scores must not change pre-game predictions.
- **U2 — Full discrete distributions, rung coherence.** Every cluster outputs a full discrete PMF over {0, 1, 2, …, K} (integer-binned yardage for NFL). Alternate rungs price from the distribution, never from per-line binary classifiers. Never price a market's opposite side by mirroring — model each side's own distribution. Harder-than-main rungs stay refused until tail calibration passes all-rows grading.
- **U3 — Dual logging, always.** Every board row logs both the market-free raw probability `p_model` (from the model's own distribution) and the served blended probability `p_served`, with truthful per-row engine labels (MOD-01 / PR #369 pattern). Prop lines and prop odds are **banned as training features**; EVSweep game-environment inputs (spread, total, implied team total) are permitted only as explicit game-environment inputs and must be ablated during validation.
- **U4 — Blend mechanics.** `logit(p_served) = a + b·logit(p_market) + c·(logit(p_model) − logit(p_market))`, c ∈ [0, 1] fit strictly on prior out-of-fold rows. To keep rung pricing coherent, shift the model distribution's location parameter so P(Y > L_main) = p_served, preserving the model's dispersion shape across rungs.
- **U5 — Raw-serving graduation bar.** A family serves raw `p_model` (level-only calibration permitted) only when untouched all-rows holdout shows: (i) `p_model` beats market consensus on paired log-loss at p < 0.05, (ii) raw slope in [0.75, 1.33], (iii) optimal out-of-sample blend weight c ≥ 0.70. Until then the blend serves.
- **U6 — Serving pattern.** Existing daily-projections Cloud Run pattern: weekly retrains write versioned bundles to `gs://concrete-crow-445205-m4-mlb-data/Models/`; scoring jobs write predictions JSON files (`trained_latest.json` pattern) consumed by the board. **Pre-lock rescore** for injury-sensitive clusters (NBA, NHL, NFL inactives): a lightweight rescore 60 minutes before each game's lock (90 minutes pre-kickoff for NFL inactives) re-reading only lineup/injury snapshots — updates probabilities before serving, never after lock. PRD-04's ≤60-minute NBA injury-report guardrail applies where the ruling cites it.
- **U7 — Standing gate form.** Every cluster: untouched forward **all-rows** holdout (grading selected picks only inflates level +4–6pp and hides calibration failure — barred), candidate run in parallel shadow with dual logging (U3) for the full window before any serving weight moves.

---

## 5. Clusters — builds, data builds, gates, kill criteria, serving

Gate shorthand: "beat MOD-02 blend" = paired log-loss **and** Brier win over the currently serving MOD-02 blend on identical all-rows. All gates are pre-registered here; a cluster that fails its gate does not serve, and its numbers are reported as-is.

### (a) Defensive fringe — NBA steals, NBA blocks, then NHL blocked shots — PROOF OF CONCEPT, FIRST

**Architecture (ruling):** Rate × Exposure decomposition — shared Expected Exposure backbone (NBA minutes distribution μ^min, σ^min; NHL EV + PK TOI) feeding a Distributional Hurdle-NB GBDT (LightGBM/XGBoost, custom log-likelihood) outputting (π, per-minute rate λ, dispersion α) for NBA steals/blocks and (λ, α) for NHL blocked shots; Stage 2 integrated over a 5-point Gauss-Hermite quadrature of Stage 1 minutes; hierarchical Empirical-Bayes shrinkage of per-minute rates toward position/role archetype priors; opponent pace/total/spread as game environment; pre-game injuries and minutes restrictions update the exposure backbone (vacated minutes flow to backups) before any rate applies. Realistic earned-weight ceiling per the ruling: c ∈ [0.20, 0.45].

**Build items, in dependency order:**
- **A0 (pre-build checks, no model code):** (i) exchange panel verification for steals/blocks/NHL blocked shots on Novig / ProphetX / Kalshi (the fringe memo verified recreational board panels only — §3.4); (ii) **NHL PK TOI split check** — does `NHL/skater_boxscores_master.csv` already split PK TOI? If absent, the situation-split TOI ingest from the NHL game API is a data build and lands before the NHL blocked-shots head.
- **A1 — Universal plumbing for this cluster:** Pre-Game Feature Store + Label Store split, `*_post` schema gate, CI time-travel test (U1). First built here; every later cluster inherits it.
- **A2 — NBA shared exposure backbone v1:** minutes distribution (μ^min, σ^min) per player-game from box-score masters, injury/out flags + vacated teammate minutes (official + ESPN injury feeds), minutes-cap/ramp status (`arm_s_index`), spread/total/rest. This backbone is the same one (b), (c), (d), (g) consume — build it as a shared module, not a steals-local helper.
- **A3 — NBA steals head:** Hurdle-NB GBDT on EB-shrunk rolling per-36 steals (L5/L15/L40/season), opponent turnover rate + live-ball vs dead-ball share (hoopR PBP), opponent rim/paint attempt share (shots parquet), archetype priors (ball-hawking guard vs low-steal wing).
- **A4 — NBA blocks head:** same shape; rim-protector vs perimeter archetype priors; opponent rim/paint shot-attempt share is the load-bearing feature.
- **A5 — NHL blocked shots head (starts once A2–A4 pipeline is stable):** NB GBDT on rolling blocked shots per-60 TOI, defenseman/forward archetype priors, opponent shot-attempt volume + point-shot share, defensive pairings/unit assignments (Rotowire), implied team totals. Requires A0(ii) resolved first.
- **A6 — v2 data build (only after the base model clears holdout):** NBA Hustle / deflections & contested shots from the NBA.com Stats Hustle API. Not a PoC dependency.

**Pre-registered holdout gate (exact, ruling):** untouched forward window **≥ 28 calendar days AND n ≥ 500 all-rows per family**; must **beat the MOD-02 serving blend on paired LL and Brier**, with **raw slope in [0.75, 1.33]** and **ECE ≤ 0.035**. NHL blocked shots: **interim check at n = 250 (~day 24), full gate at n = 500 (~day 48)** at its ~10.5–11 rows/day banking rate. NBA steals (~43/day) and blocks (~24–39/day) clear n = 500 inside the 28 days.

**Kill / change-my-mind criteria (ruling):** if Hurdle-NB shows zero out-of-fold LL gain over a plain NB on NBA blocks, ship the plain NB. If A0(i) finds no liquid Novig or recreational panel for NHL blocked shots, demote NHL blocked shots to research-only and keep the PoC NBA-only. Cluster-level failure feeds the program stop rule (§6). Failure modes under measurement: blowout/foul-trouble minutes truncation (residual bias where |actual − predicted minutes| > 6 or |closing spread| ≥ 10); arena scorekeeper bias (per-arena residual χ² heterogeneity, p < 0.01 triggers an arena random effect); trailing-spike overfit (holdout slope < 0.75, LL in extreme bins p < 0.35 / p > 0.65).

**Serving integration:** predictions-file pattern (U6) with dual p_model/p_served logging (U3); weekly Sunday retrain, expanding multi-season window (prior 2–3 seasons + current); pre-lock rescore (injury-sensitive). Blend per U4; raw serving only via U5. Compute ≈ $3–$6/mo.

### (f-probe) Turnovers venue-availability probe — RUNS IN PARALLEL WITH (a)

Not a model build. **Probe spec (exact, ruling):** monitor Novig, Kalshi, ProphetX, and recreational books (via BNK-11, BNK-12, VND-02, VND-03) for **7 NBA game days**. **Unlock condition:** turnovers props posted on **≥ 1 automated exchange OR ≥ 3 recreational books, on ≥ 5 nights/week, with two-way vig ≤ 7% and playable limits**. Probe result is reported either way; a failed probe leaves (f) frozen with no further spend. (Context from §3.6: we currently price turnovers nowhere — zero rows — so the probe is the only spend authorized for (f) until it passes.)

### (e) NFL fringe — pass attempts, completions, interceptions, rush attempts, rush yards, receptions, receiving yards, anytime TD — HARD-GATED BEHIND MOD-03

**Architecture (ruling):** Hierarchical Game-Script Opportunity Model — team play volume × pass/run script × snap/target/carry share × efficiency, strong team-level priors, player shares shrunk toward depth-chart role. Distributions: NB (Hurdle-NB for interceptions and low-target receivers) for counts; Hurdle-Gamma / compound Poisson-Gamma (Tweedie) discretized to integer yards for yardage; anytime TD as a Poisson/NegBin TD-count decomposition (RZ carries × RZ rush TD% + RZ targets × RZ rec TD% + explosive non-RZ TD rate), pricing P(TD ≥ 1) = 1 − P(0) with coherent 2+ TD rungs. Heavy market anchoring. Priority families first: receptions, receiving yards, rush attempts, anytime TD.

**Build items, in dependency order:**
- **E0 — Prerequisites (all hard, no NFL model code before these land):** (i) **MOD-03 outcome-matching fix** — join nflverse participation (snap counts) + official inactive lists until **≥ 98% of board rows match cleanly** (active-zero vs inactive resolved); (ii) **BNK-11 NFL odds span verification** — confirm whether the Action Network backfill holds multi-season NFL player-prop odds; if missing, ingest a multi-season historical odds source before any backtest; (iii) **immediate serving change on ratification of this plan's NFL section:** replace the arbitrary default c = 0.10 with **c = 0.00** for NFL families until earned (fringe memo §3.5: the served number is the EWM estimator's; the hierarchical rows are D3-dropped — the plan's E0 also scopes validating a serving path for gate-passed families); (iv) 90-minute pre-kickoff official inactive feed (data build — not currently banked); (v) pre-game outdoor weather feed (data build — required for live Sunday scoring).
- **E1 — Multi-season walk-forward backtest** against banked historical odds (post-E0(ii)): train seasons S−3…S−1 + weeks 1…w−1, score week w untouched; benchmark against the repo's unserved NFL XGBoost (MOD-03 banked-record audit) and market consensus.
- **E2 — Game-script opportunity model build** on the banked nflverse stack (PBP/PROE/CPOE/air yards, participation/personnel, depth charts + injuries for vacated share, FTN charting, NGS, PFR advanced, EVSweep spread/total for script).
- **E3 — Live shadow + gate** (below), then serving.

**Pre-registered holdout gate (exact, ruling):** multi-season walk-forward **LL win over market** PLUS live forward gate of **≥ 200 cleanly matched all-rows per family at ≥ 98% match rate**, **raw slope in [0.75, 1.33]**, **ECE ≤ 0.035**. c stays 0.00 until a family passes.

**Kill criteria (ruling):** if the multi-season walk-forward (NGS + FTN + snaps + injury-vacated share) fails to beat market LL on cleanly matched rows, accept NFL fringe as LEVEL-ONLY (c = 0.00) and stop building NFL models. Promotion trigger the other way: walk-forward LL beat ≥ +0.0050 with slope in band promotes receptions + anytime TD to normal gated serving. Failure modes under measurement: residual DNP/active-zero contamination (unmatched rate > 2%); coaching/QB regime breaks (bias in first 4 weeks after a change); unmodeled wind (bias at sustained wind ≥ 15 mph).

**Serving integration:** predictions-file pattern; weekly Tue/Wed retrain (post-MNF); three scoring runs/week (Thu, Sun-morning, Sun 90-minute pre-kickoff inactive rescore per U6). Compute ≈ $3–$5/mo (seasonal).

### (f) NBA turnovers — FROZEN behind the probe

**No build unless and until the §5f-probe unlock condition is met.** If unlocked, it enters the queue directly behind Cluster (a). Conditional spec (ruling, recorded so the unlock needs no new design round): NB / Hurdle-NB Distributional GBDT decomposing E[TOV] = Minutes × Ball-Handling Possessions/Min × Turnover Rate per Touch; EB priors by ball-handling archetype; opponent forced-turnover rate + pace as environment; injuries redistribute ball-handling possessions. **Mandatory prerequisites if unlocked:** (1) turnovers odds ingestion pipeline wired into EVSweep/nba_props and BNK-12 (we bank zero priced rows today — §3.6 — and first-time board pricing in `PROJECT_STATS`); (2) optional v2 NBA Touches / Time of Possession (NBA.com Stats). **Conditional gate (exact, ruling):** shadow grading against captured live lines for **≥ 28 days AND n ≥ 500 all-rows** before c > 0; **slope [0.75, 1.33], ECE ≤ 0.035, beat market LL & Brier**. Failure modes: prohibitive vig/low limits (realized vig + fill rates on probe nights); foul-driven vs ball-handling turnover divergence (separate bad-pass / lost-ball / offensive-foul calibration); blowout benching bias (|closing spread| ≥ 10). Compute if unlocked ≈ $1–$2/mo.

### (b) Volume counting — NHL SOG, NHL saves, NBA rebounds — POST-FRINGE, FIRST

**Architecture (ruling):** Opportunity × Rate decomposition in a two-parameter Distributional GBDT (mean μ + covariate-dependent dispersion α(x)).
- **NHL saves — upgrade in shadow only.** Preserve the proven `nhl_trained_v1` backbone (26 leak-free features; archive n = 7,350, c = +0.75, t = 7.3; forward slope +0.90 ± 0.43). Upgrade global NegBin dispersion to α(x); ablate compact shot-quality/rebound features from `xgfeat.py`; add a **Damped Weekly Regime-Intercept Monitor** (prior-only global log-rate offset, capped ±0.05, updated solely from settled prior games) aimed at the −7.1pp November level bias — without reintroducing the +6–7pp post-processing bias MOD-01 removed. **Governance (hard): the new architecture deploys only as a parallel shadow engine (`nhl_saves_sota_v2`) until after the Dec 21 promotion judgment** (live paper track at n = 305, ~14 rows/day, crosses n = 400 in ~7 game days; Dec 21 bar is LL gain ≥ +0.0020 and the current gain is −0.0033 — do not contaminate that track).
- **NHL SOG — first trained model.** Build `nhl_sog_trained_v1`: Expected EV + PP TOI (line/PP1 deployment) × unblocked shot-attempt rate × on-target rate, integrated over TOI uncertainty; target is pulling the overconfident slope 0.55 ± 0.08 (n = 3,037, currently hierarchical at c = 0.29) back toward 1.0. **The Novig × NHL SOG refusal remains in force regardless of model upgrades.**
- **NBA rebounds:** Expected Missed Shots Available (pace × missed-shot rates split rim vs 3-point — long misses to guards/wings, rim misses to bigs) × Minutes-Integrated Rebound Share (offensive/defensive split, adjusted for on-floor teammates' shares and opponent rebounding). MOD-02's refit (c = 0.13) failed holdout at slope 1.68 — this decomposition is the fix attempt, not a re-weight.

**Build items, in dependency order:**
- **B1 — Shared exposure backbone extension** (NHL TOI/line/PP deployment + confirmed starter; reuses A2's NBA backbone for rebounds).
- **B2 — Saves shadow engine** (`nhl_saves_sota_v2`): α(x) dispersion + xgfeat ablation on the 7,350-row archive + regime-intercept monitor, backtested walk-forward before any shadow serving. Monitor enablement rule: the damped offset activates only if the archive backtest proves it improves walk-forward LL; weekly 14-day all-rows bias alert at ±3.5pp.
- **B3 — SOG trained model** (`nhl_sog_trained_v1`) per above. Pre-check: **Rotowire historical depth check** — if `NHL/lineups/rotowire/` history is short, train historical rows on confirmed-starter proxies and restrict Rotowire-dependent features to the available span (applies to saves too).
- **B4 — Rebounds decomposition model** per above.
- **B5 — v2 data build (after base clears):** NBA Rebound Chances tracking (NBA.com Stats Rebounding API) — first verify whether `NBA/shots/` already banks rebound chances.

**Pre-registered holdout gate (exact, ruling):** **≥ 28 days untouched AND n ≥ 500 all-rows** (SOG, rebounds) **or n ≥ 400 for saves post-Dec-21**; **slope [0.75, 1.33], ECE ≤ 0.030**, **paired LL and Brier win over the MOD-02 serving blend**.

**Kill criteria (ruling):** if α(x) fails to improve tail Brier/LL over fixed per-family NegBin dispersion, revert to fixed dispersion. If `xgfeat.py` features fail to improve walk-forward LL on the 7,350-row saves archive, keep the 26-feature no-xG set. Failure modes: regime-monitor whiplash (offset vs no-offset walk-forward LL); late goalie/PP1 scratch (pre-lock rescore coverage + residual bias on late-scratch games); small-ball lineup shifts breaking rebound share (bias on games with a starting center out).

**Serving integration:** predictions-file pattern, dual logging; weekly retrain; pre-lock rescore (confirmed goalies/lines). Saves promotion remains governed by the Dec 21 judgment — the shadow engine's own gate (above) applies only after that date. Compute ≈ $5–$10/mo.

### (d) Scoring — NBA points (probation), NBA threes, NHL goals, NHL points — POST-FRINGE, SECOND

**Architecture (ruling):** split structurally. NBA points/threes ride the shared **Minutes × Usage × Shot-Quality backbone** (the same backbone (a), (b), (c), (g) consume — by this point built and validated); NHL goals/points get shot-quality Distributional NegBin GBDTs with covariate dispersion, xG features, and Rotowire line/PP1 deployment.
- **NBA points — one strict proving shot.** Current state: slope −0.07 ± 0.07 (n = 1,937), LL 0.744 vs market 0.692 (z = +5.0), c = 0.06. Build the structural decomposition (Minutes × Pace × [FGA/Min + 0.44·FTA/Min] × shot-zone expected efficiency) feeding a two-parameter Distributional GBDT; compare direct NegBin vs discretized Skew-Normal (on FT + 2·2PM + 3·3PM) on out-of-fold LL and ship whichever wins tail + main-line calibration. Benchmark against the unserved repo XGBoost baseline (`nba/props/train.py`, audited under MOD-03) — **that MOD-03 banked-record audit completes first** (deliverable: the exact benchmark floor; `Models/NBA/props/` is currently empty).
- **NBA threes:** attempt-driven count model (Expected Minutes × 3PA/Min × EB-shrunk zone-adjusted 3P%), NegBin (or Beta-Binomial over NegBin attempts) PMF. Current: slope 0.50 ± 0.10 (n = 1,625), c = 0.07.
- **NHL goals/points:** upgrade the existing trained artifacts (§3.9) to covariate-dispersion Distributional NegBin GBDTs with shot-level xG and deployment features. Current: goals slope 0.83 ± 0.05 (n = 5,364), ECE 0.011 vs market 0.016, trained c = 0.37 — healthiest volume family; points trained c = 0.43 provisional (MOD-02), slope 0.86 (n = 3,945).

**Data builds:** none required to start — all shot-level, PBP, injury, and lineup inputs are banked.

**Pre-registered holdout gate (exact, ruling):** **≥ 28 days untouched, n ≥ 500 all-rows per family; slope [0.75, 1.33], ECE ≤ 0.030, paired LL and Brier win over MOD-02.** **NBA points special kill clause:** raw holdout slope must reach **≥ 0.50** AND blended LL must beat market consensus; **if either fails, NBA points is demoted permanently to LEVEL-ONLY (c = 0.00)** and the program stops spending cycles on it. Conversely, slope ≥ 0.75 + market LL beat promotes points out of probation to a normal gated family; if discretized Skew-Normal beats direct NegBin on tail LL by ≥ +0.0020, ship Skew-Normal for points.

**Failure modes under measurement:** blowout 4th-quarter benching (bias at |closing spread| ≥ 8.5); hot-shooting mirage (slope isolated to top-decile trailing SH%/3P% players); usage cannibalization on multi-star returns (bias on games with ≥ 2 starters returning or under `arm_s_index` restriction).

**Serving integration:** predictions-file pattern, dual logging, weekly retrain, pre-lock injury/lineup rescore. Compute ≈ $6–$12/mo.

### (c) Playmaking — NBA assists, NHL assists — POST-FRINGE, THIRD

**Architecture (ruling):** two-stage Creation × Conversion decomposition in a Distributional NegBin GBDT — Expected Possessions × Opportunity Creation Rate × On-Floor Teammate Conversion Rate, hierarchical shrinkage on creation skill, explicit teammate shooting quality (a playmaker is not punished for teammates' misses nor credited for their heat).
- **NBA assists:** current slope 0.45 ± 0.10 (n = 1,589), c = 0.00; MOD-02's refit (c = 0.16) produced a real LL gain but failed on slope (1.49 overshoot). The creation/conversion split is the mechanism expected to hold the LL gain while pulling slope into band. **PRD-04 guardrails are hard:** injury-report snapshot ≤ 60 min before lock with zero unresolved Q/D.
- **NHL assists:** trained model serving at c = 0.34 (n = 3,331, slope 0.84, ΔLL +0.006 hairline deficit, z = +2.2, our ECE better than market; both MOD-02 candidates failed). **Data build: primary vs secondary assist split** — check whether `NHL/skater_boxscores_master.csv` splits them; if not, parse from the NHL game PBP API. Model primary assists as the core count, secondary as a separate heavily shrunk add-on. If the split fails to beat the unified model on walk-forward LL, keep the unified model (ruling).

**Build items, in dependency order:**
- **C1 — NHL primary/secondary assist split check + data build** (if absent) — precedes the NHL head.
- **C2 — NBA assists creation × conversion head** on hoopR PBP (assist-to-scorer network, assisted shot types), teammates' expected eFG% by zone (shots parquet), rolling AST/36 + TOV/36 ball-dominance proxy, vacated handler-minutes vs finisher-FGA split from injury feeds.
- **C3 — NHL assists head(s)** per the split outcome; linemate xG rates + PP1 from Rotowire; opposing goalie save%-above-expected.
- **C4 — v2 data build: NBA Potential Assists & Passes Made** (NBA.com Stats Passing API). PBP records only made assisted baskets, so creation rate is confounded by teammate shooting variance without it. Ship the banked-feature version first, add this build, then **re-gate**. Skip condition (ruling): if banked features alone achieve holdout slope in [0.85, 1.15] with ΔLL ≤ −0.0030 vs market, skip the Passing API build.

**Pre-registered holdout gate (exact, ruling):** **≥ 28 days untouched AND n ≥ 500 all-rows per family; slope [0.75, 1.33], ECE ≤ 0.030, paired LL and Brier win over the MOD-02 serving blend** (c = 0.00 NBA, c = 0.34 NHL).

**Failure modes under measurement:** unresolved Q/D teammate at score time (bias on games with any unresolved Q/D at lock; PRD-04 zero-unresolved gate enforced); teammate shooting variance bleeding into creation rate pre-C4 (slope drift < 0.75 or > 1.33 — the MOD-02 1.49 failure repeating); in-game NHL line blending (bias where linemate TOI share deviates sharply from pre-game expectation).

**Serving integration:** predictions-file pattern, dual logging, weekly retrain, **mandatory pre-lock rescore** (≤ 60 min pre-tip/puck) for confirmed active teammates. Compute ≈ $4–$8/mo (+ one lightweight daily job if C4 ships).

### (g) Combos + DD/TD — joint model — POST-FRINGE, LAST (rides on validated marginals)

**Architecture (ruling, confirms MOD-03's joint-model direction):** Shared-Latent-Minutes Mixture + 3D Gaussian Copula (upgradable to Student-t) over the calibrated single-stat marginals from (b), (c), (d). Condition component CDFs on a shared playing-time draw M from the NBA minutes backbone (captures an estimated ~60–75% of cross-stat correlation); model residual within-minute correlation with a 3D Gaussian copula, correlation matrix Σ_role shrunk hierarchically by player archetype (primary guard / wing / stretch big / rim big — 3 off-diagonal correlations per archetype, fit on historical joint residuals). Draw S = 2,000 quasi-Monte-Carlo (Sobol) samples per player-game, invert through the exact conditional marginal CDFs to integer (P, R, A) triples; derive PR, PA, PRA, RA PMFs **and** DD/TD probabilities from the same draws (extendable to 5D with (a)'s steals/blocks for defensive DDs/TDs). Marginal consistency is exact by construction (Sklar). No standalone direct PRA model (it would contradict the marginals); no vine copula (no measurable gain at 3 variables). **Fallback:** if NBA points stays LEVEL-ONLY after (d), combos still ship using market-anchored points marginals (the served blend distribution) — (g) is not blocked by the points probation.

**Build items, in dependency order:**
- **G0 — DD/TD board banking (pre-build).** Served DD/TD price rows banked today: zero (§3.7). Wire DD/TD constructs onto the daily board in shadow (dual logging, c n/a — not a board family today) so a holdout population exists before any DD/TD gate is pre-registered. PR/PA/PRA/RA already bank served rows and need no G0.
- **G1 — Dependency gate:** constituent marginals from (b)/(c)/(d) must be the calibrated MOD-04 versions (or market-anchored per the fallback); combo holdout fails by construction whenever any constituent marginal has ECE > 0.035.
- **G2 — Copula engine:** weekly fit of Σ_role on strictly out-of-fold PIT residuals; Student-t ν ablated weekly; Sobol sampling inside the existing daily NBA scoring job (2,000 draws × ~250 players/night, < 5 s).
- **G3 — Replacement of the current derived constructs:** on gate pass, the copula engine replaces `hier_v1`'s coherent-combo derivation on the board **and** supersedes the research-only `sgp_book_pricer` DD/TD construct; PRA's lingering c = 0.06 is eliminated upon replacement (combos serve at c = 0.00 until the gate earns weight).

**Pre-registered holdout gate (exact, ruling — MOD-03's standing bar):** **≥ 28 days untouched, n ≥ 500 all-rows per combo family, slope in [0.75, 1.33] AND ECE < 0.03, beating market-priced constructs on paired LL and Brier.** DD/TD families gate on the same form once G0 banking yields n ≥ 500 (gate pre-registration for DD/TD is filed when G0 banking starts, with the window counted from banked rows, not from the research frame).

**Kill / upgrade criteria (ruling):** if Student-t beats Gaussian by ≥ +0.0020 LL on DD/TD and combo tails in walk-forward, adopt Student-t permanently (tail-dependence trigger: tail bias beyond −3pp on ≥ 90th-percentile combo rungs, e.g. OT/blowout games). If a standalone direct PRA GBDT ever beats the coherent copula by ≥ +0.0050 LL on PRA main lines, the response is to audit the shared minutes backbone for missing blowout/pace interactions — **not** to ship the incoherent model. Failure modes: garbage-in marginals (G1); understated minutes variance σ^min (predicted vs realized Var(P+R+A); combo slope < 0.75).

**Serving integration:** inside the existing daily NBA scoring Cloud Run job; predictions-file pattern; dual logging; combo weight stays c = 0.00 until the gate passes. Compute ≈ $1/mo.

---

## 6. Program-wide stop rule (ruling (k)) — binding

**Evaluated clusters:** the first two clusters shipped through untouched forward holdout windows — Cluster (a) (NBA steals & blocks) and the second gated cluster: Cluster (b) (NHL SOG & NBA rebounds) by default, or Cluster (e) (NFL receptions & anytime TD) if Luc prioritizes NFL directly after MOD-03 (Decision 3, §1).

**Window:** minimum 28 calendar days of strictly untouched forward games AND minimum n = 500 graded all-rows per family, whichever is longer (n = 200 floor if an NFL family is the second cluster).

**STOP trigger:** if **NEITHER** of the first two shipped clusters produces at least one family meeting **ALL THREE** —
1. **Log-loss gain:** beats the MOD-02 serving blend by ΔLL ≤ −0.0020 (gain ≥ +0.0020, the standing Dec 21 saves bar) with paired one-sided z ≥ 1.65 (p < 0.05);
2. **Calibration integrity:** raw `p_model` slope cleanly inside [0.75, 1.33] with ECE ≤ 0.030 (or strictly lower than market ECE on identical rows);
3. **Earned independent weight:** out-of-sample blend weight c_oos ≥ 0.20 with t ≥ 2.0 against market consensus —

then **STOP MOD-04 expansion**: keep only validated winners running, build no new clusters, and redirect engineering capacity to MAK-01, NOV-03, and BNK-12. Rationale (ruling): if two full SOTA builds on PBP, shot-level data, injuries, and confirmed lineups cannot beat the market by +0.0020 LL or earn c ≥ 0.20, publicly banked pre-game data is insufficient to beat prop-market consensus, and continuing fails the mission work test.

**Cross-cutting mind-changers (ruling (h)/(i), recorded for completeness):** the modular backbone choice is revisited only if a multi-task neural/transformer model beats backbone + heads by ≥ +0.0050 pooled LL across ≥ 3 NBA families on untouched holdout with every family slope in band; the raw-serving bar (U5) is revisited only if live taker/maker P&L proves blending toward noisy fringe consensus degrades holdout-earned edge (raise to c > 0.85 with t ≥ 2.5).

---

## 7. Cost envelope (ruling estimates)

Per-cluster incremental GCP compute: (a) $3–$6/mo · (b) $5–$10/mo · (c) $4–$8/mo · (d) $6–$12/mo · (e) $3–$5/mo · (f) $1–$2/mo if unlocked · (g) ~$1/mo. **All seven running in parallel: $23–$44/mo** — inside the mission spend test against the OPS-15 fleet baseline. Spend is logged per cluster in the program log as builds land (standing operationalization-order rule: cost discipline lifted for this program, spend still logged).

## 8. Records

- Registry: WORKSTREAMS.md, MOD-04 row (Phase 4 under MOD-01).
- Program log: [model-operationalization-log-2026-11-24.md](sandbox://workspace/beezy/model-operationalization-log-2026-11-24.md), Phase 4 entry dated Nov 24, 2026.
- Design source: [argon-rulings/RUL-20261124-sota-models-verbatim.md](sandbox://workspace/beezy/argon-rulings/RUL-20261124-sota-models-verbatim.md); evidence base: [fringe-model-verification-2026-11-24.md](sandbox://workspace/beezy/fringe-model-verification-2026-11-24.md), [probability-quality-audit-2026-11-24.md](sandbox://workspace/beezy/probability-quality-audit-2026-11-24.md), [model-refinement-plan-2026-11-24.md](sandbox://workspace/beezy/model-refinement-plan-2026-11-24.md).
