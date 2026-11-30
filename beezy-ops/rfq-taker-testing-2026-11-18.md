# RFQ taker testing — audit and build (2026-11-18)

Task: Luc directed (Nov 18, ~14:40 CT) that the Kalshi RFQ flow be tested
properly AS A TAKER. Coordinator audit firsthand; build via agy
(gemini-3.8-flash-high), coordinator-verified on disk and by own test runs.

## Bottom line

Before this build, taker testing was unit tests on invented fixtures only.
The taker scanner had never been fed a real quote, nothing in production
calls it, and the only real RFQ tape in existence is two days of
demo-exchange recordings from Oct 26–27, 2026. A taker replay harness now
exists and has graded its first real combos (5 fires at the specced bars,
all lost, n=5 — machinery proof, not a verdict). No production RFQ tape
exists because the read-only production recorder was never provisioned;
that step is described at the end for Luc's call and is NOT authorized here.

## Part 1 — Audit (all verified firsthand)

### 1. Test inventory by side

Coordinator ran all four suites on post-merge main: **174 passed, 0 failed.**

- `tests/test_kalshi_rfq.py` — 126 tests, MAKER-side + pricer-math: quote
  invariants, client wire format and execution refusals, risk gate,
  last-look, kill switch, recorder tape, daemon env refusals, fee reserve
  at the maker multiplier (0.5).
- `tests/test_kalshi_rfq_replay.py` — 28 tests, maker replay machinery:
  point-in-time book, lay grading, leg coverage audit. No scanner.
- `tests/test_kalshi_sgp_rho.py` — 6 tests, pricer-math only.
- `tests/test_tail_and_combo_taker.py` — 14 tests, the ONLY taker-side
  tests: Module 4 tail taker and the combo scanner's Blades 1–4, all on
  hand-built synthetic fixtures. No real quote was ever fed, no settlement
  grading, no end-to-end chain. Before this build, the post-fix
  REJ_SGP_COLLINEAR rejection was asserted in no test anywhere.

### 2. What has ever actually run

- ONLY the demo recorder. Cloud Run job `mlb-kalshi-rfq-recorder-demo` ran
  4 executions on 2026-10-26 (00:18, 01:29, 17:08, 23:15 UTC; 31–52 min;
  all succeeded), record mode on the DEMO exchange. It banked
  `Kalshi/rfq_tape/demo/{2026-10-26,2026-10-27}/` in bucket
  `concrete-crow-445205-m4-mlb-data`: 546 chunk files, **5,443 records
  (2,730 kind=rfq, 2,713 kind=followup); 2,720 combos with ≥2 legs; 2,484
  all-sports-leg combos**. The recorder's pricer (pre-#342 config, SGP off
  by default then) returned QUOTE on only 16 and rejected 2,714 (2,636
  REJ_COMBO_LEG_UNVALIDATED, 58 REJ_COMBO_NOT_LONGSHOT, 10
  REJ_SGP_DISABLED, 10 REJ_SINGLE_LEG_OFF). **490 followups captured 490
  real trades** with yes/no prices. Demo RFQs carry target_cost_dollars
  but contracts_fp = 0, so no per-contract creator price is derivable.
- Shadow mode: no evidence it ever ran (no job, no scheduler, no
  `~/.kalshi_exec` ledger, no ledger sqlite anywhere in the workspace).
- Live: never (demo-only in code, requires KALSHI_RFQ_LIVE=1; no job).
- **No production RFQ tape exists anywhere.** The production-readonly
  recorder was never provisioned: job `mlb-kalshi-rfq-recorder` ABSENT,
  its scheduler absent, Secret Manager secrets `kalshi-prod-api-key-id` /
  `kalshi-prod-private-key` MISSING (the demo pair exists), bucket prefix
  `Kalshi/rfq_tape/production/` empty. `deploy/setup_kalshi_rfq_recorder.sh`
  fully specifies it (see "Remaining step" below).
- `ev/kalshi_game_banked.py` banks game-line FAIR VALUES (BestBook ladders,
  banked ParlayAPI, BettingPros NCAA) — fair-book inputs, not quotes.

### 3. What ev/kalshi_rfq_replay.py replays

Inputs: settled combo markets pulled live from Kalshi's public
unauthenticated /markets API (legs, last_price_dollars, volume, result,
created/close times) plus banked point-in-time fair snapshots (EVSweep NFL
cycle CSVs; OddsAccum raw ParlayAPI payloads for NFL/NBA/NHL). It reprices
with the MAKER pricer in two passes (MEASURE: permissive, grades lay-at-
market P&L and ex-ante edge; QUOTE: the daemon's config, would it have
quoted/filled) and grades outcomes against settlement. **It never
exercises combo_taker_scanner.** A banked settled-combos pull survives on
disk: `~/workspace/argon-evidence/combos_full.jsonl` (145 MB; 210,499
combos + 102 window records; 208,272 traded with yes/no results; close
days in the Oct 16–Nov 1, 2026 window).

### 4. The taker path end to end, as coded

- `ev/combo_taker_scanner.py` (evaluate_combo / scan_combos /
  ComboLiabilityGuard) and `ev/tail_taker_layer.py` are imported ONLY by
  their test file. No daemon, script, or replay constructs a
  ComboCandidate. The scanner has no producer — this was the core gap.
- The daemon (`scripts/kalshi_rfq_daemon.py`) wires only KalshiRFQPricer
  + RFQMaker/RFQRecorder (maker side).
- The merged #342 pricer fixes ARE in the shared code the scanner imports:
  pair_rho_true/pair_rho_cons from `ev/kalshi_rfq_pricer.py`; collinear
  hard-reject (REJ_SGP_COLLINEAR) at ~line 687, fail-closed
  REJ_SGP_SAME_PLAYER at ~689/697; allow_same_game_combos default True at
  line 244; maker_fee_mult 0.5 / taker_fee_mult 1.0 at lines 279–283. The
  pricer's own quote path charges taker_fee at maker_fee_mult 0.5; the
  scanner computes the Kalshi fee at taker mult 1.0
  (0.07·ask_no·(1−ask_no)) — the correct side's fee in each place.
- Tape record semantics (from `mlb/execution/kalshi/rfq_maker.py`):
  kind=rfq carries the raw RFQ + the recorder's maker decision;
  kind=followup carries the public trades ~15 s later (traded combo ticker
  resolved by paging the collection series for an exact leg-set match).

## Part 2 — Build (via agy; coordinator-verified)

Worktree `~/workspace/mlb-betting-rfq-taker`, branch
`feat/rfq-taker-replay-harness`, based on 9b87df7 (content-identical to
remote main 53948639, the PR #343 merge). Exactly 3 new files; no existing
file modified. Local commit `9c2d58a`.

- `ev/kalshi_rfq_taker_replay.py` (436 lines): converts banked fair-book
  legs into scanner candidates — player props routed through
  `ev.capability_mask.apply_capability_mask` for masked p_lambda +
  routing; game lines OVER_ELIGIBLE at fair p. Documented limits:
  q_implied is the sportsbook consensus in the leg's direction (the tape
  carries no per-leg retail quote, so Blade 1's price-gap sub-test
  measures consensus-vs-masked-model divergence); is_hot_scratch comes
  from the fair leg's hot flag, else False (fixtures carry no scratch
  feed). Tape loader pairs followups by rfq_id; bid_yes = first followup
  trade's yes price, labeled FOLLOWUP_TRADED_YES_PRICE; no trade →
  NO_EXECUTABLE_PRICE, never evaluated. Settled loader: bid_yes =
  last_price_dollars labeled TRADED_YES_PRICE — a proxy for the
  executable bid, not a recorded quote. Grading:
  pnl_per_contract = (0 if yes_won else 1) − ask_no − taker fee at
  mult 1.0. Blade 4 admission uses the harness's standard take,
  liability min($15, ask_no × 100 contracts). Module docstring states
  plainly: no production RFQ tape exists anywhere; the demo tape carries
  no settlement and is never graded.
- `scripts/kalshi_rfq_taker_replay.py` (158 lines): CLI `settled --combos
  PATH` / `tape --tape-dir DIR`; store construction mirrors the maker
  replay script; --max-combos / --days / --cache-dir / --out; summary JSON
  to stdout.
- `tests/test_kalshi_rfq_taker_replay.py` (7 tests): (1) cross-game combo
  fires (QUALIFIED_NO_TAKER) and grades to the hand-computed pnl 0.432675
  on a "no" result; (2) Blade 4 binds across a sequence — 5 × $15
  admissions = $75 player cap, 6th fire admitted=False; (3) Blade 1 flags
  a rotten leg at gap ≥ 0.050; (4) taker-fee discrimination — a combo that
  would clear ROI ≥ 0.030 only at the halved maker fee does NOT fire
  (ROI_BELOW_0.030); also asserts PricerConfig maker_fee_mult == 0.5 /
  taker_fee_mult == 1.0; (5) same-player pra×points collinear pair rejects
  REJ_SGP_COLLINEAR through KalshiRFQPricer (the unmeasured-pair
  REJ_SGP_SAME_PLAYER assertion already exists in test_kalshi_rfq.py, so
  it was not duplicated); (6) tape record without a followup trade →
  NO_EXECUTABLE_PRICE, never evaluated; (7) unresolvable leg →
  UNPRICED_LEG, not evaluated.

**Coordinator's own test run: 181 passed / 0 failed** (174 existing + 7
new), run in the worktree.

### Harness runs (coordinator's own, reproducible, GCS-backed stores)

- Demo tape, first 400 priceable combos: **0 evaluated** — 341
  NO_EXECUTABLE_PRICE (no followup trade), 59 UNPRICED_LEG. The demo
  combos are giant cross-category parlays; every leg must resolve
  point-in-time for the scanner to evaluate, and at least one leg missed
  in each of the 59. (Agy's own tape run reported 11 evaluated under a
  different store composition; the coordinator could not reproduce that
  composition and does not rely on it.)
- Settled production combos (banked pull), first 400 priceable in the
  Oct 24–25 close window, unrestricted: 0 evaluated — unpriced legs are
  structural: KXNBA1Q first-quarter legs and KXNCAAFGAME legs are not in
  the fair book (verified leg-by-leg on one 19-leg combo: 11 of 19 legs
  resolved; the misses were exactly the 1Q and NCAA legs). The maker
  replay tolerates unpriced legs (drops them, grades an upper bound); the
  taker scanner cannot — it needs every leg's masked fair.
- Settled, restricted to the evaluable population (2–4 legs, all legs in
  covered families — NBA/NHL/NFL full-game props and game lines; 2,085
  such combos in the Oct 24–25 window): 400 attempted, **9 fully
  evaluated, 5 fired, 5 admitted**; 4 blocked on ROI, 3 on edge; all 5
  fires flagged BLADE1_ROTTEN_LEG. **Graded: the 5 admitted fires all
  settled YES, so the NO takes lost: mean −0.3517 per contract** (Oct 24
  only, clustered, n=5). This proves the full chain — real quote → blades
  → caps → settlement grading — and is NOT evidence about the bars
  themselves at n=5. The other 391 of 400 still missed at least one leg
  point-in-time: the fair book's point-in-time coverage, not the scanner,
  is the binding constraint on taker measurement volume.

## Remaining step to a REAL production quote tape (NOT authorized here)

1. Create the two production secrets in Secret Manager via the secure
   flow: `kalshi-prod-api-key-id`, `kalshi-prod-private-key` (the demo
   pair already exists; production read-only credentials suffice — the
   recorder cannot place orders by construction: RFQReadOnlyClient,
   KalshiClient refuses non-GET before the network, receive-only
   WebSocket, no quote methods exist to call).
2. Rebuild the image via `deploy/deploy_service.sh` — this is also the
   only way the merged #342 pricer fixes reach any running RFQ tooling.
3. Run `deploy/setup_kalshi_rfq_recorder.sh`: creates Cloud Run job
   `mlb-kalshi-rfq-recorder` + daily scheduler
   `mlb-kalshi-rfq-recorder-daily` (10:00 UTC, one ~23h40m execution/day),
   banking real production RFQ requests + followup trades to
   `Kalshi/rfq_tape/production/{day}/`. The taker harness's `tape` mode
   then replays real production quotes through the scanner.

Dependency note: until that deploy happens, the pricer fixes exist only in
code — no running RFQ tool uses them.

## Packaging status

Remote branch `feat/rfq-taker-replay-harness` was created (at main head
53948639), but the file push was DECLINED at the approval prompt on
2026-11-18, so no PR was opened. The three files are committed locally in
the worktree (commit 9c2d58a) and test-verified; pushing and opening the
PR needs a fresh approval.
