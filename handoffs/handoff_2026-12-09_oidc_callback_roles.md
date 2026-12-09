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
- There is no Dockerfile or deploy script for contest-app in the repo (only `deploy/setup_contest_scheduler.sh` mentions contest), and the main
  checkout at `/Users/lmaynor/mlb-betting` is stale and has no `contest-app/` at all. Cloud Build history shows the images were built by uploading
  a source tarball and running `docker build --no-cache -t gcr.io/concrete-crow-445205-m4/beezy-contest:<sha7> .`, so a Dockerfile existed in whatever
  directory was uploaded but was never committed. **An image for the OIDC commit already exists**: build `a0fd6d0a-4cfb-43e6-be37-4d029fd054f1`
  (2026-12-09 06:03Z, SUCCESS) produced `gcr.io/concrete-crow-445205-m4/beezy-contest:2d6d482` (= #452). It was never deployed. It does NOT contain
  this PR's roles fix. Earlier tags: `690e448` (live), `6f93df3`, `6f93df3-r2` (two FAILURE builds for `6f93df3` before it succeeded).
- Cloud Run service facts: us-central1, port 8080, 1 CPU / 1Gi, min 1 / max 10 instances, startup CPU boost, service account
  `mlb-betting-sa@concrete-crow-445205-m4.iam.gserviceaccount.com`, ingress `all`, invoker `allUsers` (public). Created with gcloud 592.0.0 by lmaynor21@gmail.com.
- Consequence: the old path runs (contest -> beezy.fyi/auth/entry -> accounts -> beezy.fyi/auth/handoff -> ClerkJS shell -> timeout). OIDC and this
  PR's roles fix are inert until a new image is built from main (after #453 merges) and deployed with the env vars below.
- Needed on `beezy-contest` before OIDC can work: `CLERK_OAUTH_CLIENT_ID`, `CLERK_OAUTH_CLIENT_SECRET`, `CLERK_SECRET_KEY` (prefer Secret Manager
  refs for the two secrets), and the Clerk OAuth application must allow redirect URI `https://contest.beezy.fyi/auth/callback`. Without the OAuth vars
  `/auth/start` sends users to `/?auth_error=retry`. Deploy only after the owner approves the exact commands.

## The "Sign-in is taking too long" screen (explained, fix = deploy)
That screen is the OLD beezy.fyi handoff shell (`beezy-vip/lib/auth/shell.ts:227`), served by `/auth/handoff` when the server sees no Clerk session.
The old route: shell waits 6s for ClerkJS from `clerk.beezy.fyi` (`recoverOrTimeout`); first failure bounces to
`accounts.beezy.fyi/sign-in?redirect_url=<origin>/auth/handoff` and back; second failure shows the timeout screen, and "Continue to Beezy Sign-In"
repeats the same loop. The OIDC path (`/auth/start` -> `clerk.beezy.fyi/oauth/authorize` -> `/auth/callback`) never touches it. Since production contest
still runs the old image, users are on the old route. Residual risk: `beezy-vip` links (`/login`, `/signup/contest`, `/auth/entry`) still end at
`/auth/handoff` (`beezy-vip/lib/auth/entry.ts:29,123`, `app/auth/recover/page.tsx`, `app/api/auth/rescue/route.ts`); re-test after the deploy.

## What the owner must do first (the agent cannot)
Create the OAuth application in the Clerk dashboard (OAuth applications; menu names not verified by the agent):
- Redirect URI: `https://contest.beezy.fyi/auth/callback`
- Scopes: `openid profile email`
- Keep the client ID and client secret it shows.
No credential was created, read or listed by the agent. A `gcloud secrets list` was declined by the owner and was not run.

## Deploy runbook (NOT run; owner runs it, or approves the exact commands in chat)
Project `concrete-crow-445205-m4`, region `us-central1`. Run in order. Secrets come from a hidden prompt so they stay out of shell history and chat.
Skip the `clerk-secret-key` secret if one already exists in Secret Manager (then point `--update-secrets` at it).

```bash
read -rs V; printf %s "$V" | gcloud secrets create beezy-contest-oauth-secret --data-file=-; unset V
read -rs V; printf %s "$V" | gcloud secrets create beezy-contest-clerk-secret-key --data-file=-; unset V
for s in beezy-contest-oauth-secret beezy-contest-clerk-secret-key; do
  gcloud secrets add-iam-policy-binding $s \
    --member=serviceAccount:mlb-betting-sa@concrete-crow-445205-m4.iam.gserviceaccount.com \
    --role=roles/secretmanager.secretAccessor
done
```

Deploy the existing OIDC image (#452, no roles fix) with its env vars in ONE update so the new image never runs without them. Replace `<CLIENT_ID>`:

```bash
gcloud run services update beezy-contest --region us-central1 \
  --image gcr.io/concrete-crow-445205-m4/beezy-contest:2d6d482 \
  --update-env-vars CLERK_OAUTH_CLIENT_ID=<CLIENT_ID> \
  --update-secrets CLERK_OAUTH_CLIENT_SECRET=beezy-contest-oauth-secret:latest,CLERK_SECRET_KEY=beezy-contest-clerk-secret-key:latest
```

Verify (the `location` header must point at `clerk.beezy.fyi/oauth/authorize`):

```bash
curl -sI 'https://contest.beezy.fyi/auth/start?mode=signin' | grep -i '^location'
gcloud run services describe beezy-contest --region us-central1 --format='value(status.latestReadyRevisionName)'
```

Rollback (back to the revision live before this work):

```bash
gcloud run services update-traffic beezy-contest --region us-central1 --to-revisions beezy-contest-00003-jlx=100
```

Do NOT deploy the new image without the three env vars: `/auth/start` would send every user to `/?auth_error=retry`.

## Next steps (in order)
1. **Owner:** create the Clerk OAuth application (above) and run the runbook. Then sign in end to end at contest.beezy.fyi on a phone and a desktop.
2. **Review and merge PR #453** (https://github.com/lmaynor/mlb-betting/pull/453; CI was 1 passing / 2 pending at last read, with only Vercel
   preview noise). Note the Vercel `beezy-contest` project is stale; merging to `main` still auto-deploys beezy-vip on Vercel.
3. **Commit a Dockerfile (+ `.dockerignore`) for contest-app and a `deploy/deploy_contest_app.sh`** in an infra PR of its own (not in #453): Next 16,
   port 8080, build -> `gcr.io/concrete-crow-445205-m4/beezy-contest:<sha7>` with `gcloud builds submit`, then `gcloud run services update ... --image`.
   Check the Dockerfile of the previous builds with the owner first (it lives on their machine). NEXT_PUBLIC_* values are inlined at build time.
4. **Rebuild from `main` after #453 merges and redeploy** so the roles fix goes live. Then verify with a real organiser account: the organiser console
   appears, and with `AUTH_TELEMETRY=1` the `[auth-telemetry]` line shows `roles_ok: true` (`false` = Clerk lookup failed or timed out).
5. **Retire the old route** once OIDC is proven: remove the contest crossing from `beezy-vip` (`/auth/entry` intent=contest, `/auth/handoff` contest
   finish, `lib/auth/shell.ts`), keeping `/auth/handoff` only for beezy.fyi's own return. Separate PR (shared UI/infra).
6. **Small hardening, separate PR (not urgent):** `contest-app/lib/contest/oidc.ts` accepts an id_token with no `aud` claim (only checks it when
   present); require it. JWKS is fetched on every callback with no cache; a short in-memory cache would cut a network round trip off each sign-in.
7. **Docs:** `CONTEXT.md` was last updated 2026-11-17 and does not describe the OPS-141..151 auth flow, the contest bridge session lifecycle (60-day
   sliding, 120-day cap, soft revoke) or the Cloud Run hosting of contest. Update it in its own `docs:` commit, last.

## Gotchas found
- `git diff --stat main...HEAD` against the LOCAL `main` in this worktree showed 1967 files because local `main` is stale; use `origin/main`.
  The PR itself has exactly 4 code files plus this handoff.
- GitHub commit statuses "Vercel - beezy-contest: Deployment has completed" are misleading: contest is on Cloud Run. GitHub deployment records list
  only `Production - mlb-betting` (beezy-vip).
- Vercel branch preview URLs for this repo are behind Vercel SSO and cannot be probed unauthenticated.
- `isContestAdmin()` has no Clerk fallback: roles come only from the bridge session, so any new sign-in path must populate `roles`.
- Organiser role is read from Clerk `privateMetadata.contest.roles` (see `contest-app/lib/contest/access.ts`); the database is the authority for
  participants, Clerk is only a mirror.
- Mid-session `cd contest-app` persisted in the shell; always use absolute paths or `cd` back to the worktree root.
