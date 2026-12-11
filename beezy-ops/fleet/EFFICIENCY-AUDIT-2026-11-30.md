# Efficiency Audit — "Can we run better code?" (Nov 30, 2026)

Measured Nov 30, 2026, ~15:10–15:20Z, on the live systems. Report
only: nothing was changed, restarted, or reconfigured. Companion to
[UPTIME-EFFICIENCY-2026-11-29.md](sandbox://workspace/beezy/fleet/UPTIME-EFFICIENCY-2026-11-29.md);
where the two overlap, this audit re-measures rather than repeats.

## Plain summary

**Dev VM:** yes, better code buys real headroom here. Two processes
(the staleness screener and the BestBook witness) burn about **0.94 of
the 1.5 CPUs** between them, and most of that is waste with named
fixes: the screener re-evaluates its full stale-price condition
**~7,500 times a second** (43.0M evaluations this run) whether or not
anything it depends on changed, and the witness writes the majority
of its output tape twice. The top three fixes plausibly free
**~0.5 CPU and ~0.3–0.5 GB** — enough for the standing fleet plus one
heavy lane to fit inside the cap. What code cannot fix on this VM:
the platform reboots (six today, roughly every two hours), the cell
size itself, and lane-stacking discipline.

**Recorder VM (kalshi-recorder-1):** no — code is not the binding
constraint anymore. The code fixes that mattered already landed on
Nov 28 (MAK-02f / fix3: streaming finalize, bounded follow-up
executor, eviction caps) and are deployed and banking. What is left
is a box at its physical limits: the container sits at **507 of its
512 MB cap (99%)**, the 1 GB host has **801 MB of swap in use**, and
load averages **4.09 on 2 shared vCPUs**. The remaining code items
buy roughly 50–100 MB of memory relief; the e2-small resize buys a
doubled host and a raisable container cap for ~$13.50/mo. If the
goal is headroom, buy the resize. If the goal is only "keep
banking," it already does — with zero margin on peak slates.

---

## Part 1 — Dev VM

### The box, measured two ways

- **Fleet checker history** (`fleet_log.jsonl`, 107 records,
  03:36–15:11Z today): load1 median **2.0**, p90 3.0, max 7.32
  (against a 1.5-CPU effective cap, the box is at or over its CPU
  budget most of the day); MemAvailable median **668 MB**, min
  346 MB; swap median **406 MB** in use; **six boots today**
  (03:23, 05:22, 07:42, 09:23, 11:21, 13:19Z — the platform cadence
  from Nov 29 is unchanged).
- **Audit window** (12 × 15 s `/proc` samples, 15:12–15:15Z, while
  other lanes were also active): load1 fell 6.6 → 3.7 as transient
  lane work finished; MemAvailable 2.4–3.1 GB. The gap between the
  two views is the Nov 29 finding restated: the standing fleet fits,
  barely; stacked lanes are what produce the load-5-to-7 regime.

Standing fleet CPU in the audit window (mean % of one CPU; the cap
is 150%): screener 66.9, witness 26.7, ladder 4.3, recorder 2.1,
captures ~1.6 combined, desk 0.9, bridge ~0, eight pollers ~0.5
combined — **≈103% of one CPU, ~69% of the entire cap, before the
platform daemon (~11% lifetime, ~25% in this window), cron workers,
or any analysis lane.** Memory: the fleet's Python processes hold
~2.0–2.2 GB RSS in aggregate; no single tenant explains it (see the
structural note below).

### Top five consumers, what the cycles buy, and the fix for each

**1. Kalshi staleness screener — 66.9% mean CPU (82% peak), 423 MB RSS.**
The single largest consumer on the box: ~45% of the entire CPU cap.
What it does with the cycles, from `kalshi-staleness/screener.py`:

- **Full-condition re-evaluation at firehose rate.** Its own diag
  counter reads **42,971,589 condition evaluations** in ~95 minutes
  (~7,500/s). Every raw BestBook message calls `step()` for both
  sides of every line it touches, and each `step()` runs
  `evaluate_condition()`, which rebuilds the panel list from the
  line's price dict, computes a median, then loops the panel again
  to build the devigged median — all in pure Python, all from
  scratch, with no check that the Kalshi quote or the panel actually
  changed since the last evaluation of that line-side. The output
  of those 43M evaluations: 14,325 blips and a few hundred banked
  episodes.
- **Full-board persistence.** Every 60 s it serializes its entire
  board — **55,470 lines, a 38.8 MB `screener_board.json`** — via a
  full dict rebuild plus `json.dump`, and rewrites a 2.9 MB state
  file whenever the tape grows (checked every 10 s).
- **Board scope.** The 55,470 tracked lines cover every market the
  feed sends for three leagues (all alternate totals, team totals,
  player combos, games up to a week out — an NFL total for Dec 6 is
  being tracked from Nov 30). The screenable surfaces are far
  narrower than the tracked set, and every tracked line's price
  updates still pay the state-replacement cost.

  *Fixes, in order:* (a) **Change-gated evaluation** — skip `step()`
  when neither the Kalshi quote nor any panel input for that
  line-side changed since its last evaluation; est. saving **40–55
  CPU points** (screener → ~15–25%), effort ~half a day to a day,
  risk medium: episode semantics must stay bit-identical, verifiable
  by replaying a banked day and diffing episodes. (b) **Board
  persistence diet** — 5-minute cadence and a compact encoding, or
  drop persistence and reseed from the banked raw stream on restart
  (the seed path already exists); est. 3–6 CPU points and most of
  the write churn, effort hours, risk low. (c) **Prune tracked
  lines to a screening horizon** (e.g., games starting within 48 h
  for pregame surfaces); est. 150–250 MB RSS and a proportional cut
  in per-message state work, effort hours, risk low-medium
  (restart resume leans more on the bank). (d) Incremental panel
  medians instead of rebuild-per-eval — the deeper fix if (a)
  under-delivers; a day-plus, higher risk, do not start here.

**2. BestBook witness — 26.7% mean CPU (38% peak), 341 MB RSS.**
Tails the recorder's raw bank and emits the normalized tapes every
consumer joins against (`bestbook-eval/bestbook_witness.py`). This
run (since 13:25Z): **20.95M rows emitted in ~108 minutes
(~3,230 rows/s)**; **11.03M of them (53%) are NBA rows written to
both output tapes** — the NBA tape is a strict subset of the
all-leagues tape, so the majority of its write volume is duplicated
(the serialized string is shared; the cost is the second write
stream, ~430 KB/s, plus page-cache pressure). Per emitted row it
also runs `resolve_tk()`, which for totals loops the event's
ticker/strike tables. Its `BoardState` holds **52,755 lines** in
Python dicts — the second of three independent reconstructions of
the same firehose on this box (see structural note). Every 512 MB
of output it also gzips a rolled tape at compresslevel 6 in a
thread (GIL-bound: periodic CPU spikes).

  *Fixes:* (a) **Single-tape emission** — retire the NBA duplicate
  tape; its readers take the all-leagues tape with a league filter
  (or a cheap downstream extract). Est. saving **8–13 CPU points**
  and ~0.4–0.8 GB/day of writes; effort ~half a day including a
  consumer audit (desk and bridge read the NBA tape); risk
  low-medium. (b) **Cache `resolve_tk`** per (line, side) — the
  mapping is static within a day; est. 2–4 CPU points, effort an
  hour, risk minimal. (c) Nice/ionice the roll gzip; cosmetic.

**3. Props bridge — ~0% CPU, 387 MB RSS (the #2 memory tenant).**
`props_taker_desk/bridge.py` polls the BettingPros live file from
GCS every 60 s, synthesizes full-day pandas DataFrames, and holds
its accumulated quote history in-process (`_load_history` /
`_save_history`). It computes for seconds per minute and rents
~400 MB for the privilege — expensive on a box whose checker-log
median MemAvailable is 668 MB.

  *Fixes:* (a) **Disk-backed history** (append-only parquet,
  read windows instead of a resident frame) and dtype downcasting
  in the synthesis path; est. 150–250 MB back, effort half a day,
  risk medium. (b) **Fold the bridge into the desk process** — they
  are one pipeline wearing two interpreters; est. a further
  ~100 MB of duplicated interpreter/library/data baseline, effort
  a day, risk medium. **Sequencing warning:** the bridge's Dec 1
  and Dec 2 admission verdicts compare its probabilities against
  the validated path — do not touch this code until those reads
  are banked.

**4. Props taker desk — 0.9% CPU, 116 MB RSS.** Polls Kalshi
orderbooks per market (0.25 s pacing) on a 60 s cycle. Nothing
individually wasteful; its cost is the standard Python +
pandas/requests residency. Fix: only the shared one — it is the
other half of the bridge merger above. On its own: accept.

**5. Novig offset ladder — 4.3% CPU in window (1.5% lifetime),
148 MB RSS.** Polls its venues and reprices the MAK-01 ladder.
Modest CPU, standard residency. The two singles forward captures
(122 and 142 MB, ~0.5–1.1% CPU each) are the same shape and
hard-stop Dec 3. Fix for all three: none worth bespoke effort;
they are tenants of the structural problem below, not causes.

*Not ranked:* the BestBook **recorder** itself — the actual ingest
— runs at **2.1% CPU and 70 MB**. Ingest is cheap; its consumers
are the cost. The panel-fair service and Kalshi shadow quoter were
**not running** during the audit (quoter state last touched
07:43Z); when the quoter runs it preloads ~59k Kalshi tape rows
plus the raw bank and maintains a third board reconstruction, so
it adds to item 2's structural tax, not to ingest.

### Structural findings (dev VM)

- **One firehose, three parses, three boards.** The BestBook raw
  bank is independently tailed and `json.loads`-parsed by the
  witness and the screener (and the shadow quoter when it runs),
  and the board state is independently reconstructed by the
  witness (52,755 lines), the screener (55,470 lines), and
  panel-fair. A single shared board service — or a shared,
  memory-mapped board snapshot the consumers read instead of
  re-deriving — is the deepest available saving (est. a further
  15–30 CPU points and several hundred MB across consumers), and
  it is also the multi-day, highest-risk item on this page. It is
  the same "one consumption layer" integration the owner pointed
  at on Nov 30; this audit's numbers say the direction is right
  and the first two fixes above are the cheap down payment.
- **Death by a thousand interpreters.** ~15 standing Python
  processes each carry 30–150 MB of interpreter + library
  baseline before holding any data. Aggregate fleet RSS
  ~2.0–2.2 GB against chronic swap (~400 MB) is a sum, not a hog.
  Mergers (bridge+desk) and horizon pruning (screener) attack
  the sum; nothing attacks it wholesale short of consolidation.
- **Reboots multiply the parse tax.** Every platform boot
  (~every 2 h today) forces each consumer to re-preload and
  re-parse the bank to rebuild state. Code cannot change the
  boot cadence; it can only make rebuilds cheaper (fix 1b/1c).

---

## Part 2 — Recorder VM (kalshi-recorder-1, e2-micro)

### Evidence base — and its limits

No SSH exists (locked root). Everything below comes from the VM's
own health snapshot (`deploy-logs/kalshi-recorder-1/health.txt`,
written by the box itself, read at 15:13Z), the local watchdog's
state, `gcloud` describe (read-only), and the Nov 28 diagnosis +
fix3 results on this VM. **What could not be measured:** any
per-process CPU or memory time series on the host, the cause of
the one watchdog reboot on Nov 29, and docker stats history —
`docker stats` is a single instant, corroborated here by the
1/5/15-minute load averages. Anyone quoting a recorder CPU
percentage as a trend is extrapolating from one sample.

### State, measured

- Instance: e2-micro (2 shared vCPUs, 1 GB RAM), us-central1-a,
  RUNNING. Container cap **512 MB** (swap allowance 1536 MB).
  Deployed image is the fix3 build
  (`rfq-recorder-v5-20261128fix3`, MAK-02f), up **22 hours**,
  banking current (watchdog's last seen chunk ~15:03Z).
- Health snapshot 15:12:42Z: container memory **507.2 / 512 MiB
  (99%)**; container CPU an instantaneous **242%** reading (both
  vCPUs saturated); host 855 / 969 MB used, **114 MB available**,
  **swap 801 / 2047 MB in use**; load **4.09 / 3.39 / 2.84** on
  2 vCPUs.
- The daemon's shed counters are cumulative and large —
  `dropped_queue_full` 13.52M, `dropped_followup_full` 502k.
  Most shedding is by design (preview/budget filtering; PR #390's
  counted drops), but the counters also prove the offered load
  vastly exceeds the box: the Nov 28 local replica measured the
  stream offering **~290k messages/minute** at peak.
- One watchdog reboot on Nov 29 (~17:05Z, banking-silence
  trigger); cause not determinable from off-box evidence.

### What is already fixed (the code answer, Nov 28)

The Nov 28 diagnosis found three fatal terms, and fix3 removed
all three: the previous-day finalize that loaded a full day of
tape into RAM (~1.8 GB of parsed objects in a 512 MB container —
now streamed in bounded batches); the follow-up work that
starved the classification threads on a shared executor (now a
dedicated bounded executor that sheds instead of capturing); and
every unbounded accumulator (now FIFO-capped). Verified locally
with 206 targeted tests and the full suite before deploy. The
recorder's survival since — 22 h uptime, tape current — is the
fix working, not luck.

### What remains, honestly sized

- **Idle baseline ~225 MB of the 512 MB cap** before any message
  arrives: ~115 MB of imports (the fair-book path pulls pandas
  and scipy into a recorder), plus ~103 MB of prop indices built
  at startup. Lazy/slim imports on the record path could return
  **~50–100 MB**. Effort: a day of careful import surgery on the
  one box that banks the RFQ tape, plus image rebuild, redeploy,
  and re-verification. Risk: medium-high for a memory-only gain.
- **The 60-second props reload** rebuilds the ~103 MB indices
  while the old ones are still attached — a +~103 MB transient
  every minute, landing on a container already at 99%. Lengthening
  the cadence to 10–15 minutes (or building beside and swapping)
  removes the sharpest recurring transient. Effort: hours; risk
  low-medium. This is the best remaining code buy on this VM.
- **Log volume:** the journal shows duplicated INFO lines per
  game-leg resolution at firehose-adjacent rates; trimming is a
  minor CPU/IO saving, not a headroom item.
- **Not code:** the classification workload itself. The daemon
  prices/classifies a full RFQ firehose on 2 shared vCPUs; the
  intake sheds what it cannot use *by design*. No code change
  alters the offered-load arithmetic; a faster classifier would
  shed less and bank marginally more of the tail, at days of
  profiling work against a stream whose valuable fraction is
  already captured.

**Binding constraint, in order:** (1) memory — a hard 512 MB cap
at 99% with 801 MB of host swap engaged means any transient
(finalize, reload, a fat slate) has nowhere to go; (2) CPU —
saturated, but the design degrades gracefully there (shedding),
while memory degrades by dying. Only the resize moves either
wall: e2-small doubles host RAM to 2 GB, which is what allows
the container cap to rise toward ~1 GB, and raises the
shared-core CPU baseline underneath the same workload.

---

## Verdicts

**Dev VM — code can plausibly avoid living at the cap; it cannot
fix the reboots or the cell.** Top three fixes and what they buy:

| Fix | Buys (est.) | Effort | Risk |
|---|---|---|---|
| Screener change-gated evaluation | 40–55 CPU pts (~0.4–0.55 CPU) | 0.5–1 day | Medium (replay-verify episodes) |
| Witness single-tape emission + ticker cache | 10–17 CPU pts, ~0.5 GB/day less writing | ~0.5 day | Low-medium (consumer audit) |
| Screener board diet + horizon pruning | 3–6 CPU pts, 150–250 MB RSS | Hours | Low |

Combined: standing fleet from ~103% → **~45–60% of one CPU**
(30–40% of cap) and several hundred MB back — the fleet plus one
heavy lane fits, with the Nov 29 concurrency rule (max 2 heavy
lanes, start gated on headroom) still doing the rest. There is no
priced resize for this cell from inside (it is a platform
request), so the comparison here is 1.5–3 one-time engineer-days
against an unknown platform price — worth doing regardless,
because the same waste would follow the stack to a bigger cell.

**Recorder VM — code is not the binding constraint; the box is.**
The decisive code fixes already shipped (Nov 28). The remaining
items (reload cadence, import slimming) buy an estimated
**75–85%-of-cap** steady state instead of 99% — real relief,
worth ~1–2 days of risky daemon work and a redeploy — versus
**~$13.50/mo (~$162/yr)** for e2-small, which doubles the RAM
the cap is carved from and lifts the CPU floor in one metadata
change. On arithmetic and on risk, the resize is the better
lever; do the reload-cadence fix opportunistically the next time
the daemon is touched for another reason. If the resize is
refused, the recorder keeps banking as-is — the honest caveat is
margin, not survival: peak slates (Sunday NFL) are when a
transient on a 99%-pinned container turns into the next watchdog
reboot.

*Audit notes:* fleet checks during the window showed the props
desk DOWN and bridge STALE in their restart cycles — a
supervision observation, not an efficiency finding, and nothing
was restarted per this audit's report-only scope. All savings
figures are estimates derived from the measured rates above
(evals/s, rows/s, file sizes, RSS), not from prototypes of the
fixes.
