# MOD-03 Comb Reconciliation Note

Date: Dec 28, 2026. Written under the Dec 27, 2026 Neon ruling on MOD-03 (Question 1 checker caveat and Question 7), after VM-side inspection of check_framework.py.

## Why this note exists

MOD-03's comb half was FALSE-CREDITED by the framework checker; no GitHub comb inventory was ever produced for MOD-03 itself. The mechanism, verified against the code: check_framework.py sets comb_ok when a .md path cited in the row matches COMB_TOKEN_RX (the substring "comb", case-insensitive) and resolves to a file on disk. The only comb-matching citation in the MOD-03 row is beezy/MOD-03e-COMBOS-REBUILD-BRIEF.md, which matched on "COMBOS" in its filename and resolves to the existing build brief. That file is a build brief for the MOD-03e rebuild, not a comb: it is not a *-comb directory, not a *-COMB-*.md report, and not a research_notes inventory. The row carries no comb skip note (SKIP_NOTE_RX does not match). Before this note, no mod03-comb artifact existed under ~/workspace/research_notes. This note is the reconciliation artifact the ruling prescribes so the row closes on a real comb record rather than a filename accident.

## What the comb function actually covered for this design space

No standalone external-model comb was run under MOD-03's own ID. The comb work that informed this lineage happened on the successor rows: MOD-37's build inputs came from the round-2 comb (RES-49), and the MOD-03e rebuild design itself was set by RUL-20261201 (models-wiring-calibration, Sequence 3). The trail below is the complete record a comb reconciliation needs to point at.

## The trail

Merged MOD-03 sub-builds (all merged to main Nov 25, 2026, Luc approved):

- PR #372, [MOD-03] (b-i) NFL outcome matching: nflverse crosswalk, snaps, weekly rosters. Branch feat/mod-03-measurement. Gate PASS (clean-resolution 0.9928 vs >= 0.98).
- PR #373, [MOD-03] (b-ii) All-rows probability banking store. Branch feat/mod-03-all-rows-store.
- PR #374, [MOD-03] (a) NBA combo joint model: holdout-gated study, gate-killed, no serving change. Branch feat/mod-03-combo-joint. This is mod03_joint_v1: gate-killed across all four families.
- PR #375, [MOD-03] (d) Feature study 1: NBA points minutes/usage, pre-registered, gate-failed, no serving change. Branch feat/mod-03-feature-points.

mod03e/ (on this VM, ~/workspace/beezy/mod03e/: BUILD-REPORT.md plus code, data, outputs):

- The Dec 2, 2026 structural rebuild of the combo joint model under the MOD-03e brief (beezy/MOD-03e-COMBOS-REBUILD-BRIEF.md). Its shipped headline, "COMBOS (PRA) BEAT the panel outright" (paired -0.00166 +/- 0.00049 LL), was invalidated the next day by MOD-36 (below) and is REJECTED AS FINAL by the Dec 27, 2026 Neon ruling. The build report is a VM artifact; per the ruling, MOD-03e's design review closes as rejected, and any future passing review belongs on the successor row.

Successor trail (MOD-36 / MOD-37 / OPS-72):

- MOD-36 (Dec 3, 2026): pregame-pool rebuild of MOD-03e with trunk, parameters, and panel held fixed. Found the box-score pool leak (+0.00294 LL/row on dev, roughly twice the MOD-03e headline) and the m3 shrinkage no-op; corrected dev flips to -0.00097 +/- 0.00104. BELOW BAR on B1 (+0.00061 +/- 0.00035 vs +0.0008) and B3 (slope 0.008 to 0.631); holdout BELOW BAR on B1/B3.
- MOD-37 (Dec 4, 2026): COMPLETE. PRA rolling causal chain link plus rung-band isotonic calibration maps fitted on MOD-36's frozen graded files (kept low/mid-band maps).
- OPS-72 (Dec 7, 2026): MOD-37's maps applied generator-side in the nba-pra-pricing Cloud Run job (built, acceptance pass). PR #401 is OPEN and unmerged (branch beezy-ops/ops-72-mod37-generator-side) and the scheduler is paused; pricing is uncorrected on the record until that changes.

## Conclusion

The comb half of MOD-03's framework obligation is satisfied by this reconciliation note plus the successor-lineage comb record (RES-49 feeding MOD-37), not by the filename match that previously credited it. The Neon half is satisfied by the Dec 27, 2026 ruling (beezy-docs/argon-rulings/2026-12-27-mod03-phase3-design-review-NEON-RULING.md): MOD-03e REJECTED AS FINAL, superseded by MOD-36/MOD-37/OPS-72, combos blocked pending the ruling's unified Question 3 earn-back bar.
