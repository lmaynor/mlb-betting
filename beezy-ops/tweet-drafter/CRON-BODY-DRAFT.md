---
id: tweet-drafter-daily
title: Tweet drafter daily queue run
enabled: true
mode: task
schedule:
  kind: cron
  timezone: America/Chicago
  expr: "0 11 * * *"
delivery:
  - chat_id: 54d72c3d-9a4f-4762-800b-0e91775f06fe
---

DRAFT — NOT INSTALLED. Prepared Dec 2, 2026 by the wiring lane; the
parent installs this job after review. It replaces the paused Cloud
Run mlb-tweet-picks cadence (daily 17:00 UTC) at the same 11:00
America/Chicago slot. Do not create a second copy of this job.

Run the analysis-first tweet drafter's daily queue pass:

~/workspace/.minutes-venv/bin/python ~/workspace/beezy/tweet-drafter/run_daily.py

The runner scans today's slate, runs the gated pipeline, posts any
complete self-checked drafts to the Discord #tweet-queue (each draft
its own message, for Luc's 1-tap approval; nothing posts to X), writes
samples-YYYY-MM-DD.md in ~/workspace/beezy/tweet-drafter/, and appends
one line to run_log.jsonl there. Run it exactly as written: never add
--dry-run in the scheduled job, and never pass --slate.

Report exactly one line to the chat, taken from the runner's final
stdout line (or the last line of run_log.jsonl):

- If drafts posted is greater than 0: "Tweet drafter: drafts posted N (M candidates evaluated)."
- If drafts posted is 0: "Tweet drafter: queue silent today (0 drafts, M candidates evaluated)."

An empty day is the designed behavior of a gated pipeline, not a
failure: the queue receives nothing when no draft honestly completes,
and the silent line above is the whole report. Do not add commentary,
do not retry, and do not loosen any gate to make the queue busier.

If the runner exits nonzero (its summary line carries a POSTER ERROR,
meaning complete drafts existed but the #tweet-queue webhook failed
closed), report that plainly in one line instead, naming the error.
If the runner itself cannot start (missing interpreter or file), say
so in one line.
