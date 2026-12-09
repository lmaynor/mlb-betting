# Handoff -- 2026-12-09 -- OIDC callback roles fix + "Sign-in is taking too long" triage (PR #453, NOT deployed)

Branch `fix/oidc-callback-roles`, PR https://github.com/lmaynor/mlb-betting/pull/453 (base `main` at `2d6d4828`). Nothing deployed, nothing run against
Clerk or Cloud Run. Scope: contest-app only. No other sport or pillar touched.

## Context
Goal of the auth work (OPS-141..151): sign in once through Clerk (Account Portal at accounts.beezy.fyi) and have every beezy domain, including
contest.beezy.fyi, recognise the user. The contest app does not run ClerkJS, so OPS-151 made it an OIDC client of Clerk (authorization code + PKCE):
`/auth/start` -> `clerk.beezy.fyi/oauth/authorize` -> `/auth/callback` -> verify id_token -> mint + exchange a backend bridge code -> long-lived
bridge session cookie. Clerk's own session cookie lives about 60s and cannot be refreshed without ClerkJS, which is why the contest keeps its own session.

## What this PR does
- **Bug fixed:** `/auth/callback` minted the bridge session with `roles: {}` (the id_token has identity only). The old beezy-vip bridge copied
  `privateMetadata.contest.roles` into the session, and `isContestAdmin()` (`contest-app/lib/contest/identity.ts`) reads `roles[slug] === 'admin'`.
  So every OIDC sign-in lost organiser access. Not reproduced live; found by reading the code.
- **Fix:** `contest-app/lib/contest/roles.ts` `lookupContestRoles()` reads the user's private metadata through the Clerk Backend API and parses it with
  the existing `contestRoles()`. Never throws, 4s cap, failure degrades to `roles: {}` with `ok: false` (sign-in still completes). Callback telemetry
  (`AUTH_TELEMETRY=1`) now logs `roles_ok`.
- **Tests:** `contest-app/lib/contest/roles.test.ts` (4 pass) + `npm run test:roles`. `oidc.test.ts` still 7/7. The callback route itself was NOT
  type-checked or run (contest-app has no node_modules in this worktree; compiled with beezy-vip's tsc and @types/node).
- **Deliberately not in the PR:** anything in beezy-vip (`/auth/handoff`, `lib/auth/shell.ts`), `aud` hardening, JWKS caching.

## Update 2026-12-09 (later): cause found -- contest.beezy.fyi (Cloud Run) is running a PRE-OIDC image
Owner repro: start at contest.beezy.fyi, redirect to accounts, linkage fails. A live probe (`curl -I https://contest.beezy.fyi/auth/start?mode=signin`)
returned `302 -> https://beezy.fyi/auth/entry?intent=contest&mode=signin&state=<nonce>` plus a `beezy_bridge_nonce` cookie. That is the OPS-143
flow. The code at `main` (`2d6d4828`) has no such redirect (`contest-app/app/auth/start/route.ts` redirects to `clerk.beezy.fyi/oauth/authorize`, and
`beezy_bridge_nonce` appears in contest-app only where the callback clears it). So production contest is not running #452.
- CONFIRMED hosting: contest.beezy.fyi is NOT on Vercel. It is the Cloud Run service `beezy-contest` (project `concrete-crow-445205-m4`, us-central1;
  response header `server: Google Frontend`). The Vercel `beezy-contest` project is stale; its "Deployment has completed" statuses are irrelevant.
- The live revision is `beezy-contest-00003-jlx` (created 2026-12-09 05:15Z), image tag `gcr.io/concrete-crow-445205-m4/beezy-contest:690e448`
  = commit `690e448e` (OPS-148). #452 (OIDC, merged 06:06Z) and #453 were never built or deployed. Revisions 00001/00002 are from 02:32Z/02:35Z.
- Runtime env on the service (names only): `BETTING_API_KEY`, `BETTING_API_URL`, `CONTEST_SLUG`. There is NO `CLERK_OAUTH_CLIENT_ID`,
  `CLERK_OAUTH_CLIENT_SECRET` or `CLERK_SECRET_KEY`. `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` may be baked in at build time. Without `CLERK_SECRET_KEY`
  the existing participant role mirror (`app/api/contest/[slug]/[action]/route.ts:63`) also fails silently (caught and logged).
- There is no Dockerfile or deploy script for contest-app in the repo (only `deploy/setup_contest_scheduler.sh` mentions contest). How the image
  was built is not recorded; record it (a `deploy/deploy_contest_app.sh`) when it is next deployed.
- Consequence: the old path runs (contest -> beezy.fyi/auth/entry -> accounts -> beezy.fyi/auth/handoff -> ClerkJS shell -> timeout). OIDC and this
  PR's roles fix are inert until a new image is built from main (after #453 merges) and deployed with the env vars below.
- Needed on `beezy-contest` before OIDC can work: `CLERK_OAUTH_CLIENT_ID`, `CLERK_OAUTH_CLIENT_SECRET`, `CLERK_SECRET_KEY` (prefer Secret Manager
  refs for the two secrets), and the Clerk OAuth application must allow redirect URI `https://contest.beezy.fyi/auth/callback`. Without the OAuth vars
  `/auth/start` sends users to `/?auth_error=retry`. Deploy only after the owner approves the exact commands.

## NOT fixed: "Sign-in is taking too long" (open; see update above for the probable cause)
That screen is the OLD beezy.fyi handoff shell (`beezy-vip/lib/auth/shell.ts:227`), served by `/auth/handoff` when the server sees no Clerk session.
The new OIDC path never touches it, so the user is still going through the old route. How the old route ends there:
1. Shell waits 6s for ClerkJS from `clerk.beezy.fyi` and a session (`recoverOrTimeout`).
2. First failure with no prior retry: bounce to `accounts.beezy.fyi/sign-in?redirect_url=<origin>/auth/handoff` and back.
3. Second failure: timeout screen. "Continue to Beezy Sign-In" repeats the same loop, so the user stays stuck.

Candidate causes (none confirmed):
- Deployed contest-app predates OIDC (#452 is the newest main commit; check the Vercel deployment for contest-app).
- `CLERK_OAUTH_CLIENT_ID` / `CLERK_OAUTH_CLIENT_SECRET` missing from the contest-app env (that sends users to the retry page, not this screen, so it is
  less likely the cause here).
- The user enters through a beezy.fyi link (`/login`, `/signup/contest`, `/auth/entry`) that still ends at `/auth/handoff`
  (`beezy-vip/lib/auth/entry.ts:29,123`, `beezy-vip/app/auth/recover/page.tsx`, `beezy-vip/app/api/auth/rescue/route.ts`).
- Clerk session cookie not reaching beezy.fyi after the Account Portal sign-in (production instance cookie domain), or `clerk.beezy.fyi` script blocked (CSP
  was patched in OPS-126/135/148; check it is deployed).

## Next steps (in order)
1. **Get the repro facts from the owner:** the URL they start from, the URL in the address bar when the timeout screen shows, and whether opening
   `https://contest.beezy.fyi/auth/start?mode=signin` redirects to `https://clerk.beezy.fyi/oauth/authorize?...`. This decides step 2.
2. **If /auth/start works:** route every contest sign-in entry point through it (retire the beezy-vip `/auth/entry` -> `/auth/handoff` crossing for the
   contest; keep `/auth/handoff` only for beezy.fyi's own site return). **If it does not:** check the Clerk OAuth application (redirect URI
   `https://contest.beezy.fyi/auth/callback`, scopes `openid profile email`, client id/secret in contest-app env) and Vercel deploy status.
3. **Review and merge PR #453** (CI was 1 passing / 2 pending at last read). Merging to `main` auto-deploys Vercel, so treat it as a frontend deploy.
   Needs `CLERK_SECRET_KEY` in the contest-app env (its README lists it and `app/api/contest/[slug]/[action]/route.ts` already uses `clerkClient()`).
4. **After deploy, verify with a real organiser account:** sign in through `/auth/start`, confirm the organiser console appears, and with
   `AUTH_TELEMETRY=1` confirm `roles_ok: true` in the `[auth-telemetry]` log line. A `roles_ok: false` line means the Clerk lookup failed or timed out.
5. **Small hardening, separate PR (not urgent):** `contest-app/lib/contest/oidc.ts` accepts an id_token with no `aud` claim (only checks it when present);
   require it. JWKS is fetched on every callback with no cache; a short in-memory cache would cut a network round trip off each sign-in.
6. **Docs:** `CONTEXT.md` was last updated 2026-11-17 and does not describe the OPS-141..151 auth flow or the contest bridge session lifecycle (60-day
   sliding, 120-day cap, soft revoke). Update it in its own `docs:` commit, last.

## Gotchas found
- `git diff --stat main...HEAD` against the LOCAL `main` in this worktree showed 1967 files because local `main` is stale; use `origin/main`.
  The PR itself has exactly 4 files.
- `isContestAdmin()` has no Clerk fallback: roles come only from the bridge session, so any new sign-in path must populate `roles`.
- Organiser role is read from Clerk `privateMetadata.contest.roles` (see `contest-app/lib/contest/access.ts`); the database is the authority for
  participants, Clerk is only a mirror.
