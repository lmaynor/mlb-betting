# AGY BRIEF: OPS-226 S2 pure-speed build, Step 4 tooling fixes — stress corpus realism + stage_budgets accounting

Worktree: ~/workspace/beezy/s2-read-budget-wt (repo /home/hatch/workspace/mlb-betting-main)
Code dir: beezy-ops/mak02-participation/
Branch: beezy-ops/ops-226-read-budget-build2 (base: 38232b0; suite baseline 620 passed).
Python: /home/hatch/workspace/.rw-venv/bin/python.
Files in scope: shadow_tools/stress_replay.py, shadow_tools/stage_budgets.py,
tests/test_shadow_tools.py ONLY. No shipped-module edits. No push, no live
processes (the parent runs the stress and the shadow).

What the first stress run showed (out-dir ~/workspace/beezy/s2-stress-run-1;
read its core_summary.json, intake_metrics.json, and the state funnel/journal
before changing anything):
- All 160 dispatched frames decided ABSTAIN / S2_ABSTAIN_FV_MISSING at
  assembly: the corpus templates came from old recorded funnel legs whose
  games are not on the current live tape, so no leg resolved and the pool
  evaluation path (stages 4/6/7) was never exercised.
- The corpus modeled the 3,000-frame burst as 45% created-now "fresh"
  frames (~96/s of Live-tier flow). The ruling's stress design is a
  connect burst (snapshot frames, created before connect) plus live
  injections at 5/s; the pass bars bind on the injected live frames.
- stage_budgets counted stage 7 / live-injected E2E only over pool-
  evaluated rows, so assembly-decided frames (which carry t_committed)
  showed as NO_DATA, and stage 2 was not split by frame class.

Fixes:
1. Corpus profile (stress_replay.py): the 3,000-frame burst is snapshot
   frames: created_ts spread over the 120 s before the anchor (so most
   are stale at intake and a minority land inside the 15 s bound as
   Snapshot-tier survivors). Keep 500 rfq_deleted frames. Live
   injections stay 5/s during seconds 0-20 (100 frames, created at
   injection time) and remain the measured class. The 30 lifecycle
   frames stay.
2. Template realism: draw leg templates from the live funnel DB's most
   recent decided RFQs (add a --template-window-s option, default 7200:
   received_ts within the window before now), so the legs reference
   games on the current live tape. After building the corpus, verify
   resolvability: run the templates' legs against a warmed
   TapeSnapshotService on the live tape (the same warm-up the driver
   already does) and record in stress_manifest.json how many distinct
   template leg-sets fully resolve (all legs found). If fewer than 50%
   resolve, print a loud warning in the run output (do not silently
   produce another all-FV-missing run).
3. stage_budgets.py accounting:
   - Stage 7 and the live-injected E2E rows count EVERY decided frame,
     including assembly early-exits (t_committed - t_dispatched);
     split decided vs dry-sent as today (dry-sent = frames whose
     outcome was a shadow send).
   - Stage 2 (queue wait) is reported for the live-injected class
     separately (that is the class the ruling's 350 ms p95 bar binds)
     and for all dispatched frames as an informational row.
   - Stage 4 keeps the abstained vs quote-eligible split over
     pool-evaluated frames; if zero frames reach the pool, stage 4
     stays NO_DATA and the overall verdict must say so plainly.
4. Tests: extend tests/test_shadow_tools.py for the new corpus profile
   (snapshot created_ts all <= anchor; live injections at 5/s) and the
   stage_budgets changes (early-exit rows counted in E2E; stage-2 class
   split). Full suite before/after; report both counts.

Commit on the branch:
"OPS-226 S2 speed Step 4: stress corpus realism + stage budget accounting fixes"
Report: commit SHA, suite counts, the manifest resolvability number
from a corpus build against the current live tape (build-only check,
no full run needed), and any deviation.
