# OPS-223 Git Bridge, Dec 30, 2026: the stop-rehearsal branch is pushed

## Outcome

**Bridged.** Branch `beezy-ops/ops-223-stop-rehearsal` now exists on
GitHub at `1522cb1845d881d411636ab8a0ba839f008edd10`, the exact local
commit, created by exact-SHA recreation through the Git Data API
(method (a); no tree transplant was needed). The not-pushed statement in
OPS223-STOP-REHEARSAL-2026-12-30.md is superseded by this addendum, and
the OPS-223 registry step note in WORKSTREAMS.md carries the correction.

## Diagnosis: the gap was one commit, and the probe was wrong

The rehearsal report recorded the branch as unpushable because its
parent chain (HEAD 7c2e348 and the Dec 28–29 S2 chain) "is not on the
remote (verified: `GET /git/commits/7c2e348` returns 404)". Both halves
of that verdict fail on re-check:

1. **The probe used the abbreviated SHA.** `GET
   /repos/lmaynor/mlb-betting/git/commits/7c2e348` returns 404, but the
   same endpoint with the full SHA
   (`7c2e3483175ba6f54f4b3268a6ebbc4587d8bd26`) returns 200. The git
   endpoints do not resolve short SHAs; the 404 was an artifact of the
   probe, not evidence about the object.
2. **The chain had already been bridged by the Build 2 push.** The
   kill-sites lane's push of `beezy-ops/ops-226-read-budget-build2`
   (completed Dec 30, 17:24Z, before the rehearsal lane's check)
   recreated the Dec 28–29 chain parent-first with exact SHA matches,
   anchored at 447af3f. Probing every ancestor of 1522cb1 with full
   SHAs on Dec 30 found **all present**: 447af3f, 4dffa1c, 42fe125,
   387280a, e760582, and 7c2e348 all return 200 on `/git/commits/<sha>`.

The actual missing set between the nearest remote ancestor and the
rehearsal tip was therefore **exactly one commit**: 1522cb1 itself.
The earlier "not recreatable parent-first from this clone" judgment was
true of the chain as it stood before the Build 2 push and was carried
forward as a standing fact after the ground had changed; nobody
re-probed the full-SHA ancestry before the rehearsal lane repeated it.

## The bridge

- Recreated commit `1522cb1845d881d411636ab8a0ba839f008edd10` through
  the Git Data API (the estate's push.py machinery): its two blobs
  uploaded, its tree created on parent 7c2e348's tree, the commit
  created with the original author, committer, dates, and message.
- Verification at creation: recreated tree SHA equals the local tree
  (`d4af368030092212c9872459e723883a593f7d85`) and the recreated commit
  SHA equals the local SHA exactly. Tree-SHA equality is content
  identity for both rehearsal files
  (`tests/stop_rehearsal_driver.py`, +277;
  `tests/test_control_stop_rehearsal.py`, +174 — paths under the
  OPS-223 service package tree).
- Ref created only after the commit verified:
  `refs/heads/beezy-ops/ops-223-stop-rehearsal` → 1522cb1.
- Read-back: `GET /git/refs/heads/beezy-ops/ops-223-stop-rehearsal`
  returns the tip; `GET /git/commits/1522cb1…` returns tree d4af368
  with parent 7c2e348. Both match local.

Original local hash and bridged tip are the same object:
`1522cb1845d881d411636ab8a0ba839f008edd10`. No history was rewritten,
no branch was rebased or moved, and the Build 2 branch and its worktree
(in active use by the fee-unification lane) were not touched.

## Trivially bridged in the same pass

Two further local branches had no remote ref, but their tip commits
were already on the remote as Build 2 ancestors, so the same bridge
reduced to creating the ref at the existing commit (no uploads):

- `beezy-ops/ops-226-balance-fixes` →
  `387280a00ebab5f2f2fd906e949de43fe6b43724` (created, read-back 200).
- `beezy-ops/ops-226-split-fuzzy-policy` →
  `7c2e3483175ba6f54f4b3268a6ebbc4587d8bd26` (created, read-back 200).

## Wider unpushed-branch state (surveyed, not fixed)

Survey method: every local branch whose tip commit is dated Dec 28–30,
2026 (8 branches), compared against the full remote branch list
(410 branches via the API). State after this pass:

- **Pushed, identical (5):** ops-223-stop-rehearsal (this task),
  ops-226-read-budget-build2 at 1caf9e1 (the fee-unification lane's
  base is fully on the remote; its stacked commits will be a short
  chain when it pushes), predictitrage-adoption, sgplab-adoption-build,
  and the two ref-only bridges above are additional to these five.
- **Ref differs, known divergence (1):**
  `beezy-ops/ops-223-mak02-nearfair-participation` — remote ref still
  points at 837caf45 (Dec 23) while the local ref points at 42fe125 in
  the S2 chain. The work under the local tip is not lost: every commit
  in that chain is on the remote under the Build 2 branch. What is
  stale is the branch name's remote ref, not the code. Left as is;
  reconciling the name is a separate decision.
- **Ref differs, ancestry not judgable from this clone (1):**
  `beezy-ops/tweet-drafter-dec27-fixes` — local tip d6583c469, remote
  tip e7d6244a2, and the remote tip object is not present in the local
  clone at all, so neither ancestry nor divergence can be proven from
  here. Not the rehearsal root cause; flagged for whoever next touches
  the tweet drafter.

No other Dec 28–30 local branch is unpushed. The standing lesson,
added to the push checklist: probe object presence with full SHAs
only, and re-probe the ancestry after any neighboring push before
repeating a "not recreatable" verdict — the verdict expires when the
chain moves.

## Records

- This addendum and the corrected OPS-223 step note in WORKSTREAMS.md
  pushed to `beezy-ops/reference-docs-2026-12-27` under `beezy-docs/`,
  read-back verified.
- `check_registry.py`: PASS (see run log in the lane transcript).
