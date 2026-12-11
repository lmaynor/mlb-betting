## Gemini prompt (copy-ready)

You are Gemini Argon, the final technical decider for the beezy.fyi stack. You have no GitHub access; everything you need is in this packet: a factual header, the complete PR body, the complete diff, and the operating facts. Judge from this record alone.

Context you are charged with knowing: beezy's Daily Plays were choked for a week by a gate stack; PRs #209 and #210 fixed that and merged Nov 10, 2026. NHL trained prop models (goals, assists, points, saves) were flipped ON in production Nov 9, 2026, after all four serving preconditions in the Nov 1 analysis doc were verified. This PR is about protecting that production state from our own deploy tooling.

Review PR #211: fix(deploy): setup script carries NHL_TRAINED_PROPS so reruns cannot drop trained serving.

Audit, at minimum:
1. Correctness: does the change make NHL_TRAINED_PROPS a first-class, default-on entry in the env the setup script writes, following the same pattern as the NFL vars above it? Does an explicit NHL_TRAINED_PROPS=0 still work as a deliberate disable?
2. Scope: the script writes the job env with --set-env-vars (a full replace). The PR body records an env-gap audit claiming the NHL flag was the ONLY gap between the script's generated env and the live job env. Judge whether the evidence in this packet supports that claim, and whether the fix introduces any new way for a script rerun to change live behavior beyond carrying the flag.
3. Tests: the new tests execute the script's actual env-construction lines in bash rather than pattern-matching the file. Judge whether they pin the behavior that matters (default 1, explicit 0) and whether the stated test results (deploy suite 82 passed, adjacent suites 99 passed) are the right verification for a two-file deploy change.
4. Mergeability: the PR is based on ec341e6; main has since advanced to 3429be50 via PRs #209 and #210, which do not touch either file in this PR. State whether that matters.

Return exactly this format, per PR:

PR #211: fix(deploy): setup script carries NHL_TRAINED_PROPS so reruns cannot drop trained serving
VERDICT: APPROVE / FIX FIRST / REJECT
MERGE PRECONDITIONS:
REQUIRED FIXES:
OPTIONAL NOTES:
EVIDENCE BASIS: (cite the diff lines, PR body sections, and operating facts you relied on)

You are the decider, not a summarizer. If the evidence supports a different treatment than the PR takes, say so and specify it.

# Argon Review Packet: PR #211 (single PR, complete record)

Prepared Nov 10, 2026 for Luc's Argon High session. This packet is self-contained: prompt first, then the factual header, the PR body verbatim, the full diff, and the operating facts. Nothing is summarized on Argon's behalf.

## Factual header

- Repo: lmaynor/mlb-betting (public). PR #211: "fix(deploy): setup script carries NHL_TRAINED_PROPS so reruns cannot drop trained serving". Branch fix/setup-nhl-trained-props, head 15beeca9804d66727801092b8ba2bfaa5b89b990, base ec341e66d44f8ce78374c42180bfe5fc63088289. Files changed: deploy/setup_daily_projections_job.sh, tests/test_deploy_scripts_iam.py (+39 / -10).
- Main has since advanced to 3429be50 (PR #209 merged as 327dfd23, then PR #210 merged as 3429be50, both Nov 10, 2026). Neither PR touches the two files in this PR: #209 changed ev/daily_card.py and tests, #210 changed ev/model_picks.py and tests. This PR's diff is expected to apply to current main unchanged.
- The change in this PR has never been executed against production. The live daily-projections job already carries NHL_TRAINED_PROPS=1, set Nov 9, 2026 by a direct gcloud --update-env-vars on the job (generation 5 to 6), after the four serving preconditions were verified. The flag is live today independent of this script.
- On Nov 10, 2026, 27 Cloud Run jobs (including daily-projections, generation 6 to 7) were rolled to a newly built image by image-only updates. The setup script in this PR was deliberately NOT rerun during that rollout, precisely because, unpatched, a rerun could drop the flag.
- Until this PR merges: do not run deploy/setup_daily_projections_job.sh without NHL_TRAINED_PROPS=1 explicitly in its environment.

## PR body (verbatim)

## Why

On Nov 9, 2026 the four NHL trained-serving conditions from docs/analysis/nhl_trained_serving_2026-11-01.md were verified against the live project (clean scheduled nhl-trained-score runs, the weekly retrain loaded by a later score run, trained code in the feeds image, and a first read of the paper-tracking report), and NHL_TRAINED_PROPS=1 was set on the daily-projections Cloud Run job with --update-env-vars. Post-flip runs served trained NHL rows, and the job config was read back to confirm the flag.

## The trap

deploy/setup_daily_projections_job.sh builds the job env with --set-env-vars, a full replace. The script only included NHL_TRAINED_PROPS when it happened to be set in the script's own environment, so any future run of the script without it would silently turn NHL trained serving back off, undoing the Nov 9 production state with no error and no visible diff in the job's behavior until the board reverted to the empirical engine.

## The fix

- NHL_TRAINED_PROPS now defaults to 1 in the script (NHL_TRAINED_PROPS="${NHL_TRAINED_PROPS:-1}"), following the same pattern as NFL_ENGINE / NFL_HIER_LAYERS / NFL_HIER_WEATHER above it.
- The flag is carried unconditionally in the --set-env-vars list instead of being appended only when set.
- The comment block is updated to record the Nov 9 verification and flip, replacing the stale "pass it every time" warning.

Deliberate disable is now an explicit choice:

    NHL_TRAINED_PROPS=0 PROJECT_ID=... CONFIRM_IMAGE_HAS_LIVE_LINES=1 bash deploy/setup_daily_projections_job.sh

## Other env gaps checked

The script's generated env was compared against the live job env as verified Nov 9, 2026: GCP_PROJECT, GCP_REGION, NFL_ENGINE=hierarchical, NFL_HIER_LAYERS=none, NFL_HIER_WEATHER=0 are all carried with matching defaults, and the MLB_GCS_BUCKET secret reference is carried via --set-secrets. NHL_TRAINED_PROPS was the only gap; no other changes were needed.

## Tests

- tests/test_deploy_scripts_iam.py: 82 passed. Two new tests evaluate the script's actual env-construction lines and assert the generated job env includes NHL_TRAINED_PROPS=1 by default (alongside the rest of the live env) and NHL_TRAINED_PROPS=0 when explicitly set to 0.
- Adjacent suites (tests/test_daily_projections.py, tests/test_deploy_live_lines.py, tests/test_model_picks.py): 99 passed.
- bash -n on the script: clean.

## Full diff

```diff
diff --git a/deploy/setup_daily_projections_job.sh b/deploy/setup_daily_projections_job.sh
index 89c02a03..b506b84c 100644
--- a/deploy/setup_daily_projections_job.sh
+++ b/deploy/setup_daily_projections_job.sh
@@ -67,17 +67,14 @@ NFL_ENGINE="${NFL_ENGINE:-hierarchical}"
 NFL_HIER_LAYERS="${NFL_HIER_LAYERS:-none}"
 NFL_HIER_WEATHER="${NFL_HIER_WEATHER:-0}"
 
-# NHL trained models on the board. UNSET (the default) = the board stays on the empirical engine and a served trained_latest.json is
-# ignored. It is deliberately NOT switched on here: docs/analysis/nhl_trained_serving_2026-11-01.md lists four conditions (>= 6 clean scheduled
+# NHL trained models on the board. The four conditions in docs/analysis/nhl_trained_serving_2026-11-01.md (>= 6 clean scheduled
 # nhl-trained-score runs over >= 2 Central days, a successful weekly retrain loaded by a later score run, the code in the feeds image, a
-# first read of the paper-tracking report) and none could be confirmed the day the jobs were deployed. When they hold, either
-#   NHL_TRAINED_PROPS=1 PROJECT_ID=... CONFIRM_IMAGE_HAS_LIVE_LINES=1 bash deploy/setup_daily_projections_job.sh
-# or gcloud run jobs update daily-projections --region=us-central1 --update-env-vars NHL_TRAINED_PROPS=1. GOTCHA: this script uses
-# --set-env-vars (a full replace), so a flag set only through `gcloud ... --update-env-vars` is DROPPED the next time the script runs
-# without NHL_TRAINED_PROPS in its environment; pass it every time once it is on. Revert = run without it (no redeploy).
-NHL_TRAINED_PROPS="${NHL_TRAINED_PROPS:-}"
-ENV_VARS="GCP_PROJECT=${PROJECT_ID},GCP_REGION=${REGION},NFL_ENGINE=${NFL_ENGINE},NFL_HIER_LAYERS=${NFL_HIER_LAYERS},NFL_HIER_WEATHER=${NFL_HIER_WEATHER}"
-[ -z "$NHL_TRAINED_PROPS" ] || ENV_VARS="${ENV_VARS},NHL_TRAINED_PROPS=${NHL_TRAINED_PROPS}"
+# first read of the paper-tracking report) were verified on 2026-11-09, and NHL_TRAINED_PROPS=1 was set on the live job with
+# `gcloud run jobs update ... --update-env-vars`. This script defaults the flag to 1 so its --set-env-vars full replace preserves that
+# production state on reruns. Turning trained serving off is now deliberate:
+#   NHL_TRAINED_PROPS=0 PROJECT_ID=... CONFIRM_IMAGE_HAS_LIVE_LINES=1 bash deploy/setup_daily_projections_job.sh
+NHL_TRAINED_PROPS="${NHL_TRAINED_PROPS:-1}"
+ENV_VARS="GCP_PROJECT=${PROJECT_ID},GCP_REGION=${REGION},NFL_ENGINE=${NFL_ENGINE},NFL_HIER_LAYERS=${NFL_HIER_LAYERS},NFL_HIER_WEATHER=${NFL_HIER_WEATHER},NHL_TRAINED_PROPS=${NHL_TRAINED_PROPS}"
 
 FLAGS=(--image="$IMAGE" --region="$REGION" --service-account="$SA_EMAIL"
        --set-secrets="MLB_GCS_BUCKET=mlb-gcs-bucket:latest"
diff --git a/tests/test_deploy_scripts_iam.py b/tests/test_deploy_scripts_iam.py
index 6046a583..b8aebc1b 100644
--- a/tests/test_deploy_scripts_iam.py
+++ b/tests/test_deploy_scripts_iam.py
@@ -76,6 +76,38 @@ def test_bestbook_live_setup_is_ungated_and_has_pause_and_resume_switches():
     assert "gcloud scheduler jobs pause" in s and "gcloud scheduler jobs resume" in s and "RESUME" in s
 
 
+def _daily_projections_generated_env(**overrides):
+    """Evaluate only the env-construction lines of setup_daily_projections_job.sh (the script itself is never run here)."""
+    import os
+
+    text = (DEPLOY / "setup_daily_projections_job.sh").read_text()
+    prefixes = ('NFL_ENGINE="${', 'NFL_HIER_LAYERS="${', 'NFL_HIER_WEATHER="${',
+                'NHL_TRAINED_PROPS="${', 'ENV_VARS="GCP_PROJECT=')
+    lines = [line for line in text.splitlines() if line.startswith(prefixes)]
+    assert len(lines) == 5, lines
+    env = {"PATH": os.environ["PATH"], "PROJECT_ID": "test-project", "REGION": "us-central1"}
+    env.update(overrides)
+    script = "\n".join(['PROJECT_ID="test-project"', 'REGION="us-central1"', *lines, "printf '%s' \"$ENV_VARS\""])
+    r = subprocess.run([shutil.which("bash"), "-c", script], env=env, capture_output=True, text=True)
+    assert r.returncode == 0, r.stderr
+    return r.stdout
+
+
+def test_daily_projections_setup_carries_nhl_trained_props_by_default():
+    text = (DEPLOY / "setup_daily_projections_job.sh").read_text()
+    assert 'NHL_TRAINED_PROPS="${NHL_TRAINED_PROPS:-1}"' in text
+    env = _daily_projections_generated_env()
+    for token in ("GCP_PROJECT=test-project", "GCP_REGION=us-central1", "NFL_ENGINE=hierarchical",
+                  "NFL_HIER_LAYERS=none", "NFL_HIER_WEATHER=0", "NHL_TRAINED_PROPS=1"):
+        assert token in env.split(","), token
+    assert '--set-secrets="MLB_GCS_BUCKET=mlb-gcs-bucket:latest"' in text
+
+
+def test_daily_projections_setup_respects_an_explicit_nhl_trained_props_off():
+    env = _daily_projections_generated_env(NHL_TRAINED_PROPS="0")
+    assert "NHL_TRAINED_PROPS=0" in env.split(",")
+
+
 def test_alert_sweep_jobs_that_log_bets_are_wired_for_the_database():
     """sport_alerts.log_sport_alert_bets writes the bets table; a job without MLB_DB_URL + Cloud SQL used to lose every row."""
     for name in ("setup_props_alerts.sh", "setup_nfl_sweep_schedule.sh", "setup_fast_alert.sh", "setup_model_picks.sh"):
```

## Operating facts (verified Nov 9-10, 2026)

- The script builds the daily-projections job env with --set-env-vars, which is a full replace of the job's environment variables, not a merge. Any var absent from the script's payload disappears from the job on the next script run, with no error.
- Pre-fix, the script appended NHL_TRAINED_PROPS to the payload only when the variable happened to be set in the script's own shell environment. Nothing in the script, its callers, or its docs enforced that, which is the trap the PR closes.
- The Nov 9 env-gap audit compared the script's generated env against the live job env var by var: GCP_PROJECT, GCP_REGION, NFL_ENGINE=hierarchical, NFL_HIER_LAYERS=none, NFL_HIER_WEATHER=0 all carried with matching defaults; the MLB_GCS_BUCKET secret reference carried via --set-secrets. NHL_TRAINED_PROPS was the only gap found.
- Post-fix pattern: NHL_TRAINED_PROPS="${NHL_TRAINED_PROPS:-1}" declared alongside the NFL vars, and the flag is listed unconditionally in the --set-env-vars payload. Setting NHL_TRAINED_PROPS=0 in the script's environment is the deliberate disable path.
- The new tests in tests/test_deploy_scripts_iam.py do not grep the script. They extract and execute the script's env-construction lines in bash and assert on the resulting payload: default run yields NHL_TRAINED_PROPS=1 alongside the rest of the live env; an explicit 0 yields NHL_TRAINED_PROPS=0.
- Stated test results from the PR body: tests/test_deploy_scripts_iam.py 82 passed; adjacent suites (test_daily_projections.py, test_deploy_live_lines.py, test_model_picks.py) 99 passed; bash -n on the script clean.
- Production effect already observed from the flag itself (context, not part of this PR): the first post-flip daily-projections execution wrote a board carrying 585 trained_v1 rows of 1,111 NHL rows (goals 243, points 199, assists 122, saves 21).
