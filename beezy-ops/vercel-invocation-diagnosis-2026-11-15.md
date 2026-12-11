# OPS-08: Vercel Function Invocation diagnosis (Nov 15, 2026)

Trigger: Vercel notified Luc on Nov 15, 2026 that team luc-maynor-s-projects has used 75% of the Hobby free tier's 1,000,000 Function Invocations. Exceeding the allowance auto-pauses the projects (beezy.fyi goes down). Standing direction: fix usage, do NOT upgrade to Pro. The Dec 8, 2026 expiry of the Vercel 3x usage boost may shrink the effective allowance further (unverified, see below).

OPS-07 (PR #297) cut Fast Origin Transfer bytes via ETag/304 on six proxy routes. A 304 still executes the route handler, so it did nothing for invocation counts. This pass attacks the count.

## Reset date and burn rate: UNVERIFIABLE from here

The Vercel connector is connected, but team-scoped reads are blocked exactly as before: `list_teams` returns an empty list, and `list_projects` / `get_team` return 403 "Not authorized: Trying to access resource under scope luc-maynor-s-projects". There is no usage tool in the connector's catalogue. The reset date and the per-path usage breakdown therefore remain unverified; unblocking them needs Luc's team-access approval (authorize_team_access), which was not requested as part of this task. All rates below are code-side estimates, labeled as such.

Burn framing (estimate, assumption stated): Vercel reports ~750,000 of 1,000,000 used as of Nov 15, leaving ~250,000. If the cycle began Nov 1, the observed average is ~50,000/day and the remainder lasts ~5 days at that rate; the cycle start is not known, so treat the 5-day figure as an assumption-driven estimate, not a measurement. One heavy user's open tabs (see below) account for at most ~7,200/day of poll traffic, so most of the observed burn is necessarily something else: page views (each force-dynamic page view is an SSR invocation, plus a matched middleware invocation, plus one /api/collect beacon POST), crawler traffic on the public dynamic surface, OG card renders, and preview-deployment traffic are all plausible contributors that cannot be separated without the per-path breakdown.

## Ranked inventory (rates are estimates, per visible tab unless noted)

Function surface: 33 API route handlers under beezy-vip/app/api (incl. 6 OG image routes on the edge runtime), ~35 pages (many force-dynamic), and a Node-runtime Clerk middleware whose matcher already excludes the public/auth-free surface (ISR pages, anonymous API routes, static pages) by design.

| Rank | Source | Mechanism | Estimated rate before | After PR #302 |
|---|---|---|---|---|
| 1 | /ev/games board view (BestBoard + useGameFeeds) | every 3 min: /api/games/odds + /api/games/projections for each of up to 3 feed sports (nba, nhl, ncaab) | up to ~120 inv/hr (~2,880/day) | up to ~72 inv/hr (~1,728/day) |
| 2 | /ev props board (useOddsScreen) | every 3 min: /api/odds-board for 4 sports (nfl, nhl, nba, mlb) | ~80 inv/hr (~1,920/day) | ~48 inv/hr (~1,152/day) |
| 3 | /edge cockpit (useCockpitFeed) | every 60s: /api/edge-cockpit | ~60 inv/hr (~1,440/day) | ~30 inv/hr (~720/day) |
| 4 | /ev/games table view (GamePricesClient) | every 3 min: /api/games/odds for up to 3 sports | ~60 inv/hr (~1,440/day) | ~36 inv/hr (~864/day) |
| 5 | OG card routes (/api/og, picks-card, games-card, props-card, ev-recap-card, settlement-card) | one edge-function render per request, no shared Cache-Control; most renders also fetch the backend uncached (cache: "no-store") | 1 invocation per fetch, unbounded per URL | at most ~1 render/URL/hour shared at the CDN (s-maxage=3600, SWR 86400) |
| 6 | Page views of force-dynamic pages (/edge, /ev, /ev/games, /picks/*, /dashboard/*, /models, /login, /signup) | 1 SSR invocation per view + 1 middleware invocation on matched paths | 1-2 per view | unchanged (structural) |
| 7 | /api/collect beacon | 1 POST per page view (AnonTrafficBeacon; middleware-excluded, minimal handler) | 1 per view | unchanged (structural) |
| 8 | Interaction routes: /api/player-search (debounced per keystroke, per-viewer), /api/trends and /api/shot-chart (per player expand on /edge), /api/sparkline, /api/stats | user-driven; anonymous ones already carry public s-maxage=300/SWR 600 | low, user-paced | unchanged |
| 9 | /api/cron/stripe-reconcile | Vercel cron, daily 03:00 UTC | 1/day | unchanged |
| 10 | scripts/beezy_score_backtest.py | our own backtest script pulls https://beezy.fyi/api/picks | manual runs only | unchanged |

All four pollers already skip hidden tabs (document.visibilityState checks were present in every poller before this PR). No server-side loop calls the Vercel routes; backend jobs talk to Cloud Run directly. The only self-caller found is the manual backtest script (rank 10).

## Mitigations shipped: PR #302 (OPS-08, open, unmerged)

Branch fix/ops-08-vercel-invocations off main 5d2dd847, commit aa21654c. 12 files, +78/-35.

1. Cockpit poll 60s -> 120s (app/edge/cockpit.tsx). Justification: the feed is a sweep snapshot; its boards rewrite on a 30-minute banker cadence and the /api/ev backend loop runs on a 15-minute cadence, so a 60s poll almost always re-validated identical data. Worst-case pickup delay for a new snapshot grows by 60s.
2. Board polls 3 min -> 5 min (app/ev/odds-constants.ts POLL_MS; app/ev/games/use-game-feeds.ts; app/ev/games/game-prices-client.tsx). Same 30-minute cadence: 3-minute polling sampled each snapshot ~10 times (~9 identical responses); 5 minutes still samples ~6 times. Worst-case pickup delay grows by 2 minutes; displayed as_of semantics unchanged.
3. In-flight dedupe in all four pollers: a tick firing while the previous fetch is still running is skipped, so a slow upstream cannot stack overlapping invocations.
4. OG edge caching: new lib/og-cache.ts (OG_CACHE_HEADERS: public, s-maxage=3600, stale-while-revalidate=86400) wired into all six /api/og ImageResponse returns. Cards are date-scoped snapshots; the window matches the sitemap route's existing s-maxage=3600.

Expected reduction (estimate): poll-driven invocations per open tab drop ~40-50% (cockpit -50%, props board -40%, games board -40%). One user holding /edge + /ev + /ev/games visible around the clock goes from ~7,200 to ~4,500 poll invocations/day (estimate). OG invocations per card URL drop to ~1/hour.

## Deliberately not done

- s-maxage on the six board proxy routes (/api/odds-board, /api/edge-cockpit, /api/games/odds, /api/games/projections, /api/projections, /api/ev): their responses are cut per viewer (lib/access-feeds) and pinned `private` by tests/api-proxy-caching.test.ts. CDN-sharing them would leak paid-tier cuts across viewers once ENFORCE_TIERS is set. Their upstream fetches already share via the Next Data Cache (60s), and the #297 ETag behavior is untouched. The brief's edge-caching candidate was real only for the anonymous routes, which already had it (analytics, sparkline, stats, sitemap) plus now the OG cards.
- Freshness/display changes beyond the two interval changes above: none.
- /api/collect and force-dynamic SSR: structural to the per-viewer design and the anon-traffic measurement; reducing them is a product decision, not a safe config change.

## Verification

- Jest: 85/86 suites pass (1,272 tests passed, 7 skipped). The only failures are the two timing tests in tests/odds-screen.test.ts (computeMiddles 50 ms budget and warm mode switching), which pass standalone: 56/56. That is the tolerated flake pattern.
- tsc --noEmit: clean.
- next build: OK (exit 0; local BETTING_API_URL notices during static generation are the usual no-env artifact).

## Follow-ups for Luc

1. Merge PR #302 to land the reduction.
2. Approve Vercel team access for the connector (authorize_team_access) if he wants the reset date and per-path breakdown verified rather than estimated; that is also what OPS-05's watch needs.
3. Watch the Dec 8, 2026 3x boost expiry: if the effective invocation allowance shrinks then, the remaining levers are product-level (beacon sampling, ISR conversion of any per-viewer-free pages, crawler controls), not config-level.

## Addendum — dashboard read, Nov 15, 2026 ~15:42–15:48 CT (browser, read-only)

- Team Usage (last 30 days, Oct 16 2pm – Nov 15 2pm): Function Invocations 775,253 / 1,000,000 base, limit temporarily raised 3x to 3,000,000 until Dec 8, 2026. No billing-cycle start/reset date is displayed anywhere (Usage shows rolling windows only; Billing page shows "Hobby Plan, Active" only). Fast Origin Transfer 14.3 GB / 10 GB base (over base; 30 GB with boost). All invocations from project mlb-betting (100%).
- Per-route (Observability, last 12h — the longest range Hobby allows): ~70K invocations total; /ev/projections ~68K; /picks/[sport] 4.6K; everything else under 1K.
- Source identified: AI crawlers. AI Traffic page (last 12h): gptbot 52K requests / 1.21 GB; oai-searchbot 18K; applebot 150; rest negligible. AI-bot total ≈ all invocations in the window. Request Logs sampled: continuous ~2 req/s GETs to beezy.fyi/ev/projections, User Agent GPTBot/1.4, Referer the page itself with _rsc params enumerating date/game/league/market combinations — a parameter-space crawl, each hit invoking the function (~135ms).
- Web Analytics is NOT enabled (page shows demo data only); there is no real human-visitor measurement. No evidence of meaningful human traffic in any number read.
- Implication: PR #302's poller cuts do not address this burn. The Dec 8 cliff is the binding constraint: on Dec 8 the limit drops back to 1M with the count already at 775K; at the last-12h bot rate the raised 3M cap could itself be reached in roughly two weeks.

## Addendum 2 — firewall capability check, Nov 15, 2026 ~16:03 CT (browser, read-only)

- Project mlb-betting Firewall: custom rules CAN be created on Hobby (editor opens, Save available, no upsell block); no numeric custom-rule cap stated on the pages (Argon's "3-rule ceiling" claim is unverified). Rate limiting available: Fixed Window only (Token Bucket is Enterprise), window 10–600s, keys IP Address or JA4 Digest, response 429 default (or Log / Deny / Challenge).
- No custom rules exist yet. Bot Management section has an "AI Bots" toggle (block known AI bots and scrapers) currently OFF — blunt instrument, no per-agent granularity, would also block OAI-SearchBot; custom rules remain the surgical path per RUL-20261115-crawler-policy.
- Editor condition types include User Agent (operators incl. Contains and Matches expression), Request Path (excludes query), Query (parameter key + value), and Raw Path (includes query string — the practical way to express "any query string present" for Argon's Rule 2). Actions: Log, Deny (403), Challenge, Bypass, Rate Limit, Redirect.
- Past-day firewall overview: 199.7K allowed, 1.1K denied (Vercel DDoS system rule only).
