# MAK-01 Novig Offset Ladder — RUL-20261129 Conformity Fix Note

**Status: ALL SIX FIXES APPLIED, RUNNER RESTARTED AND VERIFIED, Nov 29, 2026, 1:05 AM CT** — well before the first quoting window (~8:00 AM CT). Zero quotes had rested on the old build, so no data was contaminated. All changes are in the runner's own code (`~/workspace/beezy/novig-offset-ladder/`); no imported worktree (`mlb-betting-mak03`, `mlb-betting-modeling`) was modified. Paper only, as before: no production client constructed, no live credential read.

Review answered: RUL-20261129 (Neon conformity review; verbatim at `~/workspace/beezy/argon-rulings/RUL-20261129-mak01-ladder-conformity-review-verbatim.md`). Build note amendment log: Amendment 1 in `~/workspace/beezy/novig-offset-ladder-note.md`.

## What changed, per item

1. **Price cap removal (the severe one) — `ladder.py`, `runner.py`.** New pure helper `ladder.clean_price(p_side, offset, ask_side)`: `floor(consensus − rung_offset)` to Novig's 0.5c grid (same `_floor_005` arithmetic as the repo), with ONLY a post-only ceiling — price at most `best_ask − 0.5c` so a quote never crosses. The repo `maker.quote_bid` is no longer used for clean rungs: the best_bid + 1c cap is gone, the inside-book gate is gone (a clean quote may rest at or behind the current best bid), and the stub exception is gone with the cap. `_place_clean`'s `bid_for_side` now calls `clean_price`; `pick_clean_side` passes the side's ask through and keeps a defensive never-cross check. Control pricing untouched (decide() as before).
2. **Tie-break — `ladder.py`.** `pick_clean_side` collects both quotable sides; an exact gap tie (within 1e-9) is now broken by `ladder.tie_break_side`: deterministic 50/50 sha256 (first-byte parity) keyed on `(game, league, stat, market_id)`, passed in from the candidate's game/league/stat and leg market_id. The deterministic ties-to-Over rule is removed. Largest-gap selection is otherwise unchanged.
3. **Shock guard — `ladder.py`, `runner.py`.** (a) Fast local proxy: new `LadderRunner.detect_local_shocks`, run every poll (90s) before resting-quote management. For each market with a resting/partial quote it fetches the Novig book, tracks the mid (or the touch when only one side is posted) in an in-memory per-market history, and if any sample within the trailing 5 minutes differs from the current value by ≥ 1.5pp it fires the consensus-shock response: cancel the game's resting quotes (reason `SHOCK:LOCAL_MID_MOVE`) plus the 5-minute game cooldown. (b) The cross-snapshot consensus check (`ladder.shock_between`) is kept, with its thresholds drift-scaled for the ~30-minute interval to 3.7pp (1.5pp × 2.45): `SNAPSHOT_SHOCK_BOOK_MOVE_PP = 0.037` and `SNAPSHOT_SHOCK_DISP_JUMP_PP = 0.037`. Both 1.5pp cross-snapshot thresholds were scaled, since both evaluate the same stretched interval; the books-pulled trigger is unchanged. Both changes are logged as amendments in the build note.
4. **Control reposts — `runner.py`.** `cancel_state` now marks the market of any cancelled Control quote (`control_cancel_marks`). In the same poll's placement phase, `place_candidates` sorts marked markets first, so the repost is re-evaluated inside the same poll — it cannot be crowded out by the 300-per-poll fetch cap or pushed past decide()'s 300-second publication window by the 90s poll lag. Marks clear at the end of each poll. Clean arms keep next-poll re-evaluation.
5. **Disclosure instrumentation — `ladder_bank.py`, `runner.py`, `scorecard.py`.** Quote-state rows now carry `realized_offset_c` (consensus − posted price at post, cents, next to the nominal `offset_c`) and `snapshot_age_sec_at_post`, both written in `_submit`; fill detection writes `snapshot_age_sec_at_fill`. `_place_control` counts a repost evaluation dropped because the 300s window had closed into the per-poll run stat `control_repost_dropped_300s`. `scorecard.py` gained a DISCLOSURES section: realized vs nominal offset (mean, plus realized − nominal) by rung and by stratum within rung, median/p90 snapshot age at creation and at fill by rung, and the total Control repost-drop count across banked polls.
6. **Amendment log — build note.** "Amendment 1 — Nov 29, 2026 (RUL-20261129)" appended to `~/workspace/beezy/novig-offset-ladder-note.md`, describing each change above, what it supersedes (ambiguity resolutions 2, 7-in-part, 11, 12-for-Control), what was explicitly not changed, and the watchdog repair below. Nothing silent.

**Explicitly not changed:** Control's $10 sizing (owner ratification pending at build; RATIFIED by Luc Nov 30, 2026, left as built), the DELTA_FLOOR resolution, cluster allocations (30/30/20/20), strata, all other guards and breakers, the bank prefix (`Novig/offset_ladder/`), and the settlement path.

## Verification evidence

**Unit-level worked example** (`/tmp/test_ladder_fixes.py`, run against the fixed code with the repo's old `quote_bid` imported read-only for contrast — 11/11 checks PASS):

Centered 8c-spread book (bid 45c / ask 55c, consensus 50c), Over side:

| rung | NEW price | OLD quote_bid |
|---|---|---|
| 1c | **49c** | 46c |
| 2c | **48c** | 46c |
| 3c | **47c** | 46c |

The three clean rungs now post three distinct prices (49/48/47) where the old encoding collapsed all three onto best_bid + 1c = 46c — the review's exact example, now conforming. Further checks passed: a 3c quote rests at 47c behind a 48c best bid (old encoding returned None); the post-only ceiling caps a 59c want at 54.5c against a 55c ask; the hash tie-break is deterministic per key and splits both ways across keys; a 2.0pp two-book consensus move no longer trips the snapshot check while a 4.0pp move still does.

**Restart + live verification.** Old runner (PID 4205) killed and relaunched via `run.sh` at **1:05 AM CT Nov 29, 2026**; new instance PID 8944 restored 0 quote states / 0 settlements / 0 control rows (consistent with zero quotes ever rested) and banked polls 1, 2, 3 at 07:07:03, 07:07:43, 07:09:16 UTC, cycling cleanly on the 90-second cadence with no errors from the new code paths. (One expected log line: the NFL feed stale-kill fired at poll 2 with 0 resting quotes to cancel — the known overnight NFL snapshot staleness, pre-existing behavior, self-clearing when a fresher snapshot publishes.) `scorecard.py` runs clean against the bank and prints the new DISCLOSURES section (all counts correctly zero pre-quoting; 22 banked polls read).

**Watchdog.** Finding: the `novig-ladder-watchdog` cron (every 15 min, unchanged) locates the runner with `pgrep -f "novig-offset-ladder/runner.py"`, which never matched the original launch — its command line was a bare `runner.py` — so the watchdog would have filed false restart reports every cycle. Remedy inside the runner's own code: `run.sh` now execs the runner by absolute path. Verified post-restart: `pgrep -f "[n]ovig-offset-ladder/runner.py"` returns PID 8944 with the full-path command line. The cron definition itself was not modified.

## Residual gaps

- **Local shock proxy history is in-memory.** A runner restart (e.g., a watchdog restart after a VM reboot) resets the mid/touch samples; the proxy needs up to 5 minutes of samples on a market before it can trip. The consensus shock check and all other guards are unaffected, and no quotes had rested at this restart, so nothing was lost here. Noted for the Dec 4 read.
- **Dispersion-jump scaling is a judgment call within fix 3.** The instruction named the cross-snapshot threshold at 3.7pp; both of that check's 1.5pp thresholds (book-move and dispersion-jump) were scaled, and the amendment log says so explicitly. If Neon intended only the book-move threshold scaled, the dispersion constant is a one-line change (`SNAPSHOT_SHOCK_DISP_JUMP_PP`).
- Nothing else outstanding: all six fixes are implemented as specified.
