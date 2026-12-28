# Decision card: feat/anon-traffic-id

Dec 27, 2026. Read-only check; nothing was deleted, tagged, moved or pushed on this branch.

## CONTRADICTS THE AUDIT: the work did land on main

The audit says "An analytics feature that never landed and is 50 days stale," recommends abandon, and lists no PR. The premise check lists PR #202 as closed unmerged and treats this as genuinely unmerged. **That is wrong.** PR #202 was closed on Nov 7, 2026 (05:08Z) because Luc's session replaced it with **PR #208**, titled "feat(analytics): header-level anonymous traffic identification (replacement for #202)", branch feat/anon-traffic-id-v2, head eba2021a, **MERGED 2026-11-07T04:29:11Z**, merge commit a3026e2c (verified an ancestor of origin/main). The feature is live in the code on main today. The repo's own packet beezy-ops/argon-packets/pr-202.md on main still says "OPEN, unmerged"; that line is stale.

## Plain language first

This branch holds one commit that adds a small, privacy-limited way to tell human visitors from declared crawlers and unidentified bots, by looking only at what the request headers say. The identical feature was re-submitted as PR #208 (rebased onto a newer main) and merged the day after this branch was written. Every one of the 5 new files on this branch is byte-identical on main; the 3 edited files (layout, middleware, one test) carry the same 2-, 6- and 1-line edits on main, in rebased form. Nothing unique remains on this branch.

My recommendation: **delete-safe because landed (via PR #208).** No tag needed.

## Facts

- Tip: c07ef8f41ce6b35b2a2f5596b91035a5ddbf6136, 2026-11-06 00:57:17 -0600, author lmaynor.
- Commits ahead of origin/main: 1 (`git rev-list --count` = 1). Commit: "feat(analytics): header-level anonymous traffic identification".
- Merge base: 4499b5b3a752115b7b22ee886a68ee9f585ec81a, 2026-11-05 16:56:59 -0600.
- Files: 8, +586/-2 (beezy-vip/app/api/collect/route.ts 102 lines, app/layout.tsx +2, components/anon-traffic-beacon.tsx 50, docs/anon-traffic.md 53, lib/anon-traffic.ts 170, middleware.ts 6 lines changed, tests/anon-traffic.test.ts 204, tests/middleware-matcher.test.ts +1). PR #202 body says targeted tests 51/51 passed.

## What it holds (diff read, not just the audit line)

- Classifier lib/anon-traffic.ts: pure function over request headers giving kind (human / declared_bot / unknown_automation), declared bot name, UA family, device class, country/region (Vercel edge geo headers), first Accept-Language tag.
- Beacon sink app/api/collect/route.ts: POST accepting only {path, referrer} (size and content-type guards; path reduced to pathname, query/fragment stripped; referrer reduced to host), emits one console.info JSON line (event "anon_traffic"), returns 204. No database writes.
- Client beacon components/anon-traffic-beacon.tsx mounted in root layout: fires once per page view and on route change, skips /api and /admin paths, dev no-op unless NEXT_PUBLIC_ANON_TRAFFIC_ENABLED=1.
- Middleware matcher excludes /api/collect so no Clerk middleware runs per beacon.

## Privacy implications of what it adds (read from the code and docs)

What I verified in the code on this branch:
- The route and classifier read no IP and no cookies: grep of lib/anon-traffic.ts for forwarded/cookie/hash/fingerprint finds only the comment saying it never reads them; the only header-derived location is x-vercel-ip-country and x-vercel-ip-country-region (country and region level, set by Vercel's edge, not an IP).
- The logged line contains: timestamp, kind, bot name, UA family, device class, country, region, first language tag, path (no query string), referrer host only. No user id, no session, no IP.
- Opt-outs: server drops any request with `Sec-GPC: 1` before parsing or logging; the client beacon does not fire under Do Not Track or navigator.globalPrivacyControl.
- Input is strictly limited: unknown JSON fields return 400, body over 2048 bytes returns 413.
- Storage: structured server logs only (Vercel logs). No new table.

Residual privacy points to know (my reading, not blockers):
- Combination of country+region+UA family+device+language+path+timestamp in a log line is not a unique-visitor key by design, but logs are retained under Vercel's log retention; whether that meets Luc's privacy policy page is unproven. The privacy page on main may or may not mention this beacon; I did not check it.
- The beacon sends the path of every page view, including signed-in pages other than /api and /admin, so member-route paths (e.g. /dashboard) appear in logs without a user id. That is a deliberate scope choice, not a leak, but worth knowing.
- The docs state the coverage limit honestly (cached pages and non-JS bots are not counted), so numbers from it must not be presented as complete traffic.

## Is any of it on main (blob comparison and functional search)

- Blob comparison of the 8 files, branch tip vs origin/main: IDENT for route.ts, anon-traffic-beacon.tsx, docs/anon-traffic.md, lib/anon-traffic.ts, tests/anon-traffic.test.ts. DIFFER for layout.tsx, middleware.ts, middleware-matcher.test.ts only because main has moved on (other edits around the same lines).
- The branch's own delta in those 3 files is present on main: main's layout.tsx imports and renders `<AnonTrafficBeacon />`; main's middleware.ts matcher contains `collect` in both exclusion lists; main's tests/middleware-matcher.test.ts lists '/api/collect' as excluded.
- Introducing commit on main: eba2021a (2026-11-06 21:21, "replacement for #202"), via merge a3026e2c (PR #208). `git log origin/main -- beezy-vip/lib/anon-traffic.ts` shows eba2021a.
- Also referenced on main: beezy-ops/API-INDEX-AUDIT-2026-12-01.md lists /api/collect ("No database. Validates a beacon payload and writes a structured log line.").
- Whether the feature is actually deployed on Vercel and logging in production is unproven by me; main auto-deploys beezy-vip per project notes, but I did not check the live site.

## Registry link

WORKSTREAMS.md grep for "anon-traffic", "anon traffic", "#202" and "#208": no hits. No registry ID. The only on-main record is beezy-ops/argon-packets/pr-202.md (stale, says OPEN) and the API index line above. I did not invent an ID.

## Money-adjacent?

No. Analytics classification only; no betting, pricing, orders or payments. Checked by reading the diff.

## Risk of archiving as a tag

Not needed, and if made it is cheap: 586 added lines, all already on main as identical blobs, so the tag adds essentially one commit object. No secrets found by reading the code; no data files. Identifying content: only the commit author name lmaynor and a noreply email on the commit.

## The audit's recommendation versus the evidence

Audit: abandon, because "never landed". The recommendation (get rid of the branch) is fine, but the reason is wrong: it landed via #208. The premise check's "genuinely unmerged" label for this branch (Group C) should be moved to "landed via replacement PR". This is a case the audit's tree-match and the PR-head match both missed, because the merged PR had a different head branch.

## My recommendation

**Delete-safe because landed (via PR #208).** No tag. Also suggest correcting the stale pr-202.md packet line so it does not mislead (not done here; docs-only follow-up).

## The one-line action Luc would tap

Approve deleting the remote branch: `git push origin --delete feat/anon-traffic-id` (not run by me; tip c07ef8f41ce6b35b2a2f5596b91035a5ddbf6136 recorded above). Keep feat/anon-traffic-id-v2 as the record only if wanted; it is the merged one.

## Not checked

- Production behavior of /api/collect (deployed? logging? retention period of Vercel logs).
- Whether beezy.fyi's privacy page discloses this beacon.
- Whether the replacement PR's tests pass on current main today.
- I did not read the full classifier tests; the "51/51 passed" figure is from the PR body, unverified by me.
