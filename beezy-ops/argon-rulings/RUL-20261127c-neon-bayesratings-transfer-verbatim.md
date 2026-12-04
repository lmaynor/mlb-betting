# RUL-20261127c — Neon (Gemini web app, "Neon High", picker verified) on transferring bayesratings methods into the beezy operation

Consult run by Iggy Nov 27, 2026, at Luc's direction ("Can we apply its methods of bayes anywhere else?... Come back with ideas and ask Neon"). Candidates A-F were Iggy's, drafted from the executed evaluation (~/workspace/beezy/bayesratings-eval-2026-11-27.md). Response below is verbatim.

---

1. Ranking Candidates A–F (Value-to-Effort)

Rank | Candidate | Verdict | Value / Effort | Core Reason
1 | D: Per-row audit decomposition | Build First (Extend) | Very High / Low | Directly eliminates two of your three stated operational pains (silent parity breaks and opaque config-only blend weights).
2 | B: Banked walk-forward artifacts | Build Second | Very High / Medium | Eliminates re-deriving grading per study and aligns with your existing precompute-at-ingestion principle.
3 | C: Structural odds-quarantine CI test | Build Third | Medium / Very Low | A ~20-line CI check that turns procedural discipline into a hard build failure.
4 | A: bayesratings as live witness | Extend (Low Priority) | Low–Med / Low | Cheap to run (~2 min/day), but game lines are a minority of your RFQ combos and its 5.0pp median gap from Kalshi means it is likely noisier than consensus.
5 | F: Exponential half-life weighting | Extend (Targeted) | Medium / Medium | Useful for stable team-level/rate features; dangerous if applied blindly to volatile player roles.
6 | E: Frozen base + additive ridge layer | Kill (for props) | Low / High | Structurally wrong for player props (multiplicative interactions and tail shifts); keep only if you ever build in-house game-line models.

Candidate-by-Candidate Verdicts & Failure Modes

D (Per-row audit decomposition) — Build & Extend: Log the exact components inside the serving function that emits the final probability—not from a separate config reader. Extend it by adding code_git_sha, feature_schema_hash, and postproc_version to every row.

Failure mode: Logging intended blend weights from config while a downstream post-processor silently clips, recalibrates, or overrides the output. The audit row must be emitted after the final transformation.

B (Banked walk-forward artifacts) — Build: Precompute and persist out-of-sample predictions per prop family so every gate study is a fast table read.

Failure mode: Silent upstream feature drift or retroactive data corrections poisoning historical rows while the table still looks "leak-free by construction" (see Question 3).

C (Odds-quarantine CI test) — Build: Enforce via AST/import linting and SQL table-name checks in CI that market-free modules cannot touch odds/exchange tables.

Failure mode: False sense of security. A linter catches import kalshi_odds, but it will not catch indirect leakage—such as a free injury/lineup feed that infers starter status from Vegas line movement, or a shared feature table that silently adds an implied_prob column.

A (bayesratings as witness) — Conditional / Low Priority: Run it as a standalone process (preserving AGPL isolation) and pipe its CSV/JSON output into your witness table. Do not prioritize it over D and B. Note that 0.6281 log loss vs. 0.6858 home-base-rate is a weak benchmark—sharp NFL closing lines typically sit around 0.58–0.60. A 5.0pp median gap from Kalshi mids with a +15pp flag every 23 games suggests it is currently noisier than your consensus.

Failure mode: Alert fatigue (chasing +15pp flags caused by bayesratings lagging on late QB/injury news rather than a bad sportsbook consensus) and AGPL boundary creep if you ever import its helper code into your main repo.

F (Exponential half-life weighting) — Targeted Extension: Replace flat lookback windows only for stationary or slow-moving features (team pace, defensive efficiency, base-rate rebounding).

Failure mode: Over-smoothing regime changes (trades, coaching changes, starter promotions) where a hard reset or short window is superior, or tuning the half-life parameter on the same window you grade on.

E (Frozen base + regularized context layer) — Kill for props: Do not port this architecture to your prop-model program (see Question 4).

Failure mode: Systematic mispricing of minutes × usage interactions and threshold tails, plus extra two-stage maintenance overhead for a one-person shop.

2. Designing the Forward Window for A (The Witness)

You are not testing whether bayesratings beats a home-base-rate. You are testing whether it adds incremental information on top of your live sportsbook consensus at the exact moment you quote an RFQ.

Length & Minimum Sample:

NFL: Minimum 1 full season (≥200 graded games). A 23-game or half-season slice has too much variance to detect a 0.01 log-loss edge.

NBA / NHL (better testbed): Minimum 350–400 graded games (roughly 6–8 weeks of regular season) before any promotion decision.

Timestamp-Matched Grading: Snapshot the witness probability and your sportsbook consensus probability at the same quote-time timestamp (e.g., T-60m and T-5m before lock). Never grade a T-60m witness against a closing consensus, or you will confound model skill with news latency.

Grading Metrics:

Incremental log-loss: Fit a simple blend p_blend = (1−w) p_consensus + w p_witness out-of-sample. Does w > 0 reduce log loss with statistical significance (paired bootstrap p < 0.05)?

Conditional accuracy on large disagreements: Isolate games where |p_witness − p_consensus| ≥ 5pp. Compute calibration and log loss on this subset alone—does the true outcome frequency pull toward the witness or stay pinned to consensus?

Feed-error catch rate: Track how often a ≥10pp flag corresponds to a genuine consensus data bug (stale book, inverted line, missed scratch) vs. a witness error.

Promotion Rules:

Promote to Flag-Only if it fails the incremental log-loss test but catches ≥2 genuine consensus/feed errors per 200 games with a low false-positive rate.

Promote to Small Shrink only if w > 0 is statistically significant out-of-sample and conditional calibration on ≥5pp disagreements moves toward the witness.

Demotion Rules:

Immediate demotion back to zero weight if rolling 100-game log loss trails consensus by >0.02, calibration slope drifts outside [0.85, 1.15], or the free data pipeline misses >2 confirmed starter/QB/goalie scratches in a month.

Weight If It Passes (Veto vs. Shrink vs. Flag-Only):

Never Veto. An automated veto from a free-data model with a 5pp median gap to Kalshi will kill profitable RFQ fills whenever the model is simply slow on news.

Use Flag-Only or Small Shrink: Cap any direct probability blend weight at w ≤ 0.05–0.10, or use a ≥10pp disagreement strictly to widen your quoted spread / cap max size on that combo rather than shifting your fair value.

3. Failure Modes & Guards for Banked Walk-Forward Tables (B)

What Goes Wrong

Silent upstream drift: A feature transformation changes (e.g., how overtime minutes or nulls are handled), or a historical backfill overwrites past box scores. Old banked rows reflect v1; new rows reflect v2. Your walk-forward table becomes an unrepeatable hybrid.

Point-in-time (PIT) leakage baked into the bank: If the historical table was generated using final starting lineups or retroactively corrected injury reports rather than what was known before lock, the banked artifact looks leak-free by construction while permanently overstating edge.

Serving/banked parity drift: The banked table is generated by an offline batch script, while live serving runs a slightly different post-processing path—recreating the exact bug you already suffered.

Storage and query bloat: 4,879 NFL games is tiny; NBA/NHL player props (hundreds of players × ~150 nights × multiple prop families × model iterations) will rapidly bloat if you store uncompressed audit JSON on every row.

Guards That Make It Safe

Immutable, content-addressed partitions: Key every banked table by (prop_family, code_git_sha, feature_schema_hash). Never mutate or append new model versions into an existing table.

Hard PIT timestamp constraint: Store feature_cutoff_ts and event_start_ts on every row; enforce feature_cutoff_ts < event_start_ts as a non-negotiable assertion at write time.

Nightly canary parity test: On every daily run, pass a fixed 50-row slice of historical inputs through the live serving code and compare against the banked table. Fail the pipeline if max |p_live − p_banked| > 10⁻⁶.

Lean storage + sidecar audits: Store banked tables as partitioned Parquet (family / model_version / season), retain only promoted versions plus the last 2 challengers, and split heavy audit/decomposition payloads into a sidecar table joined by prediction_id if volume grows.

4. Where Frozen-Base + Context-Layer (E) Fails for Player Props

Game lines are roughly additive in log-odds (team strength + QB delta). Player props are multiplicative, distributional, and role-dependent. A frozen player base plus an additive ridge term breaks in four specific ways:

Multiplicative Minutes × Usage × Pace interactions: When a star teammate is ruled out, a secondary player's minutes might rise +20% and their usage rate +15%. The true impact on points/assists is multiplicative (ΔMin × ΔUsage), not additive. A linear ridge layer on a frozen base systematically under-prices these compounding boosts unless you manually engineer exploding interaction terms.

Variance and tail shifts (not just mean shifts): Props are priced on discrete thresholds (e.g., Over 1.5 threes, Over 0.5 goals, Over 24.5 points). Context changes alter the shape of the distribution—blowout risk truncates 4th-quarter minutes (left skew), while a backup QB turns a wide receiver's target distribution from high-floor to boom-or-bust (higher variance). Shifting a frozen base's mean without updating its dispersion misprices the exact tails you bet on.

Role discontinuities: A trade, coaching change, or promotion to PP1/starting lineup invalidates the player's frozen base entirely. Heavy ridge regularization is designed to shrink adjustments toward zero, causing it to lag badly on genuine regime shifts.

Matchup-specific substitution effects: Losing an opponent's starting center doesn't add a flat constant to every opposing player—it shifts rim-attacking guards up, stretch bigs sideways, and rebounders up depending on the backup's profile. Jointly trained models (e.g., GBDTs or hierarchical count models with minutes/exposure offsets) learn these non-linear interactions natively.

5. What You Missed in bayesratings's Design

Four transferable patterns in bayesratings are worth stealing for your prop-model and market-making operation:

Blending two structurally different model families: bayesratings blends a slow, regularized hierarchical model (Stan Bradley-Terry) with a fast, reactive online updater (dynamic Elo). For fringe player props, blending a hierarchical/empirical-Bayes model (which shrinks small-sample players safely toward positional priors) with a GBDT (which captures non-linear matchup and injury interactions) reduces variance far more than ensembling two similar tree models.

Source-tagged inputs as feed telemetry: Tagging input_source_tag on every context adjustment isn't just for post-mortems. For a Kalshi RFQ maker, aggregating accuracy and latency by source tag tells you which free or cheap feeds systematically lag sportsbook consensus on scratches and lineups.

The ~2-minute pipeline as a design constraint: Generating 4,879 walk-forward NFL games in 19 seconds means you can re-run full out-of-sample evaluations in seconds rather than hours. For a one-person shop, enforcing a strict compute/runtime budget on your prop backtests prevents the exact friction that tempted you to re-derive grading per study.

Per-season stability bands as a gate metric: bayesratings tracks per-season log loss (0.60–0.66) alongside aggregate log loss. Adding a per-month (or per-slice) stability band to your prop walk-forward gates catches models whose aggregate edge comes entirely from one lucky 3-week stretch or a single mispriced sub-market.
