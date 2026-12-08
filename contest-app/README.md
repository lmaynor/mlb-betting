# contest.beezy.fyi — Standalone Contest App

Standalone Next.js 16 / React 19 frontend for the Bankroll Challenge at `https://contest.beezy.fyi`.

## Environment variables

### Contest backend
- `BETTING_API_URL` — Base URL of the Python contest service (e.g. `https://...`).
- `BETTING_API_KEY` — Shared API key sent in `X-API-Key` to the contest service.
- `CONTEST_SLUG` — Active contest slug (e.g. `bowls-2026`). When unset, the app renders sample fixture data for preview.
- `CONTEST_ENABLED` — Optional kill switch. The standalone app is enabled by default; set to `0`, `false`, `off`, or `no` to disable API routes with 404.

### Clerk authentication & satellite mode
- `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` — Publishable key from the main `beezy.fyi` Clerk instance (`clerk.beezy.fyi`).
- `CLERK_SECRET_KEY` — Secret key from the same Clerk instance.
- `NEXT_PUBLIC_CLERK_IS_SATELLITE` — Set to `true` in production (`contest.beezy.fyi`) to enable Clerk satellite mode on `ClerkProvider` and `clerkMiddleware`. Leave unset or `false` for standalone preview.
- `NEXT_PUBLIC_CLERK_DOMAIN` — Satellite domain, defaults to `contest.beezy.fyi`.
- `NEXT_PUBLIC_CLERK_SIGN_IN_URL` — Primary site sign-in URL, defaults to `https://beezy.fyi/login`.
- `NEXT_PUBLIC_CLERK_SIGN_UP_URL` — Primary site sign-up / waitlist URL, defaults to `https://beezy.fyi/signup`.

### Local preview without Clerk (optional)
- `AUTH_DISABLED` — Set to `1` locally to bypass Clerk (`ClerkProvider` and `clerkMiddleware` are skipped; ignored when `VERCEL_ENV=production`).
- `CONTEST_DEV_USER` — Optional stand-in user id when `AUTH_DISABLED=1` and `CONTEST_SLUG` is set.
- `CONTEST_DEV_ADMIN` — Optional `1` to preview the organiser console link when `AUTH_DISABLED=1`.

## Local development

```bash
npm install
npx tsc --noEmit
npm run dev
```
