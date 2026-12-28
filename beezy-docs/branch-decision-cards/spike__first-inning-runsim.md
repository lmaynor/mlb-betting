# Decision card: spike/first-inning-runsim

Dec 27, 2026. Read-only audit. Nothing was deleted, tagged, moved or pushed to this branch. Context: beezy-docs/GITHUB-BRANCH-DECISION-CARDS-PREMISE-CHECK-2026-12-27.md and the audit row in beezy-docs/GITHUB-BRANCH-AUDIT-REST-2026-12-26.md (section DECISION).

## Contradiction with the audit, top line (mild)

The audit says "Abandon. The branch's own verdict is FAIL, do not rebuild." The FAIL verdict is real and I confirm it by reading the branch. But "abandon" would delete the **only copy of the evidence behind that verdict**: main holds the spike's scope document and a two-line note ("decision = do not rebuild binaries as counts", "open, do-not-merge (record only)") but not the decision document with the numbers. The cheap, safe step is to keep the record as a tag (5 files, 31 KB, no data, no secrets), then delete. So: do not rebuild it, but do not throw away the record either.

## Plain language

In June 2026 we tested one idea: model the first inning as two half-innings of run COUNTS (the style that works for strikeouts and batter hits) instead of a yes/no NRFI classifier. The test failed. The count model was clearly worse than the existing v18 binary model on held-out games, and the write-up says never to rebuild F5/F1H/GAME as counts. The branch is the scaffolding code plus that write-up. The decision: keep the write-up as a tag, or drop all of it.

## Facts

- Tip: e58d94a80311c11190c82a1637549785b26742cd, 2026-06-10 21:22 -05:00. Message: "spike: run-sim decision -- FAIL, do not rebuild as counts".
- Commits ahead of origin/main: 2. Merge-base: 717c4512d899, 2026-06-10 20:32 -05:00 (about 6.5 months behind main).
- PR: none (premise-check doc; the branch's own notes say draft-PR-only, never merge).
- Diff (git diff 717c451 origin/spike/first-inning-runsim): 5 files, +679, nothing modified, all new.

## What it holds, read from the diff

| File | What it is |
|---|---|
| training/spike_runsim_nrfi_v1.py (220 lines) | TRAIN: count:poisson half-inning model plus a negative-binomial dispersion fit. Reads production model_features.csv read-only, re-derives the integer first-inning runs target from scoring_master, writes only to NRFI_Pro_System/experimental/runsim_v1/ in GCS. Needs GCS. |
| training/spike_runsim_nrfi_eval.py (259) | EVAL: composes game-level P(YRFI) from the two halves (independence assumed), scores the v18 ensemble on the same held-out slice, prints PASS/FAIL vs the scope gate, writes eval_report.json. |
| deploy/setup_spike_runsim.sh (76) | Builds a separate spike image and two throwaway Cloud Run Jobs. Never the production image, no service revision, no scheduler. |
| handoffs/handoff_runsim_decision_2026-06-11.md (67) | The verdict. Held-out n=3843: count model AUC 0.535 vs v18 binary 0.624 (gate >= 0.55: FAIL); Brier skill -0.046 vs +0.046 (FAIL); calibration max error fails for both (sparse tails); monotone: pass. Cause: discrimination first, calibration second. |
| handoffs/spike_runsim_status_2026-06-11.md (57) | Build status and design decisions (v18 features verbatim, v18 time split, dispersion fit on train+val only). |

The decision doc also records a "bigger finding": the old "NRFI/F5 AUC about 0.50" health reading came from measuring only the games the model bet (selection bias), not from the model. On the full held-out set v18 scored AUC 0.624. This is the same insight the NRFI branch (analysis/nrfi-historical-odds) later built on. Those numbers are the branch's own, from a Cloud Run job I did not re-run: UNPROVEN beyond the document.

## Already on main?

- Not the code and not the decision document: training/spike_runsim_*.py, deploy/setup_spike_runsim.sh and both handoffs are absent on main (blob comparison by path; all 5 files absent).
- Related material on main: handoffs/scope_first_inning_runsim_2026-06-10.md (the original scope, which says to open a draft PR and not merge) and handoffs/handoff_2026-06-11b.md lines 70 and 75 (a one-line decision plus "spike/first-inning-runsim: open, do-not-merge (record only)").
- Same functionality under another path: none. No count-model first-inning code exists on main. The binary NRFI v18 path is on main (mlb/runners/run_nrfi.py, mlb/training/retrain_nrfi_v18.py).

## Registry link

- beezy-docs/WORKSTREAMS.md line 37 (MLB parked to February) and MLB-01 to MLB-03. No line names this branch, NRFI or first-inning. I did not invent an ID. The spike falls in the parked-MLB bucket by sport only.

## Money-adjacent?

No. Verified by reading all five files: training and evaluation only; the setup script's header and body provision throwaway Cloud Run Jobs under a separate image and write only to an experimental GCS prefix; no order, bet, alert or gate code. One operational note: the decision doc says to delete the two throwaway Cloud Run Jobs (mlb-spike-runsim-train, mlb-spike-runsim-eval). I did not check whether they still exist.

## Risk of archiving as a tag

- Size: 5 blobs, 30,820 bytes uncompressed.
- Secrets: scanned all added lines for cloud keys, private-key headers, sk_live, Slack/GitHub tokens, api_key and bearer strings. Zero hits. The setup script mentions the GCP project id in a usage comment and wires the bucket through a Secret Manager reference (mlb-gcs-bucket), not a literal secret. Regex check only.
- External code or license: none. Original code, no third-party material.
- Effect: a tag is a pointer to commits already on the remote. Negligible.

## Audit recommendation vs evidence

Audit: abandon, because the verdict is FAIL. The evidence supports "never rebuild" fully. It does not support deleting without a record, since the numbers exist only here.

## My recommendation

**Archive as tag, then delete.** Reasoning: zero cost, zero risk, and it preserves the one document that explains why count-based first-inning modeling was rejected, which prevents someone re-spending the effort when MLB re-admission reopens (parked to Feb 1, 2027). If Luc prefers not to keep tags for failed spikes, the equally good alternative is to copy handoffs/handoff_runsim_decision_2026-06-11.md onto main as a docs-only PR and then abandon the branch. I lean to the tag because it needs no PR. Suggested tag name: archive/spike-first-inning-runsim-2026-12-27.

## The one-line action Luc would tap

"Approve: tag origin/spike/first-inning-runsim (e58d94a) as archive/spike-first-inning-runsim-2026-12-27, verify the tag resolves to e58d94a, then delete the branch."

## Not checked

- Whether the reported AUC and Brier numbers reproduce (job outputs not re-run; the GCS report eval_report.json was not read).
- Whether the two throwaway Cloud Run Jobs and the spike image still exist in the project.
- Whether a local branch of the same name has unpushed commits.
- Whether the later NRFI work on analysis/nrfi-historical-odds is consistent with this verdict beyond the shared selection-bias finding.
