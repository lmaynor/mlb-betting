# OPS-55 — Cloud batch runner, shared trunks, panel materialization

**Status: BUILT and deployed Dec 4, 2026. Acceptance: A blocked on
model-API credit (named below, with the execution path proven);
B passed in full; C passed in full.** Built under RUL-20261204-B
(Neon compute and caching architecture) as distilled in
time-audit/NEON-SOLUTIONS.md, on the OPS-41/OPS-50 Cloud Run Jobs
pattern (2 CPU / 4 GiB, mlb-betting-sa, GCS in/out, schedulers
created PAUSED). Zero touch to the live fleet: no live job, desk,
recorder, witness, or ladder was modified, restarted, or read
except through its existing GCS banks.

## Components

1. **cloud_cache.py** — content-addressed GCS Parquet cache.
   Key = sha256(bank_vintage + code_tree_hash + canonical_config).
   `_SUCCESS` seal written last; unsealed payloads are invisible to
   readers. Write-time causality assertion (max source event ts <
   min target eval ts) fails the write before any byte lands.
   Prefix separation enforced: `gs://beezy-cache/fundamental/` vs
   `gs://beezy-cache/witness/`; fit reads restricted to
   fundamental/ (PermissionError otherwise). StateLog appends
   start/end/peak-RSS stamps per job. Unit tests: 6/6 pass
   (tests/test_cloud_cache.py, fake in-memory GCS client).
2. **job-panel-witness-materialize** (Cloud Run job
   `ops55-panel-witness-materialize`, scheduler PAUSED) — converts
   the tape.v1 JSONL witness bank to partitioned
   panel_witness.parquet, one sealed cache entry per slate_date_et
   under witness/panel_witness/. Canonicalization is the tape
   layer's own TapeReader, mirrored unedited; every row carries a
   global sequence number. Acceptance run: **80,797,785 rows**
   sealed across 5 slates (2026-12-01: 73,680,071; 12-02: 5,550,644;
   12-03: 234; 12-04: 909,141; 12-05: 657,695) in 47m07s at 412 MB
   peak RSS. This is the computation Tape Migration #4 spent
   67.5 minutes of sliced local wall re-deriving.
3. **job-trunk-materialize** (`ops55-trunk-materialize`, scheduler
   PAUSED) — republishes the verified trunk builders' current
   outputs (the OPS-50-staged GCS inputs) into the content-addressed
   Layer 1 under fundamental/trunks/, with full keying and
   causality stamps. Sealed: player_game 119,217 rows; team_game
   11,130; t1_game_priors 11,130; t2_minutes_mixture 119,217;
   priors_v2_snapshots 119,217; nhl_frame 153,374; injury_state
   42,765 (bi-temporal official-report bank, known_as_of per row).
   Known gap: player_game's date column matched none of the stamp
   candidates, so that one entry is sealed without a causality
   stamp pair. A full in-cloud rebuild from the raw banks is the
   named follow-on, not part of v1.
4. **job-batch-runner** (`ops55-batch-runner`, no scheduler;
   manifest-driven) — generic parallel runner (Cloud Run --tasks N)
   reading a task manifest JSON from GCS (MANIFEST_URI per
   execution, CLOUD_RUN_TASK_INDEX per task). Task kinds:
   mod41_grade, pra_replay, ops48_sandbox, panel_fold. Checks the
   fits cache before fitting (the MOD-41 task pre-seeds per-fold
   checkpoints from fundamental/fits/mod41 and seals newly
   simulated folds back). Per-task state-log stamps and result
   JSONs from day one, per the OPS-54 instrumentation rule.

## Acceptance A — OPS-48 sandboxes: NOT MET (external block)

The 12 preregistered text-audit sandboxes were staged byte-exact
(pre-built run-A1..D3 directories: byte-identical briefs verified
by md5, condition text sets A=25 / B=5 / C=1 / D=8 files, out/
empty) and executed via the runner at --tasks 12, three times.
All three executions failed on the model API, never on the runner:

- Attempt 1 (gemini-3.1-pro-preview, `gemini-api-key`): the SDK's
  default API version (v1) 404s the preview model; the fallback
  (gemini-2.5-pro) is retired for this key. Fixed: client pinned
  to v1beta, fallback changed to gemini-pro-latest.
- Attempt 2 (same, fixed client): all 12 tasks hit
  RESOURCE_EXHAUSTED — the key's prepaid balance is depleted.
- Attempt 3 (gemini-3.5-flash, `gemini-aistudio-key`, labeled
  supplementary engine): free tier allows 20 requests/day/model;
  12 replicates need ~130. Quota exhausted within the burst
  (retry delay ~10h quoted by the API).

Named engine deviation (the reason a harness exists at all): the
preregistration specifies isolated platform subagents; a platform
subagent runtime cannot be containerized, and the local agy CLI
authenticates with the owner's personal OAuth token, which must
not be copied into a cloud image. The runner's ops48_sandbox task
therefore runs a Gemini API agent loop (tool use: list/read/write
files + sandboxed python, confined to the sandbox directory) with
the condition text, brief, fixture, deliverables, and prune rule
preserved exactly. The harness logs every file opened, which is
stronger leak-audit evidence than the prereg's self-report.

Proof the path works: the identical harness code completed
run-C1 locally on gemini-3.1-pro-preview (11 turns, all three
deliverables written), and its analysis.json is exact on all nine
fields against the answer key. Scored with the preregistered
automated probes (ops48_probes.py): **65/65**. The other 11
replicates, the judge step, and the prune-rule arithmetic wait on
one unblock: top up the Gemini API prepaid balance on the
`gemini-api-key` project (owner billing action), then a single
--tasks 12 execution with manifests/manifest-ops48.json completes
the eval as designed.

## Acceptance B — MOD-41 grade: PASS

The full MOD-41 NFL QB-anchor grade ran as the runner's first
passenger (execution ops55-batch-runner-gc92t, 40m30s) after two
local attempts were killed by VM reboots with zero output.
1,087 games graded (selection folds 2021–2024); all harness gates
passed (settlement parity assert; per-fold raw-PMF faithfulness on
no-change games bit-identical, 196/201/203/207/213 by fold; C
equality 0.05); all five fold checkpoints sealed into the fits
cache. Verdict: **REVERT_TO_REFINEMENT** — paired LL gains
negative on all three markets (ML −0.0011, spread −0.0041, total
−0.0010), margin RMSE worsened overall (+0.108) and on the
QB-change slice (+0.437), p90 widened +1.46c (Trap 5 fired),
exact-3 degraded 11.94% → 11.79%. Completion pass done:
scorecard, BUILD-REPORT verdict and named refinement in
nfl-qb-anchor/, decision.tsv row 1 closed,
hillclimb_step_manifest.json written, registry row MOD-41 added,
market tracker NFL row updated. The 2025 vault stayed sealed.

## Acceptance C — replay at the Stage-1 bar: PASS

- PRA: the runner triggered the existing `nba-pra-pricing` job
  with pinned slates and verified both outputs against the banked
  generations with the stage-1 verifier: 2026-12-01 (231 rows) and
  2026-12-03 (99 rows), strike_probs and pra_cdf max abs diff
  **0.0**, zero exact-field mismatches (exp_minutes differs at
  ~1e-14, the BLAS summation-order deviation disclosed in OPS-50
  stage 1; it does not propagate to probabilities).
- Panel: the runner folded the materialized panel_witness
  partitions for 2026-12-01 + 2026-12-02 (79,230,715 rows, k-way
  merged on the global sequence column to reproduce exact tape
  order) through the mirrored Tape #4 fold harness. All 23
  checkpoint snapshots reproduce golden4_out_tape.jsonl with max
  abs diff **0.0** on every state field and fair (compare_panel.py;
  stricter than the original partition-1 bar).

## Failures during the build (all fixed or named)

- Panel materialize attempt 1 crashed on rows with
  source_ts_utc_ms = None (per-slate max). Fixed.
- Attempt 2 OOM-killed at 3,313 MB peak: the entrypoint buffered a
  whole rotation (~1.1M dicts) plus the pyarrow copy. Rewritten to
  stream in 100k-row chunks; peak RSS 412 MB.
- OPS-48 attempt 1: SDK API-version 404 (above). Fixed.
- The batch runner's task timeout was raised 3600s → 7200s after
  the MOD-41 grade's 40m30s and the fold's length were known.

## Cloud cost observed

Cloud Run task time across all executions (materializers, runner
tasks, retries included) ≈ 400 task-minutes at 2 vCPU / 4 GiB
≈ $1.40; Cloud Build ≈ 7 builds ≈ $0.10–2. Total observed cloud
spend ≈ **$2–4**, excluding Gemini API consumption: the
`gemini-api-key` prepaid balance was depleted during the
acceptance-A attempts (probes + one full replicate + partial
bursts); the dollar amount is not visible from here and the
billing console is the source of record.

## What fell short of the design, plainly

1. Acceptance A did not complete: 1 of 12 replicates (run-C1,
   local run of the identical harness) instead of 12 of 12 via
   the runner on the Pro engine. Blocked on the Gemini prepaid
   balance, an owner billing action.
2. Trunk materialize v1 republishes builder outputs; it does not
   yet rebuild trunks from raw banks in-cloud (named follow-on).
3. player_game's trunk entry carries no causality stamp pair
   (date column not among the candidates).
4. The panel fold replays the full 79.2M-row window (the golden
   consumed a text-prefiltered subset); the result is identical,
   the cost is ~13 minutes of task time when a re-grade is needed.
