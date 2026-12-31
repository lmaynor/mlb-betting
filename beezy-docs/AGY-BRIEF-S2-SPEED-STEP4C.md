# AGY BRIEF: OPS-226 S2 pure-speed build, Step 4C — stress template selection: resolving, pricing-reached templates

Worktree: ~/workspace/beezy/s2-read-budget-wt (repo /home/hatch/workspace/mlb-betting-main)
Code dir: beezy-ops/mak02-participation/
Branch: beezy-ops/ops-226-read-budget-build2 (base: 2bfed59; suite baseline 624 passed).
Python: /home/hatch/workspace/.rw-venv/bin/python.
Files in scope: shadow_tools/stress_replay.py, tests/test_shadow_tools.py ONLY.
No push, no live processes (a build-only --corpus-only check is allowed).

Evidence from the Step 4B build-only check: of 277 distinct leg-sets from
the last 7,200 s of live funnel decisions, only 20 (7.2%) fully resolve
via TapeSnapshotService.leg() on the current tape (the tape is a
rolling ~20-40 min window, so older legs have rolled off). A 1,800 s
window yields only 2 templates (few decisions in the last 30 min).
Unfiltered corpora therefore produce all-FV-MISSING runs that never
exercise the worker pool.

Change template selection in stress_replay.py:
1. Add --templates-resolved-only (default ON for real runs; the
   --corpus-only check also uses it): after loading funnel templates,
   warm a TapeSnapshotService on the live tape (the driver already
   warms one) and keep only leg-sets whose every leg ticker resolves
   via tape.leg(). Widen the default --template-window-s to 86400 so
   the pool is large enough to filter.
2. Class the kept templates by their recorded funnel outcome:
   - pool-class: recorded decision_reason NOT IN (STALE_AT_INTAKE,
     S2_ABSTAIN_FV_MISSING) — these reached pricing when recorded.
   - quote-class: recorded decision_action == QUOTE (subset of
     pool-class when it also resolves).
   Build burst-survivor and live-injected frames from pool-class
   templates (fall back to any resolving template if pool-class is
   empty). Lifecycle quote_accepted frames reference, in order of
   preference: frames built from quote-class templates, then
   pool-class frames, then any dispatched frame (current fallback).
3. Manifest: report templates_loaded, leg_sets_resolved,
   pool_class_count, quote_class_count. If leg_sets_resolved < 10 or
   pool_class_count == 0, print the loud warning (existing mechanism)
   and, for a real (non --corpus-only) run, exit nonzero BEFORE
   starting any process: a stress run that cannot exercise the pool
   must fail at build time, not produce NO_DATA tables.
4. Tests: extend tests/test_shadow_tools.py for the filtering and
   classing (fixture funnel + fixture tape where a known subset
   resolves; quote-class preference for lifecycle references; the
   build-time failure when nothing resolves). Full suite before/after;
   report both counts, plus a --corpus-only run against the live
   funnel/tape reporting the manifest's class counts.

Commit on the branch:
"OPS-226 S2 speed Step 4C: stress templates filtered to resolving pricing-reached leg-sets"
Report: commit SHA, suite counts, the live --corpus-only class counts,
and any deviation.
