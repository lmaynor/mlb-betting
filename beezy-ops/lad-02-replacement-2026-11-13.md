# LAD-02 replacement PR (2026-11-13)

## Outcome

PR #270 (ladders frontend) could not merge after its backend #265 landed and the IA-01 stack merged on top: it conflicted with main in 7 files. The replacement is open and mergeable:

- **New PR: #280**, "[LAD-02] Ladders frontend over IA-01 main (replaces #270)"
- Branch `feat/lad-02-frontend-replacement`, base main at `e9617dcb`, head `8972fe011294163cbc90d511877440d4fa3a74b0`
- Read-back: state open, `mergeable_state: clean`, 18 changed files, +1862 / −123, exactly matching the locally composed diff
- **#270 was not modified.** Read-back confirms it is still open, head `e01853fa`, base main, still `mergeable_state: dirty`. The orchestrator closes it once #280 lands.

## Method

Fresh worktree off current main (`~/workspace/mlb-betting-lad02`). #270's head commit `e01853fa` was cherry-picked onto main; the 11 non-conflicted files applied cleanly (including `app/ev/odds-client.tsx`, which overlapped but auto-merged) and the 7 conflicted files were hand-composed. Composition rule throughout: IA-01's changes in those files are the base truth and survive intact; the ladders additions compose around them. IA step e deleted the SGP Proxies mode, and that deletion stands: no SGP code (`computeSgpProxies`, `sgpProxies`, `SgpTableRow`, `MobileSgpCard`, SGP filter blocks) is resurrected anywhere in the composed result.

The 4 files #270 added new (`lib/ladders.ts`, `app/ev/ladder-card.tsx`, `tests/ladders.test.ts`, `tests/ladders-render.test.tsx`) are byte-identical to #270's versions.

## Per-file composition notes (the 7 conflicted files)

### 1. `beezy-vip/app/edge/cockpit.tsx`
- IA-01 kept: the `initialPropId` deep-link prop on Cockpit (T-4 player search), the L10 null-safety rendering (`l10 == null ? 'n/a'`).
- Ladders added: the `renderLadderSection` prop on Cockpit and Inspector, and the Inspector's FULL LADDER section rendering.
- The single conflict was the Cockpit signature; it now takes both props.

### 2. `beezy-vip/app/edge/edge-client.tsx`
- IA-01 kept: `initialSport` and `initialPropId` props, passed through to Cockpit.
- Ladders added: the `nflBoardRows` prop and the `renderLadderSection` callback (NFL only; matches a row's game, player, and stat to its ladder group), passed to Cockpit alongside `initialPropId`.

### 3. `beezy-vip/app/edge/page.tsx`
- IA-01 kept: the `<PlayerSearch />` wrapper and the `initialSport` / `initialPropId` props on EdgeClient.
- Ladders added: the NFL odds-board fetch (`apiGetOddsBoard('nfl', { limit: 3000 })`, `limitOddsBoard`, `withHeadshots`) and the `nflBoardRows` prop.

### 4. `beezy-vip/app/ev/use-odds-screen.ts`
- IA-01 kept: the SGP Proxies mode deletion. The sgp memos, the sgp badge case, and the sgp return fields are all absent, as on main. Also kept: IA's pipeline tags, Source filter plumbing, and Net EV % sort state further down the hook, untouched by the ladders diff.
- Ladders added: the import swap (`buildLongshotRows` out, `lib/ladders` in); the old longshots memo and the dormant SGP memos both deleted at the same location; the `longshots` badge case now counts ladder groups via `groupLadderRows` + `selectLadderFeed`; `nRows` ends in `ladders.length`; ladder state and memos (`ladderSegment`, `ladderAll`, `ladderGroupsAll`, `ladderTotal`, `ladders`, `inspectLadder`); the return object drops `longshots` and gains the ladder fields; the longshots refsNote reads "Needs 4 books behind a verified ladder." (this is #270's own string).

### 5. `beezy-vip/app/ev/odds-results.tsx`
- IA-01 kept: everything IA touched in this file is outside the conflict regions and survives; no SGP table rows or cards return.
- Ladders added: imports swap (`LongshotTableRow` / `MobileLongshotCard` and SGP rows out, `LaddersView` in); `longshots` removed from both destructures; the mobile longshots branch and the PropTableView longshots headers/rows deleted; the `mode === 'longshots'` branch renders `<LaddersView odds={odds} />` before the mobile/table split, since LaddersView handles both layouts itself.

### 6. `beezy-vip/app/ev/odds-filters.tsx`
- IA-01 kept: IA's removal of the SGP filter block stands; the block is gone.
- Ladders added: the old longshots filter block (Strategy / Min payout / Min EV / Fair source) is deleted, and the DesktopFilterBar destructure drops `longSub`, `setLongSub`, `oddsMin`, `setOddsMin`; the `ODDS_MIN` import is dropped. The ladder segment control lives in LaddersView, not the filter bar, per #270's design.

### 7. `beezy-vip/app/ev/odds-filter-sheet.tsx`
- IA-01 kept: same as the desktop bar: the SGP mobile block stays deleted.
- Ladders added: the longshots mobile block (Strategy / Min payout / Min EV) deleted; the destructure drops `longSub` / `setLongSub` / `oddsMin` / `setOddsMin` and gains `setLadderSegment` / `setLadderAll`; the reset handler resets the ladder segment and the All toggle (auto-merged from #270).

## The other 11 files (no conflict)

Applied as #270 wrote them: `app/ev/ladder-card.tsx` (new), `lib/ladders.ts` (new), `tests/ladders.test.ts` (new), `tests/ladders-render.test.tsx` (new), `app/ev/odds-client.tsx` (inspect-sheet seam: `inspectLadder` + `ladderInlineAllowed(mode)` gating), `app/ev/odds-compare-sheet.tsx` (FULL LADDER section in the compare sheet), `app/ev/odds-footnote.tsx` (ladders footnote copy), `lib/cockpit-players.ts` and `lib/types.ts` (`game_key` / `player_norm` on CockpitRow), `lib/odds-screen.ts` (ladder payload types on BoardRow/BoardBook plus the disp ≤ 0.06 suppression gate in computeOutliers), `tests/odds-screen.test.ts` (disp-gate test).

## Verification (run in the replacement worktree before pushing)

- `tsc --noEmit`: clean, exit 0.
- Targeted suites: `tests/ladders.test.ts` (the 18 gate/feed tests), `tests/ladders-render.test.tsx` (three-state server render), `tests/ia.test.ts` all pass, 39/39. The IA suite passing on the composed tree is the proof IA-01 survived the composition; the ladders suites are the proof the ladders build survived.
- Full Jest suite: 81 of 82 suites pass; 1,234 tests passed, 7 skipped. The only failures are the two known odds-screen timing-budget tests under full-suite load (computeMiddles best-of-7 budgets), the tolerated flake family. `tests/odds-screen.test.ts` run standalone passes 56/56, including the new disp-gate test.
- No conflict markers remain anywhere in `beezy-vip/app`, `beezy-vip/lib`, or `beezy-vip/tests`.
- Pushed PR verified by read-back (head SHA, base, title, state, mergeable_state, file list): all as recorded above.

## Notes

- The ladders mode still registers under the existing `longshots` mode id with the "Alt & Tail Ladders" label, exactly as #270 built it. Registering the mode properly in `lib/ia.ts` remains the open LAD-02 follow-up; it was not part of #270 and is not in this PR.
- Local composed commit: `cfc8ef0` on branch `feat/lad-02-frontend-replacement` in worktree `~/workspace/mlb-betting-lad02`; the connector pushed it as snapshot commit `8972fe01` with identical content (diff stats match exactly).
- Nothing was merged. WORKSTREAMS.md was not edited.
