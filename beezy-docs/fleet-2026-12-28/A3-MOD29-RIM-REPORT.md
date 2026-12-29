# A3: MOD-29 rim artifact commit and cross-check - BLOCKED

Date: 2026-12-28. Branch: beezy-ops/sonnet-fleet-a3-mod29-rim-commit. Base: origin/beezy-ops/reference-docs-2026-12-27.

## Result in plain language (read this first)

BLOCKED. The two files this item exists to commit, mod-blk-v2/RIM-EXPOSURE-REPORT.md and mod-blk-v2/outputs/rim_kill_ledger_row.json, are not on this Mac, not in any git branch, and not in the read-only GCS locations searched. Nothing was committed, nothing was cross-checked, and no figure below is a rim figure that I computed.

Stated plainly: the evidentiary basis for MOD-29's 0.14 owner-overridden shadow status is UNPROVEN from git. Every rim number (w = 0.14, uplift +0.00027 with CI [-0.00010, +0.00066], consensus-fair ROI +1.90% with CI [-0.19%, +3.96%], population ECE 0.0041 / slope 0.991 / bias +0.33pp, priced K>=3 ECE 0.0149 / slope 0.943 / bias -0.98pp, n = 14,638) exists in git only as text in the registry row and in the Dec 28 Neon ruling, which itself tags them REGISTRY-ATTESTED / OFF-GIT PENDING COMMIT. The rim population IQR(p at L = 0.5) >= 0.16 floor has no stated rim value anywhere in git: the ruling's own "Declared off-git blanks" list names it as a recorded blank. I did not estimate it.

One trap to avoid: git does contain an IQR of 0.233 (beezy-ops/mod-blk-v2/BUILD-REPORT.md line 88 and outputs/metrics.json key dispersion_iqr_05 = 0.23340408933965828, threshold >= 0.16, pass). That figure is the v1 / v2-stage-2 population model re-checked from v1's graded rows. It is NOT the rim variant's IQR and must not be cited as satisfying the rim floor.

## What was searched (all negative for the two artifacts)

1. Mac filesystem, name patterns RIM-EXPOSURE*, rim_kill_ledger*, *rim*exposure*, *rim_kill*, rim_graded*: under /Users/lmaynor/mlb-betting (main checkout and all 138 worktrees under .claude/worktrees), ~/Desktop, ~/Downloads, ~/Documents, /private/tmp. Zero hits.
2. Lane directory in every worktree that has it (128 copies of beezy-ops/mod-blk-v2): each holds only BUILD-REPORT.md, code/build.py, outputs/fitted_params.json, outputs/kill_ledger_row.json, outputs/metrics.json. No rim files.
3. Git, after `git fetch origin`: all 383 remote branches, tree listings grepped for rim-exposure / rim_kill / rim_graded / mod-blk-v2 / mod29. The only mod-blk-v2 files on any branch are the same five v2 stage-2 files. No rim file on any ref.
4. GCS, read-only `gcloud storage ls` on gs://concrete-crow-445205-m4-mlb-data (top level, NBA/, Analysis/, OPS/, Models/, Gates/, DecisionsPrep/, and recursive greps of desktop-mirror, scratch, deploy-artifacts, probes, desktop-runner for rim / blk) and gs://beezy-cache (fundamental/, witness/). No hit. A full recursive listing of the whole data bucket did not finish within its time budget, so GCS coverage is targeted, not exhaustive.

## Why this is expected, not a surprise

The Dec 28 MOD-29 Neon ruling (beezy-docs/argon-rulings/2026-12-28-mod29-nba-blocks-v2-NEON-RULING.md, Question 1 item 2) says the rim half is off-git and lives on the VM, and names the rim parquet (rim_graded_priced_rows.parquet) as VM-resident. This Mac has no banked data, so the premise of a Mac-reachable commit does not hold. This is a missing core input, not a contradiction of a ruling.

## What the owner must supply

- mod-blk-v2/RIM-EXPOSURE-REPORT.md and mod-blk-v2/outputs/rim_kill_ledger_row.json from the VM or desktop (path as recorded on the registry row: mod-blk-v2/...). Documents only. The parquet (rim_graded_priced_rows.parquet) must NOT go to git; it is only needed for the recompute step below.
- Either the VM-side rim_graded_priced_rows.parquet (or a p_rim column extract) on this Mac, or the VM operator running the spec below.

## Prepared spec for the cross-check (not run; nothing here is a result)

Once the two files exist:
1. Commit both under beezy-ops/mod-blk-v2/ (the lane directory on git; the registry writes it as mod-blk-v2/...). Read each back through the GitHub API and compare blob hashes to the local files (git hash-object).
2. Agreement check, report and ledger row against each other and against the registry row / ruling figures: w (0.14), uplift (+0.00027, CI [-0.00010, +0.00066]), consensus-fair ROI (+1.90%, CI [-0.19%, +3.96%]), population ECE / slope / bias (0.0041 / 0.991 / +0.33pp), priced K>=3 ECE / slope / bias (0.0149 / 0.943 / -0.98pp), n = 14,638, rim consensus LL (ruling says presumed 0.6449, unprinted), rim blend LL (0.6551 per the ruling's note, to be confirmed). Any mismatch is listed as a mismatch, not reconciled.
3. IQR floor: recompute the interquartile range of the rim variant's p at line 0.5 (the same definition as dispersion_iqr_05 in beezy-ops/mod-blk-v2/outputs/metrics.json, population frame) from the VM parquet, compare to the report's stated value and to the 0.16 floor. Compare also to v2 stage-2's 0.2334 for context only.
4. Counts: record the number of exploratory rim variants graded on the holdout (the ruling says this is unaudited off-git), since it bears on the multiple-testing penalty.

## Decision needed from the parent

- Keep MOD-29's rim figures labelled REGISTRY-ATTESTED / OFF-GIT PENDING COMMIT. Do not describe the 0.14 shadow status as verified.
- Luc or the VM operator supplies the two files (or runs the spec). No registry edit or status change was made in this item.

## Verification performed in this item

Only the search above. No blob-hash read-backs and no IQR recompute were possible because no artifact exists to read. The only quoted git values (0.233, threshold 0.16) were read directly from beezy-ops/mod-blk-v2/BUILD-REPORT.md and outputs/metrics.json on the branch base and belong to the v1 / v2-stage-2 population model.
