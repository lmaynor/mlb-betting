# C3: MOD-36 Phase 0 audits and B2 pre-read verification

Worker: Claude Sonnet 5.5 fleet worker, item C3. Written Dec 28, 2026 (checks run 20:09 to 20:25 CT, 02:09 to 02:25 UTC Dec 29).
Branch: beezy-ops/sonnet-fleet-c3-mod36-phase0, based on origin/beezy-ops/reference-docs-2026-12-27 at 30553be0.
Governing ruling: beezy-docs/argon-rulings/2026-12-28-mod36-nba-pra-refinement-NEON-RULING.md (Q4 pre-read lock, Q5 Phase 0).
Support file: beezy-docs/fleet-2026-12-28/C3-assets/c3_phase0_checks.py (source only; reruns every number marked "script" below).
No B2 grade was read. Nothing was changed anywhere (GCS, Cloud Run, Scheduler, git remotes other than this branch).

## 0. Premise contradictions and headline (read first)

1. The nba-pra-pricing Cloud Scheduler job does not exist. The ruling (Q4, Q7, registry filing note) and the MOD-36 registry row say it is "PAUSED". Cloud Audit Logs show it was created and paused on Dec 4, never resumed, and DELETED on Dec 27, 2026 at 06:28:42 UTC by the project owner account, as one of a batch of scheduler deletions that evening. So "PAUSED" is stale; the true state is "no scheduler". The Cloud Run job nba-pra-pricing itself still exists, last ran Dec 7. Details in section 3a.
2. The Dec 1 slate "pool recall 100%" evidence was built with an injury report that is timestamped AFTER every game tip on that slate (231 of 231 rows). That is a point-in-time clock question the ruling's Borrow 5 audit exists to catch. Label: UNPROVEN as a leak (the generator code and its clock rule are off git), but the raw timestamps are real. Details in section 1b.
3. The staged data has no column named available_at anywhere. The Borrow 5 audit as worded (count rows where source available_at postdates the generator clock) cannot be run literally on what is reachable from the Mac. The nearest real column is banked_at_utc in the injury bank; as-of date columns exist in the trunk tables. Both were checked; neither stands in for the full audit.
4. Two of the three Phase 0 pieces that need dev-slate data are BLOCKED from the Mac (bit-identical rebuild; four-column pool table across dev slates). Exact specs are in sections 1 and 2.
5. The "99 player-games versus 99 rows" question is settled from code and from the data: they are the same unit. Section 3c.
6. The true post-Dec-3 forward count cannot be established from the Mac or GCS. Section 3d says exactly what is and is not countable.

Phase 1 readiness verdict (details in section 4): NOT READY. Do not read B2-Checkpoint yet.

## 1. Comb borrow 5: point-in-time clock audit and rebuild check

### 1a. What was run, and what it can and cannot say

Inputs (all read with `gcloud storage cp` / `cat`, read-only, from gs://concrete-crow-445205-m4-mlb-data/Models/nba-pra/inputs/, staged Dec 7, 2026 06:23 to 06:25 UTC):
- tables/priors_v2_snapshots.parquet, 119,217 rows
- tables/t2_minutes_mixture.parquet, 119,217 rows
- tables/t1_game_priors.parquet, 11,130 rows

Query (script, subcommand `clock`): for each table, count rows whose as-of column is not strictly before game_date. As-of columns: last_update_date (priors_v2, t2) and asof_date (t1).

Result (exact counts):

| table | rows | as-of column | as-of null | as-of >= game_date | as-of > game_date |
|---|---|---|---|---|---|
| priors_v2_snapshots | 119,217 | last_update_date | 940 | 0 | 0 |
| t2_minutes_mixture | 119,217 | last_update_date | 940 | 0 | 0 |
| t1_game_priors | 11,130 | asof_date | 28 | 0 | 0 |

Meaning: in the trunk tables, no row carries a last-update date on or after its own game date. The nulls are rows with no prior (first appearances; t1 shows 4 rows with reject_reason NO_PRIOR_LEAGUE_HISTORY, the other 24 null asof rows are not explained by that field and were not investigated).

What this is not: it is a proxy on game-date granularity for the trunk feature tables. It does not test the injury source, the availability pool, the forward state, or any clock finer than a day, and these tables carry no available_at column. The ruling's target ("count = 0 of rows whose source available_at postdates the generator clock") is therefore NOT demonstrated; only the trunk-table proxy is 0.

### 1b. The one source that does carry a bank timestamp: the injury bank

The injury-bank CSVs (gs://.../Models/nba-pra/inputs/injury-official/<date>/report_<date>_<HHMM>.csv) have columns report_ts_et and banked_at_utc. banked_at_utc is the closest thing in reach to available_at.

Slate 2026-12-01 (replay output gs://.../Models/nba-pra/verify/ops72-20261207/probabilities_KXNBAPRA_2026-12-01.jsonl, 231 rows, 8 games):
- Every row has injury_report_ts = 2026-12-01T23:45:00-05:00 = 2026-12-02 04:45:00 UTC.
- That report file (injury-official/2026-12-02/report_2026-12-01_2345.csv, 160 rows) has banked_at_utc 2026-12-02 04:46:47 UTC.
- The slate's tips run from 2026-12-02 00:00 UTC to 04:00 UTC (7 pm to 11 pm ET).
- Script `inj` result: rows_injury_report_ts_after_own_tip = 231 of 231; banked after first tip: true; banked after last tip: true.
- The 23:45 report lists both the Dec 1 games and the Dec 2 games, so it is a post-tip snapshot for the Dec 1 games, not a pregame one.

What it means: the Dec 1 slate that anchors "pool recall 100% vs box scores" used a post-tip injury snapshot (by its own timestamps). A true pregame clock would have used an earlier report. Whether the live generator would have picked a post-tip report on a real night depends on its clock rule, which lives in mod-pra-refinement/code/pra_forward_generator.py, not on git. So: the timestamps are verified; the conclusion that recall is inflated is UNPROVEN.

Other two reachable slates (outputs under verify/ops72-20261207/):
- 2026-12-03: 99 rows, injury_report_ts null on 99 of 99. No injury file is staged for any date after 2026-12-02 (listing of injury-official/ shows only 2026-11-27, 2026-11-28, 2026-12-01, 2026-12-02, plus an official/ subfolder with the same four dates).
- 2026-12-06: 227 rows, injury_report_ts null on 227 of 227. Same reason.
- All three slates carry feature_asof 2026-12-01 (forward_state was staged with state through Dec 1), including Dec 3 and Dec 6.

So within the three reachable slates the feature clocks are not identical: Dec 1 has a 23:45 ET injury report, Dec 3 and Dec 6 have none. The ruling's pooling condition for p_raw ("identical feature clock and unit definitions") is not met across these three slates as banked in GCS. (The slates in GCS are cloud verification replays, not the VM's live forward bank; the VM bank may differ. UNPROVEN either way.)

### 1c. Bit-identical rebuild check: partially evidenced, not done as specified

What could be checked from GCS: whether independent cloud executions reproduce each other.
- Dec 1 slate, stage1 run (computed 2026-12-04 11:18Z) versus ops55 run (2026-12-04 21:17Z): 231 rows each; strike_probs and pra_cdf identical on all 231; 36 rows differ only in exp_minutes, max abs difference 7.1e-15 (float noise, previously disclosed in the OPS-50 stage report per the registry text). 195 rows byte-identical excluding computed_utc.
- Dec 3 slate, stage1 versus ops55: 99 of 99 rows identical excluding computed_utc.
- ops72 versus ops55 (Dec 7 versus Dec 4): strike_probs and pra_cdf identical on 231 of 231 (Dec 1) and 99 of 99 (Dec 3), and p_raw equals strike_probs on every row.
This shows the cloud generator is deterministic on probabilities across executions with the same staged inputs. It does NOT show that the bank (dev frames, forward bank) rebuilds bit-identically from source: that needs the VM generator and the dev bank.

BLOCKED part: rebuild of the dev bank from source, compared byte for byte to the banked copy. Needs on the VM: mod-pra-refinement/code/pra_forward_generator.py plus its dependency chain, the dev bank. Spec for the VM owner: rebuild each dev slate with the same code hash and inputs, write to a scratch path, compare sha256 of each probabilities_KXNBAPRA_<date>.jsonl excluding computed_utc and exp_minutes noise (report both strict and noise-tolerant), report count identical / total.

### 1d. The full Borrow 5 audit, as it must be run on the VM

Audit (to run where the generator's feature tables with available_at live):
```
SELECT COUNT(*) FROM <feature_rows> WHERE available_at > generator_clock;
```
reported as an exact integer over the exact row denominator, per source (injury, lineup/pool, trunk priors, forward state), where generator_clock is the clock the generator uses for that slate (tip_utc minus the generator's stated lead, or run time). Needed from the VM owner: the table name that carries available_at, and the generator's clock rule. Target is 0. The Dec 1 injury-report timestamps above are the first rows to test; the script's `inj` subcommand is the template.

## 2. Comb borrow 4: four-column pool-quality table across dev slates

### 2a. Status: BLOCKED for the dev slates, validated on the one slate that is reachable

The dev slates' pregame pools are not in GCS or on this Mac. What is in GCS: pools for three forward slates (Dec 1, 3, 6). The trunk (player_game_repaired.parquet, 119,217 rows, staged copy) covers the "played" side through 2026-12-01.

Definition used (script, subcommand `pool`; the family file's game_id is an ESPN event id while the trunk game_id is an NBA id, so rows join on person_id within the slate date):
- given = distinct person_id in the slate's pool file (one row per player-game)
- played = trunk rows for that date with played_official not False and minutes > 0
- given_and_played, sat = given minus played, played_but_missed = played minus given

Partition identities, checked in the script's output: given = given_and_played + sat; played = given_and_played + played_but_missed. NOTE on the item wording: "the four columns sum to the banked pool size" holds only in this form (the pool size is the given column); the four named columns (given, played, sat, played-but-missed) overlap by construction, so the table reports the non-overlapping cells too. Flag for the parent if a different reading was intended.

Dec 1, 2026 slate (the single slate the ruling says is insufficient; output of `pool . pool 2026-12-01 2026-12-01`):

| date | given | given_and_played | sat | played_but_missed | played_total | given = played_in_pool + sat | played = played_in_pool + missed |
|---|---|---|---|---|---|---|---|
| 2026-12-01 | 231 | 159 | 72 | 0 | 159 | true | true |

This reproduces the registry's "pool recall 100%": 159 of 159 played players were in the pool, 72 of 231 given players did not play, 0 played-but-missed. It is a reproduction, not new evidence, and it inherits the post-tip injury-report caveat in 1b.

### 2b. What is reachable for the dev table, and what the VM owner must supply

Dev window per the registry row: Oct 21, 2025 to Jan 31, 2026. From the staged trunk (game_date joined from priors_v2_snapshots, 0 of 119,217 rows unmatched): 100 slate dates, 729 games, 15,828 trunk player-game rows, of which 15,815 meet the "played" definition above (13 rows excluded; the exclusions were not itemised). These are the expected "played" denominators for a dev table, from the trunk copy only.

Missing: the pregame pool for each dev slate (the "given" column), in the family_probs format or as (date, person_id) pairs. Run, per dev date D:
```
python -I c3_phase0_checks.py pool <tables_dir> <pool_dir> 2025-10-21 2026-01-31
```
with <pool_dir> holding probabilities_KXNBAPRA_<date>.jsonl for each dev date. Expected output: one row per slate, both identities true on every slate; any false row is a defect to report before the table is cited. The table then also needs the sum over slates and the per-slate recall = given_and_played / played_total (and precision = given_and_played / given).

## 3. B2 pre-read verification (ruling Q4)

### 3a. nba-pra-pricing scheduler state (read-only gcloud; project concrete-crow-445205-m4)

Checks, all read-only, time stamped UTC:
- 02:11 to 02:12: `gcloud scheduler jobs list --location=us-central1` returned 100 jobs; no name contains "pra". Rechecked with explicit limit and page size 500 at 02:14: 100 jobs, none containing "pra" anywhere in their JSON.
- 02:15 to 02:19: listed jobs across every Scheduler location gcloud reports; only us-central1 has jobs (100); none match "pra".
- 02:19:41: `gcloud scheduler jobs describe nba-pra-pricing --location=us-central1 --project=concrete-crow-445205-m4` returned: NOT_FOUND: Job not found.
- Cloud Audit Log (`gcloud logging read`, service cloudscheduler.googleapis.com, resource name containing nba-pra-pricing, last 60 days) returned exactly five entries: CreateJob 2026-12-04T10:53:07Z; PauseJob 2026-12-04T10:53:09Z (two entries); DeleteJob 2026-12-27T06:28:42Z and 06:28:43Z. Principal on all five is the project owner account. No ResumeJob entry exists in the window.
- The Dec 27 06:27 to 06:29 UTC window contains DeleteJob entries for many scheduler jobs (for example nhl-sog-pricing, contest-setup, novig-paper-executor-nhl-30m, ops55-trunk-materialize), so this was a bulk cleanup, not a PRA-specific act. I did not find the registry or ruling record of that cleanup (searched WORKSTREAMS.md for scheduler-deletion wording; not exhaustive).
- Cloud Run job nba-pra-pricing (describe, 02:14 UTC): exists, generation 5, last updated 2026-12-07T06:28:29Z, image gcr.io/concrete-crow-445205-m4/nba-pra-pricing, 10 executions total. Latest execution nba-pra-pricing-thkl2 created 2026-12-07T06:35:00Z, completed 06:37:28Z, succeeded. Executions: 3 on Dec 7 (all succeeded), 4 succeeded and 3 failed on Dec 4 (the failed ones created 10:53, 10:59, 11:08 UTC; cause not examined). No execution after Dec 7.
- Production output prefix gs://.../Models/nba-pra/family_probs/ holds no objects (listing at 02:17 UTC of the whole Models/nba-pra/ tree shows only inputs/ and verify/). The cloud job has never written a production forward slate; every output it ever wrote is under verify/.

Meaning: the scheduler is gone, not paused. Nothing in the cloud emits nightly PRA rows. Whatever forward rows exist since Dec 3 came from the VM desk generator (the registry says "emitting nightly rows from Dec 3"). Resuming a scheduler is no longer the question; recreating it would be a new action and is not authorized by the ruling.

### 3b. PR #401 state (gh api / gh pr view, checked 2026-12-29T02:09:49Z = Dec 28, 20:09 CST)

State OPEN, not merged (merged false, mergedAt null, closedAt null), isDraft false, mergeable MERGEABLE, mergeable_state clean. Title "OPS-72: MOD-37 generator-side rung calibration in nba-pra-pricing (RUL-20261207 Set C)". Head beezy-ops/ops-72-mod37-generator-side at a983025c589fc91fa4cfd47e60f81c430ab1476d, base main, one commit (authored 2026-12-07T12:49:44Z), created 2026-12-07T12:50:24Z, last updated 2026-12-07T12:51:27Z, 0 reviews. CI: test (Build workflow) SUCCESS, Vercel SUCCESS. The ruling's "PR #401 unmerged" is confirmed.

Side note: the deployed job (last updated Dec 7 06:28Z) already emits calibration_layer "MOD-37" rows, so the OPS-72 code was deployed from outside git before the PR was opened (PR commit is 6 hours later). origin/main contains no reference to nba-pra-pricing.

### 3c. Unit question: player-games versus rows (from code and data)

Code (PR #401 head, beezy-ops/cloud-model-migration/pra-pricing/verify_probs.py lines 19 to 25): rows are keyed `(r["game_id"], r["person_id"])`, one row per player-game. mod37_calibration.py function calibrate_row loops `for key, p in strikes.items()` inside one row, so the rungs live inside the row, not as separate rows.
Data (GCS verify outputs, counted by script-equivalent python): every file has 18 rungs per row (9.5 to 94.5 step 5), and distinct (game_id, person_id) equals row count in all five files: Dec 1: 231 rows, 231 keys, 8 games; Dec 3: 99, 99, 3 games; Dec 6: 227, 227, 7 games.
Result: in the family file, 1 row = 1 player-game = 18 rung probabilities. So "99 player-games" (MOD-36 row) and "99 rows" (OPS-50) are the same count on the generator side, and 131,220 = 18 x 7,290 holds for the holdout structure. This does NOT settle the Kalshi side: the number of quoted rungs per player-game on Kalshi is not 18 by construction and lives in the BestBook/VM bank. The ruling's rule stands: count n in unique player-games.

### 3d. True post-Dec-3 forward count

Not establishable from the Mac or GCS. What is countable:
- GCS verify slates: Dec 3: 99 player-games (3 games); Dec 6: 227 player-games (7 games), the latter a retroactive cloud run on Dec 7 (replay-scored, not live-emitted, and generated with no injury report; see 1b). Dec 1 (231) pre-dates the Dec 3 start.
- The VM desk's local family_probs bank and the Kalshi PRA quote (BestBook witness) store, which define "true forward" and "two-sided", are not reachable here. The slate dates after Dec 6 (Dec 4, 5, 7 through 28), and the two-sided-quote subset, remain uncounted.
Needed from the VM owner: for each file probabilities_KXNBAPRA_<date>.jsonl, date >= 2026-12-03 in the desk bank: row count, distinct person_id count, whether the file was live-emitted before tip (computed_utc versus tip_utc), and the Kalshi quote count per player-game split two-sided versus one-sided.

## 4. Phase 1 readiness verdict

NOT READY for the B2-Checkpoint read. Evidence:
1. The scheduler contract premise is false (deleted, not paused); the cloud path emits nothing in production, so every forward row is VM-side and unverified from here (3a, 3d).
2. The forward count and the two-sided fraction are unknown (3d). The ruling's n >= 300 unique player-games across >= 7 slates cannot be confirmed.
3. Pooling p_raw from Dec 3 onward requires an identical feature clock; the reachable slates show Dec 1 with a post-tip injury report and Dec 3 / Dec 6 with none (1b).
4. Borrow 5 is not satisfied: the trunk proxy is 0 violations, but the injury source shows 231 of 231 Dec 1 rows on a post-tip report and the literal available_at audit and rebuild check are not run (1a to 1d).
5. Borrow 4 across dev slates is not produced (section 2).
Cleared: PR #401 state (open, unmerged) and the unit definition (3b, 3c).
Owed to unblock, all VM side: the generator's clock rule, the dev-slate pools, the dev rebuild, the forward bank counts. No decision from Luc is needed until those land; the one decision to surface is whether the stale "PAUSED" wording in the ruling and registry row should be corrected to "scheduler deleted Dec 27" (a registry edit, not done here).

## 5. Verification notes

- Every count above was produced by a command run in this session on the files named; script reruns: `python -I c3_phase0_checks.py clock <dir>`, `pool <dir> <pool_dir> <d0> <d1>`, `inj <family.jsonl> <report.csv>`. The script file sha256 begins c003c7f85934 at the time of the last run (pre-commit).
- Staged files were copied to a session scratch directory outside the repo; nothing but this report and the script is committed.
- Not verified: anything on the VM; whether the staged trunk/tables copy equals the lane's dev bank; whether the cloud verify slates equal the VM's live forward rows (OPS-50 reports value-exact agreement for Dec 1 and Dec 3 only, taken from the registry text, not rechecked here).
- Not done: the literal available_at count, the dev rebuild, the dev pool table, the forward count, the two-sided fraction.
