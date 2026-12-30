# S2 coverage collapse + props desk witness gap — root cause and fix, Dec 30, 2026

Plain language first. Two different breaks, one shared trigger day.

The props desk lost its witness completely: the v2 recorder flip at
19:36Z retired the v1 stream file, but the desk's freshness check kept
stat'ing that retired file. Two minutes later the check failed on every
load and the desk priced the rest of the evening with no witness at
all. That is fixed, in the desk's own code, and the desk is firing with
witnesses again.

The S2 coverage alert is mostly not a break in S2's view of the
market. The number the watch reports collapsed because the new
near-instant intake sheds stale RFQs by the hundred thousand and writes
each shed into the same funnel the watch divides by, as a row with no
coverage value. S2's coverage on the RFQs it actually decides dipped
on the restart and has since recovered above its floor. The shed
accounting, and the reconnect churn that keeps feeding it, belong to
the intake lane; the mechanism is documented below for the parent to
fold in. No S2 code was changed by this lane.

## Symptom 1: the desk's witness gap (root cause proven, fixed)

Mechanism. `load_bestbook_panel` in
`live-sniper-signals/nba/props_taker_desk/witness.py` runs an INV-11
freshness gate before reading the tape. Its raw-stream leg stat'ed
exactly one file:

    RAW_STREAM_PATH = bestbook-eval/bestbook_stream.jsonl
    RAW_STREAM_MAX_AGE_S = 120

That is the v1 recorder's stream. The OPS-235 flip stopped v1 at
19:36:34Z on Dec 30 (v2 up 19:36:42Z); the file's mtime is frozen at
2026-12-30T19:36:31Z (size 80,184,941). The v2 recorder writes
`bestbook_stream2.jsonl` (mtime current, ~247 MB at check time). From
19:38:31Z the leg failed on every load, `stale_reasons =
["raw_stream_missing_or_stale"]`, and the loader returned an empty
panel with source STALE_WITNESS before ever reading the tape.

Traced evidence:

- Fresh-process reproduction at 21:47Z, before any fix:
  `load_bestbook_panel({NODET, NYUTAH})` returned panel keys 0,
  rows_used 0, healthy False, `raw_stream_age_s = 7827.1` (the v1
  file's age), `tape_age_s = 1.7` (the normalized tape itself fresh),
  `writer_state_age_s = 10.5`.
- Desk panel log: NODET went dark at 19:38:57Z, the first cycle after
  the 120 s bound crossed, and never recovered; per-cycle counts froze
  at `witness_none: 46`, `FIRE_NO_WITNESS: 18-20` for the whole
  evening, including after the desk's 21:02Z process restart (the
  check is data, not process state).
- Fire-class FIRE_NO_WITNESS share by hour (desk shadow decisions):
  17Z 0%, 18Z 0%, 19Z 75.3%, 20Z 100%, 21Z 100%.
- The desk's own witness_guard, run standalone, resolved NODET at
  3,502 rows and NYUTAH at 3,529 with status OK: the tape held the
  games the whole time. The break was the gate, not the tape, not the
  mapping, and not the OPS-62 guard re-scope (the bank guard's blocked
  list was verified empty in its state file during this investigation,
  inv09 trip counters at 0).

Fix (witness.py, backup
`witness.py.bak-ops235-rawstream-20261230T2158Z`):

- The raw-stream leg now resolves to the freshest of the two recorder
  generations' stream files (`bestbook_stream2.jsonl`, then
  `bestbook_stream.jsonl`) via `_live_raw_stream(now)`. V2 is picked
  up while it is live; if the v1 fallback recorder is ever restored it
  becomes the freshest file and is picked up automatically. The 120 s
  bound and the gate's fail-closed semantics are unchanged.
- The writer-lag leg now accepts the writer state's key for the
  resolved stream (`LIVE2` against the v2 file's size; `LIVE` against
  v1 as before), so that leg measures the live follower again instead
  of sitting inert.

The desk was restarted on the fixed code at 21:51Z through its own
supervisor (desk.py child replaced; run_props_taker_desk.sh relaunched
it). Fresh-process check before the restart: panel keys 28,
rows_used 3,230 (NODET 1,401, NYUTAH 1,829), dark_games [],
healthy True, raw_stream_age_s 0.34, stale_reasons [].

Live proof (desk cycles after 21:51Z, sustained past one full
witness-guard cycle of 1,800 s):

- Every cycle from 21:54Z through 22:18Z: `witness_bestbook: 46`
  (was `witness_none: 46`), `witness_panel_bestbook` (was
  STALE_WITNESS), FIRE_NO_WITNESS 0 (was 18-20 per cycle), real FIRE
  10-14 per cycle.
- Panel composition: dark_games [] throughout; NODET rows_used 1,411
  rising to 2,825.
- Fresh-window rate: 50 fire-class decisions since the fix, 0
  FIRE_NO_WITNESS (0.0%).
- Trailing-3h share: 89.9% at 22:25Z and falling only as the dead
  window (19:38-21:51Z) ages out; on the decision rate observed it
  cannot cross under the 5% bar until the last dead minutes leave the
  3 h window (about 00:51Z). The direction and the fresh-window rate
  are the recovery evidence; the trailing number is arithmetic, not a
  remaining break.
- One new line in the post-fix cycles, not caused by this fix:
  ABORT_FEED_HEARTBEAT 4-7 per cycle. That check sits behind the
  witness stage and could not be reached while the panel was dead;
  it is the Kalshi book heartbeat leg doing its own job on a handful
  of candidates. Named here so it is not mistaken for a regression.

Sibling pointers with the same retired-file assumption (not live
decision paths; not changed by this lane; named for a follow-up):
`props_taker_desk/verification.py` reads `bestbook_stream.jsonl` as
its as-of snapshot source, and `nba/executor/witness.py` names it as a
fallback source (the executor feed is held under OPS-62). Post-flip
verification snapshots and any future executor fallback would read a
frozen stream.

## Symptom 2: S2 coverage at 1.0% (mechanism traced; intake lane's path)

What the alert measures. The s2-event-watch's coverage is the share
of ALL funnel rows in the trailing hour with consensus_coverage > 0.
At the alert (about 21:41Z): 709 of 68,487 covered. Tape age at the
same polls: 0.1-0.5 s. The tape was never the problem.

Effect 1, the denominator (the alert number itself). The near-instant
intake (live 21:24:54Z) writes one funnel row per shed
(STALE_AT_INTAKE) with consensus_coverage NULL, and the watch counts
every such row as uncovered. Post-restart counts: 108,699 shed rows
vs 290 decided in the first 21 minutes; in the 22:05-22:15Z sample,
5,105 of 5,132 funnel rows were sheds. The watch's formula share at
21:57Z was 281 / 176,707 = 0.16%. The sheds keep coming because the
RFQ websocket is reconnecting on keepalive ping timeouts
(runner_error.log; ws_connects 23 at 21:24Z to 44 at about 21:57Z),
and every reconnect re-dumps the open book into the shed. Before the
intake fix, that same flow was decided (slowly) and mostly carried
coverage; now it is shed and counted as uncovered. This is the intake
lane's accounting meeting the watch's Dec 28 definition. Per the
coordination constraint, this lane did not touch the runner, the
funnel, or the watch; the fold-in for the intake lane is: (a) decide
whether STALE_AT_INTAKE rows belong in the coverage denominator (or
carry the coverage they would have had), and (b) the reconnect churn
itself, which is also what keeps the runner writing ~5k funnel rows
a minute.

Effect 2, the decided side (real, and a restart transient). Coverage
among decided rows only: 95.1% in the 20:00Z hour (the previous run),
29.7% in the new run's first 21 minutes, 39.8% at 21:40-21:50Z, then
100% (27 of 27) at 22:05-22:15Z and 85.2% (23 of 27) at 22:15-22:25Z:
recovered, above the 15% floor on the basis the floor was set from.
Mechanism: TapeConsensus warms a restarted process from a bounded
320 MB tail of the current tape segment and then only reads appends;
the tape is change-only, so a book re-enters the consensus state only
when it reprints. The tape rolled at 21:42:22Z, inside the window, so
the young segment plus the warm tail held a thin slice of the board
for the first minutes after the restart; the prior run's 95% was
state accumulated in-process since 20:01Z and carried across rolls.
Traced spot checks: a fresh TapeConsensus warm at ~21:50Z resolved
BOSCHI-BOS and HOUGSW-HOU moneylines but returned None for
NOPDET-DET and NYKUTA-NYK, whose current-segment prints were still
single-book/single-sided at that moment (NYK-UTA: one book, one side
in the whole segment). As books reprinted into the evening the
decided coverage healed on its own, with no code change. Decided
throughput is lower than the old run's (~27 decided per 10 minutes
in the late samples vs ~14/minute just after the restart), which
tracks the same shed-write load; that is also the intake lane's
surface.

Journal note: the journal holds 35 quotes built and 0 with a sent
stamp. The three sends of the 20:03-20:09Z window were venue-answered
409 rfq_closed (see S2-FIRST-SENDS-TIMELINE-2026-12-30.md) and the
journal's sent_ts was never stamped for them; the two later builds
(20:52Z, 20:55Z) also carry no sent stamp. No quote has been built
since 20:55Z, which follows from the decided mix (abstains dominate
while coverage was thin), not from a send-path break found here.

## What was NOT the cause

- Not the OPS-62 guard re-scope: blocked list verified empty, both
  inv09 counters at 0, and the desk's break is in a file the re-scope
  never touched.
- Not the tape purge or the rolling-window retention: both tapes were
  fresh and advancing at every check (follower heartbeat current,
  pos LIVE2 seg000011, tape head age about 1 s), and the desk's own
  guard resolved both priced games from the tape throughout.
- Not the follower redeploy or its heartbeat fix: its state was
  healthy at every sample.

## Records

- Code change: `live-sniper-signals/nba/props_taker_desk/witness.py`
  (desk code is not in the mlb-betting git tree; backup file above is
  the diff base).
- Registry step notes: OPS-235 (consumer miss and fix) and OPS-226
  (coverage-alert mechanism and intake fold-in) in WORKSTREAMS.md.
