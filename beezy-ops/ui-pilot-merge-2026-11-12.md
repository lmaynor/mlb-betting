# React Aria pilot: PR #246 merged and verified — 2026-11-12

**Verdict: KEPT.** PR #246 was merged into `main` in full, the merged build is the one serving beezy.fyi, and both converted surfaces return real content with no error state. No revert was needed.

## Merge

- Pre-merge read-back (GitHub connector, `pull_request_read`): PR #246 open, not draft, `mergeable_state: clean`, 4 changed files, +289/−79, head `feat/ui-aria-pilot-hyd4` at `eda8acb4a0ae39e6be65fdc8b7702ec61df70c3a`, base `main` at `2c20d87fa61b0e0ee9ad16d9c599174f09a4f24f`. Identical to the finish report; main had not moved since the branch was cut, so nothing to resolve.
- Merge method: merge commit (`merge_method: "merge"`), matching the repo's recent history on main (#231, #230, #229, #228, #217, #213 are all true merge commits). The merge call carried `expectedHeadSha` for the verified head.
- Result: `merged: true`, **merge commit `5aa3ddd0486dc9ea7d749d99782faf4453306562`**. Post-merge read-back: PR state closed, merged true, merged_at 2026-11-13T02:37:30Z; `list_commits` on main shows `5aa3ddd` "Merge pull request #246 from lmaynor/feat/ui-aria-pilot-hyd4" as the new head, with the PR commit and the old main head as its parents.

## Deployment

- The Vercel connector could not read the deployment record: `list_projects` and `list_deployments` both return 403, "Not authorized: Trying to access resource under scope luc-maynor-s-projects" (team `team_OkgQgjoKQfXOaX1mkq32AylJ`), and `list_teams` returns empty. The error's suggested recovery tool (`authorize_team_access`) is not exposed by this connector, so the deployment row itself is unread. That authorization is Luc's to grant; it is the one open item from this task.
- Substitute proof, from the live site itself: minutes after the merge, the served HTML for https://beezy.fyi/edge contains the CSS rule `.edge-teamsel-opt[data-focused]`, which exists only in this PR (it was added during the pilot finish and is absent on pre-merge main), plus React Aria `data-rac` attributes and the `edge-teamsel` markup. The merged build is the build production is serving. No build-failure signal appeared anywhere.

## Live behavior checks (text level)

Run after the merge, 2026-11-13 ~02:43–02:45 UTC:

- `browser.open` https://beezy.fyi/edge: real rendered content, page title "Prop Research — beezy.fyi", live model-results ticker populated. No error state.
- `browser.open` https://beezy.fyi/ev/games: real rendered content, page title "Game Lines — beezy.fyi". No error state.
- Direct fetch (declared Beezy Research user agent): /edge HTTP 200 (2,889,323 bytes), /ev/games HTTP 200 (1,219,766 bytes). Neither body contains "Application error" or an error-boundary marker; the games HTML carries 114 `aria-selected` attributes from its rendered board.
- The cockpit lives inside the /edge page's inspector and the game popup mounts only on a click, so neither appears in fetched HTML; that matches their client-side design and is not a gap signal.

## Limits of this verification

I cannot drive the live browser from here, so the actual keyboard interaction and the matchup popover's on-screen position (the known watch item: React Aria's inline popover positioning supersedes the old class-based top/left) were not exercised on the live site. The available bar was text-level fetches plus the pre-merge test evidence: full jest suite 78/78 suites, 1,204 passed, 0 failed, including the 6 new behavior tests for exactly these interactions; tsc clean; eslint 0 errors. All of that held, the deploy serves the merged code, and the pages render, so the merge stays.

## Revert status

Not reverted. Had the deploy failed or a converted page errored, the instruction was to revert the merge commit immediately and confirm the redeploy; neither trigger fired.
