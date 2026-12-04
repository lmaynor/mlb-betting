# React Aria pilot: finished and PR opened — 2026-11-12

**Bottom line:** The pilot is done and open as **PR #246** (https://github.com/lmaynor/mlb-betting/pull/246), against `main`, not merged. The agy diff passed review against the audit constraints with two small fixes from me, six new behavior tests pass, and the full jest suite is green (1,204 passed, 0 failed).

- Branch: `feat/ui-aria-pilot-hyd4` (off main `2c20d87`)
- Local commit: `2f7812dec471eb663fa1026095bff514f2dbf359` (4 files, +289/−79)
- Remote head after the connector snapshot push: `eda8acb4a0ae39e6be65fdc8b7702ec61df70c3a` (same content; the GitHub connector's push-files route creates its own commit). PR read-back confirms 4 changed files, +289/−79, state open, not merged.

## Diff review findings

Scope check: the diff touches exactly the three pilot files (`beezy-vip/app/edge/edge-client.tsx`, `beezy-vip/app/edge/cockpit.tsx`, `beezy-vip/app/ev/games/game-popup.tsx`). No dialogs, sheets, or other components. Audit areas 3–9 untouched.

Constraint checks against the audit (areas 1–2), all verified by reading the diff against `main`:

- **Visible text, orderings, defaults preserved.** MatchupSelect options render in the same order as the old map over `matchups` ("All games" first, then away@home in board order, same time suffix logic); the "All games" fallback label is unchanged; the sport strip order (with counts) and the Players/Games mode order are unchanged; cockpit NBA tabs and game-popup card tabs keep their labels and order.
- **Styling preserved.** All existing classes are retained (`edge-teamsel`, `edge-teamsel-btn`, `edge-teamsel-menu`, `edge-teamsel-opt`, `edge-sporttabs`, `edge-sporttab`, `edge-modetabs`, `edge-modetab`, `ck-tabs`, `ck-tab`, `gp-tabs`, `gp-tab`, and the inline-style active-tab treatment in game-popup). The styles for these components live in a `<style>` block inside `edge-client.tsx`, not `globals.css`. The listbox popover's old class-based positioning (`top/left` in CSS) is superseded by React Aria's inline popover positioning; the class's visual styling (background, border, shadow, scroll) still applies.
- **Testids preserved.** Mode tabs keep `data-testid="tab-<view>"`. The game popup's `popup-body` testid moves from the single shared body div to the tab panels, applied only to the active panel, so it stays unique in the DOM; the pre-existing game-popup suite passes unchanged.
- **One subtle behavior kept intact:** the cockpit and game-popup panels carry `hidden` styling when inactive and stay mounted, as before; game-popup's scroll-selected-tab-into-view effect still works because React Aria Tab exposes `aria-selected="true"` and `TabList` forwards the ref the effect queries.
- **Not a regression (pre-existing):** the Edge sport strip commits only on Enter/Space/click, not on arrow keys. The pilot wires this explicitly with `keyboardActivation="manual"`, matching the old onFocus-preview/onClick-commit behavior, and the new test pins it.

Two fixes I applied during finishing:

1. **Pruned unused imports** the conversion added to `edge-client.tsx` (`useId`, `AriaLabel`, `AriaSelectValue`, `AriaTabPanel`), each present only on the import line; they would have failed lint.
2. **One additive CSS rule** in the component's existing style block: `.edge-teamsel-opt[data-focused] { background: var(--color-background-secondary-default); }`. React Aria signals listbox keyboard focus via the `data-focused` attribute, and the existing CSS styled only `:hover`, so arrow-key focus in the new listbox would have been invisible. The rule reuses the same background variable as the hover style. No existing rule was changed.

One inert artifact left as is, noted for the record: the listbox carries a class `edge-matchsel-listbox` that has no CSS rule anywhere (the old hand-rolled listbox had no class either). Harmless.

## Tests added

New file: `beezy-vip/tests/aria-pilot.test.tsx` (jest + Testing Library, fireEvent style matching the repo's existing suites; API layer mocked the same way as `tests/edge-cockpit.test.tsx`). Six cases, all passing:

MatchupSelect (`EdgeClient`):

1. Opens on click with "All games" selected and exactly one option per matchup.
2. Keyboard path: focus trigger, ArrowDown opens onto the selected option, ArrowDown moves the active option, Enter selects it, closes, focus returns to the trigger, and the board filters to the chosen game.
3. Escape closes without changing the selection and returns focus to the trigger.

Tab strips:

4. Edge mode tabs (Players/Games): roving tabindex (only the selected tab is tabbable, `aria-selected` correct), ArrowRight moves selection and focus together.
5. Edge sport tabs: roving tabindex across all five tabs, ArrowRight moves selection and focus to MLB and filters the pick list; ArrowLeft on the first tab wraps to the last while only previewing (manual activation), and Enter commits it.
6. Cockpit NBA view tabs: tab-to-panel linkage (`aria-controls`/`aria-labelledby`, panel ids match `NBA_TABS`), ArrowRight switches selection, focus, and visible panel together (Trends → Shot chart).

Testing notes from the runs: React Aria's listbox uses real DOM focus on options in jsdom, and focus restoration to the trigger lands on the next frame after the popover closes, so the focus-return assertions use Testing Library's `waitFor` (a condition wait, not a timing threshold). No timing thresholds anywhere in the new tests.

## Verification results (my own runs in the worktree)

- **New tests standalone:** 6 passed, 0 failed (`npx jest tests/aria-pilot.test.tsx`).
- **eslint** on `app/edge/edge-client.tsx`, `app/edge/cockpit.tsx`, `app/ev/games/game-popup.tsx`, `tests/aria-pilot.test.tsx`: exit 0, **0 errors, 2 warnings**, both proven pre-existing on `main` (the diff adds no line containing either construct): `@next/next/no-img-element` on the untouched team-logo `<img>` in `edge-client.tsx`, and an already-unused `PriceChip` definition in `game-popup.tsx`.
- **tsc:** `npx tsc --noEmit` exit 0, clean.
- **Full jest suite:** 78/78 suites passed; **1,204 tests passed, 7 skipped, 0 failed**. The known `tests/odds-screen.test.ts` wall-clock flake did not recur in this run, so no standalone re-run was needed.

## PR

- **PR #246** — "React Aria pilot: MatchupSelect listbox + four tab strips (audit areas 1-2)", head `feat/ui-aria-pilot-hyd4`, base `main`. Body covers the per-component changes, behavior gained, this test evidence, and the explicit out-of-scope note for audit areas 3–9. Verified by read-back after creation (state open, 4 files, +289/−79). **Not merged; Luc merges.**
