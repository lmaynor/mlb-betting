# Provisioning run (second) — held banking/logging jobs

Date: Nov 13, 2026 (evening CT; all GCP timestamps below are UTC, CT = UTC−6).
Project: concrete-crow-445205-m4, region us-central1, bucket concrete-crow-445205-m4-mlb-data.
Authorization: Luc, "Do everything" (Nov 13, 2026).

## What the first run had already done (found on arrival)

The first run produced no report, but it was not idle. Inventory at 03:08Z found the
CLV banker and NCAAF banker jobs + schedulers already created minutes earlier
(03:00–03:02Z), evidently by running the repo's own setup scripts. It had NOT
created the NHL logger jobs, the DEC-08 jobs, or the Decisions capture jobs, and
it had not executed the NCAAF jobs. This run verified what existed by banked
output, executed what had never run, and provisioned the rest.

## Item 1 — CLV banker (BNK-01, PR #221): PROVISIONED (by first run), verified banking

State found: jobs and schedulers already existed, created 2026-11-14T03:00:31Z
(prop-clv-close-nba) and 03:01:12Z (prop-clv-close-nhl) via
deploy/setup_prop_clv_banker.sh. Nothing created by this run; nothing reconfigured.

- Jobs: `prop-clv-close-nba`, `prop-clv-close-nhl`
  (`python -m ev.prop_clv_banker capture --sport …`, feeds image, max-retries 0).
- Schedulers (all ENABLED, UTC): per job `eve` */5 22-23, `late` */5 0-3,
  `wknd` */5 17-21 Sat/Sun — 6 total, matching the setup script.
- Banked evidence: executions succeeding (NBA execution prop-clv-close-nba-n26h7
  completed 03:10:33Z in 21.5s; NHL execution completed 03:22:16Z). The closing
  sub-cap ledgers — written only by this banker — exist and are spending:
  `OddsAccum/basketball_nba/_credits_closing/2026-11.json` = 17 credits,
  `OddsAccum/icehockey_nhl/_credits_closing/2026-11.json` = 12 credits, both
  first entries tonight, under the 5,000/mo per-sport sub-cap.
- **CLV start date, stated plainly: the banker went live Nov 13, 2026.** The
  Nov 24 coverage test presupposed a 14-day live run; it will have 11 days.
  No bar was adjusted.

## Item 2 — NCAAF banker jobs (BNK-02, PR #213): PROVISIONED (by first run), verified banking

State found: jobs `ncaaf-bank-bp` (created 03:02:02Z) and `ncaaf-bank-kalshi`
(03:02:35Z) plus both schedulers already existed — they are PR #213's own jobs
(deploy/setup_ncaaf_banking.sh), not older partial state. Zero executions at
inventory time, so this run executed both manually (ncaaf-bank-bp-kccqq,
ncaaf-bank-kalshi-p9p4b; both succeeded ~03:17Z), and scheduler firings followed.

- Schedulers (ENABLED, UTC): `*/20 * * 8-12,1 *` for both jobs.
- Banked evidence (tonight's timestamps):
  - `Odds/bettingpros_live/ncaaf/game_lines_latest.json` — 312,261 bytes,
    `fetched_at` 2026-11-14T03:22:38Z, 4-day slate window with real quotes.
  - `Odds/kalshi_live/ncaaf/game_lines_latest.json` — 218,843 bytes,
    created 2026-11-14T03:22:04Z.

## Item 3 — NHL logger jobs (BNK-03, PR #222, nhl.game.early_market): PROVISIONED by this run

State found: absent. PR #222 shipped the module only (spec
nhl-early-market-logger-spec-2026-11-11.md §4.1/§5 designs the jobs; no setup
script was included). Created mirroring the existing jobs' conventions (feeds
image, mlb-betting-sa, MLB_GCS_BUCKET secret, scheduler-invoker run.invoker
binding per job, OAuth schedulers):

- `nhl-early-market-log` — `python -m nhl.game.early_market log --dry-run`;
  scheduler `10,40 * * * *` UTC (48 runs/day, per spec §4.1/§6).
- `nhl-early-market-settle` — `… settle`; scheduler daily 13:00 UTC (after the
  12:30 UTC nhl-refresh-data masters, per spec).
- `nhl-early-market-report` — `… report`; scheduler daily 13:15 UTC.

Why --dry-run: spec Steps 4–5 require a dry-run week first and the judgment
clock starts on a declared date; no date has been declared. Picks logged in
this state are labelled DRY_RUN and excluded from the judgment pool. The
temperature artifact is the in-code FROZEN_TEMPERATURES (version
temperature_v0_unfitted, T=1.0); the §4.3 offline fit remains a separate step.

First-run evidence: all three jobs executed green at 03:22Z (executions
nhl-early-market-log-ln9rd, -settle-qzfmq, -report-xbzf5). The log run loaded
16 game-line events from `OddsAccum/icehockey_nhl/raw/2026-11-13/game_lines_2001.json`
and produced **0 qualifying picks** — the correct output at 22:22 CT, when
tonight's games have already dropped and the gate requires quotes ≥6h
pre-drop. The module writes no picks file on a zero-pick pass, so
`NHL/early_market/` is still empty; the first banked picks are expected from
tomorrow's early snapshots for Nov 14 games. The pipeline is verified
end-to-end against live data; the sink fills on the first qualifying window.

## Item 4 — DEC-08 first-basket / first-TD accumulator (PRs #235/#236/#238): jobs created, BLOCKED on a code gap; schedulers paused

State found: absent. Created via the repo's own scripts
(deploy/setup_first_scorer_banking.sh, deploy/setup_first_scorer_outcomes.sh):

- `first-scorer-nba`, `first-scorer-nfl` — price banking, schedulers */15 UTC,
  FIRST_SCORER_BANK_ENABLED=1, NFL budget carve 500/mo per the script.
- `first-scorer-outcomes-nba`, `first-scorer-outcomes-nfl` — outcomes
  derivation, schedulers daily 14:30 UTC, FIRST_SCORER_OUTCOMES_ENABLED=1.

Blocker (in the merged code, not in provisioning): every execution fails at
container start —
`can't open file '/app/scripts/bank_first_scorer.py': No such file or directory`
(same for derive_first_scorer_outcomes.py). The Dockerfile copies only three
named scripts into the image (backfill_ev_history.py, kalshi_rfq_daemon.py,
bank_nba_designations.py; "the rest of scripts/ is local/ops tooling"), and the
DEC-08 PRs never added their two runner scripts. The underlying library modules
(nba/odds/first_scorer.py, nba/data/first_basket_outcomes.py,
nfl/data/first_td_outcomes.py) have no CLI, so no alternate in-image entrypoint
exists. Per this run's instructions the code was not changed.

This run did rebuild the feeds image from a clean checkout of origin/main
(a7a2ee8 → sha256:1da8e8d396eb636e72e71aa5e5d2b136b86b038c14d66d31afb9bf3dd955ba6e,
deploy/build_all_images.sh SKIP_PROD=1, as both setup scripts prescribe) and
re-executed all four jobs; the identical failure confirms the gap is in the
merged source layout, not image staleness. Side effect of the rebuild, by the
script's documented design: mlb-betting-ev:shadow and mlb-betting-bp-crawl:latest
were retagged to the same digest; mlb-betting:latest (production service) was
NOT touched.

Exact fix (one small PR, then rebuild): add to the Dockerfile, following its
existing per-script pattern —
`COPY scripts/bank_first_scorer.py ./scripts/bank_first_scorer.py` and
`COPY scripts/derive_first_scorer_outcomes.py ./scripts/derive_first_scorer_outcomes.py`
— then re-run deploy/build_all_images.sh (SKIP_PROD=1). Jobs resolve their
image tag at every execution, so no job changes are needed; unpause the four
schedulers at that point.

Actions taken here: all four DEC-08 schedulers are PAUSED so they do not fail
every 15 minutes until the fix lands. The failed runs spent zero ParlayAPI
credits (the runner never loaded). The outcomes script's step-1 hoopR backfill
question is moot until the runner can execute; BNK-09 records the ESPN NBA PBP
mirror as banked (Nov 11), so derivation inputs should exist once it can.

## Item 5 — Decisions capture jobs (BNK-04, PRs #264/#266): N6 provisioned; N5 blocked on its interface

### N6 line-change capture: PROVISIONED by this run

State found: absent. Created `decisions-n6-capture`
(`python -m ev.decisions_prep.n6_capture --out gs://concrete-crow-445205-m4-mlb-data/DecisionsPrep/n6_capture/capture_latest.jsonl`,
2Gi, 1800s timeout; scheduler nightly 13:30 UTC, after the 13:00 UTC
shift-chart bank). The module is GCS-native (GCS_BUCKET env + gs:// out), and
each run re-derives every banked team-game idempotently.

Banked evidence: manual execution decisions-n6-capture-mlvdt succeeded;
`DecisionsPrep/n6_capture/capture_latest.jsonl` written 2026-11-14T03:22:37Z
with **282 records** — the first-pass count, now recurring nightly. The dated
first-pass file (capture_2026-11-13.jsonl) is untouched.

### N5 corrections capture: NOT provisioned — exact blocker

ev.decisions_prep.n5_capture's CLI accepts only local filesystem paths
(--settled-dir, --games-master, --skater-master, --goalie-master, --out, all
pathlib.Path). Its inputs live in GCS: `NHL/paper_track/settled/*.jsonl`,
`NHL/games_master.csv`, `NHL/skater_boxscores_master.csv`,
`NHL/goalie_boxscores_master.csv`. No existing job pattern stages GCS inputs to
a local-path CLI. What is missing, exactly: a GCS-aware entrypoint for the
module (gs:// support like n6_capture has) or a staging wrapper script in the
image. Both are code changes, outside this run's scope. The documented cadence
(nightly, after the settlement jobs) can be applied the moment the entrypoint
exists.

## Summary

| Item | State on arrival | Result |
|---|---|---|
| 1. CLV banker (#221) | Jobs + schedulers created by first run (03:00Z) | Verified banking (executions green; closing ledgers 17 NBA / 12 NHL credits). Live since Nov 13, 2026 — 11 days by Nov 24, not 14 |
| 2. NCAAF banker (#213) | Jobs + schedulers created by first run (03:02Z), never executed | Executed; both sinks banked tonight (312 KB / 219 KB, 03:22Z) |
| 3. NHL loggers (#222) | Absent | 3 jobs + 3 schedulers created; all green; log in spec-mandated dry-run; 0 picks at 22:22 CT is the correct gate output |
| 4. DEC-08 (#235/#236/#238) | Absent | 4 jobs + 4 schedulers created, then schedulers PAUSED: runners missing from the Docker image (Dockerfile COPY gap); fix specified exactly above |
| 5a. N6 capture (#266) | Absent | Job + nightly scheduler created; 282 records banked 03:22:37Z |
| 5b. N5 capture (#264) | Absent | Blocked: local-path-only CLI vs GCS inputs; needs a GCS-aware entrypoint (code change) |

ENFORCE_TIERS was not touched. WORKSTREAMS.md was not edited.

---

## Reconciliation addendum (third pass, same night) — items 3, 5a, 5b updated

A third provisioning pass ran concurrently with the second and finished after
it. Where its verified state supersedes the sections above, the current state
is:

### Item 3 — NHL loggers: dry-run restored; scheduler timezone is America/Chicago

- The concurrent pass briefly overwrote `nhl-early-market-log`'s args without
  `--dry-run`; the spec-mandated dry-run state has been **restored**
  (`-m nhl.game.early_market log --dry-run`, verified by describe + a green
  manual execution). Picks remain DRY_RUN-labelled and excluded from the
  judgment pool until Luc declares a clock-start date.
- The log scheduler's timezone is **America/Chicago** (`10,40 * * * *`),
  matching spec §4.1's ":10/:40 CT" wording (the second run's report above
  says UTC; the cadence is 30 minutes either way). Settle 13:00 UTC and
  report 13:15 UTC are as the second run created them.
- Additional banked-output detail for Item 1 from this pass: NBA closing
  capture `OddsAccum/basketball_nba/2026-11-13/props_2210.csv` (110,165 B,
  03:10:29Z, run log 1,879 prop rows / 2 events priced) and NHL
  `OddsAccum/icehockey_nhl/2026-11-13/props_2210.csv` (32,009 B, 03:10:29Z,
  715 prop rows / 1 event); closing ledgers continued rising after the second
  run's read (NBA 23 credits, NHL 13 at last check). NCAAF game counts at
  03:17Z: BettingPros 118 games, Kalshi 121 games.

### Item 5a — N6 capture: scheduled job now writes dated files

- The `decisions-n6-capture` job's `--out` was changed from
  `capture_latest.jsonl` to a dated `capture_<YYYY-MM-DD>.jsonl` per run,
  per the fixture README ("writing a dated capture_<date>.jsonl per run").
  Scheduler unchanged: nightly 13:30 UTC, ENABLED.
- Banked evidence: `DecisionsPrep/n6_capture/capture_2026-11-14.jsonl`
  (703,983 B, written 2026-11-14T03:29:19Z) — 282 records, 141 games,
  241 with expected-lines context, exit(0). The `capture_latest.jsonl` from
  the second run remains in the prefix as that run's artifact.

### Item 5b — N5 capture: PROVISIONED and banked (supersedes the blocker above)

- The staging the second run found missing was supplied as provisioning glue
  around the merged module, with no repo code change: the job
  `decisions-n5-capture` stages the settled ledger
  (`NHL/paper_track/settled/*.jsonl`) and the three masters from GCS through
  the repo's own `mlb_core.storage` layer, invokes
  `ev.decisions_prep.n5_capture.main()` with the local paths its CLI
  requires, and uploads the dated output. Scheduler: `45 7 * * *` Etc/UTC
  (after `nhl-paper-settle` 07:30 UTC, per CAPTURE.md's "nightly after
  settlement"), ENABLED.
- Banked evidence: `DecisionsPrep/n5_capture/capture_2026-11-14.jsonl`
  (3,651,338 B, written 2026-11-14T03:30:27Z) — **5,353 records, 81
  unmatched, 31 corrections detected**, exit(0), exactly reproducing the
  Nov 13 manual first-pass counts on the same banked inputs.
- The underlying gap the second run identified is still real for the repo:
  the module has no GCS-native entrypoint. If the staging wrapper ever needs
  to change, the durable fix is the gs:// support the second run specified.

### Updated summary deltas

| Item | Current result |
|---|---|
| 3. NHL loggers (#222) | As second run, plus: dry-run restored after concurrent overwrite; log scheduler America/Chicago |
| 5a. N6 capture (#266) | Job now writes dated capture files; `capture_2026-11-14.jsonl` banked 03:29:19Z (282 records) |
| 5b. N5 capture (#264) | **Provisioned and banked**: `capture_2026-11-14.jsonl`, 5,353 records / 31 corrections, nightly 07:45 UTC |

Feeds image note: this pass also rebuilt `mlb-betting-feeds:latest` from
clean `origin/main` c0e642b (Cloud Build ad7dbb08, SUCCESS) after the second
run's rebuild; DEC-08's failure was re-confirmed identical on this image, so
the Dockerfile COPY gap stands as the second run specified it.
