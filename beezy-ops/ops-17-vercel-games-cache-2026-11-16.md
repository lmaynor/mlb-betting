# OPS-17 — Vercel Fluid CPU fix, round 3: /ev/games canonical variants

Date: Nov 16, 2026. PR **#333** (branch `fix/ops-17-ev-games-cdn-cache`) — OPEN, UNMERGED, **stacked on PR #331** (base is the OPS-16 branch `fix/ops-16-ev-projections-cdn-cache`, so the diff is only the games change; retarget to main once #331 merges). Merging deploys; the merge is Luc's call. Follow-on to OPS-16 (PR #331), whose verification plan named this page as the next lever. Direction from Luc (Nov 16, 2026): "Use caching where there's no impact to user." Standing direction holds: fix usage, do not upgrade to Pro.

## The problem, in plain words

Same shape as the projections page: the game lines page (/ev/games) renders fresh on the server for every single visit, and it is one of the remaining heavy pages behind the site's processor overage (12h 03m used Oct 17–Nov 16 against a 4-hour free-plan cap; the temporary triple allowance expires **Dec 8, 2026**). PR #331 covers the projections page; this covers the games page with the identical treatment.

## Diagnosis

- The page is force-dynamic and reads its view/sport from the query string, so every hit pays a full render. The board view (the default) is the expensive one: because the sport tabs are client-side state, the server fetches and cuts **all three** two-way sports' odds boards (NBA, NHL, NCAAB) plus the NBA and NHL projections on every visit, joins the projections onto the odds rows (`restrictProjToOdds`), applies the access cut (`limitGameOdds`), and ships everything in the initial render. The table view renders the full price table for the selected sport (or all three); the soccer view renders a projections feed plus an odds board fetched with a 3,000-row limit.
- The downloads behind it are already shared: both feed calls go through `apiFetch` in lib/betting-api.ts, which sits behind Next's data cache at 60 seconds. The per-visit cost is the cut/join/render work after the download, repeated identically for every anonymous visitor — so no below-page cache was added; there is no second identical recompute under the render for one to remove.
- While tier gating is off, the page's HTML is identical for every viewer: lib/access.ts `canViewFull` short-circuits to true when gating is off, so `limitGameOdds` returns the full feed for everyone. That is the same safety basis as the picks-board and projections caches.
- The addresses the site itself generates are finite and enumerable: `gamesHref()` in app/ev/games/games-nav.tsx (bare URL for board/all, `?sport=` for the four sport tabs, `?view=table`, and `?view=table&sport=` for the table's sport links) and `gameLinesHref()` in lib/sports.ts (`?sport=soccer`, `?sport=ncaab`), plus the bare URL linked from the footer, the projections page, and the picks pages. Ten addresses in all.

Could not measure: live per-address visit counts, and the /ev/games share of the top-10 routes was not broken out in the Nov 16 usage read (the projections page was ~78%). The connector's access to the team's usage data is not granted; the Monday usage check remains the measuring instrument.

## The fix (PR #333, three files)

A third middleware rule, `withGamesCdnCache`, mirroring the projections rule exactly: the same one-minute edge cache (both `Cache-Control` and `CDN-Cache-Control`, s-maxage=60, stale-while-revalidate=300) on the ten canonical addresses, under the same hard conditions:

- GET only; pathname exactly /ev/games; query must be one of the canonical shapes (no repeated keys; only `view`/`sport`; `view` only as `table`; `sport` only nba/nhl/ncaab/soccer). Parameter order does not matter.
- Only while sign-in tier gating is off. The rule switches itself off the moment tier enforcement is turned on (that setting is Luc's launch call and is not touched).
- Signed-in visitors (Clerk session cookie) are never served the shared copy.

Never shared, behaving exactly as today: the `?game=` deep links and `?view=analysis&game=` card links the board itself emits (an unbounded per-game key space, so they cannot join a finite canonical set), the retired `?view=prices` alias and `?view=board` (the site's links never emit them; the board is the param-free default), and any filtered, repeated, or extra-parameter variant. The /api/games proxy routes stay per-viewer private and are not covered.

Files: beezy-vip/middleware.ts (+58), new beezy-vip/tests/middleware-games-cache.test.ts (28 tests mirroring the projections suite), and a one-line change to the projections suite (its negative list swaps /ev/games for /ev/candidates, since the bare games URL is now cached by this rule). Code was written by agy (Gemini Flash) and verified line by line: middleware suites 92/92; full site suite 87/88 suites and 1,319 tests passing, the only failure the known odds-screen timing flake (green standalone at 56/56, same signature as the OPS-11 and OPS-16 runs); typecheck clean. The pushed branch's tree is byte-identical to the verified local commit.

## Estimated effect (mechanism-based, not a promise)

PR #331 takes the site total at the recent pace from ~34 hours per 30 days to an estimated ~13–19 hours. Each avoided games visit saves one full board render, and the ten linked addresses together can cause at most about one render per address per minute. If the games page carries roughly 5–10% of the original pace (bounded by the non-projections remainder of the top-10; not separately measured) and the canonical addresses are 60–80% of its visits (the OPS-16 assumption), this removes roughly half to two-thirds of the page's own processor use, and the combined total lands at an estimated **~11–17 hours per 30 days**. Honest limit: still above the 4-hour cap that returns Dec 8. This was the largest remaining named lever; what is left after it is smaller routes and the client-polling surface, not another page of this size.

## Verification plan after merge

1. Merge order: #331 first, then retarget #333 to main and merge.
2. The Monday Vercel usage cron reads the real effect: the projections share should fall first (from #331), then the games page's, then the 30-day total.
3. Read again before Dec 8 (the standing Dec 7 read). If the pace is still over the 4-hour cap, the remaining levers are smaller and separate: ISR treatment for a games view, or the client-poll reductions — rather than a plan upgrade.
