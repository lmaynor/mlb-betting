# S2 no-quote trace: why OPS-226 has never fired an RFQ quote

Dec 27, 2026. Diagnosis only; nothing was changed, no quote was submitted.
Sources: S2 journal and funnel (~/workspace/beezy/mak02-participation-s2/),
OPS-223 control journal and funnel (~/workspace/beezy/mak02-participation/),
deployed code in beezy-ops/mak02-participation (s2_decide.py, s2_engine.py,
s2_runner.py, s2_config.py, engine.py, candidate.py, runner.py).

## The answer in one paragraph

S2 has actually decided to quote 15 times. Every one of the 15 died at the
same step: the send-boundary freshness guard, in the runner's own process,
before the venue was ever contacted. The guard allows at most 250 ms between
the moment the pricing snapshot is assembled and the moment the quote is
transmitted (SNAPSHOT_TO_TRANSMISSION_MAX_MS = 250.0, s2_config.py:46). The
runner's own decision-to-send path (decision, caps reservation, and four or
more writes into a 425 MB SQLite journal, under a lock, on a shared 1.5-CPU
VM) takes 289 ms on its fastest observed run and up to 2.2 s on the Dec 27
survivors, so the guard's bound sits below the pipeline's own latency floor:
no quote this system produces can pass it. The transport was never invoked
once since launch: zero send attempts, zero venue errors, zero venue quote
IDs in the journal. This is not the Dec 26 wiring defect (that one fed the
guard the RFQ receipt time and produced 259 s to 2,024 s readings; it was
fixed, and Dec 27 readings are the true assembly-to-send latency). It is the
bound itself, inherited unchanged from the frozen OPS-223 candidate config
(candidate.py:91, also 250.0), measured against a pipeline that cannot run
that fast. The S2 preregistration requires a send-boundary freshness
re-check but never names 250 ms; the number is a code constant, not a term
Luc froze.

## 1. Funnel accounting (S2 journal decisions, America/Chicago days)

Counts verified: the two days sum to 304,874, exactly the journal's decision
event count. The recorded reason is the first gate that killed each decision
in the actual code path: the runner handler's leg stage first (leg build,
then book count when the build is incomplete), then decide_s2's shape,
structure, timing, staleness, band, fee, cap, and bridge gates, then QUOTE,
then the engine's ledger reservation, then the send-boundary guard.

### Dec 26, 2026 (launch day; S2 live from 13:38 CT). Total 124,389

| Reason | Count | Share |
| --- | ---: | ---: |
| S2_LEG_BUILD_FAILED | 85,366 | 68.6% |
| S2_ABSTAIN_BOOK_COUNT | 33,389 | 26.8% |
| S2_ABSTAIN_TIMING | 3,031 | 2.4% |
| S2_ABSTAIN_QUANTITY_OUT_OF_RANGE | 1,769 | 1.4% |
| S2_ABSTAIN_SAME_GAME | 787 | 0.6% |
| S2_ABSTAIN_SLATE | 13 | 0.01% |
| S2_ABSTAIN_STALE_INPUT | 12 | 0.01% |
| S2_ABSTAIN_PER_QUOTE_CAP | 9 | 0.007% |
| S2_ABSTAIN_OUT_OF_BAND | 7 | 0.006% |
| ABSTAIN_COMPONENT_BRIDGE | 3 | 0.002% |
| QUOTE (all 3 freshness-aborted at send) | 3 | 0.002% |

### Dec 27, 2026 (through 19:08 CT). Total 180,485

| Reason | Count | Share |
| --- | ---: | ---: |
| S2_LEG_BUILD_FAILED | 98,961 | 54.8% |
| S2_ABSTAIN_BOOK_COUNT | 57,346 | 31.8% |
| S2_ABSTAIN_STALE_INPUT | 18,390 | 10.2% |
| S2_ABSTAIN_TIMING | 3,251 | 1.8% |
| S2_ABSTAIN_QUANTITY_OUT_OF_RANGE | 1,483 | 0.8% |
| S2_ABSTAIN_OUT_OF_BAND | 586 | 0.3% |
| S2_ABSTAIN_SAME_GAME | 266 | 0.1% |
| ABSTAIN_COMPONENT_BRIDGE | 144 | 0.08% |
| S2_ABSTAIN_PER_QUOTE_CAP | 23 | 0.01% |
| S2_ABSTAIN_QUANTITY_ONE | 23 | 0.01% |
| QUOTE (all 12 freshness-aborted at send) | 12 | 0.007% |

Top three killers, both days combined (304,874 decisions):
1. S2_LEG_BUILD_FAILED: 184,327 (60.5%). On Dec 27, 93,594 of its 98,961
   rows (94.6%) built zero legs at all; 5,550 built partial legs.
2. S2_ABSTAIN_BOOK_COUNT: 90,735 (29.8%). Fewer than 3 active books on at
   least one leg (includes the handler's pre-check on incomplete builds).
3. S2_ABSTAIN_STALE_INPUT: 18,402 (6.0%). A leg consensus input older than
   the 600 s bound (or future-stamped) at decision time.

Together the top three are 96.3% of all decisions. Note on the record: the
Dec 26 first-take fix report's "leg-build failure share fell to 25-32%" was
a 372-decision post-restart sample; the full-day journal, which is the
record, shows the leg stage (build + book count) taking 86.6% of Dec 27
decisions. The leg stage thins supply severely, but it is not what stands
between S2 and its first quote: 15 baskets cleared every gate in it.

## 2. The survivors: all 15 QUOTE decisions, traced end to end

Every basket that passed all evaluable gates (legs built, cross-game, NBA,
pregame, in the 10-840 min window, same slate, fresh legs, 3+ books per leg,
primary band, fee bound, per-quote cap, component bridge, ledger caps
reserved) produced a QUOTE decision and a persisted quote intent. All 15
then died at the same step: the send-boundary freshness check in
S2Engine.process_rfq (s2_engine.py), which compares a fresh clock read
against snapshot_ts and aborts before calling transport.send_quote when the
gap exceeds 250 ms. Quote construction completed; the ledger reservation
completed; the read-back, watchdog registration, and venue submission steps
were never reached (every quote row has venue_quote_id NULL, sent_ts NULL,
state "unsent"). The transport-level re-check in the send wrapper
(s2_engine.py:211) applies the same 250 ms bound and was likewise never
reached.

| # | RFQ (first 8) | Decision (UTC) | Games | Fair NO | Price | Snapshot latency | Decision-to-send |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: |
| 1 | e8827e1a | Dec 26 19:41:35 | CHA@ATL, MEM@LAC, TOR@ORL | 0.7031 | 0.70 | 259,399.54 ms | 605.41 ms |
| 2 | b08f77fb | Dec 26 20:08:37 | CHA@ATL, TOR@ORL | 0.6057 | 0.61 | 1,084,082.87 ms | 2,496.35 ms |
| 3 | ad436777 | Dec 26 20:24:46 | DET@CHI, PHX@DAL | 0.7290 | 0.71 | 2,023,840.54 ms | 1,565.90 ms |
| 4 | a5ada190 | Dec 27 08:59:03 | BKN@NYK, OKC@HOU, WAS@CLE | 0.8580 | 0.85 | 1,499.58 ms | 1,500.08 ms |
| 5 | 72d04c18 | Dec 27 08:59:09 | BKN@NYK, OKC@HOU, WAS@CLE | 0.8580 | 0.85 | 288.71 ms | 289.45 ms |
| 6 | 3f02e956 | Dec 27 09:15:59 | CHA@MIA, MEM@LAL, MIN@GSW | 0.8188 | 0.80 | 529.99 ms | 530.95 ms |
| 7 | 7628b5da | Dec 27 09:16:09 | CHA@MIA, MEM@LAL, MIN@GSW | 0.8188 | 0.80 | 412.32 ms | 412.88 ms |
| 8 | ce5f693e | Dec 27 11:43:43 | ATL@SAS, PHI@LAC, POR@DET | 0.7971 | 0.78 | 2,205.45 ms | 2,212.27 ms |
| 9 | 211f0eaf | Dec 27 15:58:29 | BKN@NYK, OKC@HOU | 0.7559 | 0.74 | 1,505.34 ms | 1,505.66 ms |
| 10 | b473724a | Dec 27 16:07:41 | BKN@NYK, OKC@HOU, WAS@CLE | 0.7063 | 0.69 | 632.42 ms | 636.60 ms |
| 11 | acf02f65 | Dec 27 17:06:14 | BKN@NYK, OKC@HOU | 0.8224 | 0.81 | 929.01 ms | 930.23 ms |
| 12 | 8aa025fc | Dec 27 17:06:48 | BKN@NYK, OKC@HOU | 0.8224 | 0.81 | 886.40 ms | 895.38 ms |
| 13 | a91701c6 | Dec 27 17:06:59 | BKN@NYK, OKC@HOU | 0.8224 | 0.81 | 1,009.49 ms | 1,022.48 ms |
| 14 | cdd54576 | Dec 27 17:24:20 | BKN@NYK, OKC@HOU | 0.6406 | 0.63 | 537.82 ms | 538.27 ms |
| 15 | 625b5edb | Dec 27 17:37:18 | BKN@NYK, OKC@HOU | 0.7522 | 0.74 | 478.71 ms | 479.31 ms |

Rows 1-3 ran on the pre-fix wiring (the guard was fed the RFQ receipt time
while the decision queue ran far behind; fixed Dec 26 evening, commit
history in OPS-226-FIRST-TAKE-FIX-2026-12-26.md). Rows 4-15 ran on the
fixed wiring: snapshot_ts is stamped at handler assembly (s2_runner.py:502),
and snapshot latency tracks decision-to-send latency to within a few ms,
which shows the time is spent inside the engine's own persisted-decision
path between the decision timestamp and the send check: the decide call,
the component-index rebuild from the journal, the ledger check-and-reserve,
and the journal writes (record_decision, register_component, event,
persist_intent). The fastest of the 12 (288.71 ms) still exceeds the 250 ms
bound. The leg-age half of the same guard would have passed every Dec 27
survivor (oldest constituent ages 217-599 s against the 600 s bound).

Journal event census since launch, whole journal: 304,874 decision events,
15 quote_intent, 15 quote_state, 15 s2_send_freshness_aborted, and zero
s2_send_freshness_ok, zero send attempts, zero venue errors. The quotes
table holds exactly these 15 rows, all state "unsent" with note
"send_freshness_aborted:snapshot_latency_<x>ms".

Near misses (failed exactly one late gate, both days): per-quote cap 32,
component bridge 147, out of band 593. None of them is the story; the 15
above passed those gates too.

## 3. The control's 8 (OPS-223, Dec 26)

The Dec 26 daily brief's 8 "genuine in-window candidates" are funnel rows
that were cross-game, consensus-covered, resolved quantity exactly 1, in
band, and first seen 10-30 min before tip. All 8, by ID, died one step
earlier than S2's survivors and at a different step: the control runner's
pre-decision filter, reason NO_ESPN_STATE (runner.py:1340). They never
reached candidate.decide and have no journal decision at all (the control
journal holds 445,903 decisions, every one ABSTAIN, and zero quote rows
all-time). The filter drops an RFQ when the runner has no ESPN state for
one of its games; the drop is recorded only as a debug log line and a
funnel eligibility entry, never as a journal decision, which is why the
brief could only surface them from the funnel.

| RFQ | First seen (UTC) | Band (hypothetical) | Fair NO |
| --- | --- | --- | ---: |
| 7b477153-19c5-449b-8282-e37646179a6d | Dec 26 17:36:02 | secondary | 0.9300 |
| 74ef5db1-d24c-43ff-8551-a2cec6594bc5 | Dec 26 17:36:04 | secondary | 0.9300 |
| bfab7193-f954-4331-92f7-4804074384c9 | Dec 26 17:36:15 | secondary | 0.9307 |
| 41768316-d5e7-44ee-bf15-9c2399143dbd | Dec 26 17:36:17 | secondary | 0.9307 |
| 7f63c33f-cf53-4372-b697-e82bf35ea335 | Dec 26 17:36:19 | secondary | 0.9307 |
| 05e170cc-ccc0-49e6-9705-af7bc2821ca0 | Dec 26 17:36:21 | secondary | 0.9307 |
| 9e4e5b1f-9d56-492f-aa00-4c5082721f45 | Dec 26 23:32:04 | secondary | 0.9723 |
| 2ab03b01-f923-4bfe-bf0f-9368da160273 | Dec 26 23:37:28 | secondary | 0.9222 |

All 8 carry eligibility_json runner_filter result NO_ESPN_STATE, decision
fields empty. All 8 predate the Dec 26 evening control ESPN alias-fallback
fix (ab1c59c, first live proof Dec 27 03:14Z); whether that fix would have
saved these specific baskets is not provable from the records, because the
filter keeps no record of which game key failed lookup.

Do the two arms share the dying step? No. S2's survivors die at the
send-boundary snapshot-latency guard after a QUOTE decision; the control's
8 died at the runner filter before any decision. But the same wall stands
behind the control's filter: engine.py:188 applies the identical
snapshot-to-transmission check with the identical 250.0 ms default from the
frozen candidate config (candidate.py:91), and the control's own test
(test_runner.py:278) pins the abort note "snapshot_to_transmission_over_250ms".
The control has simply never gotten a basket past its filter to test it:
0 QUOTE decisions in 445,903. If the filter is fixed first (the Neon-ranked
commence_map decoupling from the first-take ruling), the control's next
survivor meets the same 250 ms bound S2 is dying on.

## 4. The mundane killers, checked

- Send path exercised as deployed: the code path is real and was reached 15
  times (quote intent persisted, reservation made, freshness check run).
  The transport call itself has never been reached in production by either
  arm: no venue quote ID, no sent_ts, no ack, no venue error anywhere in
  either journal since launch.
- Kill switches and pause flags: none on. S2 journal meta table is empty
  (no kill key, no sends_paused key). runner_status.json at Dec 28 01:01Z:
  armed true, killed false, integrity_halted false, envelope not halted,
  CLV halt not tripped, quotes stop (Jan 17, 2027) not reached, and zero
  S2_QUOTES_STOPPED or S2_STOP_KILLED decisions in the record.
- Venue account: the Dec 26, 19:36Z production reconciliation ran complete
  through the authenticated client (all sections terminated cleanly, zero
  discrepancies): cash $405.47, portfolio $99.27. The account is funded and
  the production credentials work for reads. Create-quote has never been
  attempted against production, so venue-side permission to submit is
  unproven only in the narrow sense that it has never been tried; nothing
  in the records suggests a block. The Dec 25 demo probe proved the same
  code family's create-quote path end to end on the demo venue.
- Watchdog: the TTL watchdog only acts on venue quotes. None have ever
  existed, so it has had nothing to register or delete from either arm.

## 5. What is actually between S2 and its first quote, ranked

1. **The 250 ms snapshot-to-transmission bound vs the pipeline's own
   latency floor (289 ms best observed).** Killed 15 of 15 survivors, 100%
   of quotes that passed every gate. The bound is an inherited code
   constant (candidate.py:91, copied to s2_config.py:46); the S2
   preregistration mandates a send-boundary freshness re-check but does
   not name the number. Fixable in code (raise or redefine the bound,
   re-stamp the snapshot after the persisted-decision work, or bound the
   guard by leg age alone, which already has its own 600 s check that
   every Dec 27 survivor passed). Because the guard exists to stop quotes
   priced on stale snapshots, the replacement value or shape is Luc's
   decision; the defect description is complete and the fix is unapplied.
2. **Observability gap.** The aborts are journaled (quote note + event)
   but nothing surfaces them: runner_status.json carries no abort counter,
   the runner log never prints them, and the daily reporting kept asking
   about gates upstream while the quotes table held the answer. Pure
   logging/status gap; fixable in code with no decision needed. Noted, not
   applied (this lane is diagnosis-only).
3. **Leg-stage attrition (build + book count, 86.6% of Dec 27 decisions;
   94.6% of build failures build zero legs).** Real supply thinning, partly
   by design (refused PROT series, unquoted ladder strikes per the mapping
   work), but it is not the binding constraint on the first quote: 15
   baskets cleared it. Fixable in code as coverage work; not the headline.
4. **The control's NO_ESPN_STATE runner filter.** Killed the control's
   only 8 fully evaluable in-window baskets on Dec 26, silently (no
   journal decision). The Dec 26 alias fallback fixed one cause; the
   filter still drops without a decision record, and the design fix is the
   commence_map decoupling Neon ranked in the first-take ruling. Fixable
   in code; the decoupling is a design change under Luc's existing ruling
   framework. Behind it, the control faces item 1 unchanged.
5. **Venue side: nothing found.** No venue error, rejection, or permission
   signal exists in either arm's records, because no submission has ever
   been attempted.
