# RFQ Taker Review — Dossier (Nov 23, 2026)

Read-only code review of the Kalshi RFQ taker stack, prepared for the overnight
Neon consult (brief: `~/workspace/beezy/aistudio/rfq-improvements-brief-2026-11-23.md`).
Everything below was verified against the repo and files on Nov 23, 2026 — not
taken from summaries. Code state checked in worktree `mlb-betting-aeo02-results`
(current main lineage, Nov 23) and `mlb-betting-rfq-window2` (the PR #346 commit).
Tests run by the reviewer today: `test_combo_taker_window2.py` +
`test_tail_and_combo_taker.py` = 27 passed; `test_kalshi_rfq_taker_window2_wiring.py`
+ `test_kalshi_rfq_taker_replay.py` + `test_combo_taker_window2.py` = 26 passed.

**Headline answers, up front:**

1. **The roi_no_taker audit WAS done** (Nov 19, 2026, before the Window 2 lock),
   it found exactly one bug — the ROI denominator — and that bug is fixed on
   current main with a regression test. Detail in §1.4.
2. **The Window 2 machinery is built to the locked spec, but the wired shadow
   path does not run the locked package**: no calibrator is ever fit, the family
   trust book is never fed, and ROTTEN_LEG_V2's stress inputs are never
   constructed — so Ledger B-shadow today ranks on raw claimed ROI with every
   family at the 0.75 de-rank. The pre-registration's exemption condition 2
   ("the full package shadow-logged during Window 1") is not yet satisfiable
   as wired. Detail in §1.3 (D-3, D-4) and §4 (G-2).
3. **Luc's Nov 18 pricing doctrine is entirely unbuilt in the taker path.**
   Any unpriced leg — sports included — still bricks its combo. The measured
   wall is not the missing families, though: covered-family legs failing to
   price block 62× more combos than NCAAF does. Detail in §4 (G-1, G-3).

---

## 1. Code inventory

### 1.1 Modules in the RFQ taker path

| Module | Role |
|---|---|
| `ev/kalshi_rfq_pricer.py` (776 lines) | Shared pricing core. `LegFairValue` (ticker, game_key, market_class, player_norm, stat, strike, `p_cons_yes` de-vigged consensus, `p_model_yes`, `p_true_yes` via `blend_true_prob` with a 0.15 guard, `n_books`, `disp`, `updated_ts`, team); `InMemoryFairBook` (ticker → fair value; prop resolution via `parse_prop_ticker` + per-sport `PropFairIndex`; `why_unmapped` diagnostics); `pair_rho_true` / `pair_rho_cons` (measured SGP correlation table; unmeasured same-player pairs return None → fail closed); `copula_joint` lives in `ev/sgp_book_pricer.py`. **Boundary:** this file also holds `KalshiRFQPricer`, the MAKER quoter for our own RFQ quotes — a different direction sharing the fair book. |
| `ev/combo_taker_scanner.py` (279 lines) | Module 5.2, the frozen Window 1 path (Blades 1–4). `evaluate_combo`: Blade 1 legacy rotten-leg flag (leg routing `ROUTE_TO_NO_TAKER` OR `q_implied − p_lambda ≥ 0.050`, OR-gated across legs, annotation only); Blade 2 cannibalistic flag (copula joint ≤ 0.85 × independent, annotation only); Blade 3 fire bar — `roi_no_taker ≥ 0.030` AND `net_true_edge ≥ 0.025`, plus `HOT_SCRATCH`, `GAME_TOO_CLOSE` (every leg starts ≥ now + 900s), `COMBO_TOO_NEW` (age ≥ 600s or RFQ-live) gates. Fee = 1.0 × 0.07 × Ask_NO × (1 − Ask_NO), zero for novig. `ComboLiabilityGuard` = Blade 4, Window 1 caps ($15/combo, $75/player, $150/game defaults). |
| `ev/kalshi_rfq_taker_replay.py` (~570 lines, current main) | The harness library (PR #345, wiring landed via replacement PR #356). `leg_to_combo_leg` (fair value → `ComboLeg`; capability mask `ev/capability_mask.py` produces `p_lambda`/routing for props; game lines take `p_lambda` = model true prob); `candidate_from_legs` (any unpriced leg → whole combo `UNPRICED_LEG`); `evaluate_taker_combo` (grading PnL = (0 if YES else 1) − ask_no − canonical `taker_fee` from `mlb/execution/kalshi/fees.py`; Window 1 admission through the guard in feed order, stake = min($15, ask_no × 100)); `run_candidates` (records, Dual-Ledger A / B / W2 grading over one identical pre-guard PnL field); fixture builders for settled API combos and demo tape. |
| `ev/combo_taker_window2.py` (832 lines) | The Window 2 Portfolio Architecture Package (PR #346). `Window2Config` (all locked parameters), `FamilyTrustBook` + `combo_family` (weakest-link family regime), `RoiCalibrator` + `fit_calibrator` (Q5), `rotten_leg_v2` (Q4), `Window2Admission.run_day` (60-second batching, greedy S_i admission, tiered reservation, four-level caps, an internal Window 1 shadow comparison, Ledger B-shadow decision records). |
| `ev/kalshi_rfq_replay.py` (567 lines) | Fixture/store layer. `load_combos` (settled combos from Kalshi's public API); `SnapshotStore` / `CompositeStore` with `book_at(t, max_age)` (latest banked snapshot ≤ t within max_age; `MAX_SNAPSHOT_AGE_SEC` library default = 2,400s = 40 min; the full-bank run used 120 min via CLI); store builders for EVSweep NFL cycle frames, OddsAccum raw props (`build_rung_index`), NBA/NHL game lines, and BettingPros ladders (maker-side only — NOT in the taker driver's store construction). |
| `scripts/kalshi_rfq_taker_replay.py` (165 lines) | CLI driver (settled / tape subcommands). `--window2` constructs `Window2Admission()` bare — no calibrator, no trust book (see D-3). |
| `ev/tail_taker_layer.py` | Module 4 single-leg tail taker. Adjacent; not in the combo path. |
| `mlb/execution/kalshi/fees.py` | Canonical fee model (`taker_fee`, centicent ceiling rounding). The scanner computes the same fee inline; the grading path uses this module. |
| `mlb/execution/kalshi/rfq_client.py`, `rfq_maker.py`, `scripts/kalshi_rfq_daemon.py`, `deploy/setup_kalshi_rfq_recorder.sh` | Maker-side execution, demo daemon, and the production recorder provisioning script. The recorder script is sound, but the Cloud Run job, scheduler, and production secrets are absent in GCP (verified Nov 19) — **Window 1 has not begun and no production tape exists.** The AUT-12 demo paper taker (stopped Nov 20 at Luc's direction) is the only execution-adjacent taker code; it is a separate path, not part of this stack. |

### 1.2 Where the locked parameters live, and whether code matches the pre-registration

All Window 2 parameters live in one frozen dataclass, `Window2Config`
(`ev/combo_taker_window2.py`, lines 38–78). Every locked value from
`rfq-window2-preregistration-2026-11-19.md` was checked line by line and matches:

λ_leg 0.50 · λ_game 0.15 · batch 60s · Tier A threshold ROI^cal ≥ +12% ·
Tier B cap fraction 40% · release at 60 min to tip · per-combo caps $10 Tier A /
$5 Tier B · max 40 contracts · shared-leg cap $35 · player cap $50 · game cap
min($150, 25% of pool) · ≤ 15 admitted combo-legs per game · daily pool $600 ·
calibration R_max 2.00, input floor −0.50, hinge at 0.030, EB k_0 = 100, family
min rows 30, output clamp +50%, cold-start haircut 0.50× · trust floor
n ≥ 100 fires / ≥ 250 evaluated / G ≥ 7 days, de-rank 0.75× · circuit breaker
n ≥ 50 / G ≥ 5 / mean ≤ −2.0c · ROTTEN_LEG_V2 θ_stress = 0.000, dispersion
1.5×, staleness pads +0.030 / +0.010 at 1800s / 3600s / 120 min, Condition B
claimed ROI > 1.50 AND market/true ratio > 2.50.

The trust-regime logic (`FamilyTrustBook.regime`), the weakest-link combo
family rule, the EB combination, the quartile non-monotonicity clamp, the
Tier A test (ROI^cal ≥ 12% AND family TRUSTED), and the four-level cap checks
in `run_day` all implement the locked text. The Window 1 side is also as
locked: Blade 3 thresholds and Blade 4 defaults in the scanner are unchanged,
and the Window 2 module's header fence forbids touching them.

### 1.3 Divergences between code and the pre-registration

- **D-1 — Tier B release is single-pass; refused fires are never re-presented.**
  The locked text releases the Tier A reservation at T-60m and lets Tier B
  fires "compete for full caps in descending S_i order." `run_day` evaluates
  each fire exactly once, in its own 60-second batch: a Tier B fire refused
  with `TIER_B_RESERVATION` at T-120m is final, even though the same combo
  would face no reservation at T-60m. Only fires first seen inside T-60m get
  the released caps. (In live flow a still-resting combo might be re-scanned
  and re-fire closer to tip; in the replay/shadow path — the only path that
  exists — it is not.) Ledger B-shadow therefore understates the locked
  release mechanic. The unit tests encode the single-pass reading.
- **D-2 — Two different "Window 1 admissions" exist in the codebase.**
  `scan_combos` (scanner) sorts firing combos by **raw roi_no_taker
  descending** before Blade 4 admission. The harness — which produced the
  graded 188 and which `run_day` shadows — admits in **time order**
  (first-come), matching the frozen protocol. The pre-registration's Window 1
  is first-come; the frozen Ledger B currently exists only as a harness
  convention. If any future live loop calls `scan_combos`, Ledger B silently
  changes meaning (and §8 of the pre-registration shows raw-ROI sorting is
  precisely the selection that enriches for denominator-explosion rows).
- **D-3 — The calibrator and trust book are never wired.** `fit_calibrator`
  has no caller outside tests. The CLI driver builds `Window2Admission()`
  with `calibrator=None` (so `roi_cal` = the raw claimed ROI — the statistic
  §8 proved is a ranking poison) and a fresh empty `FamilyTrustBook` (every
  family ACCRUING: τ = 0.75, Tier B only, forever, because nothing calls
  `add_fire` / `add_evaluated` either). Pre-registration §1 condition 2
  requires "the full Window 2 package" running in shadow during Window 1;
  as wired, the shadow runs the package's cap skeleton with Q5 and Q6 inert.
- **D-4 — ROTTEN_LEG_V2's stress inputs are never constructed.** Nothing in
  the repo builds a `LegStressInputs` with real values (grep-verified: the
  only constructions are the module's own defaults and tests). The wired
  replay passes `stress=()` with an explicit comment that fixtures carry no
  stress inputs. With `p_max` / `q_kalshi` / `disp` all None and `age_sec`
  defaulting to 0, `p_hi` collapses to `p_j` itself, `edge_stress` equals the
  unstressed true edge — which is ≥ 0.025 for every fire by Blade 3 — so
  Condition A (θ_stress = 0) can never trigger in the wired path. Only
  Condition B (the tail-ratio anomaly) can flag. The flag that would run in
  Window 1 shadow is therefore not the flag the validation protocol (§5 of
  the pre-registration) describes. **The validation itself has never been
  run**: no results exist in any memo, registry row, or file (searched
  Nov 23). The banked inputs for it (533 fires / 2,068 evaluated) are on disk,
  but the per-leg stress inputs were never banked (dispersion exists on
  `LegFairValue`; a book-panel maximum and Kalshi's single-leg price do not
  exist in the fair book at all).
- **D-5 — EB weight basis ambiguity.** `fit_calibrator` counts **evaluated
  rows** per family for both the n_f < 30 gate and w_f = n_f / (n_f + k_0);
  pre-registration §6 words k_0 as "100 settled **fires**." At the trust
  floor the two bases give w = 0.50 (100 fires) vs w = 0.71 (250 evaluated).
  The code's choice is forced by its fit population, but the locked text is
  genuinely ambiguous and the difference is material.
- **D-6 — An unregistered parameter.** `RoiCalibrator.predict` clamps output
  to [−1.0, +0.50] (`output_floor`, config line 61). The pre-registration
  locks only the +50% ceiling. Harmless in direction, but it is a parameter
  the lock does not name.
- **D-7 — Calibration fit charges every row the Kalshi fee.** `fit_calibrator`
  computes fee = 0.07 · ask · (1 − ask) for all rows with no venue branch
  (novig rows would be charged a Kalshi fee in their collateral). The settled
  fit population is Kalshi-only today, so this is latent, not live.
- **D-8 — One exotic leg can kill a whole day's admission.** `leg_family`
  raises `ValueError` on any leg with a player whose sport is not
  nba/nhl/nfl (an NCAAF, soccer, or MLB player-prop leg), and `run_day`
  does not isolate per-combo failures — the exception aborts the day's run
  instead of failing that combo closed. Fail-closed per leg became
  fail-catastrophic per day.
- **D-9 — V2 stresses a different edge than the one that fires.** Blade 3
  fires on the conservative edge (each p padded +0.008); `rotten_leg_v2`
  stresses the raw true-copula edge. The pre-registration does not specify
  which edge the stress applies to, so the flag is not, strictly, a stress
  test of the firing number.
- Minor: the pre-registration §4 says caps are "configuration, not code
  literals." They live in a frozen dataclass — config-shaped, but changing
  one is a code change with a PR, not a config edit.

### 1.4 The roi_no_taker audit (RUL-20261119 Q5) — DONE, with one bug found and fixed

The Window 2 ruling demanded a code audit of the `roi_no_taker` formula
**before any calibration fit**, because the banked admitted mean of 8.44
implied either tiny-Ask_NO rows or a denominator/scaling bug. Status:

- **The audit was run on Nov 19, 2026** (coordinator-run, before the lock)
  and is documented as §8 of the pre-registration. Three results:
  1. **Reproduction:** all 2,068 banked `roi_no_taker` values recompute
     exactly (0 mismatches) from the banked (p_cons_yes, ask_no) pairs using
     the code formula — the banked numbers are the code's numbers.
  2. **Fee consistency:** the scanner's taker fee (1.0 × 0.07 × Ask_NO ×
     (1 − Ask_NO)) matches the canonical fee model
     (`mlb/execution/kalshi/fees.py`, multiplier 1.0) up to that module's
     centicent ceiling rounding (≤ $0.0001).
  3. **One denominator bug (small):** the code computed
     `roi = net_edge / ask_no`; the governing definition prices ROI on
     collateral c = Ask_NO + Fee_taker, i.e. `net_edge / (ask_no + fee)`.
     The deviation inflates claimed ROI by a factor 1 + 0.07·(1 − Ask_NO)
     ≤ 1.07. On the admitted set it moves the mean from 8.4382 to 7.8974 —
     it does **not** explain the 8.44 mean.
- **The 8.44 mean is honest skew.** 21 of 188 admitted rows (11.2%) have
  Ask_NO < 0.106; their mean claimed ROI is 72.64 and they contribute 8.11
  of the 8.44 (96%). Excluding them, the admitted mean is 0.3649. The
  admitted set is enriched for tiny-Ask_NO rows (11.2% vs 1.2% of evaluated)
  because the legacy ranking sorted by raw roi_no_taker — the ranking
  statistic selected the explosion. This is the measured basis for §3's S_i
  and §6's R_max = 2.00 cap and +50% output clamp.
- **The fix landed.** Current main `ev/combo_taker_scanner.py` line 152
  computes `roi_no_taker = net_cons_edge / (ask_no + fee_taker)` with a
  comment citing RUL-20261119 Q5 and the §8 audit, and
  `test_roi_denominator_includes_fee` (test 13 in
  `tests/test_combo_taker_window2.py`) pins the corrected formula against
  the legacy one; the reviewer ran it green on Nov 23. Sequencing note: the
  harness PR (#345) carried the old denominator; the fix arrived in the
  Window 2 PR (#346) stacked on top, before any live fire existed — so no
  live number was ever produced by the buggy formula, and grading PnL never
  used roi_no_taker at all (it grades `pnl_per_contract`), so no P&L figure
  in the record is affected. Only claimed-ROI magnitudes in the banked
  record carry the ≤ 7% inflation, and §8 labels them as-coded.
- **One residual caveat:** the banked fit population's `roi_claimed` values
  are pre-fix (old denominator). If the calibrator is ever fit on those
  banked rows and then applied to live fires (which will carry the corrected
  denominator), the claimed-ROI definition differs between fit and
  application by a small monotone factor (≤ 7%). The banked inputs
  (p_cons_yes, ask_no) suffice to recompute the corrected claimed values;
  nobody has done that recompute.

---

## 2. Joins map

Every data join the stack depends on, with its key and its failure mode.

- **J-1 — Combo → legs (the signal source).** Settled combos come from
  Kalshi's public API (`load_combos` over `~/workspace/argon-evidence/combos_full.jsonl`):
  each record carries (market_ticker, side) leg pairs, the combo's own
  `result`, `last_price_dollars`, and created/close timestamps.
  `bid_yes` = the market's **last traded YES price** — labeled
  `TRADED_YES_PRICE`, a proxy for an executable bid, not a recorded RFQ
  quote. The tape path joins demo recorder RFQs to their follow-ups by
  `rfq_id` and takes the first follow-up trade's YES price
  (`FOLLOWUP_TRADED_YES_PRICE`); demo combos have no settlement and are
  never graded.
- **J-2 — Leg ticker → fair value (the pricing join; the 1.9% wall lives
  here).** `SnapshotStore.book_at(t, max_age)` selects the latest banked
  snapshot at or before the combo's creation time, within max_age.
  `CompositeStore` merges three banked sources: EVSweep NFL cycle frames,
  OddsAccum raw props (NFL/NBA/NHL), and NBA/NHL game lines. Inside the
  book, a prop ticker is parsed (`parse_prop_ticker`) and resolved against
  a per-sport `PropFairIndex` built from book rows keyed by
  (game_key, player_norm, stat, strike), with player-code aliasing
  (`kalshi_player_codes`) and rung interpolation for unswept rungs; a game
  ticker resolves via `kalshi_map.parse_event` to a game_key
  (sport:date:AWAY@HOME). Misses are classified (`why_unmapped`:
  no_game / no_player / ambiguous_player / team_mismatch / no_stat /
  no_rung / no_sport_index / sport_not_covered / known_series_unpriced).
  **Any leg miss fails the whole combo** (`UNPRICED_LEG`) — fail-closed for
  every leg, sports included; Luc's doctrine resorts (§3, R-4/R-6) are not
  in this path.
- **J-3 — Fair value construction.** `p_cons_yes` is the de-vigged
  multi-book consensus; `p_true_yes` blends consensus with our model
  (`blend_true_prob`, guard 0.15). For props, the capability mask
  (`ev/capability_mask.py`) converts model + consensus into the leg's
  `p_lambda` and routing; game-line legs take `p_lambda` = the true prob
  directly. Blade 1's price-gap sub-test compares the leg-direction
  consensus (`q_implied`) against the masked `p_lambda`.
- **J-4 — Correlation join.** Pairwise rho comes from the measured SGP
  relation table, keyed by derived relation (same player / teammate /
  opponent / cross-game) × stat pair. An unmeasured same-player pair
  returns None and the copula joint **fails closed** (the combo cannot
  price). Cross-game pairs are forced to rho 0 by the scanner.
- **J-5 — Game-start join (a soft spot).** `commence_lookup` reads commence
  times from the snapshot frames' game maps. The primary map is the
  time-valid snapshot's; the **fallback map is the union of ALL snapshots'
  maps with no time discipline** — a commence time recorded in a later
  frame can serve an earlier combo. If no map has the game, the candidate
  is stamped `game_start_ts = t + 3600` with `timing_approx = True`, which
  satisfies the `GAME_TOO_CLOSE` blade (start ≥ now + 900s) **by
  construction**. Replay fixtures also hard-set `is_rfq_live = True` and
  `age_since_creation_sec = 0`, so the `COMBO_TOO_NEW` blade can never
  trigger in replay either. Two of Blade 3's five gates are therefore
  effectively unexercised in every banked measurement.
- **J-6 — Settlement / grading join.** Combo-level only: Kalshi settles the
  combo market itself, so grading joins the fire record to the same API
  record's `result` field — **no per-leg settlement join exists in the
  grading path**, and none is needed for PnL. PnL per contract =
  (0 if YES else 1) − ask_no − canonical taker fee. Per-leg outcomes exist
  only in the analysis layer (`rfq-fullbank-run/leg_outcomes.py` derived
  22,483 leg results by constraint propagation, validated 4,210 / 4,210
  against API-pulled leg results); that derivation feeds the frequency
  table (grading memo §5) and is used by no repo code path.
- **J-7 — Cross-venue reference join: NONE EXISTS.** No ProphetX or
  Polymarket code touches leg pricing anywhere in the taker path
  (grep-verified Nov 23). The one cross-venue-flavored store,
  `store_from_bettingpros_ladders` (BettingPros NCAA ladders), belongs to
  the maker module, is **latest-only** (a single snapshot stamped at fetch
  time, so it prices nothing point-in-time), and is not part of the taker
  driver's store construction. NCAAF legs therefore cannot price in the
  taker at all today — per the grading memo, a **banking** gap (no banked
  point-in-time NCAAF history), not a pricing gap: the live fair book
  already prices NCAAF game lines from BettingPros ladders.
- **J-8 — Denominator / ledger joins.** `run_candidates` groups fired
  candidates by their record `day` for `Window2Admission.run_day` and
  merges decisions back into records by `combo_id`. Records whose legs
  carry a `KXNBA1Q` or `KXNCAAFGAME` ticker are flagged
  `denominator_excluded` (`DENOMINATOR_EXCLUDED_SERIES`,
  `ev/kalshi_rfq_taker_replay.py` line 241), graded as their own class, and
  excluded from the evaluable denominator and the summary denominators.
- **J-9 — Trust / calibration accrual joins: NONE EXIST.** Nothing feeds
  settled outcomes into `FamilyTrustBook.add_fire` / `add_evaluated`, and
  nothing calls `fit_calibrator` outside tests (see D-3). The Q5/Q6
  machinery has no data supply line.

### Date and timezone handling at the joins

- **T-1 — Settlement day is a UTC date (the standing hazard, present).**
  `settled_to_fixture` sets `day = close_time[:10]` — the UTC calendar
  date of Kalshi's close timestamp. US evening games close after midnight
  UTC, so one ET game day's combos split across two UTC "close days."
  Every day-keyed statistic inherits the split: by-day grading, the
  trust book's G_f day counts, and `run_day`'s cap resets. The banked
  record's "15 close days" (Oct 16 – Nov 2) are UTC close dates, not ET
  game dates. This is the same UTC-vs-ET class that has bitten the
  box-score masters elsewhere in the stack.
- **T-2 — Snapshot day folders are UTC-dated.** The driver derives store
  days from fixture timestamps in UTC (offsets k ∈ {−1, 0}); GCS day
  partitions follow.
- **T-3 — Snapshot timestamps are not all capture times.** OddsAccum raw
  snapshots are keyed by GCS `updated` stamps clustered within 300s. The
  NFL raw prefix's stamps do not reflect capture time — the whole window
  collapses to **1 snapshot**, so NFL prop pricing rides on the EVSweep
  cycle frames alone (NBA/NHL raw, keyed the same way, yields a sane
  53–61 snapshots). EVSweep frames exist only on some game days (absent
  Oct 6–11, 13, 15, 16, 20, 27, including a Thursday game) — evaluation
  yield swung 0% to 28.8% by day purely on banking cadence.
- **T-4 — Staleness is measured but never used in the wired path.** Snapshot
  age is computed against combo creation time (epoch seconds, UTC —
  internally consistent). `LegFairValue.updated_ts` exists, but V2's
  `age_sec` input is never populated (D-4), so no staleness pad ever
  executes in replay or shadow.
- **T-5 — The live day boundary is undefined.** `run_day` takes a
  caller-supplied day string. Nothing in the stack defines an ET (or any)
  day boundary for the $600 pool, the cap resets, or trust accrual in live
  operation. Whoever builds the live loop will decide it by accident
  unless it is settled pre-lock.

---

## 3. Rationale ledger

Each design decision, its source, and its status. "Settled" = decided by Luc
or by a ruling and not open. "Assistant-proposal" = added by the assistant in
working papers, never ratified by Luc — not doctrine.

| # | Decision | Source | Status |
|---|---|---|---|
| R-1 | Window 1 protocol: 14 calendar days / G ≥ 10, floors N_eval ≥ 1,500 and N_fire ≥ 250, PASS = mean ≥ +2.0c with clustered lower CI > 0 AND collateral ROI ≥ +2.25% AND calibration ≥ −1.5pp; Blade 3 fire bar ROI ≥ +3.0% and edge ≥ 0.025; Blade 4 caps $15/$75/$150, first-come | RUL-20261118 Q1 | **Settled** (frozen) |
| R-2 | Window 2 package locked before Window 1 begins; any post-start change to a Q1/Q2/Q5/Q6 parameter consumes 1 ADJUST slot; package deploys at 0 budget cost only if locked pre-start, shadow-logged during Window 1, and never re-tuned to Window 1 P&L | RUL-20261119 Q7; pre-registration §1 (locked Nov 19, 2026) | **Settled** |
| R-3 | Audit roi_no_taker before any calibration fit; denominator corrected to Ask_NO + Fee_taker | RUL-20261119 Q5 (demand); audit + fix Nov 19, 2026 (pre-reg §8; PR #346; regression test) | **Settled — done** (§1.4) |
| R-4 | Pricing doctrine: never brick a combo over one unpriced SPORTS leg — resorts in order: (1) sharp cross-venue reference (ProphetX/Polymarket), (2) conservative default with assumed legs flagged and graded as their own class, (3) approval flow for last-leg holds; NON-sports legs fail-closed | Luc directive, Nov 18, 2026 | **Settled as doctrine; UNBUILT** — the taker path fails closed on every unpriced leg (J-2) |
| R-5 | Conservative defaults priced from measured leg-family frequencies, shaded against us (Luc's example: −120 for a 1Q spread) | Luc directive Nov 18, 2026 (direction + example); frequencies measured Nov 18 (grading memo §5) | Direction **settled**; the shading mechanics (how a frequency becomes a price, how much shade per family) are **assistant-proposal**, not Luc-settled |
| R-6 | NCAAF extension: opening lines / a daily pull of NCAAF lines may fill missing NCAAF legs, priced conservatively (lines move ≤ 3–4 points near Saturday) | Luc directive, Nov 18, 2026 | **Settled as doctrine; UNBUILT** — no banked point-in-time NCAAF history exists (J-7) |
| R-7 | Assistant-added specifics on top of R-5/R-6: pricing defaults off measured leg-family frequencies as a formal method, the NCAAF 3-point shade, a 24-hour staleness cap on opener defaults | Assistant working papers, Nov 18–19, 2026 | **Assistant-proposal — NOT settled doctrine.** Recorded here so they are never cited as Luc's rules |
| R-8 | Cross-venue market mapper (ProphetX/Polymarket) SHELVED | Neon close-out ruling, RUL-20261119 (Nov 19, 2026) | **Shelved** — reopens only when ALL of: (a) Kalshi RFQ Window 1 OR Novig AUT-01 clears a live PASS bar, (b) BNK-12 outcome_master is merged on main, (c) Luc holds live API keys/certification for Polymarket US or ProphetX |
| R-9 | NCAAF opener-line defaults wiring SHELVED (substituting the KXNCAAFGAME denominator exclusion for the coverage gate) | Neon close-out ruling, RUL-20261119 (Nov 19, 2026) | **Shelved** — reopens for August 2027 NCAAF preseason, OR earlier only if production Window 1 tape logs ≥ 20% of Kalshi RFQ volume on KXNCAAFGAME during December bowls AND a multi-book NCAAF consensus (n_books ≥ 4) passes offline stale-opener validation |
| R-10 | KXNCAAFGAME excluded from the taker judgment denominator (with KXNBA1Q, which has no sportsbook panel) | Neon close-out ruling adopted the exclusion; implemented in replay bookkeeping (`DENOMINATOR_EXCLUDED_SERIES`) | **OPEN — Luc's call.** The exclusion is the operating default in code and in the Window 1 Day-1 burn-in plan, but Luc never ratified it as the judgment rule; his Nov 18 direction was to fill gaps rather than exclude. The ruling itself flagged the conflict as Luc's decision |
| R-11 | ROTTEN_LEG_V2 shadow-only until the banked validation protocol clears: 9-day tune / 6-day holdout, θ ∈ {−0.020, 0, +0.010}, 5–25% flag band; de-rank promotion at Δπ̄ ≥ +0.050 or calibration gap ≥ 3.0pp; hard-block promotion is a Ledger A change costing an ADJUST slot regardless | RUL-20261119 Q4; pre-registration §5 | **Settled as protocol; validation never run**, and the wired flag cannot currently discriminate (D-4) |
| R-12 | First-come admission replaced by the S_i composite in Window 2 (Window 1 stays first-come) | Grading evidence Nov 18, 2026 (admitted +23.1% ROI vs cap-free fire set +39.7%; the refused set averaged +0.2999/contract, 2.37× the admitted) + RUL-20261119 Q1 | **Settled** |
| R-13 | Assumed-leg fires grade as their own class in both ledgers | Luc's Nov 18 doctrine carried into RUL-20261118 (pre-registration §2) | **Settled as protocol; vacuous until R-4/R-6 are built** — no assumed-leg fire can exist today |
| R-14 | Dual-ledger grading (A cap-free / B admitted / B-shadow) reported for every Window 1 statistic | RUL-20261119 Q7; implemented in `run_candidates` | **Settled — built** |
| R-15 | Window 1 cannot begin until the production recorder is provisioned, which needs Luc's read-only production Kalshi keys via the secure flow | Standing plan, Nov 19, 2026 | **Open — Luc's step.** Recorder setup verified ready; job/scheduler/secrets absent in GCP |

---

## 4. Known gaps, ranked by what they cost

**G-1 — Point-in-time pricing density inside the COVERED families (the real
1.9% wall).** Of 208,272 traded combos, only 3,980 (1.9%) can be fully priced
at creation. The blocker ranking, measured Nov 18: **63,340 combos are blocked
solely by covered-family legs failing to price** — 62× the largest missing
family (NCAAF, 1,024 sole-blocked, plus 10,197 more inside combination
blocks). Inside the covered families the failure modes run: NO_SNAPSHOT
within 120 min (NBA props 129,093 leg occurrences; NFL props 101,131), the
NFL "PROT" alt-ladder series missing from the prop index (TDPROT 25,706;
RECYDSPROT 18,937; PASSYDSPROT 15,821 occurrences), STARTED legs (46k+
covered prop legs — a pre-game book structurally cannot price in-play legs,
so this share is a permanent cap, not a banking gap), then ordinary
rung/player misses. NFL game lines have **no banked store at all** (0.0% hit
rate on 117,041 leg occurrences). No doctrine resort touches this gap — it is
banking density: denser NBA/NHL banking, an NFL game-line store, PROT-series
index coverage. Until it moves, every banked measurement is a
cadence-selected slice (evaluation yield 0–29% by day), and Window 1's
unselected sample depends entirely on the production recorder (R-15).
*Cost: caps all learning; the single largest unlock available, worth ~62×
the largest family extension.*

**G-2 — The Window 2 shadow, as wired, is not the locked package (D-3 + D-4).**
No calibrator fit, no trust accrual, no V2 stress inputs. If Window 1 started
tomorrow, Ledger B-shadow would log raw-claimed-ROI ranking with all families
pinned at the 0.75 de-rank and a V2 flag that can only fire its Condition B —
the exemption's condition 2 satisfied in name only, and the counterfactual
the whole governance structure rests on would be measuring a different
machine than the one that would deploy in Window 2. *Cost: threatens the
ADJUST-budget exemption itself. This is the cheapest gap to close (a fit job
on banked rows, an accrual feeder, a stress-input builder) and the only one
whose cost is governance, not just accuracy.* Classification if fixed now:
PRE-LOCK (it completes the locked package; it changes no locked parameter).

**G-3 — Luc's doctrine is unbuilt (R-4 / R-6), and the naive version of it
would lose money.** Every unpriced sports leg still bricks its combo.
Measured upside if built: NCAAF 1,024 sole-blocked combos (+ a share of
10,197 combination-blocked), NBA period markets 756 (+ 6,371). But the
frequency table warns the other way: creators stack NCAAF moneyline
favorites (selected-side hit rate 0.882) and NCAAF overs (0.788 selected-side
vs a 0.517 raw over rate) — the legs that go unpriced are not a random
sample, they are the legs creators selected precisely because they hit.
A default priced off raw family frequencies would systematically overpay
for NO on exactly those legs. The conservative-default resort is only safe
once the shading mechanics (R-5) are settled — and the specific mechanics on
file (R-7) are assistant proposals Luc has never ratified. *Cost: the
doctrine's coverage upside is real but second-order next to G-1, and
building it before the shading rule is settled risks a negative-EV fire
class inside Window 1.*

**G-4 — ROTTEN_LEG_V2 has produced zero evidence.** The legacy Blade 1 flag
sat on 500 of 533 fires (93.8%) and the flagged set still profited — it
discriminates nothing. V2 was designed to replace it, its validation
protocol is fully specified and pre-registered, the banked population is on
disk — and the validation has never been run, in part because it cannot be
run honestly until per-leg stress inputs are reconstructed for banked legs
(the book-panel maximum and Kalshi's single-leg price were never banked).
*Cost: Window 1 will fly with a legacy flag known to be meaningless and a
replacement whose 5–25% flag band is untested; if V2's eventual promotion
case rests on live tape instead, the de-rank decision lands mid-window —
where promoting it to a hard block costs an ADJUST slot.*

**G-5 — The KXNCAAFGAME denominator question is decided in code but not by
Luc (R-10).** The replay already excludes KXNBA1Q/KXNCAAFGAME records from
the evaluable denominator, and the Window 1 burn-in plan assumes the
excluded denominator. If Luc instead wants NCAAF combos judged (with
opener defaults per R-6), the coverage gate, N_eval accounting, and the
recorder's Day-1 checks all change. *Cost: zero to decide now; an
ADJUST-grade dispute if it is still open when Window 1 starts.*

**G-6 — What the grading contradicts in the current admission math.** (a)
First-come admission demonstrably hurt (+23.1% admitted vs +39.7% fire set;
the refused set was worth 2.37× the admitted per contract) — S_i answers
this, but S_i's numerator is ROI^cal, which does not exist until G-2 is
closed; ranking on raw claimed ROI is the measured poison (§8: the ranking
statistic selected the denominator explosion). (b) The Tier B single-pass
release (D-1) means the shadow's counterfactual admission near tip is
understated relative to the locked mechanic. (c) `scan_combos` (D-2) would,
if ever used live, reintroduce raw-ROI ranking into the frozen Window 1
ledger. None of these is a parameter change; all three are wiring/semantics
questions that are free to settle now and expensive later.

**G-7 — Day-boundary and timezone exposure (T-1 / T-5).** Grading buckets by
UTC close date; live operation has no defined day boundary at all. Settling
"the taker day is the ET calendar day" (or an explicit alternative) pre-lock
is a one-line protocol note; retrofitting it after Window 1 data exists
reopens every day-keyed floor (G ≥ 10 days, no day > 25% of fires, trust
G_f ≥ 7).

**G-8 — Robustness: fail-catastrophic admission (D-8).** One combo carrying
an unknown-sport player leg aborts the whole day's Window 2 run. In live
flow this is a matter of when, not if (soccer and NCAAF player props trade
in Kalshi combos). Per-combo isolation is a small, parameter-free fix.

**G-9 — Calibration definition mismatch (small, mechanical).** The banked
fit population's claimed ROIs use the pre-fix denominator (§1.4). Recompute
the banked claimed values from their banked inputs before any fit, or the
first calibrator is fit to one definition and applied to another (≤ 7%
monotone difference).

---

*Prepared Nov 23, 2026. Read-only review: no code was edited, built, or
pushed. Companion brief for Neon:
`~/workspace/beezy/aistudio/rfq-improvements-brief-2026-11-23.md`.*
