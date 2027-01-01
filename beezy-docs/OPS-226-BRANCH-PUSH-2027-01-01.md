# OPS-226 branch push to lmaynor/mlb-betting — 2027-01-01

## Plain-language summary

The code the live S2 arm runs on existed only on this VM. The WS2 lane found
that the whole wedge-fix lineage had never reached GitHub: its commits
returned 404 on the remote and no ops-226-wedge refs existed there. This VM
was replaced three times in the ten hours before this push, so a fourth
replacement at the wrong moment could have taken the live build's source
with it. All seven branches are now on the remote, every commit recreated
through the Git Data API with its SHA matching the local object exactly,
and every remote ref read back twice (connector ref read and
`git ls-remote`) at exactly the local tip. The live build's lineage is no
longer local-only.

## Route

Established Dec 26, 2026 route: GitHub Git Data API via the custom.github
connector helper (`gh_api.py`) and the backlog push script
(`~/workspace/beezy/github-push-backlog/work/push.py`). Each missing commit
was recreated parent-first (blobs, tree on the first parent's tree, commit
with original author/committer/dates/message) and the script aborts a
branch unless every recreated SHA equals the local SHA. Refs were created
only after the full chain verified. No force-pushes; no existing remote ref
was touched (all seven refs returned 404 before the push). Object probes
used full SHAs against `/git/commits/<sha>` only. Code only: no tapes,
data, journals, or secrets.

## Preflight

- Local tips verified in the shared repo (`mlb-betting-main/.git`, read
  from the ops226-wedge worktree) before any API write.
- All seven chains converge on one remote-present frontier commit,
  `5a00fcf4fae96bff865fbf1e72ae9f6484369ef0` (tip of the already-pushed
  `beezy-ops/ops-226-reconciled`).
- 38 distinct missing commits across the seven branches; every missing
  commit's tree read locally and every parent diff ran clean before the
  push (the main clone's corrupt pack did not bite anywhere on these
  chains), and no commit carried unreproducible headers.

## Results (all pushed and verified)

| Branch | Local tip (= remote tip, verified) | Commits uploaded |
|---|---|---|
| beezy-ops/ops-226-wedge-fix | 2d29281e3edf7d48c12509b55303d45ca4befe43 | 26 |
| beezy-ops/ops-226-timing-order-fix | 9947524839a1cddbe6551a1502b1897c6a7aceda | 2 |
| beezy-ops/ops-226-ws2-decoupled-reader | 161663c1b8881d63237682438b1420b9297e754e | 3 |
| beezy-ops/ops-226-ws4-fv-journal | cc8cb3d6b8dac0832bff9ce7a4e49e8f95e014b6 | 2 |
| beezy-ops/ops-226-name-matching | 9400ee75c4bed24e306b50fdcda37501d0dd4bd4 | 1 |
| beezy-ops/ops-226-alt-extrapolation | fb8d699188958ad17445e136a693dabc697ee94d | 1 |
| beezy-ops/ops-226-step2b-intake | 673024221a46b2f97b212bff40eb8fedc9f31d8d | 3 |

Notes on scope: `ops-226-wedge-fix` at 2d29281 is the live Step 0 build's
branch; `ops-226-timing-order-fix` at 9947524 is the deployed descendant
currently live on top of it. `ops-226-step2b-intake` is built but not
deployed; it is on the remote as a record, same as the others. Total
uploaded: 38 commits, matching the preflight count exactly. No branch
blocked; no SHA diverged.

## Verification

Per branch, after the push: connector read of
`GET /repos/lmaynor/mlb-betting/git/refs/heads/beezy-ops/<branch>`
returned HTTP 200 with the exact local tip SHA, and
`git ls-remote https://github.com/lmaynor/mlb-betting.git
refs/heads/beezy-ops/ops-226-*` returned the same seven SHAs. Both routes
agree with the local refs on all seven branches.
