# OPS-223 Stop Amendment, Dec 27, 2026

## Outcome

The frozen OPS-223 control now refuses, in its own code, to transmit any quote
at or after its frozen stop instant, 2027-01-17T23:59Z. Before this amendment
the stop existed only as frozen text: the gate map (row 44) found no stop
anywhere in the control's send path, while S1 and S2 both enforce theirs in
code. Luc chose the code amendment over an operational stop on Dec 27, 2026,
22:00 CT. The change is built, tested, re-frozen, pushed, and deployed live;
the runner is armed and journaling normally under the new code.

## What changed

One file of code, runner.py, which is not one of the frozen six. It gains:

- `QUOTES_STOP_UTC = "2027-01-17T23:59Z"` and `QUOTES_STOP_TS`, the frozen
  term as a code constant, mirroring s1_config.py's `QUOTES_STOP_TS`.
- `QuotesStopTransportGuard`, a transport wrapper mirroring S1's
  `S1TransportGuard` and S2's `S2TransportGuard`. It re-reads the clock
  immediately before the venue call; at or after the stop it raises
  `ControlQuotesStopped` and the venue never sees the quote. The frozen
  Engine treats a send exception as SEND_UNCERTAIN and pauses sends, so the
  failure mode is closed and visible in the journal, not silent. Because the
  guard is constructed in `main()` on every start, the stop holds regardless
  of service restarts, including guard-initiated ones.
- `main()` now hands the Engine the guarded transport. `ParticipationRunner`
  keeps the raw transport, which it only reads `last_429` from; the guard
  also passes `last_429` through.

Deletes and confirms pass through the guard untouched: the stop blocks new
transmissions only, and a quote sent before the stop still needs its cancel
and confirm paths after it.

All six frozen files (candidate.py, journal.py, risk.py, engine.py,
settlement.py, manifest.py) are byte-identical to the Dec 26 amended freeze,
verified by git diff and by the re-frozen manifest's file hashes. No term,
cap, band, window, or TTL changed; the stop instant is exactly the frozen
term.

## Proof

Named test: `tests/test_control_quotes_stop.py`, three tests.

- The guard transmits one second before the stop and raises
  `ControlQuotesStopped` at the exact stop instant; the wrapped transport
  records exactly one send. Delete and confirm pass through after the stop.
- Through the real frozen Engine, armed with the guarded transport: a
  decision at one hour before the stop transmits (quote SENT/ACKED); the
  same shape of decision at one hour after the stop reaches the send
  boundary and is refused: the wrapped venue records no new send, the quote
  lands SEND_UNCERTAIN, and sends pause.
- Control case: the identical post-stop decision through an unguarded armed
  Engine does transmit, proving the refusal above is the stop working and
  not the decision failing for another reason.

The test file fails on the pre-fix code (collection ImportError: the stop
symbols do not exist in the old runner.py) and passes after the change.
Full suite: 413 passed, against a pre-change baseline of 410 passed run the
same evening.

## Re-freeze

Following the Dec 26 amendment pattern exactly (code commit first, then a
separate manifest re-freeze commit recording it):

- Code commit 34a71d4, "OPS-223 Amendment 2026-12-27 (Luc-authorized):
  Jan 17 quote stop enforced at the control's send boundary (gate-map
  row 44)".
- Re-freeze commit 7dad731. New manifest_hash
  add39db7aec181c6b2d0ae6849a16f11a80242bcea9a2365d23129be7b400140;
  git_head_at_freeze 34a71d4; `manifest.py verify` returns MANIFEST OK.
  Prior hashes preserved in the launch record and in git history:
  original 1ecf0673c71a56950f2bcffe08cc656dc5d2be8b5dc94097f05af7fdf4116f89,
  Dec 26 amendment 41ca61c34adb9c6aba7674140f3e75791b1b12a26c047003e736ff513ed6a50c.

Both commits were pushed to beezy-ops/ops-223-mak02-nearfair-participation-live
through the Git Data API route; every recreated blob, tree, and commit SHA
matched the local object exactly, and the remote ref reads back at 7dad731,
identical to the local tip. No PR opened, nothing merged to main.

## Deployment, verified live

ops-223-runner was restarted on the new code. The new process (MainPID
20196) logged its startup at 2026-12-28T04:12:19Z with mode=armed,
manifest=OK, env=production. The journal shows normal pre-stop operation
after the restart: 447,514 decisions before the restart, decisions
advancing after it (a post-restart decision journaled at 04:14:44Z), kill
switch untripped, quotes_sent 0 as throughout the campaign. The 5-minute
health guard was left as is; it restarts the service only if it dies, and
the stop now holds inside the code it restarts.

## Flagged remainder: the Jan 20 read's window

Reported, not changed, per the amendment's scope. The final read
(final_read.py, `build_final_read`) takes an `as_of` argument and, when it
is not supplied, sets the window end to the moment the read is run:
`end_ts = time.time() if as_of is None else float(as_of)` (final_read.py,
build_final_read). The CLI exposes the same default through `--as-of`.
Nothing in the read caps its window at the Jan 17 stop or at any other
fixed instant. Consequences: a read run on Jan 20 without an explicit
`--as-of` would include, in its window and its decision and quote
accounting, any journal rows written after the stop. After this amendment
the control cannot create post-stop quotes, so the practical exposure is
post-stop decisions and skips rather than quotes, but the read's window is
still "now", not the frozen campaign period. Capping it (for example,
running the Jan 20 read with `--as-of` set to the stop, or to Jan 20,
2027 23:59Z as the launch text names the final read) is a separate
read-side decision and change, left for Luc.

## Records

- Dated amendment appended to OPS-223-LAUNCH-2026-12-23.md (freeze text
  and both earlier sections untouched).
- Step note appended to the OPS-223 row in WORKSTREAMS.md.
- This report, the updated launch record, and the updated registry are
  pushed to beezy-ops/reference-docs-2026-12-27 under beezy-docs/.
