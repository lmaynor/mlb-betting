# Free ladder banking: ON (Nov 12, 2026)

## Bottom line

The ladder banking Luc approved is live and verified from the sink itself. Every alternate-ladder quote the NFL sweep already receives is now banked at rung level, backfilled to the first saved payload (Oct 4, 2026) and kept current by a scheduled job that runs every 15 minutes. Total banked so far: **182,386 quotes from 2,020 raw payloads across 27 days**. Zero new ParlayAPI credits were spent at any point: everything comes from payloads the sweep was already saving.

- Sink: `gs://concrete-crow-445205-m4-mlb-data/EVSweep/nfl_props/alt_ladder/{ET day}.jsonl.gz`
- Code: PR **#245** (branch `feat/alt-ladder-sink`), open for Luc's merge as usual
- Running job: Cloud Run job `ev-alt-ladder-extract` (us-central1), scheduler `ev-alt-ladder-extract-q15`, every 15 minutes, America/Chicago, ENABLED
- Retention: event-based holds set on all 2,020 banked raw payloads, zero failures

## What was built

`ev/alt_ladder_sink.py` extracts the discarded quote stream from the banked raw ParlayAPI payloads (`EVSweep/nfl_props/raw/`). A quote lands in the sink when the consensus path cannot use it as a plain main-line price:

- its market is an alternate market, or
- it is one-sided (the stream `ev/props.py` counts as `n_onesided` and throws away), or
- its book posts two or more points for the same player and stat in the payload, meaning it is part of a ladder. The main rung is kept too, so each ladder is complete.

That one rule captures both sources the brief named: Novig's two-sided ladders and the one-sided quotes (Bovada milestones, DFS app ladders) ride inside the same payloads, so no separate Novig client path was needed.

Schema, one row per quote: source, sport, stat, alt flag, book, is_dfs, player, player_norm, player_id, team_hint, game_key, event_id, rung (the line), over_odds, under_odds (either can be null on a one-sided quote), two_sided, quote_ts, commence_ts, mins_to_kick, raw_object (the payload it came from). **commence_ts is on every row**, so the pre-kickoff filter that the 2025 BettingPros archive failed is computable from the sink alone. Verified: all 182,386 banked rows satisfy quote_ts < commence_ts.

Route choice, per the steering clarification: the in-sweep change to `ev/props.py` was **not** built. Extraction from the payloads runs every 15 minutes, while the sweep itself fires every 2 hours on weekdays and every 30 minutes on Sunday mornings, so the sink is current within one sweep cycle in every cadence. Touching the live sweep path would have added risk for no freshness gain.

## Retention: what was found, what changed

Found: the bucket has **no lifecycle rules, no versioning, and no retention policy**. The raw payloads were safe only by neglect: nothing deleted them, and nothing guaranteed them.

Changed, two layers:

1. Backfill pass set an **event-based hold on every one of the 2,020 banked raw payloads** (2,020 set, 0 failures; a sampled payload from 2026-10-04 was read back with `event_based_hold = True`). A held object cannot be deleted or overwritten until someone deliberately releases the hold.
2. The extractor job sets the same hold on every raw payload it processes, so new payloads are protected as they are extracted. Holds there are best-effort by design: a failure is logged and counted, never fatal to banking.

A bucket-level retention policy was rejected on purpose: it would also freeze operational files that are supposed to be overwritten (for example the sweep's latest-state objects) and break the sweep. Per-object holds protect exactly the payloads and nothing else.

## Backfill

All 27 banked raw days, 2026-10-04 through 2026-11-12, were extracted: 2,020 payloads in, 182,386 rows out. Counts below were read back from the sink files themselves, not from run logs.

Rows by book: Novig 75,951 (61,294 of them two-sided), Bovada 72,618, FanDuel 11,191, Underdog 10,855, DraftKings 2,994, Caesars 2,244, bet365 1,641, BetMGM 1,156, Fanatics 1,078, Parx 880, Sleeper 844, BetRivers 791, Hard Rock 64, theScore Bet 45, Fliff 34.

Rows by market: receiving yards 67,651; receptions 37,174; rushing yards 32,454; anytime TD 27,079; passing yards 15,931; passing TDs 1,954; rushing attempts 93; pass attempts 28; pass completions 22.

One housekeeping note: the sink also holds a `2026-11-10.jsonl.gz` file with 0 rows. No raw payloads exist for that day (no sweep ran), and the job's trailing 3-day window writes the day file anyway. Harmless, and it makes "no data that day" explicit rather than ambiguous.

## Deployed

- Image: `gcr.io/concrete-crow-445205-m4/mlb-betting-feeds:alt-ladder-20261112` (built from the PR branch; the job pins this tag until the code merges to main and a main image roll runs, per the note in the deploy script)
- Job: `ev-alt-ladder-extract`, created by `deploy/setup_alt_ladder_sink.sh`, service account `mlb-betting-sa`, 1 GiB, 900s timeout, max retries 0, bucket supplied via the existing `mlb-gcs-bucket` secret. The scheduler-invoker run.invoker binding the Novig jobs needed was applied to this job as well.
- Scheduler: `ev-alt-ladder-extract-q15`, `*/15 * * * *` America/Chicago, ENABLED, first firing 16:45 CT Nov 12.
- Proof run: manual execution `ev-alt-ladder-extract-7xlhw` completed successfully in Cloud Run, re-extracting the trailing 3 days and reproducing the same row counts (extraction overwrites each day file wholesale, so re-runs repair rather than duplicate).

## Verification from live data

Tonight's game (Washington at New York Giants, kickoff 2026-11-13T01:15Z) is in the sink with full ladders. Example rows, Novig receiving yards for Antonio Williams, quoted 2026-11-11T12:02:15Z, game key `nfl:2026-11-12:WAS@NYG`:

- rung 19.5: over -456 / under +317, two-sided
- rung 24.5: over -300 / under +223, two-sided

Both rows carry commence_ts `2026-11-13T01:15:00+00:00` and mins_to_kick 2232.8, and point back to their raw payload object.

## Tests

Six new tests in `tests/test_alt_ladder_sink.py`, all passing (re-run clean after deployment): a one-sided quote in a fixture payload lands in the sink with all fields; a Novig ladder rung lands with both sides; the `n_onesided` counting path in the sweep is untouched; day extraction is idempotent. The wider sink/props/novig suites passed at 81 tests when the PR was built.

## Not built, on purpose

- **ff_opportunity banking**: flagged as a noted follow-on only, per the brief. It is a separate data source (not present in these payloads), so it is not a trivial add-on to this build; if Luc wants it, it is its own small job.
- OddsAccum tier="full", BestBook hourly archiving, and the BettingPros crawl-timing fix were out of scope and untouched.
- One process note: PR #245's open state is as recorded when it was opened earlier today; the GitHub connector's current read tools do not expose a pull-request lookup, so its live state was not re-verified in this final pass. The local branch is clean at commit b044e99.
