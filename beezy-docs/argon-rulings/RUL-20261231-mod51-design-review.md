# Neon ruling: MOD-51 post-grade design review (framework backfill)
# Consult run Dec 31, 2026, 7:26-7:31 AM CT, Gemini web UI, NotebookLM "Beezy.FYI" notebook context.
# Selector verified before send: Neon selected as the highest tier offered; Thinking Level High selected; mode picker showed "Neon High".
# Conversation: https://gemini.google.com/app/ecf1bd465aaad4ea
# Pack: ~/workspace/beezy/retro/neon-queue/2026-12-31-backfill-mod51.md
# FIDELITY NOTE: the Q5 item (iii) table cell ends truncated mid-sentence in the rendered answer, exactly as saved below; its full substance is stated in Q2 and Q3 of the ruling.
# SAVED VERBATIM BELOW.

### Executive Ruling — MOD-51 ( `nfl-attd-wrte-ab` )

**The Dec 11–12, 2026 MOD-51 A/B verdict ( `NEITHER ARM CLEARS; BOTH ARMS ARE LEADS; 2026 HOLDOUT SEALED FOR BOTH` ) STANDS AS FINAL, with four binding governance rules governing any future refinement work: (1) comb borrow B1 (out-of-sample proportional vs. power vs. causal Platt de-vig shape test plus 0-snap/DNP parity audit) is a mandatory precondition before any refinement grade is read and establishes a single canonical family-wide de-vigged witness across `MOD-51`, `MOD-45`, and `MOD-45b`; (2) read-only diagnostics B3 (band reliability + WR/TE slope split) and B4 (team TD expectation bias by tier) must run before any Arm A recalibration refit or Arm B Phase-2 spine build; (3) re-gating on the already-spent 2024 dev fold incurs an explicit multiplicity count ( `variants_tried` ) and requires a tightened prior-season-weighted blend-gain bar clearing B6 resolution ( `LB95 > 0.00000` ) rather than bare calibration recovery; and (4) the 2026 holdout stays strictly sealed until a single frozen champion clears the tightened dev bar and untouched 2026 backfill clears the `2,500`-row claim floor ( `+128` rows minimum above the current `2,372`-row Weeks 1–12 bank).**

Nothing is served or staked on this family, 2026 is not unsealed, no refit or new grade is triggered by this review, and the GitHub connector push/PR block on `beezy-ops/ops-200-attd-wrte` remains an operational parent step outside this ruling.

*(Provenance note: figures without brackets trace directly to the MOD-51 consult pack or cited prior rulings; added operational thresholds are bracketed as `[Neon estimate — basis: ...]` per standing labeling discipline.)*

### Q1 — Witness Shape Precondition and Family-Wide Rule

**Ruling: B1 (out-of-sample de-vig shape comparison plus 0-snap/DNP parity check) is a MANDATORY PRECONDITION before reading any refinement grade — do NOT run refinements in parallel against the Platt witness. Until B1 locks a canonical witness, all blend gains, dev-gate reads, and B2/B3/B4 results are provisional, reported against Platt as an interim witness only. This is a family-wide rule ( `MOD-51`, `MOD-45`, and `MOD-45b` ), not a row-local choice.**

#### Why B1 Gates Refinements (Without Reopening the Dec 11–12 FAIL)

- **Existing A/B verdict is witness-invariant:** Arm A failed ECE ( `0.0310` vs. `<= 0.02` ) and Arm B failed slope ( `1.303` vs. `[0.85, 1.15]` ). Both are model-vs-outcome calibration metrics independent of market de-vigging, so the Dec 11–12 FAIL stands regardless of B1's outcome.
- **Refinement blend gains are NOT witness-invariant:** Anytime-TD markets sit in the skewed longshot regime ( `p` predominantly `0.05`–`0.35` ), where de-vig curvature shifts tail probabilities materially. Fitting a 2-parameter causal Platt map on in-sample data can absorb vig-shape error into the witness itself, so a blend gain of `+0.00023` or `-0.00036` — both far inside the `+/-0.003` dev-fold interval — cannot be read as signal until the witness shape is settled out-of-sample. Running refinements in parallel would let each candidate be graded against a witness that may itself move, producing non-comparable blend gains.

**Exact three-candidate B1 specification (strictly distinct functional forms):** On the Yes-only panel, each candidate is fit on seasons `< S` (by NLL minimization against realized TD outcomes) and scored out-of-sample on `S = 2024` (fit on 2023) and `S = 2025` (fit on 2023–2024):

- **Proportional (1-parameter):** `𝑝_prop = clip( 𝑚 ⋅ 𝑞 )` (equivalently `𝑞 / 𝑚` ), uniform multiplicative scale `𝑚`.
- **Power (1-parameter):** `𝑝_pow = 𝑞^𝑘` ( `𝑘 > 1` , log-probability scaling `ln ⁡𝑝 = 𝑘 ln ⁡𝑞` ).
- **Causal Platt (2-parameter incumbent):** `logit 𝑝_platt = 𝑎 + 𝑏 logit 𝑞`.

**Mandatory DNP / 0-snap parity check (same pass):** Count all lined WR/TE rows with zero realized snaps in 2023–2025 and verify both arms and the de-vigged witness treat them identically (void or dropped) before any grade is read; a parity failure invalidates the witness for that season's rows and must be fixed before B1's winner is declared.

#### Family-Wide Witness Rule ( `MOD-51`, `MOD-45`, `MOD-45b` )

- **Single canonical witness:** All NFL anytime-TD rows grading on the Yes-only historical BettingPros panel use one canonical de-vigged witness, locked by B1, so MOD-51, MOD-45, and MOD-45b blend gains are comparable across rows.
- **Promotion threshold to replace causal Platt:** Retain causal Platt as the family witness unless power or proportional beats Platt by more than its paired game-clustered 95% interval on out-of-sample log loss on *both* scored seasons (2024 and 2025) with a consistent direction and a point-estimate improvement of at least `+0.001` nats [Neon estimate — basis: one-third of the `+/-0.003` dev-fold interval, so a witness switch is not triggered by sub-resolution noise]. A single-season win, or a win inside the interval, keeps Platt.
- **Downstream propagation:** If power or proportional wins B1, promote it as the canonical Yes-only de-vigged witness for MOD-51, MOD-45, and MOD-45b (appending a restated baseline blend-gain addendum for Arm A's `+0.00023` and Arm B's `-0.00036` without reopening the calibration FAILs), and re-run MOD-45's and MOD-45b's pending OPS-195 de-vig screen against the new witness. Wherever native two-way quotes exist on forward/2026 BestBook tapes, native two-way power de-vig governs those rows instead of the Yes-only canonical witness.
- **Buildable next step:** Run the zero-refit B1 audit script on 2023–2025 Yes-only WR/TE (and pooled ATTD) rows, reporting per-season out-of-sample log loss for each candidate ( `platt`, `power`, or `proportional` ) with SHA-256 hash recorded on the family ledger before any MOD-51 refinement runs. **Settling measurement:** Paired game-clustered 95% CIs on the per-season log-loss difference (candidate minus Platt); the witness is locked only when the winner clears the dual-season threshold above, otherwise Platt is confirmed and all existing blend gains stand as read.

### Q2 — Arm A: Platt Family, B2 Harness, and Spent-Dev Multiplicity

**Ruling: Causal Platt (intercept+slope) replacing the non-transferring band map REMAINS the single named next step for Arm A, but only as a one-shot transfer test inside the B2 candidate-on-top harness, gated behind the B3 pre-check and the B1-locked witness, with an explicit multiplicity count on the spent 2024 fold. It is a calibration repair, not a signal upgrade, and it must clear a tightened re-gate (ECE `<= 0.020` plus game-clustered blend-gain `LB95 > 0.00000` on 2024 OOF) to promote Arm A to holdout-candidate status — never to a claim.**

#### 1. Is Platt Still the Right Next Step for Arm A?

**Yes for ECE repair, with a realistic ceiling on blend gain:** Arm A's slope already clears its gate ( `1.119` inside `[0.85, 1.15]` ), while its ECE fails sharply ( `0.0310` vs. `<= 0.02` ). That signature (acceptable linear slope, large bin-level ECE error) typically points to either crossing / non-monotone miscalibration or top-end compression that a 2-parameter logit-linear rescale can partially correct, and Platt ( `logit 𝑝′ = 𝑎 + 𝑏 logit 𝑝_raw`, fit on 2023 OOF, scored on 2024 OOF) lowers degrees of freedom relative to the band map. **Mandatory B3 pre-check and identity control:** Run B3 (reliability across `<0.10`, `0.10-0.20`, `0.20-0.30`, `>=0.30` with game-clustered CIs, plus WR vs. TE split) on both band-mapped Arm A and raw uncalibrated Arm A first: if the miss is concentrated at `>= 0.25`, the Platt slope is aimed at the right place; if diffuse, the cause is upstream (team TD expectation, B4) and Platt is deprioritized. **Why Platt will not solve Arm A's signal deficit by itself:** Arm A's dev blend gain is `+0.00023 [-0.00287, +0.00326]` and spent-2025 diagnostic is `-0.00187`. Under any logit-linear blend against the market, a 1D linear Platt rescale of Arm A's logit is algebraically close to re-weighting the blend and cannot manufacture signal the frozen arm lacks; a `0.011` ECE wobble rarely manufactures `>= +0.003` nats of new market-beating lift. Therefore, run the Platt transfer test once to establish whether calibration is repairable; if Platt clears ECE `<= 0.020` yet blend gain stays at `LB95 <= 0.00000`, stop tuning Arm A's recalibrator and treat Arm A as signal-exhausted under current banked features.

#### 2. Role of the B2 Candidate-on-Top Harness

- **For Platt itself:** Platt scaling is already a frozen-logit post-hoc layer (zero refit of Arm A's underlying features), so it is tested as the single named transfer test, not as a B2 feature candidate — but its grade is reported in the same B2-style format (frozen logit + one added term, leave-one-season-out, game-clustered CIs).
- **For every subsequent feature or interaction refinement (both arms):** **B2 IS REQUIRED.** Add each candidate as a single term on top of the logit of the frozen arm probability, leave-one-season-out, and report `Δ LL` and `Δ AUC` with game-clustered 95% CIs before authorizing any full-arm refit.
- **B6 materiality gate inside B2:** Per comb B6, do not promote a candidate out of B2 into a full dev-gate run unless its leave-one-season-out point estimate is `>= +0.0015` nats **OR** its upper 95% CI is `>= +0.0030` nats [Neon estimate — basis: half of the `+/-0.003` dev-fold blend-gain interval width, preventing dev-look burn on `+0.0003`-sized tweaks like snap-share route proxy].

#### 3. Spent-2024 Multiplicity Accounting and Tightened Re-Gate

2024 OOF was already spent on the Dec 11–12 A/B and inspected to choose refinements; re-gating on 2024 without counting that look would understate the false-positive risk. **Explicit `variants_tried` ledger:** Baseline count = `2` (Arm A band-map, Arm B per-position map). Running Arm A causal Platt increments `variants_tried` by `+1` (to `3`; raw uncalibrated Arm A is logged as a 0-DOF diagnostic control, not an eligible winner unless pre-registered as a `+1` variant). Enforce a hard family cap of `variants_tried <= 5` on the spent 2024 fold across both arms combined before requiring a fresh untouched dev season [Neon estimate — basis: cap keeps the spent-fold family-wise error bounded while leaving room for one Arm A and one Arm B refinement plus the B1 witness audit]. **Tightened spent-2024 re-gate bar (both arms):**

- **Calibration:** Slope `∈` `[` `0.85` , `1.15` `]` , ECE `≤` `0.020` , and no B3 probability band deviating beyond its 95% game-clustered CI by `> 3.0pp` [Neon estimate — basis: blocks hidden top-end compression beneath an acceptable average ECE].
- **Out-of-sample blend gain (no in-sample `𝑤∗` ):** Compute blend gain against the B1-locked canonical de-vigged witness using a blend weight `𝑤` 2023 fit strictly on 2023 OOF (never a 2024-optimal `𝑤∗` , preventing the in-sample holdout weight bias previously identified on `MOD-45` ). Clearing spent 2024 requires game-clustered 95% `LB95` `> 0.00000` (not merely point estimate `> 0` ).
- **No claim from spent 2024:** Clearing the tightened bar promotes the arm solely to **SPENT-DEV PASS (HOLDOUT CANDIDATE)** — never a standalone claim.

**Buildable next step:** Execute B3 on raw and band-mapped Arm A (2024 OOF), then run the single frozen-logit Platt transfer test (fit 2023, score 2024) at `variants_tried = 3` against the B1-locked witness. **Settling measurement:** Grade JSON reports raw vs. band-map vs. Platt ECE and slope, B3 band reliability, and `w_2023` OOS paired blend gain with game-clustered 95% CI; if Platt clears ECE `<= 0.020` yet `LB95 <= 0.00000` on blend gain, halt Arm A recalibration iterations.

### Q3 — Arm B: Diagnostic Ordering of Phase-2 Spine Items vs. Recalibration

**Ruling: ADOPT comb B4's ordering test paired with B3 as a mandatory zero-refit diagnostic triage BEFORE building `T_team_pass` / `T_team_rush` , `theta_WR` / `theta_TE` , or low-snap gating blind, and do NOT assume Arm B's failure is merely recalibration shape. Arm B's slope failure is presumptively upstream (spine / team-expectation) until the triage proves otherwise; recalibration-only treatment is the last branch, not the first.**

#### Why Arm B Requires Upstream vs. Recalibration Triage First

Arm B carries two distinct failure signatures:

- **Severe compression ( slope `1.303` ) with passing ECE ( `0.0190` ):** The underlying `MOD-45` spine historically exhibited heavy compression ( slope `1.37–1.47` , meaning Arm B's per-position recalibration map only partially decompressed it. A pure recalibration-shape miss would more typically leave ECE failing alongside slope; passing ECE with a 1.303 slope points to a systematic top-end under-forecast that a monotone map cannot fully fix.
- **Negative blend gain across both seasons ( `-0.00036` on 2024 dev; statistically significant `-0.00307 [-0.00581, -0.00032]` on spent 2025):** Unlike a pure monotone slope miss, a statistically significant negative blend gain on a second season suggests the spine's ranking itself is not beating the market, not merely its scale.

#### Mandatory Read-Only Triage (B3 + B4 on 2023–2024 OOF, Zero Refit)

Run both diagnostics in a single read-only pass on Arm B (reporting both pre-recalibration spine probabilities and post-map Arm B probabilities, so the map's contribution is isolated):

- **B4 (Team TD budget calibration):** Team-game calibration of spine expected offensive TDs against realized TDs, binned by predicted team expectation, with game-clustered CIs; report the top-tier (25+ implied points) bias explicitly and the pass-heavy vs. rush-heavy team residual split.
- **B3 (Arm B reliability + subgroup splits):** Reliability across `<0.10`, `0.10-0.20`, `0.20-0.30`, `>=0.30` (game-clustered 95% CIs), WR vs. TE separate slopes, and a low-snap vs. high-snap calibration slice.

#### Deterministic Build Order Governed by B3 + B4

Execute only the highest-ranked branch triggered by the triage (respecting upstream-first modeling discipline):

- **Priority 1 — `T_team_pass` / `T_team_rush` split FIRST if B4 triggers:** Triggered if top-tier predicted team offensive TDs are low by `> 0.10` TDs/team-game (per B4) or pass-heavy vs. rush-heavy team residuals drive top-end ( `>= 0.25` ) WR/TE compression. This is the single highest-leverage Phase-2 item because fixing market-free team expectation propagates to every WR/TE probability in the affected tier.
- **Priority 2 — `theta_WR` / `theta_TE` FIRST if B4 is clean ( `|bias| <= 0.10` across tiers) AND B3 shows position divergence:** Triggered if `|slope_WR - slope_TE| > 0.15` [Neon estimate — basis: half the width of the `[0.85, 1.15]` slope gate] or systematic WR-vs-TE mean offset persists pre-recalibration.
- **Priority 3 — Low-snap gating LAST (B2 screen only):** Lined WR/TE rows are already pre-selected by sportsbook availability, so low-snap gating is the lowest-leverage item; only if the `<0.10` / low-snap slice drives the slope/LL miss, test low-snap gating strictly inside the B2 candidate-on-top harness, never as a standalone arm refit.
- **Priority 4 — Recalibration-only branch (same causal Platt test as Arm A):** Triggered only if B4 is clean, B3 shows no position divergence, and the `1.303` slope is pure monotone compression from an under-correcting per-position map. Stop condition: if causal Platt restores slope to `[0.85, 1.15]` while blend gain remains `<= 0` on 2024 (and negative on 2025), classify Arm B's spine as signal-null for WR/TE and halt Phase-2 spending on this family.

**Buildable next step:** Run the combined read-only B3 + B4 diagnostic script on 2023–2024 OOF for Arm B, reporting the B4 top-tier bias and B3 position/snap splits with game-clustered CIs. **Settling measurement:** The triage JSON names exactly one triggered priority (1–4) with its threshold comparison; no Phase-2 build starts until that JSON is on the ledger.

### Q4 — The Sealed 2026 Holdout and the 2,500 -Row Floor Shortfall

**Ruling: Keep 2026 STRICTLY SEALED. Do NOT spend 2026 as a diagnostic on failed arms. 2026 remains eligible only as a confirmatory claim holdout if and only if untouched backfill clears the `2,500`-row claim floor ( `+128` rows minimum) AND one single frozen champion clears a tightened, B6-respecting dev gate. If 2026 cannot reach `2,500` rows, it can NEVER carry a claim (diagnostic-only after a tightened dev pass, with confirmation deferred to a future season).**

#### 1. Permitted Future Uses of 2026

- **Never unseal for failed or exploratory arms:** Spending the sole untouched season as a diagnostic on arms that failed dev (or on untested refinements) burns the family's only clean evaluation and is prohibited.
- **Path A — Confirmatory Claim Holdout (Primary Authorized Use):** 2026 may be unsealed once for a formal claim only if all of the following hold:
  - **Coverage clears the `2,500` floor:** Backfill untouched 2026 games beyond Week 12 (Weeks 13–18; at the banked rate of `2,372 / 167 = 14.2` lined WR/TE rows/game, clearing the `128`-row shortfall requires roughly `~10` additional games / `>= 1` regular-season week [Neon estimate — basis: `128 / 14.2 = 9.0` games]) so verified non-void settled WR/TE rows are `>= 2,500` , and lock the canonical 2026 parquet SHA-256 before unsealing.
  - **Causal timestamp & canonical witness audit passes:** Confirm pre-kickoff odds timestamps (post-90-minute lock) and 100% coverage of the B1-locked canonical de-vigged witness (or native two-way power de-vig on BestBook rows where available).
  - **Single frozen champion only:** Exactly one frozen arm (refined Arm A or refined Arm B — never a second multi-arm comparison), with pre-registered `𝑤` , `design_fingerprint` , and full `variants_tried` tally pre-registered.
  - **Tightened dev gate cleared (below).**
- **Path B — Permanent Shortfall Fallback ( `< 2,500` rows):** If pipeline constraints prevent banking Weeks 13+ so 2026 remains permanently at `2,372` rows, 2026 is ineligible for a claim under the family protocol. Keep it sealed until a champion clears the tightened dev gate, then it may be used once as a diagnostic read (reported as a non-binding directional check, never a claim), with any formal claim deferred to a future season's holdout.

#### 2. How the Floor Shortfall and B6 Resolution Change the Pre-Unseal Dev Bar

**Yes — the combination of a spent 2024 dev fold and B6's resolution ceiling ( `~ +/-0.003` log-loss interval width at `n ~ 2,500` ) materially raises what a refinement must demonstrate on dev before 2026 unsealing is even discussed:**

- **No unsealing for sub-resolution dev passes:** Unsealing 2026 for a refined arm showing `+0.0005` to `+0.0015` blend gain (CI spanning zero) is an underpowered coin flip that burns the only clean season on noise.
- **Mandatory Pre-Unseal Dev Bar (all four required on 2024 OOF before proposing a 2026 unseal):**
  - **Calibration clear:** Slope `∈` `[` `0.85` , `1.15` `]` , ECE `≤` `0.020` , and no B3 band excess `> 3.0pp` beyond its 95% CI [Neon estimate — basis: Q2 top-end compression guard].
  - **Above-noise OOS blend gain:** Paired blend log-loss gain vs. the B1-locked canonical de-vigged witness using `𝑤` 2023 clears game-clustered 95% `LB95` `> 0.00000` (requiring a point estimate on the order of `>= +0.003` nats at current interval width).
  - **Spent-2025 non-catastrophe screen:** Log the frozen champion's non-binding 2025 diagnostic read; if 2025 blend gain is significantly negative ( `LB95` `< 0.00000` , as Arm B currently is at `-0.00307 [-0.00581, -0.00032]` ), block 2026 unsealing until the cross-season reversal is explained.
  - **Multiplicity budget respected:** `variants_tried <= 5` across the family on spent 2024 [Neon estimate — basis: Q2 multiplicity cap].

### Q5 — Item-by-Item Dispositions and Ruling File Path

| Item | Subject | Disposition | Governing Conditions & Notes |
|---|---|---|---|
| (i) | A/B verdict (neither arm clears; both are leads; 2026 holdout sealed for both) | STANDS AS FINAL | Both arms failed witness-independent calibration gates (Arm A ECE `0.0310`; Arm B slope `1.303`) and failed blend gain (`+0.00023` / `-0.00036`). If B1 switches the de-vig witness, append restated baseline blend gains as an addendum without reopening the FAILs. |
| (ii) | Two-witness grading with de-vigged as claim witness (subject to Q1) | AMEND | Two-witness reporting (raw lineage + de-vigged claim witness) STANDS AS FINAL. Amend to make B1 (proportional vs. power vs. causal Platt, out-of-sample, dual-season) the mandatory precondition that locks the single canonical family-wide de-vigged witness for `MOD-51`, `MOD-45`, and `MOD-45b`. |
| (iii) | Named refinements (Arm A Platt family; Arm B Phase-2 items), as amended by Q2/Q3 | AMEND | Arm A: Causal Platt replacing band map stands as the single named calibration step, gated behind B3 + B1 and counted as `+1` multiplicity) and not expected alone to cure blend gain. Arm B: Gate Phase-2 ordering behind read-only B3 + B4 triage; build `T_team_pass` / `T_team_rush` first if B4 top-tier bias `> 0.10`; else `theta_WR` / `theta_TE` if [the model's rendered Q5 (iii) cell ends here, truncated mid-sentence at "if `" as shown above; the rest of the answer was reproduced as rendered. No ruling file was created — the assignment asked only for the consult and its verbatim return, and the ruling-file path is the model's own recommendation.] |
| (iv) | Comb result ( `mod51-comb` , Dec 27, 2026: pass on adoption; borrows B1–B6) | AMEND | Pass on adoption STANDS AS FINAL. Operationalize borrows explicitly: B1 = mandatory precondition (family-wide); B2 = required harness for all feature refinements with B6 materiality gate; B3 + B4 = mandatory read-only triage before any build; B5 = owner's call only (explicitly outside this ruling); B6 = binding resolution ceiling on dev and 2026 decisions. |
| (v) | 2025 diagnostics' status as spent and non-binding | STANDS AS FINAL | Permanently spent and non-binding; never eligible for pass or rescue. Used only as a non-binding sanity check (not a gate) and as the 2025 non-catastrophe screen per Q4. |

#### Ruling File Path and Registry Sync

Save this ruling at `~/workspace/beezy/argon-rulings/RUL-20261231-mod51-design-review.md` so the checker credits it under the standing `RUL-YYYYMMDD-<slug>.md` convention. When syncing the registry row (bundled with or following the parent's resolution of the GitHub connector block on `beezy-ops/ops-200-attd-wrte`):

- Cite `~/workspace/beezy/argon-rulings/RUL-20261231-mod51-design-review.md` on the row.
- Retain the row verdict ( `NEITHER ARM CLEARS; BOTH ARMS ARE LEADS; 2026 HOLDOUT SEALED FOR BOTH` ) and append `NEON POST-GRADE DESIGN REVIEW COMPLETE`.
- Record directly on the row: (a) B1 as mandatory pre-refinement and family-wide witness precondition (`MOD-51` / `MOD-45` / `MOD-45b`), (b) B3 + B4 read-only triage before Arm A Platt or Arm B Phase-2 builds, (c) `variants_tried = 2` baseline count (cap `<= 5` on spent 2024), and (d) the 2026 unseal preconditions (untouched Weeks 13+ backfill clearing `n >= 2,500` settled rows + single champion clearing tightened `w_2023` OOS `LB95 > 0.00000` dev bar).
- **Settling measurement:** The checker verifies `~/workspace/beezy/argon-rulings/RUL-20261231-mod51-design-review.md` exists on disk and is cited by the registry row, and no Arm A/B refinement grade or 2026 unseal executes before the B1 witness + 0-snap parity artifact is on the ledger.
