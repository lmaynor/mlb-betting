# DEC-08 Dockerfile fix — first-scorer runners into the feeds image

Date: Nov 13, 2026 (evening CT). Repo: lmaynor/mlb-betting.
PR: [#289 "[DEC-08] Copy first-scorer runners into the feeds image"](https://github.com/lmaynor/mlb-betting/pull/289) — OPEN, not merged.
Branch: `fix/dec08-feeds-dockerfile`, head `e0fe9cd1894106e0725291caa8b4d3108f738106`, base main `60d2f93b1f39faad9a3fde60031a32a82fb5e28d`.

## Problem (from the provisioning run)

Tonight's provisioning run (provisioning-2026-11-13.md, Item 4) created DEC-08's
four Cloud Run jobs — `first-scorer-nba`, `first-scorer-nfl`,
`first-scorer-outcomes-nba`, `first-scorer-outcomes-nfl` — but every execution
fails at container start:

```
can't open file '/app/scripts/bank_first_scorer.py': No such file or directory
```

(same for `derive_first_scorer_outcomes.py`). The feeds image's Dockerfile
copies only three named scripts; the DEC-08 PRs (#235/#236/#238) never added
their two runner scripts. The four DEC-08 schedulers are PAUSED until the fix
lands.

## Which Dockerfile

The repo-root `Dockerfile` — the single Dockerfile that
`deploy/build_all_images.sh` builds all images from, including
`gcr.io/<project>/mlb-betting-feeds:latest` (the script's header names the
feeds repo as its build target; `cloudbuild.yaml` uses the same Dockerfile).
The provisioning run confirmed the gap persists on a feeds image rebuilt from
clean main, so this file is the fix point.

## Pre-fix verification

- Both scripts exist on current main (60d2f93b):
  `scripts/bank_first_scorer.py` (blob 4e4b47a9) and
  `scripts/derive_first_scorer_outcomes.py` (blob 2f916c66), confirmed via
  `git ls-tree origin/main`.
- The Dockerfile's existing per-script COPY pattern (lines 43/45/47):
  `backfill_ev_history.py`, `kalshi_rfq_daemon.py`, `bank_nba_designations.py`.

## The diff (exactly two lines, nothing else)

```diff
--- a/Dockerfile
+++ b/Dockerfile
@@ -45,6 +45,8 @@ COPY scripts/backfill_ev_history.py ./scripts/backfill_ev_history.py
 COPY scripts/kalshi_rfq_daemon.py ./scripts/kalshi_rfq_daemon.py
 # NBA designation banker (official injury reports; disabled by default -- needs --execute + MINUTES_RUN_ENABLED=1).
 COPY scripts/bank_nba_designations.py ./scripts/bank_nba_designations.py
+COPY scripts/bank_first_scorer.py ./scripts/bank_first_scorer.py
+COPY scripts/derive_first_scorer_outcomes.py ./scripts/derive_first_scorer_outcomes.py
 COPY main.py          .
 COPY tweet_drafter.py .
```

The two lines sit immediately after the `bank_nba_designations.py` COPY,
following the existing pattern. No comments added, no other files touched
(`git diff --stat origin/main`: Dockerfile only, 2 insertions).

## Verification performed

- Local diff in a fresh worktree off origin/main: Dockerfile +2/-0, nothing else.
- Both runner scripts pass `py_compile` in the pinned `~/workspace/.pra-venv`.
- Both runner scripts pass a full import check in the same venv
  (module-level imports resolve against the repo, e.g. `nba.config`
  FIRST_SCORER_* constants; the scripts are `__main__`-guarded, so importing
  does not run the bankers — and the bankers were not run).
- PR read-back via the GitHub connector: state open, not merged, title exact,
  head `e0fe9cd1` on `fix/dec08-feeds-dockerfile`, base main `60d2f93b`,
  changed_files 1, additions 2, and the remote patch matches the local diff
  byte for byte.

Not done, by instruction: no merge, no image rebuild, no changes to the
Cloud Run jobs or schedulers.

## Post-merge steps (for the merge batch lane, after #289 merges)

1. Re-run `deploy/build_all_images.sh` with `SKIP_PROD=1` to rebuild the
   feeds image (both DEC-08 setup scripts prescribe this; the production
   `mlb-betting:latest` tag stays untouched under SKIP_PROD=1).
2. No job changes are needed — the four jobs resolve the feeds image tag at
   every execution.
3. Unpause the four DEC-08 schedulers (currently PAUSED):
   the two price-banking schedulers (*/15 UTC) and the two outcomes
   schedulers (daily 14:30 UTC), per provisioning-2026-11-13.md Item 4.
4. Verify: manually execute each of the four jobs once and confirm a green
   execution plus banked output —
   - `first-scorer-nba` / `first-scorer-nfl`: fresh priced rows in the
     first-scorer banking sink (and ParlayAPI credit spend consistent with
     the enabled flags / NFL 500-per-month carve-out).
   - `first-scorer-outcomes-nba` / `first-scorer-outcomes-nfl`: derived
     outcomes written for banked games (BNK-09 records the ESPN NBA PBP
     mirror as banked Nov 11, so derivation inputs should exist).
5. Leave the schedulers enabled only after step 4 passes; if an execution
   still fails, re-pause and report the new error verbatim.

WORKSTREAMS.md was not edited (orchestrator's job).
