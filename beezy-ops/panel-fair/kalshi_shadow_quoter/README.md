# Kalshi shadow quoter (PAPER ONLY)

Rests two-sided **paper** quotes on Kalshi NBA game lines (moneyline,
spread, total) around the Kalshi-excluded panel fair from
`~/workspace/beezy/panel-fair/panel_fair.py`, at the MAK-01 ladder's
clean-rung offsets (1c/2c/3c), with the Q2 machinery of ruling
RUL-20261129 wired in full (toxic-edge cancels, anti-steam pulls,
reprice hysteresis, dark-feed pulls, per-game degradation).

**This process cannot trade.** No order-capable client is
constructed anywhere in `quoter.py`; there are no credentials, no
order endpoints, and no network calls. Inputs are local banked
files only: the BestBook stream bank, our own Kalshi book tapes,
the screener's event mapping, and the ESPN events bank. Simulated
fills are graded against the real Kalshi book as recorded on our
own tapes (see the fill model in the `quoter.py` docstring).

## Running

Live shadow (Nov 30 slate), under the flock supervisor:

    ./run_kalshi_shadow.sh

The supervisor restarts the quoter on crash. The quoter itself
exits cleanly (rc=0, supervisor loop ends) when every tracked event
is finished, or at `QUOTER_END_EPOCH` (default: start + 30h).
Quoting opens at T-4h before each game's start and closes at
start + 4h. It is deliberately **not** in the beezy fleet registry:
nothing outside this folder restarts it, and it must never be
registered as a trading process.

Replay of a banked window (deterministic, byte-identical logs):

    ~/.build1-venv/bin/python quoter.py --replay \
        --cutoff 2026-11-30T05:10:00Z --out replay_out

## Outputs

- `logs/quoter_<date>.jsonl` — every post, pull (with the ruling
  trigger as `reason`), reprice, widen, dark pull, re-arm, fill.
- `logs/fills_<date>.jsonl` — simulated fills graded at exit
  (60s adverse selection, mark at close, settlement, P&L/contract).
- `logs/summary_<date>.json` — counts and per-market grading.
- `quoter_state.json` — bank position for restart resume. Paper
  quote state is NOT restored across restarts (quotes re-post
  fresh); fills already written to the log stay there.
