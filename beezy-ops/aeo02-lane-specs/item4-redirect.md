# AEO-02 Item 4 — /tools → /ev permanent redirect

Worktree: ~/workspace/mlb-betting-aeo02-redirect (branch feat/aeo-02-redirect). Read SHARED.md (~/workspace/beezy/aeo02-lane-specs/SHARED.md) and Item 4 of the Neon package (~/workspace/beezy/argon-rulings/RUL-20261123-aeo-fixes-verbatim.md).

## Build

1. In `beezy-vip/next.config.ts`, add to the existing `redirects()` array:
   `{ source: '/tools', destination: '/ev', permanent: true }`
   with a short comment noting AEO-02 / RUL-20261123 (the /tools page is retired; /ev is the live +EV scanner and is anonymously readable, so the redirect target stands). Place it with the other retired-route redirects at the top of the array. Confirm there is no `app/tools` route in the app dir (there is none on main) and that /tools is not in `lib/sitemap.ts` STATIC_PATHS (it is not — do not add it).
2. Test: extend `beezy-vip/tests/aeo.test.ts` (or add `tests/aeo02-redirect.test.ts`) asserting the resolved Next config's redirects() contains exactly this entry (source '/tools', destination '/ev', permanent true). Importing next.config.ts in Jest is acceptable if the existing test setup tolerates it; otherwise assert by reading the file and matching the entry — follow the style of the existing aeo.test.ts (it reads files and imports lib modules).
3. Run tsc and the test; report real results.

Do NOT deploy or curl production. The post-merge production check (curl -I https://beezy.fyi/tools → 301/308 to /ev; /ev → 200) is recorded in the PR description by the coordinator.
