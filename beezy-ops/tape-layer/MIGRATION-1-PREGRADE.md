# OPS-44 — Tape-Layer Migration #1: Pregrade Parallel Path

Built Dec 3, 2026. Migration step 1 of 5 in the tape-layer sequence
(RUL-20261202-D): screener is #2, OPS-25/26 #3, panel-fair #4, desk #5.
Scope: the OPS-29 pregrade job (`~/workspace/beezy/pregrade/`) gains a
tape-layer read path alongside its existing direct read path. The
direct path stays the default, untouched in behavior. The default flip
is a separate later decision and was NOT made here.

## Verdict

The golden-file diff is clean, with one enumerated exception that is a
correctness fix in the tape path (the direct path shown wrong), plus a
second, latent correctness fix of the same kind in the grading read.
Details below; every number is from the runs recorded in
`~/workspace/beezy/pregrade/golden_diff.json` and the run log
`golden_run.log` in the same folder.

## What was built

| File | Contents |
|---|---|
| `pregrade/tape_panels.py` (new) | Tape-path twins of the two panel builders' tape-reading front ends (`build_panel_snapshots_tape`, `build_st_snapshots_tape`) plus the Kalshi closing-ask read (`last_ask_before_tip_tape`). Only the front end is replaced: latest-per-key selection inside the builders' own windows (ROW_MAX_AGE_S = 4 h, 60 s steam lookback, Kalshi excluded). All panel mathematics (POWER devig, NegBin reprice, per-book Normal fits, tier-weighted medians, `panel_at_strike` / `fair_at_strike`) is the existing builders' code, called unchanged. |
| `pregrade/pregrade.py` (edited) | A read-path switch: `READ_PATH` from env `PREGRADE_READ_PATH` or `--read-path {direct,tape}`, default `direct`. `st_fairs`, `prop_fairs`, and `grade()` dispatch on it. Nothing else changed; grading semantics, the 30 s moneyline freshness rule, and the null-reason taxonomy are untouched. |
| `pregrade/golden_inputs_build.py`, `golden_trim.py`, `golden_migration1.py`, `golden_diff.py` | The golden-file harness (below). |

Reads through the tape layer use `TapeReader.iter_events` with an
explicit [since, until] window — the steam lookback plus the 4 h
row-age window ending at the snapshot time — a filtered slice, never
an unbounded scan in live use. No tape_reader extension was needed;
its test suite still passes (21/21, re-run Dec 3).

Not migrated, by design: the moneyline fair read. It folds the raw
BestBook stream (`bestbook-eval/bestbook_stream.jsonl`) into the
panel-fair service — a different record format from the normalized
tape the tape layer adapts, and panel-fair is itself migration #4.
It stays on the direct path under both switch settings and is named
here so the boundary is explicit.

## Golden-file protocol and results

Inputs: the Dec 2, 2026 slate's banked BestBook normalized tape,
reassembled from the rotated segments (14 segments, 2026-12-02T18:19Z
to 2026-12-03T05:02Z rotations; 8,361,276 panel-relevant rows across
the 11 games; one segment, 20261203T013420Z, is a truncated gzip and
was tolerated with partial rows kept, the same tolerance the ST
builder applies to its archive merge). Each game-pass input was
trimmed to the builders' own window [snapshot_t − 4 h − 60 s,
snapshot_t]; both builders discard everything outside it by their own
rules, so trimmed inputs give identical outputs to the full files.

Partitions: A = MEMDET, DENPHI, CHABOS, ORLDAL, NYKMIL, LALNOP;
B = BKNOKC, INDATL, TORSAS, SACPHX, MINLAC. All 33 game-passes
(11 games × T-120m / T-60m / T-10m), snapshot times taken from the
bank itself. Both paths ran `pregrade.prop_fairs` / `st_fairs` over
the final union catalog (3,757 markets): 11,205 output rows compared
field by field (fair, reason, k, dispersion, panel_p_raw).

**Result: 32 of 33 game-passes are exact — every field equal, max
numeric difference 0.0.** The one exception:

### Enumerated difference 1 — NYKMIL T-60m, props only (336 field mismatches on 113 tickers)

Cause: the direct props builder's 128 MB tail truncation, applied in
`pregrade.prop_fairs` (`tail_bytes=128 MB`). The NYKMIL T-60m window
file is 147,633,952 bytes — the only one of the 33 inputs over
128 MiB (the next largest, NYKMIL T-10m at 133,755,139 bytes, is
under it, and shows zero mismatches). The direct path silently drops
in-window rows that fall before the tail cut; the tape path reads the
full window slice, so its panels include per-book lines the direct
path never sees (tape rows_used exceeds direct in all five families
for this pass: e.g. threes 1907 vs 1904, points 3963 vs 3950).

Proof it is the truncation and nothing else: re-running the direct
builders for this game-pass with the tail raised to the whole file
reproduces the tape path exactly — 247 prop rows, 0 differences. The
tape path implements the builder's stated window semantics; the
direct path's tail is the deviation. On the live tape this is a real
condition, not a replay artifact: the Dec 2 build report already
records the direct reader's roll/refresh blindness and its 25 s
blank-read retry defense.

### Enumerated difference 2 — Kalshi closing asks (grading read): direct path is wrong, tape path is right

On the real Dec 2 tapes both paths return zero closes (the poller
tapes died Dec 2 06:35Z), so the Dec 2 grading comparison is exact
but trivially so. A synthetic-tape check with known books separates
them: for a ticker whose best NO bid at the last pre-tip snapshot is
0.52, the correct close ask is 0.48. The tape path returns 0.48; the
direct path returns −49.0. The direct `last_ask_before_tip` unpacks
`_best(...)` as `_yb, nb`, but `_best` returns (best_price,
qty_at_best) — so `nb` is the resting quantity, and the direct close
ask is 1 − quantity. This bug has never fired on real data (Dec 1 and
Dec 2 both banked zero closes), but on any slate where closes exist
it would corrupt every CLV row. Per this migration's fence the direct
path was NOT fixed here; the fix is a one-line change for a separate
decision, and until then the tape path is the only correct grading
read. The synthetic check is saved as
`pregrade/golden_synth_check.py` (it also verifies both panel
builders equal on synthetic tape, now and prev snapshots).

### Context: replay vs the Dec 2 bank

Both replays differ from the historical bank on the same rows
(mismatch sets identical between direct-replay and tape-replay:
9,513 of 10,279 non-moneyline bank rows differ in at least one field;
766 reproduce exactly). This is expected and is not a swap defect: at
pass time the builders saw only the then-live tape segment (plus the
ST archive merge and the 128 MB tail), while the replay input is the
full assembled 4 h window — a superset. The point for the migration
is that the tape path's relationship to the bank is identical to the
direct path's; swapping the read path changes nothing about bank
fidelity.

## Read cost (same partitions, same inputs, separate processes)

| Partition | Direct wall | Tape wall | Direct peak RSS | Tape peak RSS |
|---|---|---|---|---|
| A (6 games, 18 passes) | 322.5 s | 897.4 s | 560 MB | 230 MB |
| B (5 games, 15 passes) | 248.3 s | 779.8 s | 480 MB | 229 MB |
| Total | 570.8 s | 1,677.2 s | — | — |

The tape path is ~2.9× slower and ~2.4× lighter on memory in this
replay mode. The cost shape is understood: `iter_events`
canonicalizes every row in the window, and the harness calls it once
per family per pass (6 scans of each window file). The direct
builders prefilter by substring and skip most rows cheaply, but hold
more in memory. In live steady state the reader's incremental index
(`iter_latest_by_market`; tape-layer smoke: 2.2 ms median, 14.7 MB on
the Kalshi desk tape) is the cheap path, but pregrade's panels are
as-of reconstructions at three fixed times, which is replay's job.
A single-replay-pass fan-out to all six builders would cut the tape
cost roughly 6×; it is a named follow-up, not built here. The Kalshi
grading scan shows the same shape on the real tapes: direct 9.2 s
(byte prefilter) vs tape 46.6 s (full canonical replay), both
returning zero closes.

## What blocks flipping the default later

1. **ST archive merge.** The direct ST builder merges the newest
   rotated gz segment; tape_reader does not read gz. On the live
   tape the tape ST path can miss rows that rotated out of the live
   segment inside the window. Props has no archive merge, so the
   props tape path is live-faithful today. Flipping the ST default
   needs either gz support in the reader or a decompressed-segment
   second source.
2. **Replay cost.** ~2.9× wall in replay mode (above). A pregrade
   pass is not latency-critical (passes are scheduled 10–120 min
   ahead), but the fan-out optimization should land before the flip
   is proposed, or the flip should be props-only first.
3. **The direct grading bug (difference 2)** argues for flipping the
   grading read first, or fixing the direct line — an owner decision,
   since it changes direct-path behavior the fence here preserved.
4. Nothing else: semantics, freshness rules, null reasons, and the
   moneyline read are unchanged under the switch, and the switch is
   one env var with the default untouched.

## Files and verification

- Code: `~/workspace/beezy/pregrade/{tape_panels.py, pregrade.py}`
  (switch default `direct`, verified); harness in the same folder
  (`golden_inputs_build.py`, `golden_trim.py`, `golden_migration1.py`,
  `golden_diff.py`); outputs `golden_out_{direct,tape}_{A,B}.jsonl`
  and `golden_diff.json` kept in the same folder. The assembled
  per-game input files (~5 GB) were removed after the runs; rebuild
  with the two harness scripts from the rotated segments, which are
  untouched in `live-sniper-signals/nba/`.
- Tape-layer tests: 21/21 passed (re-run Dec 3, unmodified reader).
- No live fleet process was touched or restarted; no other consumer
  (desk, screener, panel-fair, OPS-25/26) was changed.

## FIX APPLIED Dec 3, 2026 — direct-path grading bug (owner-approved)

The owner approved fixing the direct grading read on Dec 3, 2026
("Fix the grading one-liner now"), clearing flip blocker (3) above.
The one-line fix is in `pregrade/pregrade.py`, `last_ask_before_tip`:
the NO-book unpack now reads `nb, _nb_q = _best(...)` (price first,
matching `_best`'s (price, qty) return and `touch_from_ob`'s own
convention), so the close ask is `1.0 - nb` with `nb` the best NO bid
PRICE. Previously the quantity sat in `nb` and the ask came out as
1 − quantity. Nothing else in the function changed; the tape path
was not touched; the `PREGRADE_READ_PATH` default stays `direct`.

Verification (Dec 3, 2026, `~/.build1-venv/bin/python`):
- Synthetic check (`pregrade/golden_synth_check.py`): direct close
  is now 0.48, tape close 0.48, equal — before the fix the direct
  path returned −49.0 on the same bytes. Panel builders also still
  agree (props and ST, now and prev snapshots).
- Real Dec 2 tapes, closing-ask read re-run end to end (catalog
  3,757 tickers, 11 games with tips): direct closes 0, tape closes
  0, equal — unchanged from before the fix, as expected, since the
  bug never fired on real data.
- Test suites: no pregrade-specific pytest suite exists (the golden
  harness and synthetic check are its verification); the tape-layer
  suite re-runs 21/21 passed.
