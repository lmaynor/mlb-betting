# Form column removal — PR #247, second commit (Nov 12, 2026)

**Done. The L5/L10 "Form" column is removed from the beezy boards as its own commit on PR #247. The PR is open and unmerged; Luc merges.**

- PR: [#247](https://github.com/lmaynor/mlb-betting/pull/247), branch `feat/clean-copy-cuts`, base `main` (`5aa3ddd`)
- PR head before this work: `c594852b` — after: **`a3d4fed06641d58b46eb3d652d1dbd55122d06d0`** (read back from the PR after the push; remote blob SHAs of both edited components match the local files byte for byte)
- Local commit: `b6413fd` ("Remove the L5/L10 Form column from the projections board"), a separate commit on top of the clean-copy commit, per the brief. The connector snapshot push created the remote commit `a3d4fed0` with the identical tree.
- Diff: 4 files, +20 / −52.

## Where the column lived

One component renders every board (picks, projections, and system pages for all sports), so there was exactly one column to remove:

- `beezy-vip/components/picks/sport-projections-board.tsx` — the header, the cell, the phone detail-row item, and the visibility plumbing.
- `beezy-vip/components/picks/lambda-bar.tsx` — `FormBars`, the hit-rate micro-bars the cell drew in visuals mode; the board was its only consumer.

Checked and confirmed **not** the Form column (left untouched): the edge cockpit's L10 sort, pills, and inspector game log, and the edge board's `FormSparkline` (separate surfaces the review passed as labels for computed values); the learn articles' trend flags (out of scope per the first pass); and the compare page's "instead of recent hit rate" claim (untouched, as decided).

## What was removed

From `sport-projections-board.tsx`:

- The `'Form'` header entry and the `showForm` visibility computation.
- The whole Form cell: the hit-share text ("L5 x% · L10 y%" with its tooltip), the `FormBars` visuals branch, and the no-line averages fallback ("L10 avg · szn") that rode in the same cell.
- `'Form'` from the phone hide-on-mobile set.
- The detail row's `Form` item (`L5 … · L10 …`).
- The `hitColor` helper, which existed only to color the hit-share text, and the `FormBars` import. Two code comments that described the column were updated to match.

From `lambda-bar.tsx`: the `FormBars` component (15 lines). Its only caller was the removed cell.

Scope note on the averages: the desktop cell's "L10 avg · szn" fallback was part of the Form cell, so it went with the column. The detail row's separate item, labeled `AVG`, is not the Form column and is unchanged in content; its render condition no longer needs the "no hit rates" clause now that the Form item is gone. One consequence to be aware of: a no-line row's averages no longer print in the desktop table (they still show in the phone detail row under `AVG`).

## What was intentionally left, and why

- **All the data.** `BoardRow.l5`, `l10`, `avg10`, `avgSzn` and their computation in `lib/board-rows.ts` (from `l5_hit_rate` / `l10_hit_rate` / `avg_l10` / `szn_avg`) are untouched, as is every producer (`lib/mlb-board.ts`, `lib/trends.ts`, `lib/types.ts`). Nothing on these boards sorted or filtered by the hit rates; the values now simply have no display on this component. The cockpit and trends surfaces that use the same fields are unaffected.
- **The legend definition.** `components/ui/edge-ev-legend.tsx` still defines "Form" ("the share of recent games that landed on the listed side of the line, or the player's own average when there is no line") and renders above these boards on the sport-board, system, and projections pages. The brief barred touching any other copy, so it is left exactly as is, but it now defines a column that no longer exists. Recommend a one-line follow-up cut of that clause whenever Luc next touches copy.

## Test updates

Content assertions updated to the new state (no behavior tests were bent; none failed for behavior reasons):

- `tests/multisport-hub.test.tsx`
  - Header list expectation drops `'Form'`; the first board test's `L5 80%` / `L10 70%` expectations became absence assertions (the fixture row still carries hit-rate data, so the test now proves the data is present but never displayed).
  - The listed-side test now asserts the under price follows the side and the hit rates stay off the board (title updated to match).
  - The no-line row test: the `L10 avg` / `szn` expectations became absence assertions (title updated); its "never fake odds" assertions are unchanged.
  - The empty-column test now expects `'Form'` to be absent alongside `Market fair` / `Result`.
- `tests/winter-props-bets.test.tsx`
  - Phone header/hide-flag list drops `['Form', true]` (the cell hide-flag mapping check adjusts itself, since it compares against the header list).
  - The detail-row test: `L5 80%` flipped from expected-present to expected-absent (title updated).
- `tests/mlb-projections.test.tsx` already expected no Form column for MLB and passes unchanged.

## Verification (my own runs, in the worktree)

- **eslint** on the 4 changed files: exit 0, 0 errors, 1 warning — `'BoardRow' is defined but never used` in `lambda-bar.tsx`. Verified pre-existing: the import is the only `BoardRow` occurrence in that file at the base commit too. Left untouched.
- **`npx tsc --noEmit`**: clean, exit 0.
- **Full jest suite**: 78 suites, 1,211 tests — 1,203 passed, 7 skipped, 1 failed. The single failure is the known flake, `computeMiddles › scans 9,000 rows in under 50 ms` in `tests/odds-screen.test.ts` (151.5 ms against the 120 ms threshold under full-suite load). Standalone re-run of that suite: **54/54 passed**. All board suites (multisport-hub, winter-props-bets, mlb-projections, and the rest) pass.

## State checks

- Before editing, the worktree was confirmed to match remote head `c594852b`: git blob SHAs of all five files in play (both components, three board test files) equal the remote blob SHAs at `refs/heads/feat/clean-copy-cuts`.
- Remote head was re-checked immediately before the push (still `c594852b`), the push was confirmed by the provider result (`a3d4fed0`), the sync record gained its second entry, and the PR read-back shows head `a3d4fed0`, base `main` at `5aa3ddd`, state open.
