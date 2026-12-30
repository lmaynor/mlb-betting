# OPS-223 Service-Level Stop Rehearsal, Dec 30, 2026 (gate 44)

## Outcome

The OPS-223 QUOTES_STOP guard (stop instant 2027-01-17T23:59Z) now passes a
non-sending, service-level rehearsal, not only the Dec 27 unit/send-boundary
tests. Every case below ran the full service stack exactly as `runner.main()`
assembles it, driven through the runner's own event entry
(`ParticipationRunner.handle_event`), with an injected clock and a stubbed
transport. No venue contact of any kind; no credentials loaded; all state
under temp dirs. **Gate 44 can now be called proven at the service level.**

No defect in the stop enforcement was exposed, so no code fix was needed and
no frozen term, file, or live behavior changed. The only new code is the
rehearsal itself (two test files, below).

## What "service-level" means here

Each rehearsal phase is a separate OS process (a supervised service start)
running `tests/stop_rehearsal_driver.py`, which mirrors `main()`'s
construction order and wiring:

1. `manifest.verify()` first (main's step 1; it passes on the live tree).
2. `Journal` opened on a state dir that persists across phases (the durable
   state a systemd restart inherits).
3. The frozen `Engine` receives `QuotesStopTransportGuard(stub, clock=fake)`
   — the guard around the transport, as in `main()` — while the
   `ParticipationRunner` receives the raw transport, also as in `main()`
   (it only reads `last_429` from it).
4. RFQs arrive through `handle_event("rfq_created", ...)`, the same call the
   websocket main loop makes; tape and ESPN snapshot are built fresh for
   each phase's injected now (legs 0.5 s old, games 30 min out, snapshot
   fetched at now), so each RFQ is otherwise eligible and decides QUOTE.
5. The stub transport appends every call to a durable venue log; "the venue
   saw it" means exactly "a send_quote line exists in that log".

In production, the engine, runner, and guard clocks are all the same
`time.time`; the rehearsal injects one fake clock into all three seams,
which is the service's own configuration with time shifted. The websocket
ingest thread and the credential load are the only `main()` components not
exercised; neither can run without venue contact, and neither contains any
part of the stop: the guard is constructed in `main()` before the stream
starts and wraps the only transport the Engine ever sees (proven by the
enumeration case below).

## Cases and outcomes

| # | Case | Setup | Result |
|---|------|-------|--------|
| 1 | Just before the stop | Fresh process, fresh journal, clock = stop − 1 s | PASS. Decision QUOTE, quote ACKED, exactly 1 send reached the stub. The harness is not refusal-only. |
| 2 | Pre-stop send (campaign A1) | Fresh process, shared campaign journal, clock = stop − 120 s | PASS. QUOTE, ACKED, venue sends = 1. |
| 3 | **At the stop, after a supervised restart (A2)** | **New process over A1's journal**, clock = stop exactly | PASS. Decision QUOTE, quote **SEND_UNCERTAIN**, sends_paused set, venue sends still 1. SEND_UNCERTAIN is the proof of mechanism: the freshly constructed guard raised at the send boundary in a process whose only inheritance was the durable journal. The stop was re-derived at startup from the code constant, not held in memory. |
| 4 | Post-stop under carried state (A3) | New process over the same journal, clock = stop + 3600 s | PASS (no transmission). Decision ABSTAIN / REJ_CONCURRENT_CAP, venue sends still 1. Honest mechanism note: this RFQ was refused two layers before the guard, because A1's acked quote and A2's uncertain quote still stand reserved against the concurrent cap (the harness runs no tick/reconcile machinery to clear them). The guard-layer attribution for a post-stop restart is carried by cases 3 and 5. |
| 5 | Post-stop, fresh journal (guard attribution) | New process, fresh journal, clock = stop + 3600 s | PASS. Decision QUOTE, quote **SEND_UNCERTAIN**, venue sends = 0. With no carried pause or reservation, the guard itself is the refusing layer. |
| 6 | Running service crosses the stop | ONE process; clock starts at stop − 120 s, then advances to stop + 60 s; tape/snapshot refreshed in place | PASS. Step 1: QUOTE, ACKED, sends = 1. Step 2 (same process): QUOTE, **SEND_UNCERTAIN**, sends still 1. The guard re-reads the clock at every send; the stop is not a startup-only check. |
| 7 | Post-stop cancel pass-through (A4) | New process over the campaign journal, clock = stop + 7200 s, shutdown cancel sweep (`cancel_all_resting`) | PASS. A1's pre-stop quote was deleted through the guard after the stop (venue delete log gains `vq-rh-a1-0`, cancelled = 1); venue sends still 1. The stop blocks new transmissions only; pre-stop quotes keep their cancel path. |
| 8 | Send-path enumeration | Source scan of the 16 control-service modules | PASS. `main()`'s body contains `transport=QuotesStopTransportGuard(transport)`. `.send_quote(` call sites exist only in engine.py (the Engine's transport call) and runner.py (the guard's pass-through); the venue POST `/communications/quotes` exists only in kalshi_transport.py (the wrapped transport's own send); `ttl_watchdog.py` contains no `send_quote` at all. Every path that could produce a quote in this service passes through the guard `main()` installs. S1/S2 have their own services and their own guards and are out of scope here. |

Full suite on the rehearsal tree: **535 passed** (530 baseline at HEAD
7c2e348 + the 5 new rehearsal tests). The Dec 27 unit tests
(`tests/test_control_quotes_stop.py`) still pass unchanged.

## What was not touched

- The live `ops-223-runner` service: never restarted, reconfigured, or sent
  anything. It remains active on its live code; the rehearsal ran in a
  separate git worktree (`~/workspace/beezy/ops223-stop-rehearsal-wt`) at
  the same HEAD the live checkout runs (7c2e348, package tree clean).
- The frozen six, runner.py, the $60 envelope, and every frozen term:
  unchanged. The manifest still verifies.
- OPS-223's accounting and journal: the rehearsal used temp-dir journals
  only.

## Records

- Code: `tests/stop_rehearsal_driver.py` +
  `tests/test_control_stop_rehearsal.py`, built with agy as code hand from
  a parent brief, reviewed and re-run by the parent lane; committed locally
  on branch `beezy-ops/ops-223-stop-rehearsal` at 1522cb1. The branch is
  NOT pushed: its parent chain (HEAD 7c2e348 and the Dec 28–29 S2 chain
  beneath it) is not on the remote (verified: `GET /git/commits/7c2e348`
  returns 404) and that chain is already recorded as not recreatable
  parent-first from this clone, so pushing this branch would mean
  uploading the whole unrelated chain. The local branch is the record,
  per the connector's mismatch rule.
- This report and the OPS-223 registry step note pushed to
  `beezy-ops/reference-docs-2026-12-27` under `beezy-docs/`, read-back
  verified.
- Astra ruling answered: `astra-rulings/2026-12-30-rfq-launch-ASTRA-RULING.md`,
  disagreement (c). The Jan 20 `--as-of` pin from the same ruling is a
  separate read-side item and is not part of this rehearsal.
