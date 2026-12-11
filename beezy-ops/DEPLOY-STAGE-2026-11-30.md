# Deploy staging report — mlb-betting service (Nov 30, 2026)

## Verdict: BLOCKED before the test step could run (not a test failure)

The deploy is not staged, and the reason is procedural, not code. The fresh
checkout of main failed the runtime's execution-risk check on cloned content.
Under that check, nothing from the checkout may be run, installed, imported,
or inspected with git until the owner explicitly approves executing it. The
test suite is exactly that kind of execution, so it did not run: zero tests
run, zero passed, zero failed. No SKIP_TESTS was used, nothing was built,
pushed, or deployed, and no code was changed.

What is needed to proceed: Luc's explicit go-ahead to execute code from the
fresh checkout (run its test step in a venv built from its requirements).
Once given, the remaining staging work is mechanical and is fully specified
below.

## What was verified

- Main's head, read through the GitHub connector: 
  `d379669ca878c8eb48e615a953ec54f36d6374e5` — "Merge pull request #394 from
  lmaynor/ops/dockerfile-layer-caching" (Nov 30, 2026, 20:49Z). This matches
  the expected head (PR #394 merge commit d379669c).
- A fresh shallow clone over HTTPS completed into
  `~/workspace/deploy-stage-2026-11-30/repo`. Its HEAD could NOT be verified
  against main: git commands inside the clone are barred by the same check,
  so the clone's own state is unconfirmed and nothing in it has been executed.
- VM headroom at staging time: ~0.9 GB RAM available of ~7.9 GB (fleet live
  on tonight's prop-desk paper slate), disk ample (203 GB free). The test run,
  when approved, should use modest parallelism for the same reason.

## The exact test gate (read from deploy/deploy_service.sh, step 0.5)

The script puts the repo venv first on PATH (`export PATH="$PWD/.venv/bin:$PATH`)
and then runs, in order:

```bash
python3 -m compileall -q mlb_core/ mlb/ main.py
find mlb_core mlb -name '*.py' -print0 | xargs -0 python3 -m py_compile
python3 -m py_compile main.py
pytest tests/ -q
```

If pytest exits non-zero, the script prints "Tests failed -- aborting deploy"
and exits before any build. That is the gate Luc restated for this staging:
any failure blocks the deploy, with no bypass.

## Remaining staging work once execution is approved

1. Verify the clone's HEAD equals d379669c (git rev-parse HEAD in the clone).
2. Create the checkout's .venv and install requirements per the repo's own
   docs (CLAUDE.md / RUNBOOKS.md in the checkout).
3. Run the step-0.5 commands above, in full, and capture counts plus any
   failure output.
4. If green: assemble the ship summary (commits since the Nov 18 revision
   mlb-betting-00340-n4p, grouped by theme), the ordered Cloud Shell steps
   from RUNBOOKS.md (deploy_service.sh, then only the setup_* scripts the
   shipped changes actually need), preflight checks (clean tree on main;
   note the Nov 25 :latest image means Cloud Run jobs already resolve newer
   code — the web service revision is the stale piece), and the rollback
   note (revision mlb-betting-00340-n4p remains available for a traffic
   shift-back).
5. If red: classify each failure (genuine breakage in main vs staging
   environment vs flaky) with evidence. No fixes in the staging lane.
