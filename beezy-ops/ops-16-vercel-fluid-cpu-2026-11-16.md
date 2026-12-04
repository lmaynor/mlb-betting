# OPS-16 — Vercel Fluid CPU fix, round 2: /ev/projections canonical variants

Date: Nov 16, 2026. PR **#331** (branch `fix/ops-16-ev-projections-cdn-cache`, off main aa7a30e8) — OPEN, UNMERGED. Merging deploys; the merge is Luc's call. Companion to OPS-11 (PR #313). Standing direction holds: fix usage, do not upgrade to Pro.

## The problem, in plain words

The website host bills (in allowance terms) for the processor time pages spend rendering on their servers. For Oct 17–Nov 16 the site used 12h 03m of it, three times the free plan's 4-hour cap; the last 7 days ran at a pace of about 34 hours per 30 days. A temporary triple allowance expires **Dec 8, 2026**, when the cap falls back to 4 hours. One page causes most of it: the projections board, at roughly 78% of the top-10 routes' processor time.

## Diagnosis

- The projections page renders fresh on the server for every single visit. Each render rebuilds the whole board from up to 1,200-row feeds (today's board plus yesterday's archive), reshapes every row, and draws the full table. The data downloads behind it are already shared and cached; the cost is the per-visit rebuild and drawing.
- An earlier fix (Nov 15 crawler policy) already capped the page's bare web address at one rebuild per minute. What still burns is the same page at its normal linked addresses — one per league, plus the game-lines views — because those are the page's own buttons and the addresses every other page on the site links to. Every click and every crawler visit to those addresses pays a full rebuild.

Could not measure: live per-address visit counts from Vercel. The connector's access to the team's usage data is not granted, so the split between the linked addresses, filtered addresses, and signed-in visits is inferred from the site's own link structure. The Monday usage check remains the measuring instrument.

## The fix (PR #331, two files)

The site already has a proven pattern for this: the picks boards get a one-minute edge cache under strict conditions, set in the request middleware. PR #331 extends the projections page's existing rule from just the bare address to the finite set of addresses the site itself generates: the bare address, the five league addresses, the game-lines address, and its four per-sport forms. Same one-minute cache, same conditions:

- Only while sign-in tier gating is off. The rule switches itself off the moment tier enforcement is turned on (that setting is Luc's launch call and is not touched).
- Signed-in visitors are never served the shared copy.
- Any filtered or otherwise non-standard address (date and game filters, search, sorting, repeated or extra parameters) is never shared and behaves exactly as today.

No page code changes, no new services, no plan change. Code was written by agy (Gemini Flash) and verified line-by-line by the parent: diff is exactly the two intended files; middleware test suites 64/64; full site suite 86/87 suites and 1,290 tests with the only failure the known odds-screen timing flake (green standalone, 56/56, same signature as the OPS-11 run); typecheck clean. The pushed branch's file hash matches the verified local file exactly.

## Estimated effect (mechanism-based, not a promise)

Each avoided visit saves one full board rebuild, and the 11 linked addresses together can cause at most about one rebuild per address per minute. If those addresses are 60–80% of the page's visits (the stated assumption), the page's processor use falls by roughly half to two-thirds, and the site total at the recent pace falls from ~34 hours per 30 days to an estimated **~13–19 hours**. Honest limit: still above the 4-hour cap. This is the largest single lever available without changing what the page is; it does not by itself close the whole gap.

## Verification plan after merge

1. The Monday Vercel usage cron reads the real effect on its next run: the projections page's share of the top-10 should fall first, then the 30-day total.
2. Read again before Dec 8. If the pace is still over the 4-hour cap, the named next levers are the same treatment for the game-lines page (/ev/games) and a cached treatment for the games view — separate decisions, not bundled into PR #331 — rather than a plan upgrade.
