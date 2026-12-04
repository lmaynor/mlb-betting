# Packet: Argon-audit code fixes 1 and 4 (RUL-20261118)

Worktree: ~/workspace/mlb-betting-fixes, branch fix/argon-audit-fixes-2026-11-18 (off main f7a6028).
Coder: agy (gemini-3.8-flash-high via agy-coder). Do NOT commit; the coordinator commits after verification.
Authority: Luc directed both fixes Nov 18, 2026. Ruling record: ~/workspace/beezy/argon-rulings/RUL-20261118-argon-audit-answers-verbatim.md (Fix 1 in Answer 4; Fix 4 in Answer 1) and RUL-20261118-argon-audit-answers-verification.md.

## FIX 1 — remove the invented 0.37% fill-cost drag from the AUT-01 evaluator

The 0.37% drag was admitted invented and withdrawn in full. Restated definition: no drag is measured; net CLV == gross CLV until a measured cost is banked.

### ev/autopilot/config.py
- Line 89: `fill_cost_drag: float = 0.0037         # Argon-supplied; see module docstring`
  → value `0.0`, comment replaced with the restatement: no drag is measured; the 0.0037 was invented and withdrawn (RUL-20261118); gross == net until a measured cost is banked.
- KEEP the field. Do NOT delete it.
- Module docstring: do not rewrite the ruling history. Append one short dated note after the drag paragraph (the paragraph beginning "The 0.37% fill-cost drag is an Argon-supplied constant"): RESTATED Nov 18, 2026 (RUL-20261118): the drag was admitted invented and withdrawn; fill_cost_drag is 0.0 and net CLV == gross CLV until a measured fill cost is banked. Comment/docstring only.

### ev/autopilot/closes.py
- Remove line 63 `drag_pp = cfg.fill_cost_drag * 100.0`.
- Three net fields lose the subtraction (they keep their names and stay in the output):
  - `r2["consensus_confirm_clv_net_pct"] = round(cc - drag_pp, 4)` → `round(cc, 4)`
  - `r2["same_book_clv_last_net_pct"] = round(last - drag_pp, 4)` → `round(last, 4)`
  - `r2["same_book_clv_net_pct"] = round(sb - drag_pp, 4)` → `round(sb, 4)`
- Module docstring: the sentence "Net forms subtract the ruling's 0.37% fill-cost drag." is replaced with a statement that the net forms equal the gross forms (no drag deducted) per the RUL-20261118 restatement. Rest of the docstring unchanged.
- Do NOT rename any function or output field (Dec 1 scoring consumes them). Do NOT touch evaluate.py, shadow_job.py, stream.py, or any other file for this fix.

### tests/test_autopilot_shadow.py
- Update `test_closes_sticky_quote_divergence`: it currently asserts `same_book_clv_net_pct == approx(-0.37)` ("net of the ruling's drag") and its docstring says same-book CLV "is exactly the negative drag". After the fix, net == gross: assert `same_book_clv_net_pct == approx(0.0)` (equal to `same_book_clv_pct`), and fix the docstring wording. This test encodes the withdrawn behavior; updating it is part of the fix.
- Add ONE new test proving the restated definition on synthetic inputs, reusing the file's existing helpers (`_filled_row`, `_close_rec`, `rec()`, `closes_mod.attach_closes`, `ShadowConfig`):
  (a) assert `ShadowConfig().fill_cost_drag == 0.0`;
  (b) run the sticky-quote scenario (same construction as test_closes_sticky_quote_divergence) and assert all three net fields EXACTLY equal their gross counterparts: consensus_confirm_clv_net_pct == consensus_confirm_clv_pct, same_book_clv_net_pct == same_book_clv_pct, same_book_clv_last_net_pct == same_book_clv_last_pct.
- Do NOT change the `_eval_row` / `_p0_row` fixture helpers (their +0.37 offsets are synthetic banked-row inputs for evaluate_window, not attach_closes outputs).
- Do NOT assert backtest population counts or CLV ranges (data, not code).

## FIX 4 — waterfall queue tie case

Under price-time (FIFO) priority, a bid that merely TIES the book's best bid joins the back of the queue (Q > 0). Q=0 requires strictly improving the best bid. The built guard admits ties; tighten it.

### ev/novig/waterfall.py (only this file for this fix)
- Lines 210-211 currently:
  ```
  # Queue position Q = 0 rule: only emit if P_bid >= P_novig_bid
  if p_bid_candidate >= p_novig_bid:
  ```
  → guard becomes strict `>`; comment rewritten to state the corrected rule: a tie joins the back of the FIFO queue (Q > 0), Q=0 requires strictly improving the best bid, so emit only if P_bid > P_novig_bid and ties fall through to MAKER_BEHIND_BOOK_BID (RUL-20261118).
- Leave the candidate cap `p_novig_bid + 0.010` and everything else in the file untouched.
- Do NOT touch ev/novig/exec.py, gate.py, liability.py, client.py, paper_orders.py (maker-study window runs to Nov 28).

### tests/test_sgp_and_waterfall.py
Add one test next to the existing State 2 tests (test_waterfall_state_2_maker_wide_stink_bid_q0 / test_waterfall_state_2_maker_behind_book_bid_no_bid), using evaluate_waterfall with the built code's real signature and reason codes:
- TIE case: p_cons=0.50, p_blend=0.50, p_model=0.51, p_novig_ask=0.55, p_novig_bid=0.465, n_books=5, disp=0.02, stat_kind="count", fee_charged="WHEN_LIVE", l1_ask_dollars=10.0, minutes_to_start=60.0. Worked math: fair floor 0.50; delta = max(0.035, 0.025 + 0.5*0.02) = 0.035; raw bid 0.465, floored 0.465; cap 0.465+0.010=0.475; candidate = 0.465 == bid → expect state "MAKER_WIDE_STINK_BID", reason_code "MAKER_BEHIND_BOOK_BID", p_bid is None, notional 0.0.
- ONE TICK ABOVE case: identical except p_novig_bid=0.46 → candidate 0.465 > 0.46 → expect reason_code "MAKER_WIDE_STINK_BID_POSTED", p_bid == 0.465.
- Verify the worked math against the code while writing; if the code's arithmetic differs, adjust inputs so the candidate EXACTLY equals the book bid in the tie case, and say what you changed.

## Fences (both fixes)
- Evaluator math + the one waterfall guard only. No changes to the AUT-01 runner, signal generation, capture jobs, schedulers, gates, or bars. Nothing deployed. No other files.
- When done, run: ~/workspace/.minutes-venv/bin/python -m pytest tests/test_autopilot_shadow.py tests/test_sgp_and_waterfall.py -q and report the result counts. Do not commit.
