# Desktop pipeline pause — manifest, Dec 27, 2026

Luc's direction, Dec 27, 2026, 09:08–09:09 CT: "Let's get the GCP costs
cleaned up. I think we don't need the desktop stuff for now" and "Honestly
it was meant to save on compute but now we're just spending on egress."

This manifest is the pause record and the resume source. Nothing was
deleted. Nothing on the keep-list was touched.

## What the desktop pipeline actually is (verified Dec 27, 2026)

The desktop pipeline is a job queue in the data bucket, not a GCP service:

- Queue: `gs://concrete-crow-445205-m4-mlb-data/desktop-runner/` with
  subfolders `queue/`, `claimed/`, `code/`, `inputs/`, `results/`,
  `logs/`, `outputs/`.
- This side submits a job by dropping a JSON file into `queue/` (helper:
  `~/workspace/proactivity/desktop-runner-dec14/submit.py`). Submissions
  have always been ad hoc, by agent lanes, never by a standing job.
- The desktop (DESKTOP-0J6E5EV, Windows) runs a Scheduled Task,
  BeezyDesktopRunner, that polls `queue/` about once a minute, claims
  jobs, pulls each job's named inputs out of the bucket
  (`pull-job-inputs.ps1`), runs the job, and uploads results and logs.
  A second desktop script, `sync-always.ps1`, mirrors a fixed set of
  small masters from the bucket on the desktop's own schedule.
- The desktop uses Luc's own Google sign-in. Its bucket reads and this
  VM's bucket reads carry the same identity (lmaynor21@gmail.com); the
  audit logs separate them by caller IP and user agent (desktop =
  Windows gcloud client from 205.178.32.13, seen live Dec 27).

## Inventory verdict: there is nothing GCP-side or VM-side to switch off

Checked live on Dec 27, 2026, before this pause was written:

- **Cloud Scheduler (100 jobs, us-central1; 87 ENABLED / 13 PAUSED):**
  none dispatches to or collects from the desktop queue. Every scheduler
  fires a Cloud Run job directly. That fleet is the separate cloud
  architecture, already trimmed Dec 26–27; it is not desktop stuff.
- **Cloud Run (182 jobs, 3 services, us-central1):** no job or service
  dispatches to the desktop queue.
- **VM crons (about 110 saved schedules) and hooks (11):** no enabled
  cron or hook writes to the desktop queue. The only cron files that
  mention the desktop are three spent one-shot jobs from Dec 18 and
  Dec 21, 2026. No systemd timer or unit on this VM submits desktop jobs.
- **Queue state at pause: EMPTY.** The last three jobs all completed:
  `nhl16-goalie-covariate-test` and `mod68-pace-totals-test` (claimed
  Dec 24, results uploaded) and `lane1b-tape-census` (claimed Dec 27,
  03:51Z, result uploaded). Nothing is waiting and nothing is mid-flight.

## The pause (what "off" means here)

1. **No-submit order, effective Dec 27, 2026:** no VM lane, cron, hook,
   or agent submits a job to `desktop-runner/queue/`, stages job inputs
   under `desktop-runner/inputs/`, or uploads job code under
   `desktop-runner/code/` until Luc resumes the pipeline. The queue is
   empty and stays empty. This binds lanes spawned by other standing
   work too, including thick-model build lanes (see flag below).
2. **Desktop-side stop (Luc's hands only, 30 seconds, optional):** on
   DESKTOP-0J6E5EV, Task Scheduler → BeezyDesktopRunner → End. Until
   then the runner idles against the empty queue: its cost is the
   one-minute queue poll (a listing, effectively $0) plus any
   sync-always mirroring of changed masters, which today's logs show
   at negligible size. The runner restarts at next logon by design.
3. **Nothing else changes.** No scheduler paused, no Cloud Run job
   touched, no cron or hook disabled, no IAM change, no file moved.

## Flagged, deliberately left ON

- **`thick-model-dispatch-daily`** (VM cron, goal
  `every-market-on-a-thick-model`): dispatches model build lanes; it
  does not itself write to the desktop queue, but lanes it spawns are
  the historical source of desktop submissions. Ownership is ambiguous
  (a model program, not a desktop dispatcher), so it stays enabled and
  the no-submit order above binds its lanes instead.

## Keep-list (stays on, untouched)

- OPS-223 / OPS-226 RFQ runners, TTL watchdog, all recorders and guard
  crons/hooks on this VM (live lanes; not desktop stuff).
- The whole GCP Cloud Scheduler / Cloud Run fleet as it stood after
  the Dec 26–27 cuts (87 ENABLED / 13 PAUSED schedulers).
- The kalshi-recorder-1 VM (us-central1-a) and its data collection.
- Bucket data-access audit logging (enabled Dec 27, 00:13 CT): this is
  what makes the next egress question answerable in hours.
- The desktop queue contents themselves (`claimed/`, `results/`,
  `logs/`, `inputs/`): the record of finished work, kept as is.

## What stops working while paused

- New desktop compute simply does not happen: heavy fits, walk-forwards,
  and test packages that would have been queued wait until resume.
  Queued work is resume-safe by design; nothing in flight is lost
  (nothing was in flight).
- No dated read loses an input today: NHL-16 and MOD-68 desktop test
  packages already ran, and the Lane 1B census already ran, so the
  Dec 28 Lane 1B read and the Jan 5 re-read proceed on banked data.
- VM lanes must not quietly substitute heavy compute onto this VM
  (its RAM is the binding constraint) without Luc's call.

## Egress verdict (audit logs, Dec 27, 2026, from 06:13Z enablement)

- The desktop is a real billed-egress reader: in about 9 hours it made
  4,788 bucket reads, of which 4,462 were the Lane 1B census job pulling
  `Kalshi/rfq_tape/production/2026-12-20/` — 2,232 distinct files, each
  read exactly twice, about **3.75 GB** (about 10 GB/day at that pace,
  about $1.20/day at the $0.12/GB internet rate). The rest was queue
  polls.
- This VM is a request storm but not an egress driver: about 77,000
  reads of Novig offset-ladder files in sampled windows total **42.6 MB**
  (the whole prefix is 6.9 MB).
- The bucket's total sent rate is 40–48 GB/day (Cloud Monitoring,
  Dec 17–26), but most of the non-desktop share is read by the project's
  own in-cloud service accounts (Cloud Run's mlb-betting-sa and the
  recorder VM, same region), which is not billed as internet egress.
  The 41 GB/day figure overstates the billed part.
- The Dec 17–26 reader cannot be named retroactively: no access logs
  existed before Dec 27, 00:13 CT. Today's evidence is consistent with
  the Dec 17 step-up being the desktop's job pulls (its first unattended
  day, with heavy-fit jobs claimed Dec 16–24), but that is inference,
  not log proof.

## Expected saving

- December pace before this pause: about $200 through Dec 26, running
  about $9–11/day (Dec 26 reconstruction; no billing export exists, so
  per-line dollars are reconstructed, not exact).
- This pause takes the desktop job-pull egress to about zero. At
  today's measured desktop pull pace that is worth about **$35/month**;
  in a month where heavy-fit packages are queued at the Dec 17–26 rate
  it is worth up to the reconstruction's full download line, about
  **$90–150/month**. The honest planning figure is the range, with
  $35/month as the measured floor.
- The total GCP bill will not fall by the full 41 GB/day download line:
  much of that traffic was never billed, and the contest-stack sleep
  (about $95–135/month, applied Dec 27) is a separate, larger cut.

## Resume procedure

1. Luc says resume (a date or "when I'm back at the desktop" both work;
   the desktop is unattended until Dec 29, 2026 anyway).
2. Re-enable from this manifest: there are no disabled GCP or VM jobs
   to re-enable. Resume = lift the no-submit order, and, if Luc ended
   the desktop task, start BeezyDesktopRunner again on the desktop (or
   just log on; it starts at logon).
3. Verify: `gcloud storage ls gs://concrete-crow-445205-m4-mlb-data/desktop-runner/queue/`
   answers, one smoke job (`jobs/smoke.json` in the runner package)
   completes end to end, and the scheduler fleet still reads
   87 ENABLED / 13 PAUSED plus whatever Luc changed in between.
4. Expect a burst of stale alerts on resume (guards and banks aged
   through the pause). Batch them, deduplicate repeats of the same
   failure, and keep no-page items for the next routine report.
5. Re-check the egress rate 24 hours after resume in the audit logs
   (caller 205.178.32.13 / Windows user agent) against the ~10 GB/day
   active-job pace recorded here.

## Resume checklist (added Dec 28, 2026, Luc approved)
- Egress discipline on resume: objects the desktop downloads travel compressed (JSONL/CSV-class payloads compress ~12:1, per the Dec 27 tape rolls); the desktop decompresses locally. Fix the double-read found in the December analysis (each file was being read twice) in the same pass; the two stack. Code zips are already compressed and gain nothing. Size the expected saving from the bucket access logs (logging on since Dec 26-27) before the first heavy window.

## Bounded resume window (Dec 31, 2026, Luc's order, now closed)

Luc ordered a bounded exception on Dec 31, 2026 (11:31 AM CT): resume
the desktop for the MOD-68 grade and the MOD-50 heavy phase only,
with every transfer compressed, then re-pause. What ran on
DESKTOP-0J6E5EV: the resume smoke job (passed), MOD-68 grade attempt
and its one allowed retry (both failed on gcloud transfer plumbing;
no grade produced; record in MOD-68-GRADE-2026-12-31.md), and the
MOD-50 heavy phase (completed, exit 0; record in
MOD-50-HEAVY-PHASE-2026-12-31.md). Window closed the same day:
`desktop-runner/queue/` verified empty, nothing claimed-pending, and
the no-submit order is back in force exactly as before the window.
The desktop-side runner task was never stopped by this window; the
pause remains the no-submit order plus the empty queue. One durable
lesson from the window: the grade codes' Python-subprocess gcloud
calls are unreliable on this host (extensionless-shim WinError 193,
then copies exiting 0 without landing files at the target path);
wrapper-side PowerShell gcloud transfers with relative file
destinations are the proven route, and the MOD-50 job used them end
to end.

## Bounded resume window 2 (Dec 31, 2026, Luc's order, OPEN)

Luc ordered a second bounded exception on Dec 31, 2026 (12:35 PM CT):
"Run MOD-68 once more with the proven transfer pattern", then
re-pause. Scope is the MOD-68 grade only, rerun with wrapper-side
PowerShell transfers and the bootstrap in --local mode (the MOD-50
pattern from window 1), after the first window's two transfer
failures produced no grade. Every transfer compressed (code as gzip;
inputs are parquet, natively compressed). Pre-submit verification on
the VM: PREREG.md SHA-256 unchanged
(ff808b01d1ee21145f3130f0f1d4908cc151d6a634b581a6ac687c170a046c34);
the pre-flight assertion suite re-run against the bucket-staged
inputs passes all 8 assertions and reproduces the saved preflight
report exactly; bucket input sizes match the first window's verified
record object for object, and SHA-256 hashes of all seven input files
are recorded in the run-2 report and embedded in the job wrapper,
which re-verifies size and hash on the desktop before compute.
Window close-out (re-pause verification) is appended below when the
run lands.

Window 2 close-out (same day): the MOD-68 grade ran once on the
proven pattern and landed (job mod68-pace-totals-test-run2,
DESKTOP-0J6E5EV, exit 0, 91.85s; smoke job passed immediately
before). Frozen bar NOT met on either leg (pooled ΔMAE +0.1211
[+0.0590, +0.1842]; season ΔRMSE intervals entirely above zero in
2022-23 and 2023-24); full record in
MOD-68-GRADE-RUN2-2026-12-31.md. Re-pause verified at close:
`desktop-runner/queue/` is empty, the run's claimed/ entry is a
finished-work record with its result on file (status ok), nothing
is claimed-pending, and the no-submit order is back in force
exactly as before the window. The desktop-side runner task was
never stopped; the pause remains the no-submit order plus the
empty queue.
