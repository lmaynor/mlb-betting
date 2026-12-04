# PR #334 post-merge evidence check — Nov 18, 2026

**Question (Luc, Nov 18, 2026, 00:11 CT):** PR #334 ("OPS-15: parallelize BettingPros live crawls
under a shared rate limiter") was merged before the A/B lane's evidence report was reviewed. Is the
merged change safe to deploy at the next image rebuild?

**Bottom line: YES — safe to deploy at the next rebuild.** The evidence report had in fact landed
(it is the A/B EXECUTION RECORD in `gcp-deep-efficiency-2026-11-16.md` and the OPS-15 registry row);
what was missing was the review. This check recovered that record, verified the merged code is
exactly the code that was A/B-tested, re-ran the tests on merged main, re-ran the live A/B tonight
on both sports, and confirmed the deployed jobs are still on a pre-#334 image. No defect found.

---

## (a) What #334 actually changed

Merge commit `92a7aa9` (Nov 18, 2026 06:06 UTC), one branch commit (`627ae05`), 3 files:

- `ev/bettingpros_events.py` (+160/−30 in effect): markets are fetched concurrently
  (`ThreadPoolExecutor`, `BP_WORKERS` env, default 6, one session per worker thread). Every HTTP
  call in the crawl — events, market resolution, offer pages, retries — goes through a
  `_CountingSession` whose `get()` first acquires one shared `_SpacingLimiter` (0.8s default):
  successive releases are at least one interval apart, no bursting, so the site sees at most one
  request per 0.8s from the whole crawl, same as the serial pacing it replaces. The old per-page
  sleep inside `fetch_offers_paged` is now `delay=0` (that parameter only ever controlled the
  between-page sleep; pagination still terminates on `page >= total_pages or empty batch` — verified
  in `mlb_core/odds/bettingpros_props.py`). The serial per-market and per-day sleeps are superseded
  by the limiter.
- `mlb/runners/bettingpros_live_props.py` (1 line): startup jitter 5–30s → 0–5s.
- `tests/test_bettingpros_events.py` (+108): the new concurrency/limiter tests.

Semantics preserved, verified line by line in the diff:

- **Error isolation identical:** a market whose offers fetch raises returns an error record, lands in
  `errors`, and is marked `error: True` in `per_market` — same as serial. A failure to list events
  still raises (nothing publishes). A row-builder exception still fails the whole crawl in both
  versions (builders were outside the try in serial too).
- **Merge order deterministic:** futures are collected in submission order
  (`[f.result() for f in futures]`), so rows merge in the same market order as the serial loop.
- **Request accounting identical in construction:** main-session requests (events + market
  resolution) plus the sum of per-worker per-market deltas.
- **Blast radius:** `crawl_sport`'s only caller is the bp-live runner (bp-live-nba / -nhl / -nfl).
  `publishable()`, `write_latest`, and the downstream reader in `ev/daily_projections.py` are
  untouched. `bp-backfill-*` jobs do not use this path.

## (b) BettingPros completeness

### Recovered Nov 16 record (run-grade, from `gcp-deep-efficiency-2026-11-16.md`)

Back-to-back live runs on the same evening slate, serial = production code, both arms local `--out`
runs (no bucket writes); the underlying data did not move between arms (identical
`newest_quote_update`), so the test was exact:

| Sport | Serial | Parallel | Requests | Quotes | Errors |
|---|---|---|---|---|---|
| NHL | 129.5s | 86.6s (−33%) | 107 = 107 | 3,210 = 3,210 | 0 = 0 |
| NBA | 181.3s | 103.9s (−43%) | 128 = 128 | 5,909 = 5,909 | 0 = 0 |

Digest: identical event id sets, identical (event, book, market) pairs (NHL 179, NBA 678), identical
outcome sets (NHL 4,302, NBA 11,056 — identical even including prices), identical per-market row and
request counts. Expected saving ≈ $4/mo of the family's ~$10.90/mo.

### Post-merge verification, tonight (Nov 18, 2026, ~00:15–00:20 CT)

- **Merged code = tested code.** The merged diff (above) is the single-commit branch the A/B record
  describes, point for point (BP_WORKERS default 6, shared 0.8s limiter, jitter cut bundled).
- **Tests re-run on merged main** (scratch clone of current main): 39/39 across
  `tests/test_bettingpros_events.py` and `tests/test_bestbook_events.py` — the same count the A/B
  record cites.
- **Live A/B re-run, serial (pre-merge main `32dac10`) vs parallel (merged main), local `--out`
  runs, bucket untouched:**
  - **NHL — exact.** 36 = 36 requests, 0 = 0 errors, identical `newest_quote_update`
    (2026-11-18 06:15:23, slate static between arms), identical counts (1,747 quotes), identical
    `per_market` (offers/rows/requests per market), identical event sets, identical 90
    (event, book, market) pairs, and all **2,601 flattened outcome rows identical including
    prices**. 35.2s serial vs 31.6s parallel (thin early-morning slate: 3 priced events).
  - **NBA — identical modulo live market movement.** The slate moved between arms
    (`newest_quote_update` 06:17:33 → 06:19:22), so exact price identity is not expected and did not
    occur: 5,074 outcome keys shared, of which 281 (5.5%) changed price between arms (e.g.
    Michael Porter Jr. assists Under −225 → −134 on Novig) — direct proof the differences are
    market movement, not code. 89 keys serial-only vs 105 parallel-only (quote churn; 20 of the
    serial-only are the same player/book/market repriced at a new line). In every market whose
    counts differed, the parallel arm captured **more** rows (ast +17, pra +21, threes +20,
    reb +13, pa +15 on equal offer counts) and more offers where offers changed (double_double
    79 → 81, hence requests 113 → 114: one extra page). A drop defect in the parallel code would
    cut the other way; none is visible. 136.7s serial vs 92.9s parallel (−32%).
- **Code-level drop-path audit (audit-grade, all paths):** limiter (paces, never drops — a request
  is delayed, never skipped); pagination (delay is sleep-only); dedupe/re-keying (row builders
  untouched by the diff); queue behavior (no queue — futures are awaited in order, exceptions
  propagate exactly as serial); retries (inside `bp.api_get`, still paced by the same session
  limiter).

**Completeness verdict: the parallel crawl captures everything the serial crawl captures.**
Run-grade on NHL (twice: Nov 16 at 107 requests / 3,210 quotes, tonight at 36 / 1,747, both exact)
and on the Nov 16 NBA slate (128 / 5,909, exact); tonight's NBA re-run is consistent with that
verdict under a moving slate.

## (c) NHL trained-scorer 1-CPU A/B — recovered, already run

This was the second half of the same lane's assignment, and it **was run** on Nov 16, 2026 (full
record: the A/B 2 addendum in `gcp-deep-efficiency-2026-11-16.md`). A throwaway 1-CPU copy of
`nhl-trained-score` (identical image/args/env, 4 GiB memory, CPU 4 → 1) ran once on the live evening
input:

- **Outputs row-identical:** 1,963 prediction rows both sides, zero rows unique to either, zero
  value differences; the only differing field is the run timestamp.
- **Wall time:** 335.4s at 1 CPU vs 207.4s / 236.8s for the standing 4-CPU config the same day
  (+~45%, far inside the 1,800s timeout; the job runs 3×/day).
- **Saving ≈ $1.09/mo** at list prices (less than the ~$1.70 desk estimate, which assumed no
  wall-time growth).

Verified tonight: the standing job still runs **4 CPU / 4 GiB** (the right-size was recorded as a
spec, never applied — it is a config change and Luc's separate call, **not part of PR #334**), and
the throwaway `nhl-trained-score-ab1cpu` job is deleted, as recorded. Nothing remains to run for
this item; the only open step is Luc's decision on the config change itself.

## (d) Deployed jobs confirmed still on the pre-#334 image

All three bp-live jobs (nba / nhl / nfl) pin the same image:
`gcr.io/concrete-crow-445205-m4/mlb-betting-feeds@sha256:baa92ceb…`, whose registry upload timestamp
is **2026-11-11 14:56 UTC** — a week before the merge (Nov 18 06:06 UTC) and before even the A/B
runs. The parallel code has never run in production; every BettingPros bank since the merge was
written by the serial code. The jobs continue to execute successfully on that image.

## (e) Bottom line

**Safe to deploy at the next image rebuild.** No fix needed, no revert warranted.

- Completeness: run-grade (two exact-match live A/Bs on NHL, one exact on NBA, one moving-slate
  NBA re-run fully attributed to market movement) + audit-grade drop-path review of the merged diff.
- Scorer A/B: run-grade, recovered from the Nov 16 record; its config change is a separate,
  still-open decision for Luc (≈ $1.09/mo) and is not gated on #334.
- Deployment state: verified by registry timestamp — production is untouched by #334 until a
  rebuild, so deploying it later carries no catch-up risk.

One process note for the record: the evidence was never actually missing — it was filed inside the
OPS-15 memo and registry row on Nov 16. What failed was the hand-off: nobody routed the record to
Luc for review before the merge. The numbers were sound; the routing was not.
