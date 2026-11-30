# Git workflow — beezy ops stack

- **One repo.** The ops stack's canonical home is `beezy-ops/` in the
  `lmaynor/mlb-betting` repository. There is no separate beezy-ops repo;
  the short-lived local repo used to assemble the 2026-11-30 baseline was
  retired once the baseline landed in the main repo.
- **Deployed working copy.** `~/workspace/beezy` on the dev VM is the
  deployed working copy: running processes execute from it. Git is the
  record and the review surface; the working copy is what runs.
- **Change flow: branch -> PR -> merge -> sync.** Production code and
  config changes are made on a branch in `lmaynor/mlb-betting`, opened as
  a pull request, and merged only on the owner's explicit direction for
  that named change. PRs are opened unmerged by default. After a merge,
  the changed files under `beezy-ops/` are synced into the working copy
  (copied from the merged repo state into `~/workspace/beezy`, same
  relative paths); running processes pick them up under their own
  supervisor rules. The sync step is part of the change, not an
  afterthought: a merged PR that was never synced has not landed.
- Data tapes, bulk data, logs, runtime state, and secrets never enter git.
  If it is banked, generated, or a credential, it belongs on disk, in GCS,
  or in Secret Manager — not in this repo. Secret NAMES may be referenced
  in code; secret VALUES never appear, in any file, under any name.
- Scratch and exploratory work stays out of the repo until it is promoted.
  When a study or lane is promoted into the standing stack, its code and
  write-up are committed as part of that promotion.
- The working copy is live: running processes execute from it. Commits are
  additive bookkeeping — never move, rename, or delete a file in the
  working copy just to make the repo tidier.
