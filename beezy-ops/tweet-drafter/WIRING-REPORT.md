# Tweet drafter wiring report — Dec 2, 2026

Owner decision (Dec 2, 11:28 CT): pause the three old Cloud Run
Gemini-copy schedulers and wire the rebuilt analysis-first drafter to
the Discord #tweet-queue in their place. This lane built the wiring.
It did not touch the Cloud Run jobs, the schedulers, or the bot
project (the parent paused the schedulers in parallel), and it made
no live post.

## What was built (all in ~/workspace/beezy/tweet-drafter/)

- **post_queue.py** — the queue poster. Takes completed draft texts
  and posts each one to the #tweet-queue webhook as its own message,
  in order, for Luc's 1-tap approval; nothing posts to X from here.
  The webhook URL comes from Secret Manager `discord-webhook-tweets`
  (fallback `discord-ops-webhook-url`), fetched at runtime with
  gcloud and held in memory only: it is never printed, logged, or
  written to disk, and every error message is built so it cannot
  contain it (a test proves this). Fails closed: neither secret
  resolving means QueuePostError and nothing posted. An empty draft
  list returns 0 without even resolving the secret. All drafts are
  length-checked against Discord's 2,000-char limit before the first
  post, so a bad draft cannot leave a partial sequence. Both secrets
  were verified to resolve during this build (checked by exit code
  and value length only; the values were never printed).
- **run_daily.py** — the daily runner. Generalized from
  run_samples_dec2.py with the same tape scan, evidence assembly,
  thesis library, eligibility rules, and points/PRA bans; nothing was
  loosened. Each rebounds candidate is thesis-evaluated AND put
  through the full drafter.build_draft pipeline; only a draft that
  completes and passes selfcheck.verify counts as complete. It then
  hands complete drafts to post_queue, writes samples-YYYY-MM-DD.md,
  and appends one line to run_log.jsonl (drafts posted, candidates
  evaluated, gate stops by reason). `--dry-run` prints exactly what
  would be posted and never calls the webhook. `--slate` defaults to
  today in America/Chicago. Assists/threes/points get tape-only
  tallies, as in the Dec 2 samples; they produce no drafts.
- **test_post_queue.py** — mocked-webhook tests (below).
- **CRON-BODY-DRAFT.md** — the prepared cron job body for a daily
  11:00 America/Chicago run (the old picks cadence), reporting one
  line: drafts posted N, or "queue silent today". Not installed.

## Dry run on today's slate (2026-12-02, --dry-run, no post made)

- Candidates evaluated: 160 rebounds candidate sides; unevaluable: 31
  (tape name forms with no banked-log match, plus a few short logs).
- Drafts completed: 0. Drafts that would post: 0.
- Gate stops: no_sanctioned_probability, 160 of 160. No lane has
  banked a sanctioned probability for tonight's slate, so every
  candidate stopped at the eligibility gate and the queue would have
  stayed silent. That is the designed behavior, not a failure.
- Cross-check against the Dec 2 samples run: same 11 games, same
  injury freshness (Dec 1, 23:45 ET official report), same
  absence_opportunity fires (9, clearest case Aday Mara over 5.5 with
  Cason Wallace out). The candidate count differs (160 vs 194)
  because this scan read a newer tape batch (newest batch 17:47Z vs
  15:57Z) roughly two hours later; main-line selection and the player
  pool move with the tape.
- The full dry-run output and the day's samples file are on disk:
  samples-2026-12-02.md (regenerated in place by this run) and
  run_log.jsonl (one dry_run line appended).
- Runtime note: the first dry-run attempt was lost to a runtime
  restart at about 19 minutes with no partial effects (the runner
  writes only at the end); the detached re-run completed in about 11
  minutes. A full scan takes on the order of 10-30 minutes because
  the pipeline re-reads the box master per player (inherited design);
  the 11:00 CT slot leaves ample room before evening tips.

## Tests

- test_post_queue.py: 5 of 5 pass (pytest, mocked webhook, no real
  HTTP, no real secret). Coverage: drafts post in order with the
  right payloads; an empty list posts nothing and never fetches the
  secret; a missing secret fails closed with zero HTTP calls; an HTTP
  failure mid-sequence reports the count posted and never leaks the
  webhook URL into the error; an oversize draft is rejected before
  any post.
- Existing self-check still passes: run_samples.py over demo_picks
  regenerates samples.md with both real drafts at Self-check: PASS,
  and the Hield points demo is still killed by the points ban gate.

## Scope limits (per the brief)

- This wires the picks/morning draft path only. The old recap and
  reply-ammo modes have no equivalent in the new drafter; none was
  built, and they stay paused.
- The deterministic settlement mode is untouched, as is everything
  it depends on. Nothing in ~/workspace/beezy-discord-bot/ was
  modified.

## The exact enable step for the parent

Install the cron job from CRON-BODY-DRAFT.md (daily 11:00
America/Chicago, body as written). No code change is needed:
run_daily.py defaults to live mode and posts only complete,
self-checked drafts; on the current evidence most days will complete
zero drafts and the queue will stay silent until a lane banks
sanctioned probabilities into the pipeline. First live run should be
read against run_log.jsonl (drafts_posted) and the queue itself.

## Registry and staging

- WORKSTREAMS.md OPS-37 row updated with the wiring note ("wiring
  built Dec 2, schedule pending parent enable").
- Staged for the beezy-ops branch at
  ~/workspace/beezy-dec2-wiring-stage/beezy-ops/tweet-drafter/:
  post_queue.py, run_daily.py, test_post_queue.py,
  CRON-BODY-DRAFT.md, WIRING-REPORT.md. The parent pushes.
  (samples-2026-12-02.md and run_log.jsonl are runtime outputs in the
  working dir, not staged.)
