# Closing-Snapshot Capture — Build Report

**Lane:** CLOSING-SNAPSHOT (Dec 2, 2026). **Purpose:** make CLV gradeable. The BAND-CLV extraction (`~/workspace/beezy/BAND-CLV-2026-12-02.md`) proved the wall-step CLV prong and the Dec 13 rebounds read ungradeable because no closing touch exists for any evaluated market: the shared Kalshi props poller only polls games already in play. This build adds closing-price capture to the props taker desk. **Additive logging only — no evaluation, fire, sizing, floor, or order-path logic was changed; no lock was touched; nothing was armed; no git commits.**

## What was built

The desk already polls every listed market of every pregame game on its own cycle via REST orderbook reads (`desk.poll_books`). The new tracker rides that existing cycle — **zero new Kalshi requests, no new process**:

1. `desk.evaluate()` now *notes* every ticker it evaluates in a cycle (ticker, game, scheduled tip from the ESPN games dict, the Verification Layer `audit_id`s produced for that ticker, and decision refs for FIRE-class / NEAR_MISS rows). Noting is write-only bookkeeping; nothing reads it back into any decision.
2. At the end of each cycle, a hook (wrapped in try/except so a tracker failure can never break a desk cycle) first **emits** snapshots for tracked games that have left the pregame set, then records this cycle's evaluated tickers with their poll touches, then persists tracker state.
3. Emission rule: when a tracked game is no longer ESPN-"pre" (or vanishes from the scoreboard for **two consecutive cycles**, so one missed ESPN fetch cannot force an early close), exactly **one** snapshot per evaluated ticker is appended to `closing_snapshots.jsonl`, built from the last stored touch, and the game is dropped from tracking. Tracker state persists in `state/closing_tracker.json` across desk restarts, and the tracker refuses to re-emit a `snapshot_id` already present in the log.

**When it fires:** end of every desk cycle (~60s sleep + poll time), i.e. within one cycle of a game's tip. **Cadence / cost:** touches refresh at the desk's existing poll cadence; snapshot capture adds no polling of its own — it only snapshots markets the desk actually evaluated that slate, per the build order. CPU cost is a few dict updates plus one small state-file write per cycle.

## Files changed

| File | Change |
|---|---|
| `closing_snapshot.py` | **New.** `ClosingTracker` (tracking, flag classification, emission, persistence, already-emitted guard), `GRACE_S = 180`. No desk imports; pure logic. |
| `desk.py` | **Patched, additive only.** Import + `CLOSING_PATH` / `CLOSING_STATE_PATH` constants; tracker construction in `Desk.__init__` (defensively wrapped — on failure the desk runs with the tracker disabled and logs it); `_note_evaluated` call in the strike loop; `_note_audit` after each `_verify_fire`; `_note_decision` before each `fires.append`; `_closing_hook` invoked at the end of `cycle()` inside try/except. No existing line of evaluation/fire/sizing logic was altered. |
| `tests/test_closing_snapshot.py` | **New.** 11 unit tests for the tracker (flag boundaries, freshness, hysteresis, complements/depth math, persistence, no-double-emit, NaN handling). |
| `closing_snapshot_replay.py` | **New.** Offline design-check replay (below); read-only except its own output file. |
| `closing_snapshot_replay_output.json` | **Generated** by the replay: full per-candidate results. |

Untouched, verified: `order_path/LIVE.LOCK` (mtime Nov 30, predates this lane), all other locks, `verification.py`, `desk_core.py`, `witness.py`, the order path entirely.

## Snapshot schema (`closing_snapshots.jsonl`, one row per evaluated ticker per game)

| Field | Meaning |
|---|---|
| `kind` | `"closing_snapshot"` |
| `snapshot_id` | `"{ticker}@{int(scheduled_tip_ts)}"` — the grader dedupe key |
| `ticker`, `event`, `game` | Kalshi market ticker, event ticker, desk game code (e.g. `MINPOR`) |
| `player`, `strike` | From the evaluated probability row (fallback: touch metadata) |
| `scheduled_tip_ts` / `scheduled_tip_iso` | ESPN scheduled start used by the desk |
| `snapshot_ts` / `snapshot_ts_iso` | Time of the touch the snapshot was built from |
| `snapshot_lag_s` | `snapshot_ts − scheduled_tip_ts` (negative = before tip). Graders should weight by this — see the staleness finding below |
| `yes_bid`, `yes_ask` | Best bid/ask from the touch (null if that side was empty) |
| `no_bid`, `no_ask` | Complements (`1 − yes_ask`, `1 − yes_bid`), matching the desk's own side-price semantics in the Verification Layer |
| `depth_at_yes_ask_cts`, `depth_at_no_ask_cts` | Resting contracts at the touch (Kalshi book quantities from the REST orderbook — the desk's own tape, never BestBook `size`) |
| `depth_at_yes_ask_usd`, `depth_at_no_ask_usd` | Contracts × the corresponding ask |
| `market_status_at_touch` | Kalshi market status at the touch (e.g. `active`) |
| `source` | `"desk_poll_rest"` — the desk's REST orderbook poll (the same fetch `poll_books` already makes). The Verification Layer's fire-time REST recheck is a separate, earlier record and is not reused here |
| `flag` | `CLOSING` / `STALE_INPLAY` / `NO_TOUCH` (rules below) |
| `flag_basis` | Which rule produced the flag |
| `grace_s` | The grace window in force (180) |
| `audit_ids` | Verification Layer audit ids for this ticker — the join back to `verification_audit.jsonl` rows (the candidate source for both the wall-step review and the Dec 13 read) |
| `decision_refs` | `[{ts, side, reason}]` for FIRE-class / NEAR_MISS decision rows on this ticker |
| `sides_evaluated`, `n_evaluations` | Coverage bookkeeping |
| `emitted_ts` / `emitted_ts_iso` | When the snapshot was appended |

## Flag rules

Let `lag = snapshot_ts − scheduled_tip_ts`:

- `lag ≤ 0` → **CLOSING** (`at_or_before_scheduled_tip`): a pre-tip quote predates any score by construction.
- `0 < lag ≤ 180s` → **CLOSING** (`polled_while_espn_pre_within_grace`): the touch was polled in a cycle where ESPN still reported the game "pre" — the desk polls nothing else — so no score existed per the feed (the delayed-start case). The 180s grace (three minutes, the documented bound) caps the residual risk that ESPN's state flip itself lagged the real tip.
- `lag > 180s` → **STALE_INPLAY** (`beyond_grace_after_scheduled_tip`): banked for diagnostics, **excluded from closing use** — past the grace bound, pre-score can no longer be established.
- No touch ever banked for an evaluated ticker → **NO_TOUCH** (`no_touch_banked`), prices null. The one-row-per-evaluated-market invariant holds, so a grader's join never silently drops a candidate.

## Test results

Run with `~/.build1-venv/bin/python -m pytest` (the desk's own interpreter):

- Desk suite (`tests/`): **41 passed** — the 30 pre-existing tests pass unchanged, plus 11 new closing-snapshot tests.
- Order-path suite (`order_path/tests/`): **37 passed** — unchanged from the pre-build baseline.
- `desk.py` compiles and imports cleanly in the build venv.

## Replay verification (design check on logged data — not a claim of real captures)

`closing_snapshot_replay.py` reconstructs the 36 BAND-CLV band candidates from `verification_audit.jsonl` under BAND-CLV's exact rule (EXCLUDED_OVER_BAND, p_blend ∈ [0.40, 0.48), net edge ≥ +2.5c after the desk's own fee function, best evaluation per ticker — reconstruction validated by count: **36 = 13 Slate 1 + 23 Slate 2**, with Slate 1 edges matching the memo's table, e.g. Pritchard +4.2c), takes per-game tips from the audit itself (WASCHA from the ESPN scheduled start, as BAND-CLV did), and applies the tracker rules to the desk's own banked book tape (`props_taker_books.jsonl`): the last banked row at or before tip + grace is the would-be touch.

**Result: 36 of 36 candidates WOULD have received a CLOSING snapshot** (0 STALE_INPLAY, 0 NO_TOUCH). Every candidate ticker was in fact polled pregame by the desk and banked in its own tape — the closing data existed all along; only the shared poller's tape lacked it, and nothing had ever extracted a per-market close from the desk's tape.

**The honest caveat — touch age at tip.** The would-be snapshots are CLOSING by the flag rule, but many are stale, and the distribution must travel with the headline number:

| Touch age at tip | Candidates |
|---|---|
| ≤ 5 min | 7 |
| 5–60 min | 11 |
| > 60 min | 18 |
| Median | 3,816s (≈64 min) |

Cause, verified at event level: **the desk stops discovering a game at UTC date rollover.** `espn_pregame_games` queries ESPN scoreboards by UTC date (today … +2), but ESPN keys games to their ET date; a game tipping after 00:00Z sits on the *prior* ET date's board and falls out of discovery at the first cycle that starts after 00:00Z. The desk's final polling cycle for the entire Dec 1 slate banked its last rows at 23:58:52Z; e.g. the MINPOR event (tip 04:00Z) has 13,653 banked rows before 00:00Z and **zero** at/after it, so its four candidates' closes are 4h02m old. Slate 1 shows the same pattern around its own rollover. Games tipping at 00:00Z got 67–216s closes; staleness grows linearly with tip lateness after midnight UTC.

Consequences and limits, stated plainly:

- CLV computed from these snapshots is a true pregame-to-pregame comparison, but for late games it measures movement from an hours-old quote, not from the close. Graders have `snapshot_lag_s` on every row to filter or weight (a ≤30-min filter would have covered 7 of 36 in this replay — all of them early tips).
- The replay also *understates* live freshness in one respect: the live tracker uses the in-memory touch from the final pregame cycle, while the tape banks rows only on change or a 120s heartbeat. This does not change any flag outcome above.
- **Recommended follow-up (NOT done here — it changes desk behavior, so it is outside this lane's additive-only constraint):** make `espn_pregame_games` query ET dates instead of UTC dates. That one change keeps late games in the polling set until their actual tips, which both freshens the closing snapshots to ~1 cycle and lets the desk evaluate late games in their final pregame hour (it currently cannot). It changes evaluation coverage, so it needs its own approval and its own test pass.

## Activation note

The code is on disk and test-verified, but the currently running desk process predates the patch and **this lane did not restart it** (no process or lock was touched). Capture activates on the desk's next restart under its existing supervisor. `closing_snapshots.jsonl` and `state/closing_tracker.json` are created on first emission / first tracked cycle after activation; neither exists yet, which is expected.
