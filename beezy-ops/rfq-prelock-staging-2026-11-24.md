# RFQ Taker Pre-Lock Staging — RUL-20261123

**Date:** Nov 24, 2026 (overnight staging run, coordinator lane)
**Ruling:** RUL-20261123 (Neon), verbatim at `argon-rulings/RUL-20261123-rfq-improvements-verbatim.md`
**Scope discipline:** LOCAL WORK ONLY. Nothing pushed, no PRs, no merges, no GCP/scheduler changes, no recorder provisioning, no edits to the pre-registration file. Locked parameter VALUES are byte-identical everywhere (caps, λ_leg 0.50 / λ_game 0.15, floors, breaker, clamp, haircut); the single flagged exception is item 4's unit alignment, which implements the pre-registration's own words.

## Branches

| Branch | Worktree | Base | Commits |
|---|---|---|---|
| `feat/rfq-prelock-wiring` | `~/workspace/mlb-betting-rfq-prelock` | 33d3750 (merge PR #358, verified current local main tip) | 45f59d7 (items 2,4,5,6,7,8,11,14b + scripts 3,9,12), f069821 (validation script §5 fixes) |
| `feat/rfq-nfl-pricing-unlocks` | `~/workspace/mlb-betting-rfq-nfl` | 33d3750 (same) | 5fb8554 (item 15) |

## Test runs (coordinator's own runs, this staging)

- Branch 1 targeted suites: **52 passed** (13 engine `test_combo_taker_window2`, 6 wiring, harness replay, scanner, + 12 new `tests/test_rfq_prelock_rul20261123.py`). Neighboring suites over every touched module (pricer, props index, game legs, replay, game banked, NCAA wiring, soccer, NBA/NHL game models, AUT-12): **394 passed**. Total **446 passed, 0 failed**.
- Three existing wiring tests were updated to construct the wired shadow via `build_shadow_admission` (they previously passed a bare `Window2Admission()`, which the item-2 fix now refuses on the shadow path — that refusal is the point of the change). No other existing test expectations changed.
- Branch 2: **40 passed** (5 new `tests/test_rfq_nfl_unlocks_rul20261123.py` + replay suites), plus the before/after banked-sample probe below.

## Per-item status

### Item 2 — wire the shadow (DONE)
- `build_shadow_admission(fit_rows)` (new, `ev/combo_taker_window2.py`): fits the calibrator and seeds the trust book by accruing the fit rows. Raises on an empty population and on rows without fire flags.
- `run_candidates` now raises `ValueError` when handed an admission with `calibrator=None` — the shadow path can no longer silently rank on raw `roi_no_taker` with every family pinned at the 0.75 de-rank. The engine itself stays permissive for unit tests; the boundary is the shadow path, per the ruling.
- CLI `--window2` requires `--fit-rows` and builds through the same builder; without fit rows it errors out instead of degrading.
- Trust accrual wired into `run_candidates`: after each day's `run_day`, that day's settled rows accrue. **Settled-only lag (defined in `accrue_settled_rows`):** a day's rows accrue only after that day's decisions, so a family's regime on day D reflects settlements through D−1 at the latest. **Mixed-family attribution:** a combo accrues only to its single weakest-link family label (the `combo_family()` label its decision carries), never fractionally. Weakest-link was verified as the Nov 19 build's rule and kept.
- Smoke-verified on the real banked fit rows: the seeded book reproduces the Nov 19 probe's reads (NFL_PROP TRUSTED, 370 fires / 8 days; NBA_PROP TRUSTED via 360 evaluated; GAME_LINE and NHL_PROP ACCRUING) and `counts_basis = "fires"`.
- One behavioral consequence worth knowing: family labels are regime-dependent, so a combo's label can migrate as families graduate (in the lag test, once day A's settlements made NFL_PROP TRUSTED, day B's prop+total combo labeled GAME_LINE — its new weakest link). That is the engine's own `combo_family` semantics, unchanged.

### Item 3 — recompute banked roi_claimed (DONE)
Script: `scripts/rfq_recompute_roi_claimed.py` (Branch 1). Outputs in `~/workspace/beezy/rfq-prelock-outputs/`: `roi_claimed_corrected.jsonl`, `fit_rows.jsonl`, `summary.json`. The banked archive is untouched.
- 2,068 evaluated rows recomputed: `net_cons_edge = roi_banked × ask_no` (exact by the §8 reproduction), corrected = edge / (ask_no + canonical `taker_fee`).
- Mean claimed ROI: 0.8627 banked → 0.8014 corrected (all evaluated rows; the admitted-subset means 8.4382 → 7.8974 from the §8 audit are the same correction on a different population).
- **Only 2 of the 533 banked fires fall below the 0.030 Blade 3 threshold under the corrected denominator.**
- Cross-check: recomputed per-contract PnL for every fire matches the banked PnL exactly (max abs diff 0.0).

### Item 4 — EB n_f unit alignment (DONE, DECISION-NEEDED for Luc)
**Choice made: fires-based.** `fit_calibrator` now counts settled fires per family (rows carry `is_fire`/`fires`) and `RoiCalibrator.predict` weights by fires; evaluated-row counts remain as the family-curve fit gate and diagnostics. `counts_basis` is recorded on the calibrator ("fires" vs "evaluated_fallback"); the fallback exists only for legacy flag-less callers whose rows are all fires by construction, and `build_shadow_admission` refuses it.
**Why:** pre-registration §6's words name "settled fires" for n_f, and this reading leaves every locked config value (k_0 = 100, min_rows = 30) untouched. The alternative (k_0 = 250 / min_rows = 75 in evaluated units, from §7's 250-evaluated ≈ 100-fires equivalence) is documented in a DECISION-NEEDED comment at the change site.
**Materiality on the banked population:** NHL_PROP's weight goes from 166/(166+100) = 0.62 (evaluated) to 0 (23 fires < 30, pooled-only); NBA_PROP from 0.78 to 0.47 (89 fires). This is a real behavior change in the calibrated ranking — Luc ratifies in the morning.

### Item 5 — ROI^cal ≤ 0 sign-inversion guard (DONE)
In `run_day`, after scoring, any fire with calibrated ROI ≤ 0 is refused outright (`NONPOSITIVE_CALIBRATED_ROI`, 0 contracts) before ranking — it can never be admitted and never outrank a positive-ROI^cal combo through the concentration denominator. Tier determination and caps are untouched for positive fires.

### Item 6 — per-combo exception isolation (DONE)
The scoring loop and the V2 evaluation in `run_day` are wrapped per combo: a `ValueError` from `leg_family` on an unknown-sport player leg (or any other per-combo evaluation error) produces an `EVALUATION_ERROR` refusal for that combo only; the day completes. Verified by test: an MLS player-leg combo fails closed while a clean combo in the same day is admitted.

### Item 7 — timing_approx (DONE)
- `Window2Fire` carries `timing_approx`. In `run_day`, the Tier B reservation now applies when `mins_to_tip > 60 OR timing_approx` — a synthetic start (now + 3600, mins_to_tip exactly 60.0) no longer satisfies the T-60m release. Verified by test (same fire admitted with a verified 60-minute start, refused `TIER_B_RESERVATION` with synthetic timing).
- `rotten_leg_v2` takes `timing_approx`: the +0.030 near staleness pad (which requires verified proximity to tip) does not fire on synthetic timing; the +0.010 age-only far pad still applies.
- `commence_lookup`'s future-snapshot fallback is removed — a commence time is now read only from the snapshot in force at t (no look-ahead). Games missing there stamp `timing_approx` instead. Note: the banked 533 fires were produced WITH the fallback; removing it is prospective.

### Item 8 — ET day boundary (DONE)
`window2_day_key()` (harness): a combo's Window 2 pool day is the ET calendar date of its **earliest leg's game start**; multi-game combos charge to that day, and the earliest leg's mins_to_tip is what the engine's gates already use (min over legs — now documented at both sites). The harness record's own `day` field (the fixtures' settlement/close day) is untouched — Window 1 grading keeps its frozen day definition; only the Window 2 block re-buckets.

### Item 9 — forensic: which admission order made the 188? (DONE — verdict: FIRST-COME)
Evidence, three independent lines:
1. **Call graph:** `scan_combos` (the raw-ROI sorter in `ev/combo_taker_scanner.py`) has exactly one caller in the repo — its own unit test (`tests/test_tail_and_combo_taker.py:331`). It is not reachable from the frozen Window 1 path; no code change was needed or made.
2. **Run log:** `~/workspace/beezy/rfq-fullbank-run/harness_run.log` shows the banked file was written by the harness CLI run itself ("wrote 30398 records"; summary 2,068 evaluated / 533 fires / 188 admitted, matching the grading memo). The harness admits through one shared `ComboLiabilityGuard` in iteration (creation-ts) order; the CLI sorts priceable fixtures by ts before building candidates.
3. **Empirical reproduction** (`scripts/rfq_item9_admission_order.py`, Branch 1): replaying the frozen guard over the 533 banked fires in **ts order recovers all 188 banked admitted rows** (simulation admits 191; the 3 extras are player-key approximation noise — ticker codes vs normalized names). In **roi-descending order it recovers only 128 of 188** (60 banked-admitted missing). Decisive.
Conclusion: the dossier's D-2 (first-come) is correct; §8's sentence attributing the tiny-Ask_NO enrichment to a "legacy ranking sorted by raw roi_no_taker" misdiagnoses the mechanism. The consistent explanation is Neon's alternative: tiny-Ask_NO combos carry tiny stakes under min($15, ask_no × 100) and squeeze into leftover cap slack. The §8 ROI/skew numbers themselves are unaffected (they are properties of the admitted set, not of the ordering story).

### Item 11 — stress inputs (DONE)
- `LegFairValue.p_max` added: populated from per-book values where the source retains them — raw prop-index exact rungs (max over books at the rung; curve/ladder resolutions use the anchor envelope), directly-quoted game-line rungs in `slate_rows` (totals/spreads/moneyline). `leg_from_row` passes it through. Cycle-frame consensus rows and interpolated rungs carry none (None — the component drops out of the stress max, never fabricated).
- `candidate_from_legs` attaches `cand.stress_inputs`: per leg, `disp` and `age_sec` (t − `updated_ts`) off the fair value, `p_max` as above, **`q_kalshi = None` — a typed empty slot.** Kalshi's own single-leg prices exist only on the live recorder's tape, which is not wired; nothing synthesizes them.
- `run_candidates` passes these into every `Window2Fire` (previously `stress=()` for all fires, so V2 Condition A could never trigger).

### Item 12 — ROTTEN_LEG_V2 banked validation (DONE, PARTIAL by data)
Script: `scripts/kalshi_rfq_v2_validation.py` (Branch 1). Artifact: `~/workspace/beezy/rfq-prelock-outputs/v2_validation.json`.
**Partiality, quantified:** the banked fires carry no per-leg stress inputs, so legs were re-priced point-in-time through the full-bank store and inputs taken off the reconstructed fair values. All 533 fires reconstructed (0 unpriced); 2 no longer fire under current code (corrected denominator / removed commence fallback). Component presence across reconstructed legs: disp 100%, age > 0 100%, **p_max 28.8%, q_kalshi 0%** (never banked — it exists only on the live recorder's tape). Outcomes graded from the banked PnL fields. Split: tune = first 9 close days (405 fires), holdout = last 6 (128 fires).

| θ | flag rate tune / holdout | flagged mean PnL tune / holdout | Δπ̄ (unflagged − flagged) tune [95% CI] | Δπ̄ holdout [95% CI] | calibration prong, flagged worse by (holdout) |
|---|---|---|---|---|---|
| −0.020 | 6.9% / 16.4% | −0.006 / +0.200 | +0.281 [+0.023, +0.539] | −0.016 [−0.185, +0.152] | **19.6 pp** |
| 0.000 | 10.9% / 22.7% | +0.115 / +0.166 | +0.157 [−0.058, +0.373] | +0.026 [−0.153, +0.206] | **16.2 pp** |
| +0.010 | 17.3% / 32.0% | +0.194 / +0.176 | +0.075 [−0.106, +0.256] | +0.014 [−0.225, +0.254] | **8.7 pp** |

All three tune flag rates sit inside the 5–25% band. Collateral-weighted ROI gaps: every CI spans 0 on both splits at every θ. Flag composition: EDGE_COLLAPSE grows with θ (tune 13 → 29 → 55); TAIL_RATIO_ANOMALY is θ-independent (15 tune / 8 holdout), as expected.
**Monotonic calibration check (§5's second component): PASSES.** All 2,068 evaluated combos reconstructed; realized NO win rate is non-decreasing across predicted-probability deciles (0 adjacent inversions; decile realized rates 0.00, 0.00, 0.25, 0.41, 0.75, 0.79, 0.87, 0.94, 0.97).
**Verdict against §5's bars — the two de-rank prongs CONFLICT:**
- PnL prong (holdout Δπ̄ ≥ +0.050): **fails at every θ.** The flagged slices were profitable out-of-sample (+0.17 to +0.20/contract); de-ranking them would have de-ranked winners.
- Calibration prong (flagged calibration worse than unflagged by ≥ 3.0 pp, out-of-sample): **met at every θ** (19.6 / 16.2 / 8.7 pp). The flagged slices' NO prices are overconfident in absolute terms at θ ∈ {−0.020, 0} (+11.6 pp / +7.7 pp pred−realized on holdout) while unflagged slices run underconfident (−7.6 to −8.5 pp); at θ = +0.010 the prong trips mostly on unflagged underconfidence (flagged slice itself ≈ calibrated).
- Hard-block bar (flagged mean < +0.010 on full bank AND holdout): **not met** anywhere.
**No promotion is staged.** §5's bar is written as an OR, so a literal reading promotes on the calibration prong alone — but the flag set here is partial (no q_kalshi; p_max on 28.8% of legs, so the production flag set will differ), the prongs point in opposite directions, and the ruling's step 3 pre-committed V2 to stay shadow-only after the offline run. This is a decision item for Luc (below), not a coordinator action.

### Item 14 — audits + plain-defect fixes
- **(a) Cold-start haircut binding point: report only, no fix.** `sizing_value()` (the only place the 0.50× haircut applies) is referenced only where `run_day` records a decision's `sizing_roi` field. Contracts derive from the flat collateral caps (floor(cap / unit)); the Tier A gate uses the un-haircutted `roi_cal`. §6's sentence puts the haircut on "the ROI used for position sizing," and the package contains no ROI-proportional sizing formula for it to bind to — the caps are the sizing. No contradiction found; changing caps would breach the locked-values fence. (D-6's companion question — `output_floor` — is covered by draft amendment 16 below: `predict` clamps to [output_floor = −1.00, +0.50]; the +50% clamp is registered in §6, the −1.00 floor is not.)
- **(b) Window 1 fee overshoot: DEFECT CONFIRMED AND FIXED.** Both Window 1 stake sites used `min($15, ask_no × 100)`, excluding the taker fee, so charged collateral understated the true position collateral by up to ~7% (≈ $1.05 at the cap) and the $15 cap bound looser than §4's collateral definition. Fixed to fee-inclusive in both places: the harness's `evaluate_taker_combo` (canonical `taker_fee`; largest whole-contract position ≤ 100 contracts whose stake + fee fits $15) and `run_day`'s internal Window 1 shadow (same formula in the module's closed-form fee — the module's fence bars execution-module imports). The Window 2 engine's own stake math was already fee-inclusive (`unit = ask + fee`). `ComboLiabilityGuard` itself is untouched (frozen). Consequence to note: future Window 1 replays will differ marginally from the banked grading near caps; the banked numbers and the Dec 1 AUT-01 scoring (a different ledger) are unaffected.
- **(c) HOT_SCRATCH feed: report only.** The mechanism exists (`LegFairValue.is_hot_scratch`; `InMemoryFairBook.mark_hot` with a TTL registry, applied on `get()`), but in the taker path nothing ever marks a game hot: `mark_hot`'s only caller is the maker daemon (`scripts/kalshi_rfq_daemon.py`, from its `--hot-games-file`). Replay/shadow fair legs carry no hot flag, so the Blade 3 HOT_SCRATCH gate cannot fire in the taker path as wired. Wiring a scratch feed into the taker is a separate decision, not staged.

### Item 15 — covered-family pricing unlocks (PARTIAL — Branch 2)
Before/after on the same banked sample (13,619 combos created Oct 24–25, 2–4 legs, CLI store construction, max_age 120 min; probe tallies in the staging outputs):
- **T-3 timestamp collapse: FIXED and verified.** NFL raw snapshot times now derive from the sweep filenames (folder day = ET date; HHMMSS = UTC time-of-day — verified against the cycle frames' own ts to the second: folder 2026-10-24, file `_010136` ↔ frame ts 2026-10-25T01:01:36Z). Root cause confirmed with hard numbers: every 2026-10-24 file's GCS `updated` stamp sits inside one 6-second window on **2026-11-12 22:31 UTC** (a bulk re-upload). Raw NFL snapshots on the sample: **1 → 40**; total store snapshots 71 → 111; banked tickers 5,036 → 6,858.
- **NFL game lines: wired, live-forward only.** `bestbook_ladder_snapshots` + `store_from_bestbook_ladders` feed the taker fair book through the live path's own conversion (`events_from_bestbook` → `slate_rows`), single snapshot stamped at the ladder file's `fetched_at` — point-in-time honest (silent for combos created before the stamp). Verified mechanically by unit test (a current-shaped ladder payload resolves KXNFLGAME / KXNFLSPREAD / KXNFLTOTAL legs after the stamp, nothing before it). On the Oct sample the game-line outcomes are **unchanged (1,469 MISS_no_game_line + 23 sport-not-covered)** because no banked NFL game-line history exists — the sweep banks props only and BestBook keeps only a latest file. The 117,041 historical leg occurrences stay unpriced in replay; this staging does not claim them.
- **PROT: the wall is rung range, not timing.** PROT totals are identical before/after (HIT_exact 718, HIT_curve 1,409, MISS_no_stat 4,260, MISS_no_rung 157, NO_SNAPSHOT 362, MISS_unknown_series 300); base NFL props gained 2 curve hits. Spot-checks against the raw store alone show the sampled PROT misses DO carry the (player, stat) in the raw index and fail at `no_rung`: PROT strikes (e.g. 14.5 receiving yards for RBs Gibbs / K. Williams / Warren) sit below the books' quoted ladder range, where the curve/ladder will not extrapolate. (In the composite audit they surface as `no_stat` because the cycle-frame index, which lacks the stat, is the one the composite reports.) Widening extrapolation below the quoted range is a pricing-policy decision — it invents fair values where no book quotes — and is **not** staged here.
- **TDPROT / anytime TD: data-blocked.** The stat exists in no banked replay source: 0 `anytime_td` rows in the EVSweep cycle frames (their stats are pass_tds / pass_yds / rec_yds / receptions / rush_yds only) and no anytime-TD market in the raw payloads (400-file scan: 12 market keys, all player props of other stats). Separately, 6,898 base KXNFLTD tickers with N=2 rungs fail parsing by the deliberate `_ONLY_N1` rule (only the 1+ anytime-TD rung is mapped) — a fail-closed design choice, out of this item's scope.

### Item 1 (partial) — recorder field audit (READ-ONLY; nothing provisioned)
Setup script `deploy/setup_kalshi_rfq_recorder.sh` is sound as specified (read-only client by construction, secrets checked before job creation, daily 10:00 UTC scheduler, tape to `Kalshi/rfq_tape/production/{UTC day}/`). What the recorder's tape records per RFQ (`RFQTape.record_rfq`): receipt ts, the **raw RFQ message verbatim** (legs, `target_cost_dollars`, `contracts_fp`, and `created_ts` when Kalshi includes it), our would-be quote (yes_bid / no_bid, plan, reason), `p_yes_true` / `p_yes_cons`, ev, roi, per-leg snapshots ({ticker, game_key, player_norm, side, p_leg, p_true_yes, n_books}), notes (per-leg gate status, bounded flag), plus a +15 s follow-up of public trades on the combo's traded ticker(s).
**Gaps against what Window 1 / V2 need:**
1. **q_kalshi is not recorded.** No Kalshi single-leg market price for any leg is ever captured (the tape carries OUR fair values, not the exchange's own leg prices). V2's `q_kalshi` component cannot be populated from this tape — the recorder would need a per-leg market snapshot at RFQ time.
2. **Per-leg stress metadata is missing.** Leg snapshots carry no `disp`, no fair-value `updated_ts` (so no `age_sec`), and no `p_max`. V2 Condition A cannot be graded from recorder tape until the leg snapshot carries them (all three exist on the daemon's `LegFairValue` at decision time — this is a tape-schema addition, not a data problem).
3. **No fair-book snapshot identity.** Nothing on the record identifies which book snapshot/feed vintage produced the prices (no feed published-ts, no snapshot id), so staleness of a recorded decision cannot be audited after the fact.
4. **Executable price evidence is thin by design:** one follow-up trade pull at +15 s. An RFQ that fills later leaves no executable price on the tape (the taker replay's FOLLOWUP_TRADED_YES_PRICE basis would miss it).
5. **Bounded quotes:** record mode runs `MAX_UNPRICED_LEGS=16`, so tape `p_yes_true` for bounded combos is an upper bound (flagged in `notes.bounded`) — any consumer must respect that flag.
6. Tape day folders are UTC-dated; the replay derives days from record ts, so this is a note, not a defect.

## Draft pre-registration amendments (DRAFT ONLY — not applied; the pre-registration file is untouched)

**Item 10 — denominator exclusion ratification line:**
> Amendment (RUL-20261123, item 10) — The evaluable-denominator exclusions for KXNBA1Q and KXNCAAFGAME, implemented in PR-A as an explicit flag on every record, are RATIFIED for Window 1 as locked: combos carrying a leg from either series are graded as their own class and are excluded from the Window 1 evaluable denominator and from every pass/fail bar computed on it. [Ratified: Luc, ____]

**Item 13 — Tier B release wording for ephemeral RFQs:**
> Clarification to §3 (Tier B reservation and the T-60m release) — A retail RFQ is ephemeral: it expires or fills and never rests as a book quote. The release therefore applies to (a) fires first evaluated at mins_to_tip ≤ 60, and (b) any still-resting book quotes re-scanned at mins_to_tip ≤ 60. A fire evaluated before T-60m carries no reservation credit forward; reservation state is computed per day from fires as evaluated. Fires whose game-start times are synthetic (timing_approx) are never released by this clause.

**Item 16 — output_floor and V2 edge specification:**
> Specification (RUL-20261123, item 16) — (i) `RoiCalibrator.predict` clamps its output to [output_floor, output_clamp] = [−1.00, +0.50]; the +50% clamp is as registered in §6, and the −1.00 lower clamp is hereby registered. It binds only recorded values: admission refuses ROI^cal ≤ 0 outright (staged pre-lock, item 5). (ii) ROTTEN_LEG_V2 Condition A is computed on the PADDED stress edge: each leg's p_j^hi includes the staleness pad (+0.030 verified-near / +0.010 age-only) before the worst-leg edge is taken, against the fee-inclusive Ask_NO; Condition B's ratio uses the unpadded signal fields. Both as implemented in `ev/combo_taker_window2.py`.

## Decisions needed from Luc (morning)

1. **Item 10 ratification** — sign the draft line above (the KXNCAAFGAME / KXNBA1Q denominator exclusion). Still the standing pre-start blocker alongside the production read-only keys.
2. **Item 4 unit choice** — ratify fires-based n_f (staged), or direct the evaluated-units equivalent (k_0 = 250 / min_rows = 75).
3. **Item 12 V2 verdict** — the de-rank prongs conflict on a partial flag set (calibration prong met at all θ; PnL prong fails at all θ). Staged recommendation: keep V2 shadow-only; revisit once the recorder supplies q_kalshi.
4. **Item 15 follow-up (optional)** — whether to take up the PROT rung-range question (extrapolation below quoted ladders) as its own pricing-policy item; not staged.

## Registry

One dated note appended to the RES-12 row in `~/workspace/beezy/WORKSTREAMS.md` recording RUL-20261123 and this staging; read back and verified (row intact, note present exactly once).

---

## Addendum (Nov 24, 2026): RFQ flow intel from Luc

Luc supplied Kalshi flow mechanics the recorder plan must absorb: Kalshi fires a **$10.00 RFQ at every leg-add** during parlay construction (previews, not genuine requests — filter by dollar amount), and repeat-request users should be flagged over **rolling 10-minute windows** by creator ID so we stop quoting spam. Verified against the demo tape the same morning: `target_cost_dollars` and `creator_id` are already recorded (no schema addition needed for these filters); a 30-second prime-time slice held 17 RFQs, 35% of them exactly $10.00, with the top two creators firing 6 and 5 requests in 30 seconds. Full note + draft filter spec: `rfq-flow-intel-2026-11-24.md`. The $10 exclusion from the judgment population joins the item 10 / 13 / 16 ratification drafts; the flag threshold numbers are Luc's to set (draft: ≥60 requests per 10-min window, sustained 2 windows).

---

## Decisions recorded Nov 24, 2026 (Luc, in chat)

- **Item 10 ratified:** KXNCAAFGAME / KXNBA1Q denominator exclusion is locked for Window 1.
- **Item 4 ratified:** settled-fires n_f, as staged on feat/rfq-prelock-wiring; the evaluated-units alternative is rejected.
- **Item 12 decided:** ROTTEN_LEG_V2 stays shadow-only; no promotion.
- **$10 preview exclusion ratified** with the same signature (per the Nov 24 flow-intel note): $10.00 RFQs are recorded and tagged, never quoted, and excluded from the Window 1 judgment population.
- Items 13 / 16 amendment texts adopted as drafted.
All six are written into the pre-registration as a dated addendum (Nov 24, 2026), pre-Window-1, no ADJUST cost. Still open at this point: the spam-flag threshold (card 4), pushing the two branches (card 5), and the production Kalshi keys (card 6).
- **Spam-flag threshold set:** ≥60 requests per rolling 10-minute window per creator_id, sustained across 2 consecutive windows; flagged creators are recorded but not quoted. (Luc, Nov 24, 2026 — the draft numbers, adopted as drafted.)
