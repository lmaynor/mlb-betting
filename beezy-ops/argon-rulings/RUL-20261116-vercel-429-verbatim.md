# RUL-20261116-vercel-429 — Argon verbatim response
Consult: beezy.fyi Vercel 429 incident diagnosis. Gemini notebook "Beezy fyi" (f4ef1121-4f96-41af-b5d3-d388906acc3e), submitted Nov 16, 2026 ~23:52 CT, completed ~23:58 CT. Saved verbatim first per standing rule; summary lives in the chat report and the daily log.

---

ARGON INCIDENT DIAGNOSIS: Production Vercel 429 ("This site is rate limited")

A. Ranked Candidate Root Causes

1. (Top Suspect — ~90% Probability): A Dashboard-Configured Vercel WAF Rate Limit Rule (Specifically Rule 3)

The Mechanism: While your code audit correctly confirmed no checkRateLimit() or @vercel/firewall SDK calls in the git tree, Vercel Web Application Firewall (WAF) rules live in the Vercel Dashboard project settings ( Settings -> Security -> Firewall ), completely outside git.

The Smoking Gun: In the ratified Beezy.fyi Crawler Policy & WAF Setup, the exact specification mandates this exact rule [cite: 7].

WAF Rate Limiting Rule 3 — Dynamic App Route Ceiling (Rate Limit 429):
If: Path starts with /ev OR /edge OR /picks OR /results
Window & Threshold: Fixed Window 600 seconds (10 minutes), 30 requests per IP [cite: 7]

Why Light Human Browsing Trips It in < 60 Seconds: Next.js App Router uses automatic viewport <Link> prefetching. When a user loads any page containing the top nav or sport ribbon (/ev, /ev/projections, /ev/games, /edge, /picks, /results), Next.js automatically fires individual HTTP requests for React Server Component (RSC) flight payloads (?_rsc=...) for every link visible in the viewport.

A single page load can emit 8–15 edge requests instantly (HTML + chunks + 5–8 route prefetches).
Clicking two tabs (e.g., /ev /ev/projections /picks) generates 25–40 edge requests.
On a 30 req / 10 min window, normal human navigation breaches the threshold within 45 seconds of casual clicking.

Why the Facts Fit 100%:
Egress VM got 200s: The VM made 1 or 2 targeted curl requests (well under 30).
Cellular worked at 22:22: Fresh IP with 0 prior requests, tested with 1 single page load.
Fresh Home IP blocked again at 23:50: Resetting the router allocated a new IP; the owner loaded the site, clicked a few links (firing the prefetch storm again), crossed 30 requests, and triggered an immediate 10-minute platform lock.

2. (Secondary Suspect — ~8% Probability): Vercel Edge Platform Heuristic / Under Attack Heuristic

The Mechanism: When an account on the Hobby plan operates under elevated CPU utilization (such as the 301% Fluid Active CPU utilization over the last month), Vercel's platform-level 'Under Attack' / DDoS heuristic may become hyper-sensitive to rapid-fire requests from a single IP and enforce a temporary 429 block at the edge POP (cle1) to protect function capacity.

Why It's Less Likely: Vercel platform-level DDoS mitigations typically challenge via Cloudflare/Vercel Challenge Page (JS challenge) or return a 403 Forbidden rather than a standard 429 TOO MANY REQUESTS with error prefix cle1:: (Cleveland edge POP) unless a specific per-IP burst rate is breached.

3. (Unlikely — ~2% Probability): Carrier-Grade NAT (CGNAT) / Shared Residential Subnet

The Mechanism: Some residential ISPs (or cellular-backed home internet) assign shared public IPv4 addresses via Carrier-Grade NAT (CGNAT). If another user sharing the same egress IP is scraping the site, your legitimate browser inherits the block.

Why It's Less Likely: Resetting the connection changed the IP address, yet the exact same failure occurred within minutes on the new IP. It is improbable that the new IP was also dirty with a concurrent scraper.

4. (Ruled Out): Project-Wide Hobby Plan Usage Enforcement

Why Ruled Out: When a Vercel Hobby plan exhausts its monthly build minutes, edge requests, or hard execution caps, it typically returns a platform-wide suspension or 'Usage Limit Exceeded' banner (402) rather than a per-IP 429 error page. The VM's 200 OK (with X-Vercel-Cache: HIT) proves the project itself was healthy and unthrottled.

Distinguishing Evidence Matrix

Candidate | Distinguishing Header / Metric | Distinctive Signature
Dashboard WAF Rule | x-vercel-matched-path, Vercel Security Event Log | Log shows action: rate_limit referencing Rule 3 on path /ev*, /picks*, or /edge*. Zero function execution.
Next.js RSC Prefetch Storm | Request URL Query Strings | The 429 responses will predominantly target URLs ending with ?_rsc=... or route prefetch requests carrying header Purpose: prefetch / Next-Router-Prefetch: 1.
Vercel Platform Abuse Guard | Response Body & Headers | Generic Vercel edge rate limit without a matching rule in the project firewall log; triggered regardless of path (even /favicon.ico or /).

B. Verification Protocol (Once Team Access Is Granted)

Navigate to vercel.com/luc-maynor-s-projects/mlb-betting and inspect these specific surfaces:

1. Settings -> Security -> Firewall: Inspect Rate Limiting Rules. Look for an active rule targeting paths /ev*, /edge*, /picks*, or /results* with a low count (e.g., 30 or 60 requests per 10 minutes). Inspect Custom Rules to ensure no blanket path match is catching browser navigation.

2. Security Tab -> Activity / Attacks Log: Filter by Action: Rate Limit (429). Check the client IP matching the owner's home IP around 22:20 CT and 23:50 CT. Key Field to check: Rule Name and Request Path. You will likely see rapid-fire bursts to /ev/projections?_rsc=... or /picks?_rsc=....

3. Logs (Edge / Runtime Logs): Filter by Status: 429. Examine x-vercel-id: notice whether the request completed with 0ms execution duration (mitigated at edge before reaching serverless functions) or if it reached a route handler before returning the 429.

C. Ranked Fixes (Zero Cost / Preserving Hobby Plan)

To permanently resolve this without upgrading from the Hobby plan:

1. Fix the WAF Rule in the Vercel Dashboard (P0 — Immediate)

The Fix: If Rule 3 is active in the Dashboard, do not rate-limit raw paths at 30 req / 10 min unconditionally.

Adjusted Parameters:
Option A (Relax Threshold): Change the threshold to 300 requests per 5 minutes per IP (1 req/sec average, 5 req/sec burst)
Option B (Exempt Human Browsers): Add a condition to the Rate Limit rule: Only apply if User-Agent matches regex bot|crawl|spider|python|curl|wget|axios|Go-http-client OR if header sec-ch-ua is empty. Human browsers on Chrome/Safari send sec-ch-ua and will never be locked out.
Option C (Delete the Rate Limit Rule): Rely on Custom Rule 1 (Deny 403 on bulk AI scrapers) and Custom Rule 2 (Deny 403 on headless browsers). A dedicated rate-limit rule is redundant if bots are blocked at the UA layer.

2. Tame Next.js App Router Prefetching ( beezy-vip/ ) (P1)

The Problem: In Next.js, <Link href="/ev/projections"> defaults to prefetch={true}, causing the browser to pre-render full RSC payloads for every link that enters the viewport.

The Fix: In components/layout/nav.tsx and high-density link lists, explicitly pass prefetch={false} on secondary tabs or large menus:
<Link href="/ev/projections" prefetch={false}>Projections</Link>
This defers loading until the user actually hovers or clicks, eliminating 70% of background edge request volume.

3. Client Polling Hygiene & Visibility Safeguards (P2)

Ensure that the client-side polling loops in /ev (3 min), /ev/games (5 min), and /edge (120s) use exponential backoff if they ever receive a 429. If a client gets a 429 and continues polling every 3 minutes, it keeps the IP permanently trapped in the 10-minute sliding ban window.

D. Middleware Edge Caching Interaction with Vercel Rate Limiting

Can Middleware Edge Caching Cause or Worsen This?

Yes, in one critical way: Edge WAF rules evaluate BEFORE the Edge Cache.

1. Vercel Request Execution Pipeline:
2. The Trap: Your newly shipped middleware edge cache (Cache-Control: public, s-maxage=60, stale-while-revalidate=300) successfully saved Serverless Function CPU (X-Vercel-Cache: HIT, 0 function invocations) [cite: 7, 75, 83]. However, Vercel's WAF rate limiter counts every incoming edge request to the edge POP, regardless of whether it is a cache HIT or a cache MISS.
3. Does it misattribute IPs? No. Vercel's Edge POP terminates TLS directly from the client. The client IP is derived from the socket connection ( X-Real-IP ), not from forwarded middleware headers. Caching does not pool or misattribute client IP addresses.

How to Test and Prove This Right Now

From the owner's home IP (or using curl from any machine while tracking headers):

# 1. Fire 5 rapid requests to a cached canonical board:
for i in {1..5}; do curl -I -s https://beezy.fyi/picks/nba | grep -E "HTTP/|x-vercel-cache|x-vercel-id"; done

# 2. Inspect the output:
# If you see:
# HTTP/2 200
# x-vercel-cache: HIT
# followed suddenly by:
# HTTP/2 429
# x-vercel-error: rate_limited

This test conclusively proves that Vercel's edge firewall is incrementing its counter on cached edge hits before the CDN layer can serve the response.

Summary Recommendation

Do not upgrade to Vercel Pro. The incident is almost certainly caused by WAF Rule 3 (30 req / 10 min) configured directly in the Vercel Dashboard interacting with Next.js link prefetching. As soon as team access is restored, open Security → Firewall, relax the threshold to 300 req / 5 min or scope it strictly to non-browser user agents, and normal browsing will immediately recover.

---

Iggy notes (not Argon): the rule Argon cites comes from the crawler-policy/WAF spec stored in the notebook's sources. Whether that rule is actually ENABLED in the dashboard is unverified — team-scope firewall reads return 403 pending Luc's team-access authorization. Everything else in the diagnosis is consistent with the verified facts (per-IP limit, light use tripping it twice, 200s elsewhere, no rate-limit code in the repo). Secondary fixes (prefetch={false} on nav links, 429 backoff in pollers) are code changes for a later lane.
