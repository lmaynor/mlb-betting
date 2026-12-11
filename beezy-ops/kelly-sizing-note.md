# Kelly Sizing Build — Completion Note

**Status:** Complete, with one explicitly scoped exception (bestbook_events, below).
**Commit:** `31ba830` on `feat/modeling-build1` in `~/workspace/mlb-betting-modeling` (on top of `d5cc2ce`, the Rebounds shadow runner), unmerged. No deploys. Discord bot and its arming state untouched.

## Blend constant used, and where it came from

The sizing blend is **the repo's existing doctrine constant**, not the spec's fallback 0.75 market / 0.25 model linear blend:

- `ev.sizing.blended_probability()` delegates to `ev.daily_projections.blend_p_over()` — the MOD-02 market-anchored posterior, logit(p) = logit(market) + c × (logit(model) − logit(market)).
- The model weight `c` is the doctrine constant resolved by `ev.daily_projections.blend_c()`: `BLEND_C_BY_SPORT_STAT` per (sport, stat), else the sport default, else `BLEND_C = 0.10` (all in `ev/daily_projections.py`, lines ~160 and ~215). For NBA rebounds, **c = 0.14** (walk-forward value, Argon props direction D3, 2026-11-10). NHL trained-model rows use `BLEND_C_TRAINED`.
- This is the same blend the serving path already computes on every board row (`p_blend_side`) and the same one `ev.model_picks` already sizes its ledger stakes on, so the new surfaces are consistent with the existing one instead of introducing a second blend.
- Per the spec's own condition ("unless the repo already has a doctrine constant for the blend — if one exists, use it and cite it"), the flat 0.75/0.25 was **not** used. If Luc wants the flat blend instead for these paper surfaces, it is a one-function change in `ev/sizing.py`.

Sizing constants (in `ev/sizing.py`): `PAPER_BANKROLL_USD = 1000.0`, `KELLY_FRACTION = 0.25` (quarter Kelly — the repo-wide fraction, matching `ev.model_picks.KELLY_FRACTION`), `MAX_STAKE_FRACTION = 0.05` (per-bet cap $50; note `ev.model_picks` caps its own ledger at 2 units on a 100-unit bankroll — the spec's 5% cap governs this module). Stake math reuses `mlb_core.odds.utils.kelly_pct`, which returns 0 unless the price beats the blend — that is the price gate: a bet exists only when the best available price beats the blended probability, otherwise the stake is exactly $0 and the fire/pick is still logged.

## Files changed

- **`ev/sizing.py` (new)** — the shared module: `blended_probability`, `kelly_stake_usd`, `size_side`, `gate_stamp`, `annotate_pick`, `pnl_usd`, and the constants above.
- **`modeling/build1/rebounds_shadow.py`** — every fire gains `fair_probability` (model prob for the taken side), `best_price` (the fire's taken open quote, American), `blended_probability` (blend of `p_open` market fair and `p_glm` model, side-oriented), `kelly_stake_usd`, and `kelly_pnl_usd` (settled dollar P&L at that stake; pushes $0, ungraded/void blank). The cumulative grade JSON gains a `kelly_sizing_usd` block (bankroll, staked-bet count, total staked, total dollar P&L, ROI on stakes), the daily log CSV gains `day_kelly_staked_usd`, `day_kelly_pnl_usd`, `running_kelly_staked_usd`, `running_kelly_pnl_usd`, and the plain-language summary gains one Kelly line. The STACK+E fire set is computed exactly as before; sizing is annotation after the fact.
- **`ev/daily_card.py`** — `build_daily_card` annotates every returned pick, after all selection/dedupe, with the same four fields plus `gate_stamp` ∈ {pass, fail_price, fail_witness, fail_cell, no_model_check}. Stamp precedence: no_model_check (no blend exists) → fail_price (price does not beat the blend, or no usable price) → fail_witness (`sharp_agrees is False`) → fail_cell (no measured signal for the cell, via `ev.model_picks.has_measured_signal`, deferred-imported) → pass. Card membership is unchanged — verified by the existing daily-card tests and an end-to-end check (a qualifying NBA rebounds row: blend 0.56 at −110 → stamp `pass`, stake $19.00).
- **`tests/test_sizing.py` (new)** — 22 tests: blend doctrine identity (equals `blend_p_over`, c = 0.14 for rebounds, differs from flat 0.75/0.25), quarter-Kelly math against the repo `kelly_pct`, price gate, $0 floor, 5% cap, side orientation, gate-stamp vocabulary and precedence, pick annotation (board blend, recomputed blend, no-model rows), and P&L (win/loss/push/ungraded/zero-stake).

## Parity re-proof (Nov 27 inputs)

The parity harness is the runner's own `--verify-fold2-parity` (frozen STACK+E fit on Nov 27-era inputs vs `improvement_results.json` Fold 2), run with `/home/hatch/.build1-venv/bin/python -m modeling.build1.rebounds_shadow --verify-fold2-parity`:

- **Before wiring:** exact match — 204 bets, EV-at-close **+5.5361%**, ROI +28.0375%.
- **After wiring:** exact match — 204 bets, EV-at-close **+5.5361%**, ROI +28.0375%.

+5.5361% rounds to the **+5.54%** the Nov 27 smoke run produced. Identical before and after; the frozen firing rule is untouched.

## Test results

- New: `tests/test_sizing.py` — 22 passed.
- Affected suites: `test_sizing.py + test_daily_card.py + test_model_picks.py + test_bestbook_events.py + test_rebounds_shadow.py` — **89 passed**.
- Full suite (`tests/`, build1 venv): **3793 passed, 3 failed, 59 errors**. Every failure/error is a `ModuleNotFoundError: No module named 'flask'` in web-route test files (`test_waitlist.py`, `test_public_api.py`, `test_odds_board.py`, `test_game_odds_board.py`, `test_daily_projections_live.py`) — a pre-existing venv gap, unrelated to this change (confirmed: `tests/test_offseason.py` fails collection the same way on the pristine tree, so it was excluded from the run). No test in any touched area failed.

## What was not wired, and why

**`ev/bestbook_events.py` was not modified.** That module emits raw ParlayAPI-shaped bookmaker event payloads (a line feed); it contains no picks, no model probability, and no side selection, so fair/blended probabilities and Kelly stakes cannot be computed there. BestBook-sourced props become picks only after `ev.daily_projections` prices them into board rows and `ev.daily_card` gates them — and that is exactly where the annotation now applies, so BestBook-sourced picks gain all five fields through the daily-card wiring. If a BestBook-specific pick surface is wanted later, `ev.sizing.annotate_pick` is the reusable entry point.
