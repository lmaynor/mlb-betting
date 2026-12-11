# Recorder RFQ intake collapse — diagnosis (read-only)

Run Nov 27, 2026 (evening CT). Sources: the banked tape in GCS (production folders
2026-11-26 and 2026-11-27, all top-level chunks, 141,086 unique RFQ records), the
Nov 28 post-reboot chunks, the recorder and quoter code in `mlb-betting-combined`,
and the repo's own Kalshi mechanics research. Nothing was changed.

## Verdict

The recorder did not slow down, and its code did not change. Its intake fell off a
cliff at the exact minute of the 14:31:44Z restart on Nov 27, and every recorder
connection opened since then, including tonight's full VM reboot, has behaved the
same way: a snapshot of already-open RFQs in the first seconds, a few minutes of
real flow at most, then silence, while the tape chunks keep banking on cadence so
nothing looks broken. The quoter, running the same stream code, the same
subscription message, and the same venue address on a different API key, received
heavy live flow in the same minutes.

The best-fitting mechanism is on the venue's side of the recorder's subscription:
a fresh subscription made with the recorder's read-only key gets the connect-time
snapshot but does not keep the live broadcast. The one connection that ever held
the full feed was the long-lived one started Nov 26 at 14:50:52Z; it ran at full
rate for about 24 hours, and no replacement connection has ever regained what it
had. A compounding factor on our side is real and worth fixing second: the
recorder processes every RFQ serially inside its stream loop (full pricing plus
synchronous per-leg orderbook fetches, measured at ~1 second per RFQ on a good
day and ~6 seconds per RFQ in tonight's snapshot drain), where the quoter's
intake is a claim-and-queue that costs microseconds. That made the recorder a
metastable, minutes-behind consumer even when healthy, and it is why each
snapshot takes many minutes to drain. But processing speed alone does not
explain a step change at the restart minute, or 91% of post-collapse minutes
banking literally nothing.

Cheapest confirming test and smallest fix are at the bottom.

## Timing evidence (from the tape itself)

Run headers banked in the tape (all git dc41919, env production-readonly,
mode record, same feed):

- 2026-11-26 03:58:51Z (git 7a00c81, segment 1)
- 2026-11-26 14:50:52Z (segment 2)
- 2026-11-27 14:31:44Z, then further restarts 15:32:54Z, 19:41:00Z, 22:08:56Z

Unique RFQs banked per hour by venue creation stamp, Nov 27: every hour from
00:00Z through 13:00Z lands between ~3,500 and ~4,800 (00:00Z 3,907; 05:00Z 3,865;
09:00Z 4,314; 13:00Z 3,536). The 14:00Z hour totals 2,510, all of it before or at
the restart. After that: 15:00Z 450, 18:00Z 16, 19:00Z 299, 20:00Z 69, 22:00Z 271.
Per-minute detail around the break shows no decay beforehand: banked counts run
a steady ~60–85 per minute right up to 14:31Z, then the pattern changes character
in the restart minute itself. There is no pre-restart degradation to blame.

Healthy vs collapsed, same recorder, same day:

- Nov 27 00:00–14:31Z: 61,854 RFQs banked; **0 of 871 minutes banked nothing**;
  mean 71 per active minute.
- Nov 27 14:32–24:00Z: 1,548 RFQs banked; **515 of 568 minutes (91%) banked
  nothing**; the flow that remains arrives in isolated bursts.

Delivery lag (banked time minus venue creation stamp): even in the healthy era
the recorder ran behind — median 140s, p90 1,072s, max 1,457s. Post-collapse:
median 434s, p90 4,252s, max 10,978s (~3 hours). The venue's wire stamps are
also heavily batched: in one healthy hour, 3,805 of 4,200 consecutive distinct
creation stamps are ≤5ms apart (median gap 1ms), so this feed was never a clean
one-by-one live trickle for the recorder; it moved in machine batches that the
recorder only just kept up with.

Burst anatomy after the collapse (grouped by banked time):

- At each restart (14:31:45Z, 15:32:56Z, 19:41:02Z, and tonight 02:21:50Z) a dump
  of RFQs stamped within a sub-second window at the connect instant: 192, 146,
  113, and 110 RFQs respectively. Tonight's dump is fully checkable: 110 unique
  RFQs, ~109 distinct creators, varied sizes ($10 previews, $25, $50, $140,
  contract-sized), all in the cross-category collection, all stamped
  02:21:50.30–02:21:50.46Z, then banked over the following 662 seconds as the
  recorder chewed through them one at a time. Diverse creators with identical
  creation instants cannot be organic creation; this is the venue handing a new
  subscriber its currently-open backlog.
- Between dumps, the remaining bursts are aged backlogs, not live flow: e.g.
  banked 18:33:51Z with creation stamps spread over the prior 10,884s and median
  lag 10,905s; banked 21:44:00Z, stamps spread 4,051s, median lag 7,419s. These
  look like later snapshot or poll-page catch-ups of RFQs that had been open
  for hours.
- Zero duplicate RFQ ids across all restarts in two days of tape: no dump ever
  re-delivered an RFQ a previous run had already recorded.

One more timing fact: on Nov 27 the 14:31 process received its dump plus real
flow stamped up to about 14:39:07Z, roughly seven minutes of live delivery,
before its intake dried up. Tonight's process got the dump and nothing after.

## Code evidence

Both sides use the same class, `KalshiRFQStream`
(`mlb/execution/kalshi/rfq_client.py`), and the venue address is the same for
both production environments in `WS_URLS`: `wss://external-api-ws.kalshi.com/trade-api/ws/v2`
(demo is the only different host). On every connect, both send exactly:

```json
{"id": <n>, "cmd": "subscribe", "params": {"channels": ["communications"]}}
```

No market tickers, no interest list, no filter parameters, on either side. Both
sides also run the same REST backstop: `get_rfqs("open")` every 5 seconds
(`_RFQReads.get_rfqs`, whose pagination loop stops once 100 RFQs are collected,
so the poll only ever sees one 100-RFQ page). The recorder daemon is
`scripts/kalshi_rfq_daemon.py`; the quoter runner is
`scripts/kalshi_rfq_fill_test.py`. The daemon file differs between
mlb-betting-main and mlb-betting-combined only in tape bookkeeping (book
stamping, run header, day summary); the stream and subscription code is
identical, and the deployed recorder build (dc41919) matches the established
fact of same code and config across the fateful restart.

The differences that remain are exactly two:

1. **Identity.** The recorder authenticates with the production read-only key
   pair (env label `production-readonly`); the quoter with the production
   quoting key pair (env label `production-quotes`). Same URL, same account
   owner, different key pair and therefore a different venue-side registration.
2. **Per-message cost.** The recorder's stream dispatch awaits the full handler
   per message (`_dispatch` awaits `on_event`; the daemon's handler prices the
   RFQ and performs synchronous per-leg orderbook REST fetches in a thread
   before the next message is read). The quoter's `rfq_created` path is an
   inline claim plus heap push; only lifecycle events take the thread path.

Two code details let this failure stay invisible:

- `KalshiRFQStream._dispatch` ignores subscription acknowledgements entirely
  and only logs `error` frames; nothing anywhere verifies that a subscription
  is actually delivering. The reconnect logic resets its backoff the moment a
  connection opens, so a connected-but-starved subscription looks healthy
  forever.
- The daemon's watchdog raises only if the stream has never connected within
  120s. It logs `rfqs_seen` every 300s but nothing acts on it staying flat.
  (The on-host health monitor's behaviour tonight is the same story.)

## Venue behaviour, from the repo's own research

`~/workspace/beezy/kalshi-rfq-mechanics-2026-11-10.md` (researched against
docs.kalshi.com, RFQ guide updated 2026-11-03): "The RFQ is broadcast to all
makers"; `rfq_created` and `rfq_deleted` go to **all subscribers** of the
authenticated `communications` channel; any authenticated member can subscribe;
no market-interest gating and no per-connection sharding is documented. The
OpenAPI spec is **not** vendored anywhere in the repo — code comments reference
docs.kalshi.com/openapi.yaml as consulted online (most recently 2026-11-27 for
the `user_filter=self` question) — and nothing in the repo describes the venue
reserving live delivery for one registration per key or account. So the
documented model says the recorder's subscription should work; the observed
behaviour says the venue's actual routing has a per-registration memory the
docs do not mention. That gap is precisely what the probe below is for.

## Ranked mechanisms

1. **Venue-side subscription routing bound to the recorder key's first
   registration (top).** A fresh subscription under the recorder's read-only
   key receives the open-RFQ snapshot, and at most a few minutes of live
   events, because live routing for that key still belongs to the registration
   made by the Nov 26 14:50:52Z connection, which died at the 14:31:44Z
   restart. Fits: the cliff at the restart minute with zero pre-decay; 5 of 5
   replacement connections (four restarts on Nov 27 plus tonight's full VM
   reboot) showing the identical dump-then-starved shape; dumps containing
   only never-before-seen RFQs; the quoter's different key receiving full live
   flow in the same minutes on identical code. Soft spot: the recorder stayed
   healthy for ~20 hours while the quoter was also live (Nov 26 evening into
   Nov 27), which a naive one-subscription-per-account rule would not allow —
   but the per-key form of the mechanism is untouched by that, and whether the
   dev-VM quoter stream was even connected for much of that window is
   unverified (the VM rebooted repeatedly on Nov 26).
2. **Slow-consumer starvation (compounding, probably not primary).** The
   recorder's serial ~1–6s per-RFQ processing against a ~72/min batched feed
   kept it minutes behind even when healthy; if the venue sheds live delivery
   to a connection whose receive window stays shut, a restart's instant
   ~370-item snapshot backlog could tip a fresh connection into shed state
   within minutes, after which only snapshots and poll pages land. Fits the
   measured processing rates, the deep healthy-era lags, the 11–35 minute
   dump drains, and Nov 27's ~7 minutes of post-connect flow before dry-up.
   Does not fit, alone: the healthy era's 0 empty minutes in 871 at the same
   processing speed, and a step change at the restart minute rather than a
   decay.
3. **REST poll first-page trap (contributing only).** With the stream starved,
   the 5-second poll's single 100-RFQ page is the only remaining intake, and
   it surfaces aged open RFQs in small batches — the likely source of the
   hours-old backlog bursts. It cannot be the primary mechanism: the same poll
   runs in the quoter and coexisted with ~4,300 RFQs/hour in the healthy era,
   and it does not produce connect-instant dumps stamped at the connect second.
4. **A venue change at 14:31Z unrelated to the restart.** Weakened by the
   quoter's post-14:31Z connections (17:23Z, 23:48Z) receiving full flow on the
   same channel and URL, and by the absence of any pre-restart decay. In its
   per-key form it is indistinguishable from mechanism 1 and is tested the
   same way.
5. **A recorder code or config change at the restart.** Excluded: same git sha
   (dc41919) and identical config across the restart (established), and the
   stream/subscription code is byte-identical between the worktrees checked.

## Smallest fix for the top mechanism, and the cheapest test first

**Cheapest test (do this before changing anything; ~15 minutes, no service
changes):** run a throwaway probe on any other host using the repo's own
`KalshiRFQStream` with the **recorder's** production-readonly credentials and a
counting-only handler (no pricing, no REST calls), logging per-minute
`rfq_created` counts and stamps for ~15 minutes while the recorder stays up.
Two outcomes, each decisive:

- Probe gets the snapshot and then sustained live flow past the first few
  minutes → the key and the venue routing are fine at a fast consumer; the
  defect is the recorder's serial processing (mechanism 2), and the fix is to
  decouple intake from processing the way the quoter does (claim-and-queue in
  the stream handler, pricing in workers).
- Probe gets the snapshot and then silence, like every recorder restart →
  per-key routing (mechanism 1) is confirmed with the recorder host itself
  eliminated as a variable.

A parallel probe with the quoter's key pair is the control: it should show
sustained live flow in the same minutes, proving the venue was active.

**Smallest fix if mechanism 1 confirms:** issue a fresh production read-only
API key pair for the recorder and swap it into the recorder host's secrets — a
new venue-side registration identity, no code or config change. Verify by
intake over the following hour (expect a return to thousands of RFQs/hour and
near-zero empty minutes). If a fresh key also starves, the routing is bound at
account level, and the fallback is to source the tape from the connection that
provably holds live routing: have the quoter host's stream also write the raw
RFQ tape. Either way, the stream should gain a liveness check (no
`rfq_created` for N minutes on an active venue = treat the subscription as
dead and re-register loudly), because today nothing in the stack can see this
failure.
