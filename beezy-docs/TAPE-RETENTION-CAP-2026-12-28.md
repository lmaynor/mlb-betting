# Tape retention cap: fixed size, oldest rolls first

Date: Dec 28, 2026 (implemented Dec 29, 2026, 05:46Z).
Decision: Luc, Dec 28, 2026, 11:42 PM CT, on the retention card: "Cap the tape stores at a fixed size, oldest rolls go first." This is the retention rule that had been open since Dec 25, 2026, and it discharges the Sonnet fleet's D4 tape census, which had been blocked for lack of VM access.

## What the rule is, in plain words

The two BestBook tape stores together may hold at most **275 GiB (295,279,001,600 bytes) of compressed rolls**. After every clean compression-sweep run, a retention step checks the combined compressed total. If it is over the cap, it deletes the oldest compressed rolls first, by roll date across both stores together, until the total is back under the cap. Every deletion is written to a manifest before the file is removed. Uncompressed rolls are never deleted (they go through the sweep's verified compression first), the live file is never touched, and nothing outside the two tape stores is in scope.

## Census (Dec 29, 2026, 05:45Z, metadata only)

One directory listing per store, file metadata only. A "roll" is a rotated `bestbook_books.jsonl.<UTC stamp>.jsonl` file, compressed to `.jsonl.gz` by the sweep after byte-for-byte verification.

### live-odds-measurement

| Class | Rolls | Bytes | GiB |
|---|---|---|---|
| Compressed rolls (.jsonl.gz) | 1,760 | 68,254,117,712 | 63.57 |
| Uncompressed rotated rolls | 1 | 2,174,354,357 | 2.03 |
| Live file (currently writing) | 1 | 56,604,741 | 0.05 |
| Tape total | | 70,485,076,810 | 65.64 |

- Compressed roll stamps: 2026-12-06T22:09:07Z (oldest) to 2026-12-29T05:37:24Z (newest).
- The one uncompressed roll (stamp 20261229T054410Z) was the sweep's in-flight file at census time, with its `.part` beside it (47,972,352 B); the sweep finished and verified it minutes later.
- Truncated asides: none. No other tape-named files.

### live-sniper-signals/nba

| Class | Rolls | Bytes | GiB |
|---|---|---|---|
| Compressed rolls (.jsonl.gz) | 1,368 | 47,958,428,051 | 44.66 |
| Uncompressed rotated rolls | 0 | 0 | 0.00 |
| Live file (currently writing) | 1 | 186,636,511 | 0.17 |
| Tape total | | 48,145,064,562 | 44.84 |

- Compressed roll stamps: 2026-11-30T03:56:06Z (oldest) to 2026-12-29T05:42:19Z (newest).
- The store also holds 70 non-tape files (docs, lock files, caches; 471,098,856 B total). They are not tape and are untouched by this rule.

### Combined

| Class | Rolls | Bytes | GiB |
|---|---|---|---|
| Compressed rolls | 3,128 | 116,212,545,763 | 108.23 |
| Uncompressed rotated rolls | 1 | 2,174,354,357 | 2.03 |
| Live files | 2 | 243,241,252 | 0.23 |
| All tape | | 118,630,141,372 | 110.48 |

### Compressed growth by roll-stamp day (both stores)

| Day | Rolls | GiB | | Day | Rolls | GiB |
|---|---|---|---|---|---|---|
| 2026-11-30 | 24 | 0.71 | | 2026-12-15 | 123 | 3.98 |
| 2026-12-01 | 35 | 1.00 | | 2026-12-16 | 76 | 2.44 |
| 2026-12-02 | 70 | 1.64 | | 2026-12-17 | 52 | 1.79 |
| 2026-12-03 | 14 | 0.39 | | 2026-12-18 | 154 | 4.85 |
| 2026-12-04 | 9 | 0.24 | | 2026-12-19 | 222 | 6.51 |
| 2026-12-05 | 7 | 0.17 | | 2026-12-20 | 232 | 6.67 |
| 2026-12-06 | 12 | 0.33 | | 2026-12-21 | 270 | 7.64 |
| 2026-12-07 | 23 | 0.66 | | 2026-12-22 | 320 | 9.15 |
| 2026-12-08 | 21 | 0.57 | | 2026-12-23 | 275 | 8.08 |
| 2026-12-09 | 18 | 0.47 | | 2026-12-24 | 294 | 8.45 |
| 2026-12-10 | 26 | 0.85 | | 2026-12-25 | 137 | 3.77 |
| 2026-12-11 | 49 | 1.48 | | 2026-12-26 | 211 | 5.76 |
| 2026-12-12 | 30 | 0.91 | | 2026-12-27 | 242 | 10.09 |
| 2026-12-13 | 56 | 1.63 | | 2026-12-28 | 42 | 7.49 |
| 2026-12-14 | 53 | 1.62 | | 2026-12-29 (partial) | 31 | 8.88 |

## The cap number and its arithmetic

- Current compressed footprint (census): **108.23 GiB** (116,212,545,763 B, 3,128 rolls).
- Recent growth: roll-stamp days Dec 22-28 banked 52.79 GiB of compressed tape in 7 days, an average of **7.54 GiB/day**. (The trend is rising; the most recent week is the honest predictor.)
- Window to cover: Dec 29, 2026 through the Jan 20, 2027 reads = **22 days**.
- Growth margin: 22 x 7.54 = **165.9 GiB**.
- **Cap = 108.23 + 166.77 = 275 GiB = 295,279,001,600 bytes** (the round cap leaves a margin of 179,066,455,837 B over the census footprint, about 22.1 days at the recent rate).

The cap is deliberately sized so it binds growth right around the Jan 20 reads instead of forcing an immediate cut into banked history. It is a single number in one place (`TAPE_CAP_BYTES` in `tape_retention_cap.py`); Luc can tighten it when he sees it, and the step re-reads it on every run.

## Mechanism

- New companion module: `~/workspace/beezy/bestbook-witness-rs/tape_retention_cap.py`. It can also run standalone (`--wait-lock SEC` retries the sweep lock).
- `tape_compress_sweep.py` now calls it at the end of every clean sweep run (both the full run and the no-candidates idle path, which includes the supervisor's per-roll `--one` runs), while the sweep still holds its flock, so retention can never race a compression.
- The step sums canonical compressed rolls (`bestbook_books.jsonl.<stamp>.jsonl.gz`) across both stores. If the total is over the cap, it deletes oldest-first by roll stamp across both stores until under the cap.
- Never deleted: uncompressed rolls; the live file; a compressed roll whose raw `.jsonl` twin still exists (the sweep retires the raw only after byte-for-byte verification, so a surviving twin means not verified); `.truncated-*` asides and `.part` files; the newest compressed roll in each store; any roll modified in the last 15 minutes; anything outside the two stores.
- Fail closed: the manifest must open for append before any deletion; each deletion record is written and fsynced before the file is unlinked; the first failure stops the run with a `RETENTION_FAIL` line in `supervisor.log`. Retention outcomes (`RETENTION_OK`, `RETENTION_DELETE`, `RETENTION_DONE`, `RETENTION_FAIL`) are logged on every pass, never silent.
- Manifest: `~/workspace/beezy/bestbook-witness-rs/live/tape_retention_manifest.jsonl` (one JSON record per run and per deletion: path, bytes, roll stamp, covered-from stamp, deleted-at, totals before and after).

## First application

Ran Dec 29, 2026, 05:46:12Z, standalone under the sweep lock, then verified again through the sweep itself at 05:46:21Z (`SWEEP_IDLE` then `RETENTION_OK`).

- Combined compressed total at application: **116,396,592,328 B (108.40 GiB), 3,129 rolls**. This is slightly above the census figure because the sweep finished the in-flight 20261229T054410Z roll in between (raw 2,174,354,357 B to a verified ~184 MB .gz).
- Cap: 295,279,001,600 B (275 GiB).
- **Result: deleted nothing. The total is already under the cap**, with about 166.6 GiB of headroom, roughly 22 days at the recent growth rate. The first deletions under this rule are expected around the Jan 20 reads if growth holds at the recent rate, and they will take the November 30 rolls first.

## What this does not change

- The Dec 27 compression rules stand unchanged: compress within one sweep cycle, verified before raw removal, compression failure is a surfaced alert, any single uncompressed roll over 10 GB or uncompressed total over 15 GB is a same-day incident, and `df` is never the headroom check.
- This rule governs only the two BestBook tape stores. Other stores (for example the all-league books bank, whose Dec 6-9 segment loss Luc ruled expected retention on Dec 26) are out of scope.
