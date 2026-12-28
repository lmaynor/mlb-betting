# Decision card: feat/brand-kit-solo-legal

Dec 27, 2026. Read-only audit of origin refs and GitHub PR records. Nothing was deleted, tagged, moved, pushed to or merged.

## Evidence contradicts part of the audit (read this first)

The audit says this branch holds "the October surface-spec commit (via a merge of PR #82) plus a legal/brand commit," and that "the design system on main has moved past the October spec." Two corrections:

1. There is no separate legal/brand commit. The legal pages and brand kit were PR #80, which merged into main with head 404a4357 (an ancestor of main). The branch's two commits ahead of main are the surface-spec commit 9ec40d68 and the merge commit 7b7a1518 of stacked PR #82. The branch tree is byte-identical to feat/ui-debt-typography's tree.
2. The October surface spec is not merely "moved past" on main. It is on main: a rebased copy of the same commit landed as PR #83 (fc665028, Oct 17) five minutes after #82 merged into this branch. So the content of the "unlanded" work is on main.

The audit's "abandon" is supported; the reasoning should read "landed via PR #83" rather than "superseded."

## Plain language

This branch carried the solo-operator legal pages and a single-SVG brand kit (PR #80, on main since Oct 17). A second pull request (PR #82, the type-and-surface cleanup) was merged into this branch instead of main by mistake of base, so it never reached main directly. The author then re-did the same change on a branch from main (PR #83) and merged it. The result: everything this branch holds is on main. Main has since moved on and tweaked the same files. Deleting this branch loses nothing.

## Facts

- Tip: 7b7a151823df392d46e6f08fb82a04595316d343, Oct 17, 2026 17:47 -0500 (merge commit of PR #82).
- Commits ahead of origin/main (6f90a2cc, Dec 27): 2. Merge base 404a4357 (PR #80's head), Oct 17, 2026.
- The two commits: 9ec40d68 "feat(beezy-vip): one surface spec, 10px type floor, 3-face quant font stack" (Oct 17 17:23) and 7b7a1518 "Merge pull request #82 from lmaynor/feat/ui-debt-typography" (a merge of that same commit).
- PR #80 "Solo-operator legal pages and single-SVG brand kit (beezy-vip)": MERGED Oct 17 22:24 UTC into main, 38 files, head 404a4357, merge commit 5e64a452, both ancestors of origin/main. The branch tip is later than #80's head only by the #82 content.
- PR #82: MERGED Oct 17 22:47 UTC, base was feat/brand-kit-solo-legal (not main), 43 files, head 9ec40d68, merge commit 7b7a1518 (the branch tip). Neither 9ec40d68 nor 7b7a1518 is an ancestor of main (verified with `git merge-base --is-ancestor`).
- PR #83 "one surface spec, 10px type floor, Space Grotesk / Jakarta / Plex Mono (rebased onto main)": MERGED Oct 17 22:54 UTC into main, head fc665028, merge commit a58e5c50, both on main.

## What the remainder (beyond PR #80) actually holds

One substantive commit, 9ec40d68 (43 files, +406/-249): beezy-vip/PRODUCT.md and NO_SLOP_CHECKLIST.md, app/globals.css, app/layout.tsx (three next/font faces), lib/tokens.ts (SURFACE_CARD, SURFACE_ELEVATED, TABLE_TH, TABLE_TD), 38 component and page files (gray palette and font-size floor replacements), tests/no-slop-ui.test.tsx (new guard) and tests/tokens.test.ts. I read the commit message and the diffs of PRODUCT.md, globals.css, layout.tsx and tokens.ts; the other 38 files are mechanical replacements per the commit message, not individually read.

Tree check: `git rev-parse 7b7a1518^{tree}` equals `git rev-parse 9ec40d68^{tree}` (6e3fed20...), and `git diff 404a4357 7b7a1518` has the same patch-id as `git diff 404a4357 9ec40d68`, so the merge commit adds nothing.

## Is it on main

Yes, via PR #83.

- Compare the two commits' changes: the main copy (fc665028) touches 44 files (the same 43 plus components/models/projection-model-detail.tsx, which only exists on the rebased base) and 411/254 lines vs 406/249. A diff of the changed lines between the two commits differs by 12 lines in total out of 633. Patch-ids differ only because of the rebase.
- Blob comparison of the 43 files against origin/main today: 0 identical, 43 differ. Expected: main has edited them for 10 weeks (for example layout.tsx last touched Dec 8 by OPS-137 and OPS-143, OPS-119).
- Functional check on origin/main, current state, requested by the task:
  - Type floor of 10px: present. PRODUCT.md line 37 "10px is the minimum size for any text"; app/globals.css `--text-micro: 10px`, `th` and `.ui-heading` at 10px; tests/no-slop-ui.test.tsx has a test "renders no text below the 10px floor" and asserts `TABLE_TH.fontSize` is '10px'. Exception: OG card routes (app/api/og/games-card and picks-card) still use 9px labels; those are Satori image routes that the October commit message says are out of scope. Whether the guard test excludes them is not verified (I did not run the test).
  - Quant font stack: present. app/layout.tsx loads Plus_Jakarta_Sans (--font-inter), Space_Grotesk (--font-display), IBM_Plex_Mono (--font-mono, weights 400-700); the guard test asserts it; OPS-80 (Dec 7 UI-smells sweep) independently records "fonts are Plus Jakarta Sans / Space Grotesk / IBM Plex Mono."
  - SURFACE_CARD, SURFACE_ELEVATED, TABLE_TH, TABLE_TD in lib/tokens.ts: present (lines 24-56).
- How main differs from the October commit (checked in PRODUCT.md, layout.tsx, globals.css): the legacy `.dell-*` class aliases were removed (PRODUCT.md says "The old .dell-* aliases were removed"); the font weight arrays on Plus Jakarta Sans and Space Grotesk in layout.tsx were dropped (Plex Mono keeps its weights); main's tokens.ts and layout.tsx have since changed by roughly 111 added/31 removed lines (`git diff fc665028 origin/main`) from later work. These are evolutions of the same spec, not a different design system. I did not look for a newer top-level design doc; none named DESIGN*.md exists under beezy-vip on main.
- PR #80's legal pages and brand kit: app/legal/{privacy,refunds,responsible-gambling,terms} and lib/brand-paths.ts exist on origin/main.

## Registry link

No WORKSTREAMS.md row names this branch or PRs #80, #82, #83 (all predate the registry's IDs). Related, as context only: OPS-80 ui-smells-sweep (Dec 7) records the same three-face font stack and the 10px `.ui-heading` on main; OPS-136 landing-feature-tiles and OPS-65 github-structure-review are adjacent. No ID is claimed for this branch.

## Money-adjacent?

No. It is front-end surface and typography (CSS, tokens, component styling, tests) plus legal page text. I checked the file list: no model, EV, odds, staking or execution files. A secret-pattern grep over added lines (sk_live, api_key, secret, AKIA, private-key header) found nothing. The legal pages being on main are the live ones; this branch does not alter them beyond PR #80, which is merged.

## Risk of archiving as a tag

Low if wanted, but not needed. Size: 43 files, about 650 changed lines, plus the PR #80 assets already on main. The branch tree includes public/brand/*.png and *.svg from PR #80 (already on main, so no new binary weight). No secrets found by the regex check.

## The audit's recommendation and whether evidence supports it

Audit: Abandon. Evidence supports abandoning, but strengthens it: the work is landed on main (PR #83), not just superseded. The audit's "legal/brand commit" does not exist as a separate commit.

## My recommendation

Delete-safe because landed. PR #80's head and merge are on main; the surface spec is on main through PR #83 (same content, rebased; 12 differing lines out of 633 changed lines between the two commits, none read hunk by hunk). No tag needed: the commits stay readable in GitHub through PRs #80, #82 and #83.

Caveat: if Luc wants the exact pre-rebase commit 9ec40d68 kept for the record, a tag costs almost nothing (one commit, no data). I do not see a reason.

## Exact action for Luc to tap

`git push origin --delete feat/brand-kit-solo-legal` (delete together with feat/ui-debt-typography, which holds the same tree; do both or neither so the stacked pair is not half-removed).

## Not checked

- The 38 mechanical component files were not read hunk by hunk; "same as main's PR #83" rests on tree identity within the branch pair, the 12-line difference count between the two commits, and key-symbol greps.
- I did not run the jest suite or build main to confirm the guard tests pass today, and did not confirm the guard test excludes the 9px OG cards.
- Live rendering of beezy.fyi (fonts actually served) was not inspected.
- Local-only commits on same-named local branches.
- A newer design-system document elsewhere (outside beezy-vip) that might define a replacement spec: not searched.
