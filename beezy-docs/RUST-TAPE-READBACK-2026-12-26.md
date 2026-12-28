# Rust tape read-back for the INV-02 witness coverage checker (Dec 26, 2026)

Registry: OPS-231. Backlog: RUST-BACKLOG-2026-12-26.md item 2.
Built by agy (code hand) under coordinator brief; verified by the
coordinator with independent re-runs (unit tests, both proofs, code
read line by line against the Python). SHADOW ONLY: the live guard,
its cap, its thresholds, and its state files were not touched
(guard file mtime is still Dec 21, 2026).

## The plain version

The coverage checker was crying wolf. Its tape read is capped at
the live file plus 3 rolls because reading more in Python is slow,
and on Dec 26 the cap itself caused the trips: at 15:04 CT the read
reached back only to 20:42Z against a 20:35Z window start (7
minutes short), and at 17:05 CT to 22:44Z against 22:35Z (9 minutes
short). The tape was fine both times.

The Rust helper now does both of the checker's scans (the raw
stream scan and the tape scan) with no cap. Re-scoring the 17:05 CT
run with a complete read: the scan reaches back to 22:31Z, past the
22:35Z window start, and the verdict is a clean pass — 41 in-scope
raw prop events, every one covered by a tape row within 5 minutes,
zero missing. That Tier 2 page should never have fired.

## What was built

Project: `~/workspace/beezy/tape-readback-rs/`

- `src/main.rs` — the `tape-readback` CLI (serde_json + flate2
  MultiGzDecoder, so multi-member gzip rolls read whole, matching
  Python's gzip). Two subcommands mirroring the guard's two scans:
  - `raw-scan --lo --hi (--file|--gzfile)...` →
    `{"first": {event_key: first_recv_t}}`
  - `tape-scan --lo --hi --truncated 0|1 (--file|--gzfile)...` →
    `{"first": {...}, "covered": bool, "files_read": n,
    "earliest": t|null}`, with the guard's exact per-file
    early-stop rule (stop after the file whose rows reach the
    window start) and its exact covered rule.
- `glue/readback.py` — stdlib-only drop-in equivalents
  (`raw_prop_events_rs`, `tape_prop_events_rs`) with the same
  signatures and return shapes as the Python functions, plus a
  read-only `tape_chain()` wrapper for the harness.
- `BRIEF.md` (the build brief), `NOTES.md` (agy's build notes),
  `proof/prove.py` + `proof_a.json` + `proof_b.json` (the proof
  harness and its recorded outputs).

Guard logic, trip thresholds, scoping rules, and alert semantics
stay in Python, unchanged, exactly as the backlog specified. The
helper only replaces the two scans' reading machinery.

## Verification

Code: the coordinator read `main.rs` and `readback.py` against
`raw_prop_events()`, `tape_prop_events()`, and `_line_event()` in
the guard, including the bb_event key normalization, the game-line
market filter, the truthiness rules for `bb_event`, files_read
counting (only successfully opened files), and the covered rule
(`not truncated` when the chain is exhausted). Unit tests re-run
by the coordinator: 7 passed, 0 failed.

### Proof A — current window (Dec 27, ~03:57Z)

Same inputs to both implementations (raw: the guard's own
`files[-3:]` selection; tape: the capped live + 3-roll chain, and
separately the full 2,152-roll uncapped chain):

- Raw maps identical: 26 events, exact float equality.
- Tape results identical on the capped chain (covered=true,
  files_read=1, earliest=1798335099.752009, 0 in-window events —
  the witness was ~2h behind this window, so the tape genuinely
  had no rows in it).
- Rust on the full uncapped chain returned the identical result
  (early stop at the same first file).
- Derived verdicts identical: 26 scoped events, all 26 missing.
  That is tonight's real witness lag (INV-11's territory), not a
  read failure, and both implementations call it the same way.
- Caveat: a Python-vs-itself stability re-run at the end of the
  ~13-minute proof disagreed with its first run, because both the
  raw stream file and the tape file are being written continuously
  tonight and the inputs moved between runs. The head-to-head
  Python-vs-Rust comparisons were run back-to-back on the same
  captured inputs and were exactly equal; proof B below is on
  closed historical files and carries no such caveat.

### Proof B — the Dec 26, 17:05 CT false trip, re-scored

Reconstructed the run at now = 2026-12-26T23:00:00Z (raw window
[22:40Z, 22:55Z], tape window widened to [22:35Z, 23:00Z]):

- Capped chain as of that hour (the then-live file, now roll
  20261226T230513Z, + rolls 225914Z, 225359Z, 224822Z), Python:
  covered=**False**, files_read=4, earliest=**22:44:03Z** — the
  recorded trip said "earliest reachable row 22:44Z". The
  reconstruction reproduces the live failure to the minute.
- Uncapped chain (2,105 rolls available; scan early-stops after
  7 files): Python and Rust **identical** — covered=true,
  files_read=7, earliest=**22:31:31.606860Z**, 44 tape events.
- Raw side over the 8 segments spanning the window: Python and
  Rust identical, 43 events; widening the segment set did not
  move the map (coverage of the window is complete).
- The verdict the guard would have produced with a complete
  read, computed identically from both implementations:
  41 in-scope events, 2 out of scope (the 48-hour rule), missing
  = **[]** — a clean pass. The 17:05 CT Tier 2 PAGE was purely
  the read cap.

## Speed (capped Python vs Rust)

The box was heavily contended all night (parallel Rust lanes
building), so wall times are inflated for everything; CPU time is
the transferable measure and is given where it was measured.

- Single full roll (20261226T225914Z.jsonl.gz, read end to end,
  maps verified identical): Python **11.0 CPU-s** vs Rust
  **5.07 CPU-s** — **2.17x** on CPU. Of the Rust 5.07, ~3.4 CPU-s
  is gzip decompression alone (`gzip -dc` baseline), so the parse
  itself is ~4x cheaper; decompression is the floor. (A zlib-ng
  backend could shave more; not needed for the adoption call.)
- Proof B full window (7 rolls), wall under tonight's contention:
  Python uncapped 465.0s vs Rust uncapped 193.1s (2.4x in wall
  despite the contention); Python capped took 161.6s and still
  failed the read. On CPU basis the 7-roll read is ~77 CPU-s of
  Python vs ~36 CPU-s of Rust.
- Raw scan, proof B (8 segments), wall: Python 233.4s vs Rust
  143.7s.
- In guard terms: with the Rust helper the full 25-minute window
  read completes in well under the guard's run interval even at
  slate volume, and the cap (live + 3 rolls out of 2,100+) stops
  being a correctness input at all.

## Known divergences (all in malformed-data territory)

Reviewed and accepted for shadow purposes; none occur in the
recorded streams the proofs ran over (both proofs are exact):

- Lines Python's `json.loads` accepts but strict JSON rejects
  (NaN / Infinity literals) are skipped by Rust. If a tape row
  ever carried a NaN `t`, Python's `earliest` could be poisoned
  by it (NaN comparisons are all false); Rust skips the row.
  Arguably a Python bug, noted here because it is a real
  behavioral difference in a corrupt-data case.
- Invalid UTF-8 is replaced (U+FFFD) instead of dropped
  (Python `errors="ignore"`). Only matters inside a line that
  otherwise parses.
- Cases where Python would raise (non-numeric `recv_t`, truthy
  non-object `msg`, non-dict price items, unhashable `market`)
  are skipped by Rust instead of crashing the guard.
- Non-string `bb_event` values stringify as JSON, not Python
  `repr()` (real tape rows always carry string bb_events).

## The adoption decision (Luc's)

Two options, with the numbers above:

1. **Swap the live checker's two scan calls to the Rust-backed
   glue with the uncapped chain.** Guard logic, thresholds, and
   state untouched; the only change is which machinery reads the
   files and how much of the chain it may read. Removes the
   false-trip class entirely (the read can always reach the
   window start while ≥25 minutes of tape is retained) and cuts
   the checker's CPU roughly in half, so it stops competing with
   the witness for the same cores.
2. **Raise the Python cap** (the older open option, e.g. live +
   more rolls in `tape_file_chain`). Cheaper to do, but the read
   stays slow, the cap stays a correctness input, and at higher
   slate volume the same false trips come back.

Recommendation: option 1. The parity evidence is exact on both a
current window and the false-trip window itself, and option 2
leaves the known failure mode in place. Nothing was changed
live; the swap is a small, separately-reviewed edit to the
guard's two call sites when Luc gives the word.
