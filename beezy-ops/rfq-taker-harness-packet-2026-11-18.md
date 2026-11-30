# RFQ taker replay harness — build packet (Nov 18, 2026)

## Why

The combo NO-taker scanner (`ev/combo_taker_scanner.py`, RES-12 Module 5.2) is imported
only by its own unit tests. Nothing in the repo has ever fed it a real combo quote, and
its fire/pass behavior has never been graded against settlement. Build the missing
taker replay harness, the missing chain tests, and nothing else.

## Hard fences

- NEW FILES ONLY: `ev/kalshi_rfq_taker_replay.py`, `scripts/kalshi_rfq_taker_replay.py`,
  `tests/test_kalshi_rfq_taker_replay.py`. Do not modify any existing file.
- Do not change the scanner's bars or caps (ROI >= 0.030, per-contract edge >= 0.025,
  caps $75/$150/$15). Measuring them is the point.
- No network in tests. No order paths. No daemon/scheduler/deploy changes.
- ASCII only in all new files.
- Work in this worktree: ~/workspace/mlb-betting-rfq-taker (branch feat/rfq-taker-replay-harness).

## What already exists (reuse, do not reinvent)

- `ev.combo_taker_scanner`: ComboCandidate, ComboLeg, evaluate_combo, scan_combos,
  ComboLiabilityGuard. Read its source first: Blade 1 flags rotten legs (routing
  ROUTE_TO_NO_TAKER, or q_implied - p_lambda >= 0.050) and cannibalistic pairs as
  annotations on a fire; Blade 3's gates (ROI_BELOW_0.030, EDGE_BELOW_0.025,
  HOT_SCRATCH, GAME_TOO_CLOSE <15 min, COMBO_TOO_NEW) are what block a fire.
  Its Kalshi fee is the taker formula at multiplier 1.0: 0.07 * ask_no * (1 - ask_no).
- `ev.kalshi_rfq_replay`: SnapshotStore, CompositeStore, load_combos, epoch,
  pull_combos. Its SnapshotStore.book_at(t) never prices a leg whose game had started
  by t, and returns an InMemoryFairBook whose .get(ticker, t) -> LegFairValue | None
  (fields include sport, game_key, market_class, player_norm, stat, strike,
  p_cons_yes, p_model_yes, p_true_yes, n_books, disp, pooled, team).
- `ev.kalshi_rfq_pricer`: leg_from_row, PricerConfig (defaults include
  maker_fee_mult=0.5, taker_fee_mult=1.0, allow_same_game_combos=True),
  KalshiRFQPricer, parse_rfq. Post-fix same-player behavior: collinear containment
  pairs reject with REJ_SGP_COLLINEAR; unmeasured same-player pairs fail closed with
  REJ_SGP_SAME_PLAYER.
- `ev.capability_mask.apply_capability_mask(p_model, q_book, sport, stat, line, ...)`
  -> CapabilityDecision with .p_lambda (masked P over), .p_under_masked, .routing.
- `mlb.execution.kalshi.fees.taker_fee(price, contracts, multiplier)`.
- Store-building helpers live in ev.kalshi_rfq_replay: fetch_cycle_frames,
  raw_prop_snapshots, store_from_raw, raw_game_line_snapshots, store_from_game_lines.

## File 1: ev/kalshi_rfq_taker_replay.py

Module docstring must state plainly, in this order:
1. What it does: feeds recorded combo quotes through the taker scanner with the
   merged pricer, records every fire/pass with blade-level reasons, grades admitted
   fires against settlement where the outcome is known.
2. The two real fixture sources and their limits:
   - SETTLED: production combo markets pulled from Kalshi's public API (the same
     jsonl ev.kalshi_rfq_replay.load_combos reads). bid_yes is the market's LAST
     traded YES price, labeled TRADED_YES_PRICE: a proxy for the executable bid,
     not a recorded RFQ quote.
   - TAPE: the banked recorder tape (Kalshi/rfq_tape/demo/{day}/*.jsonl in the data
     bucket). These are REAL RFQ requests, but from the DEMO exchange, recorded
     2026-10-26/27. bid_yes is the first follow-up trade's yes_price_dollars,
     labeled FOLLOWUP_TRADED_YES_PRICE. Demo combos have no settlement in the
     tape, so tape records are never graded.
   - No production RFQ tape exists anywhere (the production-readonly recorder was
     never provisioned). Say so in the docstring.
3. Known input gaps: fixtures carry no injury/scratch feed, so is_hot_scratch is
   False unless the fair leg itself carries a hot flag; per-leg q_implied is the
   sportsbook consensus probability in the leg's direction (the tape carries no
   per-leg retail quote), so Blade 1's price-gap sub-test measures
   consensus-vs-masked-model divergence.

Functions:

- `leg_to_combo_leg(fv, side) -> ComboLeg | None`:
  direction = +1 if side == "yes" else -1.
  p_dir_true = fv.p_true_yes if direction > 0 else 1 - fv.p_true_yes; same flip for
  p_cons (fv.p_cons_yes) and p_model (fv.p_model_yes, falling back to p_cons when
  None).
  If fv.market_class == "player_prop" (or fv.player_norm is not None): call
  apply_capability_mask(p_model=p_model_overdir, q_book=p_cons_overdir, sport,
  stat, line=fv.strike, p_peer_med=p_cons_overdir, n_peer_books=fv.n_books) where the
  *_overdir values are the OVER-direction probabilities (unflip first if direction
  < 0). p_lambda = decision.p_lambda if the combo event is the over side else
  decision.p_under_masked. routing = str(decision.routing).
  Else (game line): p_lambda = p_dir_true, routing = "OVER_ELIGIBLE".
  q_implied = p_dir_cons. line = fv.strike. is_hot_scratch = bool(getattr(fv,
  "hot", False)). game_start_ts filled by the caller (commence lookup), default
  None -> caller substitutes.
- `candidate_from_legs(combo_id, venue, legs_with_sides, book, t, bid_yes,
  game_start_lookup) -> (ComboCandidate | None, status)`: resolve each
  (ticker, side) via book.get(ticker, t); any unresolved leg -> (None,
  "UNPRICED_LEG"). Any mask exception -> (None, "MASK_ERROR"). game_start_ts per leg
  from game_start_lookup(game_key); when unknown use t + 3600.0 and remember
  timing_approx=True. age_since_creation_sec=0.0, is_rfq_live=True (the quote was
  live at t), now_ts=t, stake=None.
- `commence_lookup(store, t) -> callable(game_key) -> float | None`: build from the
  stores' snapshot commence maps (SnapshotStore internals hold per-snapshot
  commence dicts; CompositeStore wraps several). Consistent with
  ev.kalshi_rfq_replay.audit_legs, which also reads store internals.
- `evaluate_taker_combo(candidate, yes_won=None, guard=None) -> dict`: run
  evaluate_combo; if yes_won is not None and signal.fires: pnl_per_contract =
  (0.0 if yes_won else 1.0) - signal.ask_no - taker_fee(signal.ask_no, 100, 1.0)/100.
  Return a record dict: combo_id, ts, n_legs, bid_yes, bid_src, ask_no,
  p_true_yes, p_cons_yes, roi_no_taker, fires, reasons (list), has_rotten_leg,
  is_cannibalistic, timing_approx, yes_won, pnl_per_contract.
- `run_candidates(candidates_with_meta, guard=None) -> (records, summary)`:
  evaluate in the order given (callers sort by ts), tracking Blade 4 admission with
  a shared ComboLiabilityGuard: for firing signals, admission uses a standard take
  whose liability is min(15.0, ask_no * 100) dollars (100 contracts, the fee
  formula's normalization unit; Blade 4's own per-combo cap then applies). Set the
  candidate's stake accordingly before guard.admit. Record admitted=True/False on
  each fire. Summary: n_total, n_evaluated, n_fires, n_admitted, reasons histogram
  (count every reason on every evaluated record), graded stats over admitted fires
  with a known outcome: n, mean pnl_per_contract, by-day means. Mark in the summary
  that rows share legs/games (clustered; no independence claim).
- `load_tape_records(tape_dir) -> list[dict]`: read every *.jsonl under tape_dir
  recursively; split kind == "rfq" and kind == "followup"; pair followups by
  rfq_id; for each rfq record with >= 2 mve_selected_legs produce
  {combo_id: rfq id, ts: record ts, created: rfq created_ts, legs: [(ticker,
  side)], bid_yes: first followup trade's yes_price_dollars as float or None,
  bid_src: "FOLLOWUP_TRADED_YES_PRICE" or None}. Records with bid_yes None are
  returned with bid_src None (the runner counts them NO_EXECUTABLE_PRICE and does
  not evaluate them).
- `settled_to_fixture(combo) -> dict`: from a load_combos combo dict:
  {combo_id: ticker, ts: epoch(created_time), legs, bid_yes:
  float(last_price_dollars), bid_src: "TRADED_YES_PRICE", yes_won: result == "yes",
  day: close_time[:10]}.

## File 2: scripts/kalshi_rfq_taker_replay.py

CLI mirroring scripts/kalshi_rfq_replay.py's store construction (NFL cycle frames +
raw prop snapshots for nfl/nba/nhl + nba/nhl game-line stores, CompositeStore):
- `settled --combos PATH [--out records.jsonl] [--max-combos N] [--days ...]`
- `tape --tape-dir DIR [--out records.jsonl] [--max-combos N] [--days ...]`
Both: skip fixtures the store cannot price at all (store.may_price equivalent for
tape legs), evaluate in ts order through run_candidates, print the summary JSON to
stdout, write records JSONL when --out is given. Header comment states the two
sources and the no-production-tape fact, matching the module docstring.

## File 3: tests/test_kalshi_rfq_taker_replay.py

Follow tests/test_kalshi_rfq_replay.py's fixture patterns (InMemoryFairBook /
SnapshotStore built from leg_from_row rows). Required tests:
1. A two-leg cross-game combo whose fairs clear Blade 3 at the fixture bid_yes
   fires (QUALIFIED_NO_TAKER in reasons) and, with result "no", grades to the
   hand-computed pnl_per_contract (assert with pytest.approx).
2. Blade 4 binds across a sequence: repeated firing combos sharing one player are
   admitted until the $75 player cap; the next fire has admitted False. (Use the
   harness's standard take so each admission is a known dollar amount.)
3. Blade 1 flags a rotten leg: a leg whose consensus-vs-masked gap is >= 0.050
   yields has_rotten_leg True.
4. Taker fee, not maker fee: a combo whose ROI clears 0.030 only if the fee were
   halved does NOT fire and carries ROI_BELOW_0.030; plus a config test asserting
   PricerConfig().maker_fee_mult == 0.5 and PricerConfig().taker_fee_mult == 1.0.
5. Post-fix pricer behavior: a same-player collinear containment pair (pick a pair
   the pricer's collinear table actually covers, e.g. pra with points; verify
   against ev/kalshi_rfq_pricer.py's table) priced through KalshiRFQPricer
   rejects with REJ_SGP_COLLINEAR; and an unmeasured same-player pair fails
   closed with REJ_SGP_SAME_PLAYER. If an existing test already covers one of
   these exact assertions, skip the duplicate and say so in your summary.
6. A tape-style record with no follow-up trade is classified NO_EXECUTABLE_PRICE
   by the loader and never evaluated.
7. A combo with an unresolvable leg is recorded UNPRICED_LEG, not evaluated.

## Verification you must run and report

- The new test file: all passing.
- Existing suites still green: tests/test_kalshi_rfq.py,
  tests/test_tail_and_combo_taker.py, tests/test_kalshi_rfq_replay.py,
  tests/test_kalshi_sgp_rho.py.
- A real harness run (the coordinator will re-run it; make sure it works):
  python scripts/kalshi_rfq_taker_replay.py tape --tape-dir /tmp/rfqtape/all
  --max-combos 400 (needs GCS_BUCKET=concrete-crow-445205-m4-mlb-data,
  GOOGLE_CLOUD_PROJECT=concrete-crow-445205-m4,
  GOOGLE_APPLICATION_CREDENTIALS=~/.config/gcloud/legacy_credentials/lmaynor21@gmail.com/adc.json,
  python = ~/workspace/.minutes-venv/bin/python).

Report back: files written, any place the spec did not match the code as found
(name it, do not silently deviate), and the test/run outputs.
