# UI SDK fit audit: beezy-vip (2026-11-12)

Scope: read-only audit of the Next.js frontend at `~/workspace/mlb-betting-main/beezy-vip` (beezy.fyi), mapping its real interactive surface against Vercel Labs' UI SDK (`@ui-sdk/core` behaviors: keyboard navigation, focus management/recovery, selection, dismissal, popups, drag and drop, ARIA wiring; React adapter). Every claim below traces to a file opened during this audit. Where runtime behavior could not be settled from source, it is marked undetermined.

## Baseline: which world we are in

- **No behaviors library is in use anywhere on the site.** `package.json` (line 26) declares `react-aria-components: ^1.22.1` — Adobe's React Aria Components, a full behaviors library in the same class as the UI SDK — but a repo-wide search finds **zero imports** of it outside `package.json` itself. It is a declared-but-never-adopted dependency.
- No Radix, no Headless UI, no MUI, no shadcn (`components.json` does not exist). Styling utilities only: Tailwind CSS 4, `class-variance-authority`, `clsx`, `tailwind-merge`. Icons: `lucide-react`, `@remixicon/react`. Charts: `recharts`. Auth UI: Clerk (`@clerk/nextjs`). Framework: Next 16.2.6, React 19.2.4.
- **Every interactive behavior on the site is hand-rolled**: a home-grown focus trap (`components/ui/use-focus-trap.ts`, 38 lines), at least six separate hand-written "close on Escape + close on outside click" listener pairs, four hand-built `role="tablist"` strips, one hand-built `role="listbox"`, and native controls elsewhere.
- The calculus this creates: the comparison is not "UI SDK vs. nothing." It is UI SDK (beta, created 2026-10-26, no releases, APIs may change) vs. the hand-rolled status quo vs. an already-declared, stable 1.x behaviors library (React Aria Components) that covers the same behavior space. Any area below could in principle be served by either library; the audit maps what is missing, and the beta-risk column is where the UI SDK specifically pays for being new.
- The hand-rolled code is not careless: global `:focus-visible` rings exist (`app/globals.css` lines 347-349, 547), dialogs return focus to their opener via `useFocusTrap`, the waitlist form uses `role="alert"`/`role="status"` correctly, and the hand-rolled behaviors carry their own tests (`tests/nav-menu.test.tsx`, `tests/mobile-sheet.test.tsx`, `tests/section-tabs.test.tsx`, `tests/mobile-filters.test.tsx`). Swaps are therefore not free: each one retires tested code.

## Ranked areas

Ranking key: (user-facing pain today) × (fit with the SDK's behavior set) × (smallness of the swap), highest first.

### 1. MatchupSelect, the site's only true listbox — `app/edge/edge-client.tsx` (lines ~483-545)

- **Today:** hand-rolled popover listbox. The trigger correctly carries `aria-haspopup="listbox"` and `aria-expanded`, and options are real `<button role="option">` elements. But there is no arrow-key navigation, no typeahead, no Home/End, and no active-descendant management: a keyboard user must Tab through every matchup button one by one. When a selection is made or Escape is pressed, the menu unmounts and **focus is dropped to the document body** (no focus return to the trigger exists in the code), so a keyboard user loses their place in the filter bar entirely.
- **SDK behavior:** selection + keyboard navigation + focus management for listboxes.
- **Concrete improvement:** arrow keys and typeahead move through matchups; Enter selects; Escape or selection returns focus to the Matchup button, every time.
- **Swap size:** one self-contained component. The smallest high-fit swap on the site.
- **Beta risk:** low exposure if confined to this leaf component; the listbox pattern is the SDK's core case.

### 2. Four tab strips that promise the Tabs pattern and do not deliver it

- **Where:** `app/edge/edge-client.tsx` line 965 (`role="tablist"` "Sport") and line 1045 (`role="tablist"` "Player or game props"); `app/edge/cockpit.tsx` line 419 (`role="tablist"` "NBA research views"); `app/ev/games/game-popup.tsx` line 234 (`role="tablist"` "Card", with a `role="tabpanel"` body at line ~245).
- **Today:** all four render `role="tab"` buttons with `aria-selected` and click handlers — and nothing else the Tabs pattern requires. No roving tabindex (every tab is a separate Tab stop), no ArrowLeft/ArrowRight movement, and no `aria-controls`/`id` linkage between tabs and panels (the game popup's tabpanel is not labelled by its tab). A screen reader announces a tabs widget, which contractually promises arrow-key operation that does not exist; a keyboard user Tabs through every tab to reach content.
- **SDK behavior:** selection + keyboard navigation (the Tabs behavior).
- **Concrete improvement:** one Tab stop per strip, arrow keys move between tabs, panels are programmatically tied to their tabs in all four places, including inside the game popup dialog.
- **Swap size:** small per site (the buttons and state already exist), but four sites.
- **Beta risk:** moderate — four call sites on two flagship surfaces (`/edge`, the game popup). A pilot on one strip (the popup's, it is the most self-contained) proves the pattern before the others follow.

### 3. The dialog family: one shared sheet, three separate hand-rolled stacks, and one inspector that is not a dialog at all

- **Where:** `components/ui/mobile-sheet.tsx` (`MobileBottomSheet`, used by `app/ev/odds-filter-sheet.tsx`, `app/ev/odds-compare-sheet.tsx`, and the mobile pick detail in `app/edge/edge-client.tsx`); `app/ev/games/game-popup.tsx` (`GamePopup`, `role="dialog"` + `useFocusTrap` + its own Escape listener + its own body-overflow write); `components/layout/install-app-button.tsx` (install modal, lines ~158-190: `role="dialog"` + `useFocusTrap` + its own Escape listener); `app/edge/cockpit.tsx` (the prop inspector, lines ~570-586 and ~649-660).
- **Today:** `useFocusTrap` (`components/ui/use-focus-trap.ts`) does the basics honestly — initial focus, Tab wrap, focus return to the opener — and `MobileBottomSheet` adds a counter-based body scroll lock so nested sheets cannot strand the page. But the behavior is re-assembled per dialog: three separate Escape listeners, two different scroll-lock mechanisms (the sheet's counter vs. `GamePopup` writing `document.body.style.overflow` directly, which would clobber the sheet's lock if the two ever stacked), no inert/background isolation anywhere, and a focusable-element selector that is a fixed string with no handling of elements that become disabled or hidden while open. The cockpit inspector is the outlier: on phones it behaves as a full-screen sheet (scroll lock + Escape, lines 570-586) but the element is a plain `<aside>` with `aria-label` — **no `role="dialog"`, no focus movement into it, no focus trap, no focus return**. A keyboard or screen-reader user who opens a prop on mobile gets no announcement and no focus change; the inspector opens invisually to them.
- **SDK behavior:** popup/dialog + dismissal + focus recovery.
- **Concrete improvement:** one tested dialog behavior under the shared sheet (which immediately fixes the filter sheet, compare sheet and mobile pick detail at once), the game popup, and the install modal; the cockpit inspector becomes a real dialog that takes and returns focus.
- **Swap size:** medium, but leveraged — `MobileBottomSheet` is one component with many callers.
- **Beta risk:** highest of the ranked list if done wholesale, because dialogs sit on every surface. The sheet-first order keeps the blast radius to one component at a time.

### 4. Master-detail prop lists in Edge and Cockpit: arrow keys move the selection but not the focus

- **Where:** `app/edge/edge-client.tsx` lines 930-938 (`onListKeyDown` on the `<ol className="edge-list">`, rows rendered as buttons at lines ~1131-1175) and `app/edge/cockpit.tsx` lines 582-589 (`onListKeyDown` on the `role="list"` wrapper, line 649).
- **Today:** both handlers implement ArrowUp/ArrowDown by changing the *selected id* in state. Neither calls `.focus()` on the newly selected row, neither marks the list as a listbox/grid (Edge uses `aria-current` on row buttons; Cockpit uses `role="list"`/`listitem` around cards), and there is no Home/End or page movement and no live announcement of the newly selected prop. Focus and selection therefore diverge: a keyboard user arrows down the list while their focus (and their screen reader) stays wherever it started, and the detail panel changes content silently. Exact runtime focus position after arrowing could not be fully determined from source (it depends on which child held focus when the key was pressed); what source does establish is that nothing moves or announces focus on selection change.
- **SDK behavior:** keyboard navigation + selection, with focus-follows-selection semantics.
- **Concrete improvement:** arrowing through props moves focus and selection together and announces the prop in the inspector; the list reads as one navigable widget instead of dozens of Tab stops.
- **Swap size:** medium-large; these are the two flagship research surfaces and the row markup differs between them.
- **Beta risk:** moderate-high — worth doing after the pattern is proven on areas 1-2, not as the pilot.

### 5. The games board rows — `app/ev/games/best-board.tsx` (line ~211)

- **Today:** each game is a `<tr tabIndex={0}>` with `aria-selected` but no grid semantics on the parent table, click selects, double-click opens the game popup, and `onKeyDown` handles **Enter only** — no Space, no arrow movement between rows. A keyboard user Tabs row by row through the whole board and has no way to move by arrow.
- **SDK behavior:** selection + keyboard navigation (grid/listbox-style row navigation).
- **Concrete improvement:** arrow keys walk the board, Enter/Space opens the card, selection state is exposed through a real grid pattern.
- **Swap size:** medium (table markup plus the popup-open contract).
- **Beta risk:** moderate; the board is a primary surface (`/ev/games`), so after areas 1-3.

### 6. The book-picker popovers, duplicated by hand — `app/ev/odds-controls.tsx` (`BookPicker`) and `app/ev/games/game-prices-parts.tsx` (line ~89, a second copy of the same component)

- **Today:** two independent copies of the same checklist popover, each with its own outside-click + Escape listeners. The trigger has `aria-expanded` but no `aria-haspopup`; the popover is a `role="group"` div; focus is never deliberately managed (it stays on the trigger, which makes the native checkboxes reachable by Tab in document order — usable, but there is no arrow navigation within a long book list and no announced relationship between trigger and panel).
- **SDK behavior:** popup + dismissal.
- **Concrete improvement:** one popover behavior under both copies (ideally collapsing the duplication), consistent dismissal, trigger/panel relationship exposed to assistive tech.
- **Swap size:** small-medium; pain today is duplication and inconsistency more than outright breakage.
- **Beta risk:** low-moderate.

### 7. The mobile nav menu — `components/layout/nav.tsx` (lines 64-82, 139-176)

- **Today:** a disclosure menu done mostly right — `aria-expanded`/`aria-controls` on the burger, closes on navigation, Escape, and outside tap, with a scrim. What is missing is focus behavior: focus is never moved into the opened menu and there is no focus recovery if the menu closes while focus is inside it (e.g. on route change, the focused link unmounts and focus drops to the body).
- **SDK behavior:** dismissal + focus recovery.
- **Concrete improvement:** focus lands in the menu on open and returns to the burger button on close, including the navigation-close case.
- **Swap size:** small. **Beta risk:** low, but so is the pain — this is polish, not repair.

### 8. Tooltips that are `title=` attributes — 206 occurrences across `app/` and `components/`

- **Today:** explanations live in the native `title` attribute, which is mouse-hover-only, on an uncontrolled delay, and effectively invisible to keyboard and most screen-reader users. Several are load-bearing, not decorative: the Edge and Move column headers on the games board explain their metrics *only* via `title` (`app/ev/games/best-board.tsx` header cells); the `+EV` live-outlier badge explains itself only via `title` (`app/edge/edge-client.tsx`, row markup); `ScoreBadge` explains the Beezy Score only via `title` (`components/ui/primitives.tsx`).
- **SDK behavior:** tooltip (popup + ARIA wiring via `aria-describedby`).
- **Concrete improvement:** the metric explanations become reachable on keyboard focus and announced to screen readers.
- **Swap size:** poor — there is no single tooltip component to swap; it is dozens of small sites. Rank reflects aggregate pain discounted by swap size. A shared tooltip primitive adopted at a handful of load-bearing sites (board headers, the score badge) captures most of the value.
- **Beta risk:** low per site.

### 9. The two sliders — `app/analytics/analytics-client.tsx` (`Slider`, line ~166) and `app/edge/edge-client.tsx` (Min edge, line ~1077)

- **Today:** native `<input type="range">`, which is already keyboard-operable and screen-reader visible — the gap is only that the announced value is the raw number. The analytics slider formats its value visually (`fmt`) but exposes no `aria-valuetext`, so a screen reader hears "5" where the screen shows a formatted quantity; the Min edge slider announces "5", not "5%".
- **SDK behavior:** slider behavior with formatted value text.
- **Concrete improvement:** screen readers announce the same formatted value sighted users see.
- **Swap size:** tiny. Pain is small but real, and this is the cheapest item on the list. **Beta risk:** minimal.

## Not a fit: where the UI SDK does not help

- **Drag and drop: there is none.** A repo-wide search finds no `draggable`, no drag handlers, nothing to improve. The SDK's drag-and-drop behavior has no target on this site today.
- **Link-based tab strips that are correctly not tabs:** `components/layout/section-tabs.tsx`, `components/picks/research-tabs.tsx`, `app/dashboard/tab-bar.tsx`, `app/ev/games/games-nav.tsx` — navigation links with `aria-current="page"`, which is the correct pattern for page navigation. No behavior is missing. (One adjacent authoring nit, not an SDK matter: `components/layout/bottom-nav.tsx` renders its five links with no `aria-current` on the active one.)
- **Toggle-button groups that are already correct:** `Segmented` (`app/edge/cockpit.tsx` line 499), `Pill` (`app/ev/odds-controls.tsx`), `LeagueFilter` (`components/ui/league-filter.tsx`), the market chips in Edge — real buttons with `aria-pressed` in a labelled `role="group"`. Correct pattern; nothing for the SDK to supply.
- **Native selects and checkboxes:** 14 native `<select>` elements (filter bars, sort, season) and the native checkboxes inside the book pickers get complete keyboard and screen-reader behavior from the platform. Replacing them with an SDK listbox would be effort for no user gain.
- **Native `<details>` accordions:** models index (`app/models/page.tsx` line 51), the edge/EV and score legends (`components/ui/edge-ev-legend.tsx`, `components/ui/score-legend.tsx`), the ledger strip — platform behavior, fine as-is.
- **Forms, mostly:** the calculators (`app/tools/odds-calculator/page.tsx`, `app/tools/kelly-calculator/page.tsx`) are plain labelled number inputs with live results; the waitlist form (`components/ui/waitlist-form.tsx`) is genuinely well built (`role="alert"` on error, `role="status"` on success, `noValidate` with its own handling). The defects that do exist in this family are one-line authoring fixes, not behavior-library gaps: the Kelly calculator's `<label>` elements have no `htmlFor` and their inputs no `id` (`app/tools/kelly-calculator/page.tsx` lines 33-44), so label and field are unassociated; `components/ui/bankroll-input.tsx` has no label at all (placeholder only) and its error is a plain `<p>` with no `role="alert"`, so a failed save is silent to a screen reader; `components/ui/checkout-button.tsx` likewise renders its checkout error with no `role="alert"`. The SDK does not fix any of these; a developer with a checklist does.
- **Sortable table headers:** `components/picks/picks-table.tsx` (line ~363) puts real buttons in the header cells (keyboard-operable), but the `<th>` carries no `aria-sort` and the direction indicator is a literal " v" / " ^" text suffix. That is an ARIA authoring gap; table-sort semantics are not a behavior the SDK's core set supplies.
- **Copy-button feedback:** `components/ui/copy-bet-button.tsx` and the cheat sheet's copy buttons swap their visible text to "Copied" on a timer with no `aria-live` region, so the confirmation is visual-only. A live region is a two-line authoring fix; not an SDK behavior purchase. (Contrast: `app/edge/shot-chart.tsx` line 468 already does this correctly with `role="status"`.)
- **Clerk-owned surfaces:** the sign-in form (`app/login/page.tsx` renders Clerk's `<SignIn>`), the `UserButton`, and the `SignInButton mode="modal"` in the nav are third-party components whose behavior Clerk owns; the SDK cannot and should not replace them.
- **Product gaps, not behavior gaps:** `/tools/bet-tracker` is an "Under construction" placeholder page (`app/tools/bet-tracker/page.tsx`); the post-launch branch of `/signup` renders a "Create Account" heading with the Clerk `<SignUp />` commented out (`app/signup/page.tsx`). No behaviors library fixes an unbuilt page.
- **Pure content:** about, legal (terms/privacy/refunds/responsible gambling), learn articles, compare, sports hubs, landing sections, the pricing page's plan cards (its one interactive widget, the league `role="radiogroup"` in `components/landing/pricing.tsx` line 109, uses real buttons with `role="radio"`/`aria-checked` — arrow-key movement between radios is not implemented, a small nit that ranks below every item above). Charts (`recharts`, the SVG shot chart and ladder chart) are outside the SDK's behavior set; note the ladder chart's SVG rungs (`app/ev/games/ladder-chart.tsx` line ~112) are already focusable `role="button"` rects with Enter/Space handling — arrow-key movement between rungs is absent, a minor instance of the area-4 pattern inside an SVG.

## Bottom line

The site's behavior layer is uniformly hand-rolled and mostly competent, with four real defects in ranked order: a listbox that strands keyboard focus (area 1), four tab strips whose ARIA promises arrow keys that do not work (area 2), a dialog family assembled three times with one member that is not a dialog at all (area 3), and flagship prop lists where selection and focus part company (area 4). The UI SDK's behavior set maps onto exactly those four defects. The standing complication is that `react-aria-components` — a stable, non-beta library covering the same ground — is already in `package.json` and has never been imported; adopting the UI SDK means choosing a two-week-old beta over an installed stable alternative, so any pilot should be small, leaf-level, and reversible (area 1 or the game-popup tab strip), with the shared bottom sheet (area 3) last, not first.
