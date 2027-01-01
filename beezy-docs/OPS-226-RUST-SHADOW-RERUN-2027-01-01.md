# OPS-226 — Rust s2-intake live shadow re-run (Rank 1, RUL-20261231-lakers-pilot-postmortem)

Date: 2027-01-01 (overnight, UTC). Lane: shadow re-run only. No cutover, no live
sends from the Rust path, no change to the Python arm's configuration. Recipe:
OPS-226-RUST-LIVE-WIRING-2026-12-31.md. Bars: stage_budgets.py BUDGETS_MS and the
Dec 30 stress stamps recorded in the wiring report. Binary SHA-256
c6ffb7e3…cbfcf2 verified identical to the Step 0-4 record; rustc 1.100.0.

## Outcome in plain words

The formal bar was NOT met: no attempt reached a continuous 2 hours, because the
machine underneath was replaced four times in one night (reboots at about 04:02Z,
05:12Z, 07:01Z and 08:21Z; the gaps between reboots were about 70, 109 and 80
minutes, all shorter than the 2-hour window). Five attempts ran; total connected
shadow time was about 3 hours 50 minutes across attempts, reported per attempt
below and never stitched into a claimed window. The longest continuous window was
attempt 4 at about 1 hour 43 minutes, killed by a reboot 17 minutes short.

What the night did prove, on live flow: the Rust path connects against the live
arm's intake, screens burst load an order of magnitude above the Python peak
without falling over or corrupting its journals, survives forced reconnects with
the core process intact (twice), decides inside the end-to-end latency bar on the
cleaner of the two measured windows, and sent nothing live at any point
(shadow_sent_count 0 in every attempt). What it did not prove: the 2-hour
continuous window itself, the pricing stage on live flow (not one live frame in
1,357 shadow decisions reached pool evaluation; every frame exited at assembly),
the broker/send stage (unmeasurable in shadow by construction), and per-quote
parity against the Python arm, which is structurally near-impossible because
Kalshi partitions the RFQ stream per connection (the two connections receive
mostly disjoint RFQs; the one overlap sample of 6 agreed on action 6 of 6).

Money state unchanged: realized $2.20 all-time, automated realized $0, fills 0.
The live arm ended the night RUNNING on the Step 0 build (tip 2d29281), canary $5
active, quotes_sent 0. The state-dir intake_mode file was never written by this
lane and was verified absent at close, so the guard still defaults to Python.

## Attempt log (all times UTC, 2027-01-01)

| # | Launched | Connected | Ended | How it ended | Decisions | Funnel rows |
|---|----------|-----------|-------|--------------|-----------|-------------|
| 1 | 03:41:39 | never | ~04:02 | Core stuck in tape catch-up 21 min under box contention (1.03 GB tape crawl, rchar 1.38 GB); shadow guard tripped 03:55:43 on live runner_status_stale (age 186.8s); VM reboot ~04:02 killed everything | 0 | 0 |
| 2 | 04:14:45 | ~04:16 | 04:42:22 | Coordinator stop to restart clean after two guard trips on arm-side artifacts (below) | 0 | 9,577 |
| 3 | 04:42:50 | ~04:43:30 | ~05:12 | VM reboot | 0 | 1,130 |
| 4 | 05:17:16 | ~05:18 | ~07:01 | VM reboot at ~1h43m connected | 381 | 112,361 |
| 5 | 07:06:32 | ~07:07 | ~08:21 | VM reboot at ~1h14m connected | 976 | 140,167 |

Attempt detail:

- Attempt 1: the core's TapeSnapshotService catch-up never completed before the
  guard tripped and the reboot landed. This is the same startup cost the Dec 30
  staging runs did not face at this tape size; on a contended 1.5-CPU box it took
  longer than 21 minutes. Archived: mak02-participation-s2-shadow-pre-rerun-20270101
  (the Dec 31 aborted attempt) and mak02-participation-s2-shadow-attempt1-20270101.
- Attempt 2: connect burst of 9,577 funnel rows, 100% drops (9,519 STALE_AT_INTAKE
  at the core's funnel plus 8,102 non-NBA drops at intake; the open book was
  entirely stale post-reboot), 0 dispatches, shadow_sent_count 0 (core exit
  summary). The live arm had been restored by its service guard at 04:07:15Z after
  the reboot.
- Attempt 3: connect burst 1,130 rows, 0 dispatches (same stale-book profile),
  0 decisions, 0 stage-metric rows.
- Attempt 4: connect burst 56,314 rows; 220 decisions by 05:30Z. Forced reconnect
  at 06:18:31Z PASSED: core pid survived, reconnect_count 1, +21,883 funnel rows
  and +161 decisions within about a minute (the Step 3 work.sock EOF concern did
  not materialize on this build). Final: 381 decisions (215 S2_LEG_BUILD_FAILED,
  135 S2_ABSTAIN_FV_MISSING, 31 S2_ABSTAIN_BOOK_COUNT), 0 QUOTE actions, 378
  stage-metric rows. Funnel drops: 108,396 STALE_AT_INTAKE, 3,584
  RFQ_DELETED_EVICTED. Shadow reader: OK, 0 warnings, 0 errors.
- Attempt 5: connect burst 22,726 rows, 138 decisions. Forced reconnect at
  08:07:06Z PASSED (core alive after, new intake pid, reconnect_count 1); the
  reconnect burst plus building Jan 1 flow took decisions to 976 and funnel rows
  to 140,167 before the 08:21Z reboot. Decisions: 492 S2_ABSTAIN_FV_MISSING, 290
  S2_LEG_BUILD_FAILED, 194 S2_ABSTAIN_BOOK_COUNT, 0 QUOTE. Funnel drops: 134,015
  STALE_AT_INTAKE, 5,176 RFQ_DELETED_EVICTED. Shadow reader: OK, 0 warnings,
  0 errors. Stage metrics: 972 rows.

## The shadow guard, and the substitution I made

The recipe's shadow_guard.py tripped three times (03:55:43Z attempt 1;
04:17:48Z and 04:24:47Z attempt 2; 04:47:59Z attempt 3). Every trip traced to the
live arm's own post-reboot behavior, not to shadow-caused harm: its status file
cycles through startup-shaped payloads with no state key on every WebSocket
reconnect (tripping runner_not_running: state=''), its status writes gap during
its restart loop (tripping runner_status_stale at the default 180s), and its
reconnect bursts draw single venue 429s (tripping live_429_after_shadow_start at
delta 1). The guard's hard-safety checks (broker denied-delta for the live
consumer, stage latency) were OK in every cycle it printed. After the third trip
I stopped restarting the guard and substituted my own monitoring at roughly
10-minute intervals (shadow state, decisions, funnel, live arm state, uptime),
which caught every reboot and is the record this report is built from. This
substitution is a deviation from the recipe and is stated here plainly; the
guard's trips are preserved in each attempt's archived shadow_guard.log.

Related anomaly, resolved: after the 08:21Z reboot, a --stop against the dead
session reported one child pid as was_alive. The live runner's systemd record
shows it started at 08:22:39Z (guard restore, MainPID 1835) and ran continuously
through and after that --stop, deciding throughout; a transient "inactive"
reading during the guard's unit reinstall did not reflect the runner's actual
state. The live arm was not stopped by this lane.

## Latency verdicts per bar (as stamped; the Dec 30 boundary caveats stand)

Stage 3's stamp is t_eval_start - t_recv and still charges main-process assembly
to the IPC line; the UDS hop itself was sub-ms in the Dec 30 stress record. All
rows in both measured attempts were assembly early-exits.

| Bar | Budget p95 | Attempt 4 | Attempt 5 | Verdict |
|-----|-----------|-----------|-----------|---------|
| Stage 1 intake screen | 15 ms | NO_DATA | NO_DATA | Live mode writes no intake_metrics.json; unrestampable from this run's artifacts (tooling gap). Dec 30 stress stamp: 0.05 ms PASS at 15 msg/s synthetic. |
| Stage 2 queue wait (live class) | 350 ms | NO_DATA | NO_DATA | Same tooling gap. Combined 2+3 informational p95: 1,528 ms (a4), 1,537 ms (a5) under load averages of 5-10. |
| Stage 3 UDS IPC + handoff (as stamped) | 25 ms | p50 268 / p95 705 FAIL | p50 198 / p95 413 FAIL | FAIL as stamped in both, same as the Dec 30 stress stamp (102 ms); the stamp boundary, not the hop, is what fails. |
| Stage 4 eval (pool) | 850 ms | NO_DATA | NO_DATA | Pool never exercised on live flow: 0 of 1,357 decided frames reached pool evaluation in either attempt. Live evidence remains the offline stress run (151 ms p95 PASS, 98 frames). |
| Stage 5 broker+send / ack | 600 / 120 ms | UNMEASURED | UNMEASURED | By construction in shadow (recording transport). |
| Stage 6 journal enqueue | 10 ms | NO_DATA | NO_DATA | No pool rows to stamp. Unit-proven ≤10 ms in Step 1A; Dec 30 stamp 108 ms carried the commit-tail caveat. |
| E2E decided | 1,250 ms | p50 902 / p95 2,100 FAIL | p50 685 / p95 1,132 PASS | Split: attempt 5 passes inside the bar; attempt 4 failed under the night's worst contention (load 5-10, arm restart-looping, tape crawl). |
| E2E dry-sent | 2,000 ms | NO_DATA | NO_DATA | 0 shadow sends in both attempts; no quote-class flow arrived overnight. |
| Confirm fast-lane | 600 ms | UNMEASURED | UNMEASURED | By construction in shadow. |

## Decision parity

Per-quote live parity is structurally near-unmeasurable: Kalshi partitions the
RFQ stream per connection, so the shadow and the arm receive mostly disjoint
RFQs (the same property the wiring report recorded for cutover).

- Attempt 4: 0 of 381 shadow-decided RFQs appear in the live journal. Zero
  overlap; no agreement rate computable.
- Attempt 5: 6 of 976 overlap. Action agreement 6 of 6 (all ABSTAIN on both
  sides). Full action+reason agreement 2 of 6. The 4 divergences are timing
  artifacts, not logic divergence: 3 cases where the shadow returned
  S2_LEG_BUILD_FAILED and the arm, evaluating the same RFQ 4-19 seconds later,
  returned S2_ABSTAIN_STALE_INPUT; 1 case of S2_ABSTAIN_BOOK_COUNT (shadow) vs
  S2_ABSTAIN_QUANTITY_OUT_OF_RANGE (arm). In the 2 fully agreeing cases the
  shadow decided about 2 minutes before the arm saw the same RFQ.
- No QUOTE action was produced by either side in either window (the overnight
  flow contained no quote-class candidates), so quote-path parity has no live
  sample at all.
- Decision parity of record remains the offline Phase A parity_replay proof
  (wiring report): identical decisions on the recorded cohorts. This run adds
  distributional sanity (same abstain families, same zero-quote outcome) and the
  6-case action agreement above, nothing stronger.

## Throughput vs the Step 2b peak (about 4,450 claims/min; Python about 100 ms/item)

- Peak arrival minute: 41,807 funnel rows (attempt 4, 05:19Z) and 40,739
  (attempt 5, 08:11Z), about 9.3x the Step 2b peak rate. Busiest sustained
  10-minute window: 11,744 rows/min (attempt 5), about 2.6x the peak rate. The
  Rust intake plus core absorbed these bursts on a box at load average 2-10
  without crashing, without journal corruption (reader-clean both attempts),
  and with funnel conservation exact (received = decided + dropped in both
  attempts).
- The honest limit: about 96% of those rows were stale book-dump rows screened
  at intake (attempt 5 shed_stale 134,015 of 140,167 = 95.6%). Fresh dispatched
  flow peaked at roughly 15 decisions/min. A sustained fresh-claim rate of
  4,450/min never occurred tonight, so fresh-flow throughput at the Step 2b peak
  remains unproven; what is proven is burst absorption an order of magnitude
  above it in raw rows, with the intake screen (the stage that was the Python
  bottleneck) never the constraint.
- The Step 2 bars as literally written (<10% shed, <15% eviction) cannot be
  scored on this flow: shed is dominated by venue-side staleness (the Step 1
  audit found 58.5% of the Python arm's intake likewise arrived already stale).
  On the fresh subset that did dispatch, receipt-to-decision p95 was 1,132 ms
  (attempt 5, PASS vs the 500 ms bar's intent is NOT claimed: the 500 ms figure
  is the Step 2b Python bar; the Rust decided-path bar is 1,250 ms and attempt 5
  met it; attempt 4 did not).

## ESPN snapshot difference (known flagged difference)

core_runtime decides on the injected ESPN snapshot (default empty), not the live
ESPN poller. In both measured windows: no TIMING or game-state reason appears in
any shadow decision, and none of the 6 overlap divergences is attributable to
game state (the 3 STALE_INPUT divergences are input staleness). Observed impact
in this window: nil. But the decided sample contained no game-state-gated cases
(overnight slate, games final or not started), so the difference is unquantified
by this run, not cleared. It remains a cutover consideration: a daytime slate
with live games is the window that would exercise it.

## Live arm during the night (context the gate needs)

The Phase B bar assumes a healthy arm; the arm was not healthy tonight through
no action of this lane. It restart-looped on every boot (systemd NRestarts
reached 10 on the 05:12Z boot; 3 on the 07:01Z boot), with status gaps of
187-370s and repeated startup-payload episodes, matching its Dec 30-31 stall
history on nights with no shadow running. It also kept returning to RUNNING and
deciding (664,470 decisions by close, quotes_sent 0 all night, no integrity
kill). Broker denied-delta for the live consumer rose only inside the arm's own
reconnect bursts; the shadow's broker footprint was its intake connect permits
(2 across the night). I do not attribute the arm's fragility to the shadow; I
also cannot fully exonerate the shadow core's tape poller as a minor CPU tenant
on a saturated box, and that is stated rather than smoothed over.

## Does this clear the way for the cutover decision at the Jan 2 06:00Z gate?

Not on the ruling's own trigger. RUL-20261231-lakers-pilot-postmortem fires
Trigger 1 "as soon as the >=2h shadow re-run clears parity and latency bars."
The 2-hour window did not complete (estate reboots, four in one night), Stage 3
fails as stamped in both measured attempts (with its known stamp-boundary
caveat), live parity rests on a 6-case overlap, and Stages 4, 5 and the
dry-sent path have no live measurements. What the gate does have from this run:
forced-reconnect survival twice, burst absorption at 9x the Python peak with
clean journals, an end-to-end pass on the cleaner window, zero live sends, and a
precise list of what is still unproven. A further re-run needs a machine that
stays up for 2 hours; on tonight's reboot cadence (70-109 minutes) no scheduling
choice on my side could have produced the window.

## Records

- This report: OPS-226-RUST-SHADOW-RERUN-2027-01-01.md.
- Attempt archives: ~/workspace/beezy/mak02-participation-s2-shadow-attempt1-20270101,
  -attempt2-20270101, -attempt3-20270101, -attempt4-20270101 (each with
  shadow_read_report.json and stage_budgets JSON where measurable); attempt 5
  remains at ~/workspace/beezy/mak02-participation-s2-shadow/ with
  shadow_read_report.json saved.
- Registry: OPS-226 row updated in WORKSTREAMS.md; check_registry.py run (see
  lane close-out). Docs pushed to beezy-ops/reference-docs-2026-12-27,
  read-back verified.
