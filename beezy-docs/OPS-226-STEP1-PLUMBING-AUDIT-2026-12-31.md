# OPS-226 Step 1: read-only plumbing & scorer audit (Dec 31 slate)

Lane: Step 1 of Neon ruling RUL-20261231-s2-readback-restart.md (Q4), executed
read-only against the live journal (URI mode=ro) while the arm ran. No live
state, configuration, T_fresh, anchors, split policy, or caps were touched.
Population: the settling measurement's Dec 31, 2026 20:00Z to Jan 1, 2027
01:00Z slate, 90,859 unique claimed RFQs (shed_stale 78,681; fast_abstained
8,279; evicted_deleted 3,395; decided 504).

## Bottom line

The two gate failures have different owners. Everything that arrived fresh
and died, died in our own queues: 90.7% of the steady-state shed aged past the
15s bound waiting to be screened (median wait about 20s), and effectively
100% of the screen-passing evictions waited a median 26s for an evaluation
that never ran, against a median venue lifetime of about 29s. Everything that
arrived already old was old before our receive stamp: the frames reach the
WS prefilter in tight, uniformly aged batches whose freshest frame is
typically about 12s old, which is the signature of venue-side distribution
lag, not host read starvation. The clock is not the problem: host-vs-Kalshi
offset measures about +0.8s (server ahead), not 15-20s. Both scorer defects
are diagnosed and fixed below; the corrected receipt-to-decision p95 is
298,854.5 ms (n=86, about 299 seconds: candidates typically reached the
pricing stage only after minutes of screen abstains and re-decisions, the
same queue starvation measured above) and the corrected venue_age at POST
p95 is 120.78 s (n=1).

## 1. Clock offset (hypothesis a: refuted)

The runner already measures and applies a server clock offset on every row:
all 90,859 claims in the window carry a clock_offset_s from the
ServerClockTracker (Date-header samples, kalshi_transport.py). 114 distinct
samples in the window: as recorded they average +0.31s (standard error
0.03s). The Date header is whole-second, so each sample floors the server's
time and reads low by half a second on average; the unbiased estimate is
therefore about +0.81s. The arrival floor corroborates it independently: the
fastest 1% of frames show raw (uncorrected) ages of -0.70s or lower, which is
only possible if the true offset is at least about +0.7s; with the offset at
+0.8s those frames' true transit delays are 0-0.1s, as expected for the
fastest websocket frames. Central estimate: offset = +0.8s, plus or minus
about 0.05s, inside the ruling's 100 ms bar for the estimate itself (single
samples carry the header's plus or minus 0.5s quantization). There is no
15-20s skew and no missing calibration. One immaterial bias does exist: as
applied, the correction averages +0.31s against a true +0.8s, so scored
arrival ages are understated by about 0.5s; the shed problem is marginally
worse than the gate read, not better.

## 2. Shed decomposition (hypothesis b: refuted for arrived-stale; the queue is ours)

ws_recv_ts is stamped in S2PrefilterWrapper at the websocket prefilter,
before enqueueing (s2_runner.py:348): it is the frame's entry point to the
host pipeline, upstream of the claim queue and all screening. Arrival age
below is (ws_recv_ts - created_ts) + clock_offset_s; dwell is outcome stamp
minus ws_recv_ts.

Root-cause table, all 78,681 shed_stale rows (100% accounted):

| Mechanism | Rows | Share | Evidence |
|---|---|---|---|
| Arrived already stale, 15-45s old at the receive stamp (venue-side distribution lag) | 31,447 | 40.0% | Shed almost immediately (dwell p50 0.02s). Only 10.5% fall in >=50 claims/s burst seconds and 0% within 10s after a runner start, so these are not connect snapshots or redeliveries. |
| Arrived fresh (<=15s), aged past T_fresh waiting in the intake claim queue | 28,794 | 36.6% | Arrival age p50 6.1s; dwell p50 19.5s (p75 30.2s); age at shed crosses 15s in queue. Includes 2,360 boundary rows shed at an effective 14.8-15.0s (the shedder's clock runs about 0.2s ahead of the outcome stamp). |
| Arrived already stale, >45s old (venue-side lag tail, to 330s) | 14,556 | 18.5% | Dwell p50 0.04s; arrival ages p50 70.6s, p95 145s. |
| Restart-stranded claims reconciled as shed | 3,884 | 4.9% | Dwell 390-420s across the night's kill/restart gap; expected residue of the restarts, not a freshness mechanism. |

The gate's steady-state population (arrived <=15s, shed: 31,737) decomposes
as 28,794 aged out in queue (90.7%) and 2,943 restart-stranded (9.3%): the
steady-state shed failure is entirely host-side queue dwell.

Why the arrived-stale mass is venue-side, not hypothesis (b)'s unread socket
buffer: frames received in the same second form tight batches (933 batches
of >=20 frames; none has an internal age spread over 15s) whose FRESHEST
frame is typically about 12s old (batch minimum age p50 11.99s, batch
maximum p50 12.8s). A host that left frames unread for 15-30s would drain
batches containing frames created moments before the drain (age near 0);
across 933 batches that essentially never happens. Arrival age also
anti-correlates with arrival rate (p50 age 53s at 1-2 claims/s vs 1.7s above
100 claims/s), the opposite of loop starvation, and the age distribution is
a smooth continuum from 0 (5.2% of frames arrive under 0.25s, proving the
read path can stamp near-instantly) to 330s, not the bimodal shape a stall
produces. The delay sits before the receive stamp, on the venue's side of
the socket: Kalshi RFQs become visible to this maker seconds to minutes
after created_ts. This is the ruling's genuine-upstream-lag branch (Step 2c)
for the arrived-stale population specifically. Residual honesty note: these
fields cannot distinguish the venue's distribution pipeline from a
venue-side websocket flush cadence; both are venue-side, neither is fixable
by host intake work, and the measurement that would separate them (a
socket-read timestamp independent of the venue's own delivery) does not
exist on the host.

## 3. Eviction decomposition: evaluation starvation under newest-first service

All 3,395 evicted_deleted rows (gate population: the 3,317 that arrived
fresh and passed screens) show eval_time exactly 0.000s: deletion is
discovered at evaluation pickup, so the evaluation never ran. The mechanism
is single and accounts for 100% of the gate population:

| Mechanism | Rows | Share | Evidence |
|---|---|---|---|
| Deleted at the venue while waiting for an evaluation worker (queue starvation) | 3,317 | 100% of gate pop. | Queue wait (eval_start - ws_recv) p50 26.1s, p25 15.4s, p95 47.3s; 96.5% waited >10s, 76.8% >15s, 36.1% >30s. Observed venue lifetime (deletion discovery - created) p50 28.9s: the wait consumed about 90% of the median lifetime. |

Where the queue time went: not into evaluation (decided rows take a median
2.5s receipt-to-outcome, of which queue wait is 1.5s at p50). It went into
dwell behind newer arrivals. The decided population's queue wait caps at
14.4s (p50 1.5s, p95 8.6s) while the evicted waited up to 192s: under the
intake's newest-first ordering, an item that is not picked up within about
15s of arrival is effectively never picked up while inflow continues, and
the venue deletes it in the meantime (the remaining 78 unrestricted evicted
rows arrived already stale and are the same mechanism one stage earlier).
Burned candidates: at the decided population's pricing rate (86 of 504 =
17.1%), the 3,317 starved evictions plausibly burned about 566 candidates
that would have reached pricing, in line with the ruling's ~500+ estimate;
had they been served at the decided population's p95 wait (8.6s), at least
three quarters of them (venue lifetime p25 20.8s) would have survived to a
decision.

## 4. Scorer and counter defects: diagnosed, fixed, verified

(a) Receipt-to-decision p95 scored n=0 because the scorer filtered
funnel_outcomes for pricing-stage reasons (QUOTE, S2_ABSTAIN_PER_QUOTE_CAP,
...), but an outcome row carries the RFQ's FINAL decision reason; in this
window the 504 decided outcomes carry only ESPN/FV/stop reasons (274
S2_ABSTAIN_ESPN_SNAPSHOT_STALE, 208 S2_ABSTAIN_FV_MISSING, 12 S2_STOP_KILLED,
10 other), never a pricing reason. The intersection is empty on every slate
by construction. The pricing population lives in the decisions table (the
Funnel Unblock pass's own source). Fix (shipped in this lane; offline, no
live state): the latency population is now the decisions table's distinct
pricing-reached RFQs, latency = first pricing decision ts minus the claim's
ws_recv_ts, plus a clearly labelled context line for all decided outcomes.
Re-scored on the Dec 31 slate: candidate receipt-to-decision n=86 (matching
the Funnel Unblock count), p95 = 298,854.5 ms (bar 500 ms: FAIL, on a real
measurement instead of a null);
context, all 504 decided outcomes receipt-to-outcome p95 = 12,973.6 ms.

(b) Venue_age at POST scored n=0 because the scorer scanned quote_state
event payloads for a SENT state, but the Q_SENT transition goes through
Journal.mark_sent, which emits a quote_sent event and no quote_state event
with that state (all 107 quote_state events in the window are
cancel_pending). Fix (shipped): transmitted sends are now read from
quote_sent events, mapped to RFQs through the quotes table, with venue age =
send ts - RFQ created_ts + clock offset. The canary population is kept
distinct, per ruling Q3: only transmitted quotes whose current state rests
in a venue-confirmed state (sent/acked/accepted/confirmed/executed) count
toward canary clearance; tonight's quote sits in cancel_pending and still
does not settle the canary. Re-scored: transmitted sends n=1, venue_age at
POST p95 = 120.78 s (bar 5.0s: FAIL; the single send's
decision-to-send alone was 113.6s per its freshness event, so this leg now
fails on a real measurement instead of a null). All other scorer outputs are
unchanged from the settling measurement (conservation [0,0,0], shed 0.7251,
eviction 0.8686, unblock 86, T_fresh trigger does not fire), and the overall
pass verdicts are unchanged: Accounting & Plumbing FAIL, Funnel Unblock
PASS, Canary Clearance FAIL.

Provenance of the re-score: the fixed scorer was run against the live
journal and printed its population, conservation, shed, and eviction lines
(identical to the settling measurement) before its decisions-table query
degenerated into a random-IO plan under live-writer contention (24 minutes
without completing). The remaining lines were produced by the scorer's own
code, unmodified except the state-directory path, against a consistent
snapshot copy of the journal (the window is closed history: unresolved
outcomes 0), with a NOT INDEXED plan hint on the decisions queries only;
the copy run reproduced every live-run line exactly and completed in
seconds. The shipped scorer file itself carries no plan hint; on a quiet
journal the default plan completes (the settling measurement's run did).

(c) Runner status quotes_sent counter: the post-decision block counted a
quote only if it was still resting in (sent, acked, send_uncertain) at that
moment, so tonight's transmitted-then-deleted quote (cancel_pending inside
the same pass) read 0. Fix, built and tested on the wedge-fix branch lineage
(journal.py gains Journal.transmitted_quote_ids(); s2_runner.py counts a
quote exactly once on transmission evidence - venue_quote_id/sent_ts set
atomically by mark_sent, or the send_uncertain state - seeded from the
journal at startup, and status_payload gains quotes_resting alongside
quotes_sent): new tests/test_s2_quotes_sent_counter.py (4 tests: breach-to-
cancel_pending counts sent=1/resting=0; verified quote counts 1/1; no-send
counts 0/0; restart seeding without double count). Proven green as a change
set on branch tip 303d3c3 in an isolated worktree, including the required
manifest re-freeze: full suite 702 passed / 2 skipped (698 baseline + 4 new;
the six affected files pass 82/82). NOT deployed: in the shared wedge
worktree the source edits are in place but the manifest there is owned by
the in-flight Step 0 lane, so the manifest re-freeze and the commit ride
with the next approved deploy, as the task specifies.

## 5. What this means for Step 2

Step 2b (host queue starvation) is proven for everything that arrived
fresh: the intake claim queue and the evaluation queue, both under
newest-first service, are the fixable surface, and they carry the entire
steady-state shed failure and the entire eviction failure. Step 2a (clock
calibration) is closed by measurement: no skew to calibrate. Step 2c
(genuine upstream lag) is the arrived-stale population's branch: 46,003 rows
(58.5% of shed) were already 15-330s old at the receive stamp, and per the
ruling that branch returns to Neon before any T_fresh discussion; the 0.0
fair-value count in the 15-45s band remains an artifact of shedding, exactly
as the ruling suspected. T_fresh was not touched.
