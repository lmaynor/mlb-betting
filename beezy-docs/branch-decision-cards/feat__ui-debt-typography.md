# Decision card: feat/ui-debt-typography

Dec 27, 2026. Read-only audit of origin refs and GitHub PR records. Nothing was deleted, tagged, moved, pushed to or merged.

## Evidence contradicts part of the audit (read this first)

The audit says "Abandon. The pair holds one October design spec that main has moved past." The first half is right (the pair is one spec; the two branches hold the same tree). The second half undersells it. This exact spec is already on main: PR #83 re-landed the same commit, rebased onto main, five minutes after PR #82 merged it into the wrong base. Main still carries the 10px type floor and the three-face quant font stack today, so main has not "moved past" it; main has evolved it slightly (details below).

## Plain language

This is the October 17 design cleanup: one card surface spec, nothing smaller than 10px text, and three fonts (Space Grotesk for headings, Plus Jakarta Sans for dense UI, IBM Plex Mono for numbers). Its pull request (#82) was aimed at feat/brand-kit-solo-legal instead of main, so it merged there and never reached main. The same day a second pull request (#83) applied the same change to a branch cut from main and merged it. So main has the work; this branch is a stranded duplicate. Deleting it loses nothing.

## Facts

- Tip: 9ec40d683d0dd22c08a3a541fcbefa358401658a, Oct 17, 2026 17:23 -0500.
- Commits ahead of origin/main (6f90a2cc, Dec 27): 1. Merge base 404a4357 (PR #80's head), Oct 17, 2026.
- Its only commit: "feat(beezy-vip): one surface spec, 10px type floor, 3-face quant font stack". 43 files, +406/-249.
- PR #82: MERGED Oct 17 22:47 UTC, base feat/brand-kit-solo-legal (not main), head 9ec40d68, merge commit 7b7a1518. Neither 9ec40d68 nor 7b7a1518 is an ancestor of origin/main (verified).
- PR #83, head branch feat/ui-debt-typography-main, "(rebased onto main)": MERGED Oct 17 22:54 UTC into main, head fc665028, merge commit a58e5c50, both ancestors of main.
- The branch tree equals feat/brand-kit-solo-legal's tip tree (`git rev-parse` of both trees: 6e3fed20fe182e6e7a437bd361e26fec8642757e), so the pair is one change.

## What the branch actually holds (read from diffs)

The single commit does: lib/tokens.ts exports SURFACE_CARD, SURFACE_ELEVATED, TABLE_TH, TABLE_TD; six off-palette grays mapped to tokens (55 replacements); 141 font-size sites raised to the 10px floor; the home hero's gradient and large radius removed; `.btn-primary` hover made a flat colour shift and `--glow-signal` deleted; `.ui-display` / `.ui-heading` made canonical with `.dell-*` as aliases; next/font loads Space Grotesk, Plus Jakarta Sans and IBM Plex Mono in app/layout.tsx; th and headings use mono; tests/no-slop-ui.test.tsx is the guard; PRODUCT.md and NO_SLOP_CHECKLIST.md record the spec. I read the commit message and the diffs of PRODUCT.md, NO_SLOP_CHECKLIST.md, globals.css, layout.tsx and tokens.ts. The other 38 files (components and pages) are mechanical replacements per the commit message; not read hunk by hunk.

## Is it on main

Yes, via PR #83.

- Same-commit evidence: fc665028 on main has the identical subject line, same author and timestamp (Oct 17 17:23:56 -0500). It touches 44 files (the same 43 plus components/models/projection-model-detail.tsx, which exists only on the rebased base) and 411/254 lines vs 406/249. A line-level diff of the two commits' changed lines differs by 12 lines out of 633. Patch-ids differ only because of the rebase.
- Blob comparison against origin/main today: 0 of 43 files identical, 43 differ. Expected, because main has edited these files for ten weeks.
- Check of main's design system today, as the task asked:
  - 10px type floor: still on main. PRODUCT.md line 37 states it; app/globals.css has `--text-micro: 10px`, 10px on `th`, `.ui-heading` and `.odds-table th`; tests/no-slop-ui.test.tsx has "renders no text below the 10px floor" and asserts `TABLE_TH.fontSize` is '10px'. Remaining 9px text exists only in OG image routes (app/api/og/games-card, picks-card), which the original commit left on Satori system fonts. I did not verify whether the guard test excludes them.
  - Quant font stack: still on main. app/layout.tsx loads Plus_Jakarta_Sans as --font-inter, Space_Grotesk as --font-display, IBM_Plex_Mono as --font-mono (400/500/600/700); the guard test asserts all three and the slashed-zero and tabular settings. OPS-80 (Dec 7) independently records the same stack.
  - SURFACE_CARD / SURFACE_ELEVATED / TABLE_TH / TABLE_TD: present in lib/tokens.ts.
- How main differs from this branch: (1) `.dell-*` alias classes were removed (PRODUCT.md on main: "The old .dell-* aliases were removed"); (2) font weight arrays dropped from the Plus Jakarta Sans and Space Grotesk loaders, Plex Mono keeps its list; (3) later work added or changed about 111 lines in tokens.ts and layout.tsx (`git diff fc665028 origin/main`), for example OPS-119/137/143 touching layout.tsx on Dec 8. These are evolutions of the same system.

## Registry link

No WORKSTREAMS.md row names this branch or PRs #82/#83. Context only: OPS-80 ui-smells-sweep (Dec 7) audits the same main-side stack (and notes `.ui-heading` 10px mono labels used 148 times); OPS-82 is its fix consult. No ID is claimed for this branch.

## Money-adjacent?

No. Only styling, tokens, copy, tests and docs; no model, EV, odds, staking or execution files. Regex secret check over added lines (sk_live, api_key, secret, AKIA, private-key header) found nothing.

## Risk of archiving as a tag

Low and unnecessary. One commit, about 650 changed lines, no data files, no secrets found by the regex check. The commit remains readable through PR #82 and, in rebased form, PR #83.

## The audit's recommendation and whether evidence supports it

Audit: Abandon, because main's design system has moved past it. Evidence: the abandon call is supported, but the reason is wrong. Main is not past the spec; main contains it (PR #83), with small later edits.

## My recommendation

Delete-safe because landed. Same reasoning as the paired branch feat/brand-kit-solo-legal: identical tree, content landed through PR #83. If Luc wants a record of the stranded merge (PR #82's merge commit 7b7a1518 never reached main), GitHub's PR #82 page keeps it.

## Exact action for Luc to tap

`git push origin --delete feat/ui-debt-typography` (do this with feat/brand-kit-solo-legal; the two are a stacked pair with the same tree).

## Not checked

- 38 mechanical files not read hunk by hunk; equality with PR #83 rests on the 12-of-633 line-difference count, the same-day subject/author/timestamp match, and key-symbol greps on main.
- jest and build were not run; guard-test coverage of the OG routes is unproven.
- Live beezy.fyi rendering was not inspected.
- A newer design spec outside beezy-vip: not searched.
- Local-only commits on same-named local branches.
