# GCP cost re-audit and efficiency pass — 2026-11-16 (OPS-14)

Luc's question, verbatim: "That seems like way more than we're currently spending. We need more
efficient code." He was right on the first point. This memo re-audits the Nov 16 inventory
estimate (~$253/mo) against the last 7 days of real Cloud Run executions, then reports an
efficiency pass over the heaviest non-gated jobs. Companion pieces: the original inventory
(gcp-compute-cost-inventory-2026-11-16.md) and OPS-13's audit-and-trim
(gcp-cost-audit-and-trim-2026-11-16.md), which ran in parallel, reached the billing console,
and applied live trims while this re-audit was in flight. Where the two overlap, they agree.

## Corrected run-rate

Method: every Cloud Run job in project concrete-crow-445205-m4 (164 jobs), every execution in
the last 7 days (Nov 9–16), durations measured as execution wall-clock (start to completion,
which is what Cloud Run bills), priced at the same published Tier 1 rates the inventory used
so the comparison isolates method, not price book. Only scheduler-driven jobs count toward the
run-rate. Fixed lines (scheduler definitions, Cloud SQL, the Discord bot service, storage) are
carried from the inventory unchanged; they are not execution-based.

| Line | Inventory | Corrected (trailing 7d) |
|---|---|---|
| Cloud Run jobs, successful runs only | $217.02 | $80.44 |
| Cloud Run jobs, every billed second (failures included) | (not split out) | $104.73 |
| Scheduler definitions | $19.00 | $19.00 |
| Cloud SQL | $9.37 | $9.37 |
| Discord bot service | $6.88 | $6.88 |
| Storage | $0.51 | $0.51 |
| Free tier | −$5.22 | −$5.22 |
| **Total** | **≈ $253** | **≈ $111 (success only) / ≈ $135 (all-in)** |

So the stack's actual run-rate over the last week was roughly half the estimate. OPS-13's
billing actuals corroborate: October $62.07, Nov 1–16 $66.09 (about a $124/mo pace across a
half-month in which the fleet was still ramping).

One honest caveat in the other direction: the trailing week catches several jobs mid-ramp.
Priced at their true cadences with their real measured durations (pre-trim configuration), the
steady-state forward rate was ~$237/mo all-in while the maker study lives, falling to ~$170
after it closes Nov 28. OPS-13's trims (applied Nov 16, after this measurement window) bring
the forward jobs figure to $184.62, then $118.16 after Nov 28. The $253 was wrong as a picture
of current spend and still too high as a forward rate; it was not wrong that the fleet, left
alone, was growing into real money.

## Where the $253 went wrong, line by line

1. **Jobs counted for a full month that had only just started.** The inventory simulated a
   full month at cadence for every enabled scheduler. Execution history shows a mid-November
   build-out: novig-maker-study first ran Nov 14, ev-alt-ladder-extract Nov 13, first-scorer
   and the NCAAF bankers Nov 14, the AUT-01 capture executors Nov 15, and prd04-opener-shadow,
   res11-shadow, ownbettor-paper, autopilot-shadow and closing-panel all stood up Nov 16.
   Their trailing-week costs are therefore a fraction of the simulated month:
   prd04-opener-shadow $11.89 claimed vs $0.84 actual; res11-shadow $10.57 vs $0.15;
   ownbettor-paper $3.98 vs $0.03; novig-maker-study $67.66 vs $19.70.
2. **Small-sample medians overstated durations.** The inventory used the median of at most 40
   recent executions. Full-window medians are lower on several lines: ev-alt-ladder-extract
   156s claimed vs 106s real; first-scorer-nfl 98s vs 69s; first-scorer-nba 98s vs 79s.
3. **Windowed schedulers were simulated as if wider than they are.** prop-clv-close-nba/nhl
   fire only in evening and weekend windows; the inventory simulated ~2,640 executions/mo
   against ~1,180 real, doubling those lines ($4.09 → $2.17 and $4.00 → $2.10).
4. **Jobs counted that have never run.** 12 of the 14 an-daily jobs had zero executions in the
   window (first scheduled fires are Nov 17). The inventory carried ~$3.70/mo for them; real
   trailing cost of the whole family was $0.09 (two one-off test runs).
5. **Real dollars buying zero output: bb-live-\*.** All four BestBook live jobs (nba, nhl, nfl,
   cbb) failed every single execution in the window: 679 of 679, ~215 seconds each before
   exiting, ~$16.60/mo of pure failure burn. The BestBook feed has been dead since Nov 4
   (OPS-01; restore waits on Luc's cookie seed). The inventory priced these as ordinary
   productive runs. OPS-13 has since paused their schedulers.
6. **Two lines the inventory understated.** daily-projections: $6.51 claimed vs $7.10 real
   (339 executions, a full week at 30-minute cadence). The combined novig-paper-executor:
   $2.30 claimed vs $4.53 all-in — 17 of its 64 executions failed and failures run long, which
   a success-median method cannot see. Same effect, smaller: novig-shadow-nfl failed 25 of 41
   executions (its line still landed close: $5.87 vs $5.71).
7. **Maker study framing.** The inventory's $67.66 for novig-maker-study is a fair forward
   rate (real: $66.45 at cadence), but the study only runs Nov 14–28, so its actual November
   spend is roughly $31, and it is $0 from Nov 29. No action taken or recommended inside its
   window (NOV-03 gate).

## Efficiency pass (Job 2)

Profiled for the full-recompute pattern: re-deriving everything from scratch each firing,
loading whole datasets to use a slice, oversized configs, duplicate work. Gated jobs
(novig-maker-study, res11-shadow, the AUT-01 capture set, prd04-opener-shadow) were profiled
only; nothing about them was changed.

### Fixed and shipped as a PR

**ev-alt-ladder-extract — incremental skip (PR #329, open unmerged).** The textbook case:
every 15 minutes it re-read and re-derived all trailing 3 ET days and re-set a retention hold
on every raw file, although a closed day's raw directory never changes and extraction is a
deterministic pure function of the payloads. The job now fingerprints each day (name +
generation + size + crc32c from the listing it already pays for) and skips days whose
fingerprint is unchanged and whose sink file exists; a day is sealed only once its holds are
complete, so a failed hold is retried, not sealed over. Equivalence evidence, in the PR:
12/12 unit tests (6 new), plus dry comparisons on two real frozen days where the new code's
output was byte-identical to the production-banked sink files (2026-11-13: 6,641 rows, 77,343
bytes, sha256 dbf513ae4adb5c3d; 2026-11-14: 58,706 rows, 687,446 bytes, sha256 5d89c7b4282cfa9f),
plus a live skip check against the real bucket. Expected saving ≈ $4/mo of the job's ~$8/mo
steady-state cost. Deploy happens on merge, per the standing rule; nothing was deployed.

### Specced, not shipped

**bp-live-\* crawler concurrency (~$6/mo).** The BettingPros live crawls are single-threaded
and sequential; most billed wall-clock is deliberate pacing sleep (0.8s between offer pages,
1.0s between markets, 0.4s between days, plus a 5–30s startup jitter). Spec: fetch markets
with bounded concurrency (4–8 workers) under one shared token-bucket limiter set to today's
effective request rate, so the site sees the same request pressure while wall-clock falls an
estimated 50–65%. Not shipped because a live crawl's output is a timing-dependent snapshot;
byte-equivalence cannot be proven, and per the work order unprovable fixes get specced, not
shipped. The same spec applies to bb-live-\* if and when the BestBook feed is restored.

**first-scorer-outcomes-nba season-skip (~$0.40/mo).** Every run re-derives outcomes for all
nine NBA seasons (2019–2027) from mirrored play-by-play, median 748s. Historical seasons are
static once mirrored. Spec: fingerprint each season's mirrored PBP and skip unchanged seasons
whose outcome parquet exists (the PR #329 pattern). Not shipped: the dollars are small and the
outcomes feed DEC-09's grading during its accrual window; revisit after the grader's reads.

### Profiled, no fix warranted

- **first-scorer banking (nfl/nba):** not a recompute pattern. Each run makes one slate call
  and buys only the markets for events inside the T-120/T-30/T-5 windows, credit-guarded. Its
  cost is the polling cadence, which OPS-13 already trimmed (07:00–24:00 CT hours).
- **odds-bank-\*:** live ParlayAPI snapshot buyers, credit-ledger-guarded, sequential per-event
  calls. The compute is API wait time; there is no banked state to resume from, and concurrency
  against a live API cannot be proven output-equivalent. No change.
- **an-daily-\*:** already incremental by design — checkpointed partitions and a lookback
  window that only re-banks missed or failed dates. No change.
- **ownbettor-paper:** already incremental — it restores its audit directory (its dedupe
  state), settles only unsettled fills, and processes only signals not already audited. Two
  notes for later, neither worth a change now: it re-reads the full AUT-01 ledger file each
  firing (small today; grows with the ledger), and it calls audit.all_events() three times
  per run.
- **Gated, notes only:** novig-maker-study's ~27-minute runs are its resting-quote loop by
  design (closes Nov 28). res11-shadow re-derives the trailing window each firing because
  Stage 2 must stay byte-equivalent to the Stage 1 engine; its memory right-sizing was
  OPS-13's config-only change. The AUT-01 capture set's one wart is the combined
  novig-paper-executor's failure burn (above), flagged here for the Dec 1 review; untouched.
  prd04-opener-shadow's in-window density is ruled; OPS-13 restored its ruled schedule.

### Not a run-rate item

41 jobs executed in the window with no enabled scheduler — the Action Network backfill fleet,
driven by the VM chainer. That is the one-off harvest tail (~$15 of trailing-week-equivalent
compute), not recurring run-rate; both methods exclude it.

## Bottom line

Corrected current run-rate: **~$111/mo** (successful runs only) or **~$135/mo** counting every
billed second, against the $253 estimate. One code fix shipped as PR #329 (≈ $4/mo, proven
byte-equivalent), two more specced (~$6.40/mo combined), and the largest single waste found,
~$16.60/mo of bb-live failure burn, was already stopped by OPS-13's scheduler pause.
