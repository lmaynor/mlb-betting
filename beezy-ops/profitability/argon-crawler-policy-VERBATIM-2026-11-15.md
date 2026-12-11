Provenance: Argon (Gemini web UI, "Beezy fyi" notebook, Hydrogen High), new chat submitted Nov 15, 2026 ~15:52 CT in response to packet ~/workspace/beezy/argon-packets/crawler-policy-2026-11-15.md. Ruling ID: RUL-20261115-crawler-policy. Chat: https://gemini.google.com/app/7511218bf79624da. Everything below the line is Argon's response, verbatim.

---

1. Per-Agent Disposition & Verbatim Implementation

Deploy a split-layer policy today: robots.txt governs path-level indexation for compliant search agents, and Vercel Firewall (WAF) enforces hard blocks and rate limits at the edge with 0 Function Invocations and 0 Fast Origin Transfer on mitigated requests.

Agent / Token | Role | Disposition | Allowed Paths | Blocked / Disallowed Paths | Primary & Edge Enforcement
GPTBot | OpenAI model training | BLOCK (Site-wide) | None | / (entire site) | robots.txt Disallow: / + Vercel WAF Custom Rule (Deny 403 on UA GPTBot)
OAI-SearchBot | ChatGPT Search indexing | ALLOW WITH RATE LIMIT (Canonical only) | /, /ev$, /ev/projections$, /ev/games$, /edge$, /picks$, /picks/history$, /picks/[sport]$, /picks/[sport]/[system]$, /results$, /analytics$, /models$, /learn, /learn/*, /pricing$, /about$, /compare$, /legal/* | /*?* (all query/RSC params), /api/*, /dashboard*, /login, /signup, /admin*, /blocked | robots.txt path rules + Vercel WAF Deny 403 on bot query strings (/*?*) + WAF Rate Limit (30 req / 10 min per IP)
ChatGPT-User | On-demand user prompt fetch | ALLOW (Unthrottled up to global ceiling) | All public canonical pages (and user-shared links) | /api/*, /dashboard*, /admin* (auth-gated/closed) | Exempt from WAF bot query-string block; subject only to global safety ceiling
Applebot (split from Applebot-Extended) | Apple Search / Siri (Applebot); Apple AI training (Applebot-Extended) | ALLOW Canonical (Applebot) / BLOCK Site-wide (Applebot-Extended) | Same canonical paths as OAI-SearchBot (Applebot only) | /*?*, /api/*, /dashboard*, /login, /signup, /admin*, /blocked (Applebot); / site-wide (Applebot-Extended) | robots.txt split rules + Vercel WAF Deny 403 on Applebot-Extended and bot /*?* hits
Generic / Other Crawlers (*) | Search (Googlebot, Bingbot, PerplexityBot, Claude-User) vs. Training/Bulk (CCBot, Bytespider, ClaudeBot, Google-Extended, Meta-ExternalAgent, Amazonbot) | TIERED: ALLOW Canonical + Rate Limit (Search/User) / BLOCK Site-wide (Training/Bulk) | Same canonical paths as OAI-SearchBot (for Search/User agents) | /*?*, /api/*, /dashboard*, /login, /signup, /admin*, /blocked; / site-wide for listed training/bulk bots | robots.txt per-agent blocks + Disallow: /*?* + Vercel WAF Deny 403 (training bots & bot /*?*) + WAF Rate Limit (30 req / 10 min per IP)

Verbatim public/robots.txt (or app/robots.ts output)

Plaintext
# Training & bulk scrapers: site-wide disallow
User-agent: GPTBot
Disallow: /

User-agent: Applebot-Extended
Disallow: /

User-agent: CCBot
Disallow: /

User-agent: Bytespider
Disallow: /

User-agent: ClaudeBot
Disallow: /

User-agent: Google-Extended
Disallow: /

User-agent: Meta-ExternalAgent
Disallow: /

User-agent: Amazonbot
Disallow: /

# Search & retrieval crawlers: canonical pages only, zero parameterized/RSC URLs
User-agent: OAI-SearchBot
Allow: /
Disallow: /*?*
Disallow: /api/
Disallow: /dashboard
Disallow: /login
Disallow: /signup
Disallow: /admin
Disallow: /blocked

User-agent: Applebot
Allow: /
Disallow: /*?*
Disallow: /api/
Disallow: /dashboard
Disallow: /login
Disallow: /signup
Disallow: /admin
Disallow: /blocked

User-agent: *
Allow: /
Disallow: /*?*
Disallow: /api/
Disallow: /dashboard
Disallow: /login
Disallow: /signup
Disallow: /admin
Disallow: /blocked
Crawl-delay: 10

Sitemap: https://beezy.fyi/sitemap.xml

Verbatim Vercel Firewall Configuration (Fits Hobby's 3-Rule / 1-Rate-Limiter Ceiling)

WAF Custom Rule 1 — Hard Block Training & Bulk Bots (Deny 403):

If: User-Agent matches regex/contains GPTBot|Applebot-Extended|CCBot|Bytespider|ClaudeBot|Meta-ExternalAgent|Amazonbot

Then: Deny (403)

WAF Custom Rule 2 — Hard Block Bot Enumeration of Query-Parameterized App Routes (Deny 403):

If: (Path starts with /ev OR Path starts with /edge OR Path starts with /picks OR Path starts with /results OR Path starts with /analytics) AND Query String is not empty AND User-Agent matches OAI-SearchBot|Applebot|bot|crawler|spider|PerplexityBot|python-requests|curl|Go-http-client|axios (explicitly excluding ChatGPT-User, Claude-User, Perplexity-User)

Then: Deny (403)

WAF Rate Limiting Rule 3 — Dynamic App Route Ceiling (Rate Limit 429):

If: Path starts with /ev OR Path starts with /edge OR Path starts with /picks OR Path starts with /results

Window & Threshold: Fixed Window 600 seconds (10 minutes), 30 requests per IP

Then: Rate Limit (429) (caps any single IP/crawler at ≤ 180 req/hr while allowing normal human navigation)

2. Where Discovery Value Actually Lives

Canonical-page indexing is 100% sufficient for AI-search discovery. The parameterized projections space carries zero discovery value and must be explicitly closed to all crawlers.

Why: AI search engines (OAI-SearchBot, Googlebot, Bingbot, Applebot) cite entity and category surfaces (/, /ev, /ev/projections, /ev/games, /edge, /picks, /picks/[sport], /results, /models, /learn/*, /pricing) when answering generic betting and analytics queries. They do not index or cite ephemeral multi-filter combinations (date × game × league × market) or Next.js React Server Component flight payloads (?_rsc=...).

Why leaving parameters open breaks Vercel Hobby: In Next.js App Router, reading searchParams forces per-request SSR (force-dynamic), bypassing edge caching (withBoardCdnCache requires !req.nextUrl.search). Leaving query strings open expands a ~84-URL sitemap into an unbounded combinatorial URL space.

Closed URL Patterns (Explicit): Close all query-parameterized dynamic routes (/*?* in robots.txt plus WAF Rule 2), specifically:

/ev/projections?* (?league=, ?date=, ?game=, ?market=, ?_rsc=)

/ev?* and /ev/games?* (?mode=, ?sport=, ?book=, ?q=, ?_rsc=)

/edge?* (?sport=, ?prop=, ?source=, ?band=, ?type=, ?_rsc=)

/picks?* and /picks/*?* (sport/system filter, sort, and ?_rsc= params)

/results?* and /analytics?* (tab, system, date, pagination, and ?_rsc= params)

3. Crawl Budget & Enforcement Hierarchy

Sustained Daily Budget Math (1,000,000/Month Base Cap)

Steady-State Monthly Ceiling (Post-Dec 15, 2026): 1,000,000 / 30 days = 33,333 invocations/day hard limit. Apply a 25% safety margin for a 25,000 invocations/day target ceiling (750,000/month), reserving 8,333 invocations/day (250,000/month) as unallocated spike buffer.

Critical Dec 8 Cliff Bridge Budget (Nov 15 – Dec 14, 2026): Today's rolling 30-day window already holds 775,253 invocations, and the 3x boost expires in 23 days on Dec 8, 2026. Because the pre-Nov 14 baseline was nearly flat, virtually none of that 775K rolls off before Dec 8. Remaining headroom before Dec 8 is 1,000,000 - 775,253 = 224,747 invocations across 23 days = ≤ 9,770 invocations/day total project burn until Dec 8 (and ≤ 12,000/day until the Nov 14–15 spike ages out on Dec 15).

Traffic Class / Agent | Steady-State Target (Post-Dec 15) | Dec 8 Bridge Target (Nov 15 – Dec 14) | Expected Actual After Policy
Product Traffic + Internal APIs/Crons | ≤ 19,000 / day | ≤ 7,500 / day | ~500 – 2,000 / day (pre-launch + CDN caching)
GPTBot | 0 / day | 0 / day | 0 / day (WAF 403 blocked)
OAI-SearchBot | ≤ 2,500 / day | ≤ 1,000 / day | < 300 / day (~84 canonical URLs, s-maxage=60)
ChatGPT-User | ≤ 500 / day | ≤ 250 / day | ~75 / day (current 38/12h pace)
Applebot (Applebot-Extended = 0) | ≤ 500 / day | ≤ 250 / day | ~300 / day (current 150/12h pace)
All Other Crawlers (Googlebot, Bingbot, etc.) | ≤ 2,500 / day | ≤ 770 / day | < 500 / day
Total Project Invocations | ≤ 25,000 / day | ≤ 9,770 / day | < 3,500 / day

Enforcement Hierarchy

Primary — robots.txt Path Access Rules (Disallow: / for GPTBot; Disallow: /*?* for all others): Eliminates >95% of invocation load by collapsing the crawlable surface to ~84 canonical URLs.

Co-Primary / Enforceable Backstop — Vercel Firewall (WAF Custom Rules + WAF Rate Limiting): Mandatory because robots.txt is advisory, takes up to 24 hours for OpenAI agents to propagate, and does not stop rogue scrapers. WAF Deny and Rate Limit drop excess traffic at the edge with 0 Function Invocations.

Tertiary / Non-Reliant — Crawl-delay: 10: Included under User-agent: * for Bingbot/Yandex hygiene, but ignored by OpenAI and Googlebot—never rely on it for budget protection.

4. GPTBot Specifically

Block GPTBot site-wide (Disallow: / in robots.txt + WAF Deny 403). There is zero discovery or future-brand downside that outweighs pausing the site on Dec 8.

No Search Impact: OpenAI strictly decouples model training (GPTBot) from ChatGPT Search indexing (OAI-SearchBot) and live user fetches (ChatGPT-User). Blocking GPTBot has zero effect on ChatGPT Search citations or real-time answers.

Zero Value in Ephemeral Odds Pretraining: beezy.fyi's core payload is perishable daily lines and projections; ingesting November 2026 odds into a static foundation-model checkpoint yields zero future referral value, whereas GPTBot's current ~104K/day burst rate will exhaust the 1M rolling cap and take the site offline.

Unmeasured Fact Named: We currently have zero measurement of human visitor volume or AI-search referral conversions because Vercel Web Analytics is disabled and PR #202 (anon-traffic beacon) is unmerged. Revisit GPTBot on /learn/* only after beezy.fyi is post-launch, revenue-generating, on Vercel Pro, and measuring AI referral attribution.

5. Cheap-Serve Alternatives

Do NOT build a crawler-specific static/cached snapshot pipeline for parameterized projections—neither instead of nor alongside access control.

Why: Pre-rendering static snapshots across (date, game, league, market) permutations solves a non-existent indexing need while adding cron/storage overhead, stale-odds risk, and Fast Origin Transfer bloat.

Mandated Architecture:

Merge the open caching PR immediately so canonical boards (/picks/[sport], /picks/[sport]/[system]) and public stats/analytics APIs serve with Cache-Control: public, s-maxage=60, stale-while-revalidate=300.

Extend the exact same edge cache rule to bare /ev/projections: In middleware.ts, when req.method === 'GET', !gatingOn(), !req.nextUrl.search, !req.cookies.get('__session'), and req.nextUrl.pathname === '/ev/projections', attach Cache-Control: public, s-maxage=60, stale-while-revalidate=300. That caps repeat crawler and anonymous human hits on /ev/projections at 1 invocation per 60 seconds (~1,440/day max) using one unified path.

Forbidden Practices:

Forbid User-Agent cloaking / split HTML: Never serve different page content to OAI-SearchBot or Googlebot than to an anonymous human browser; search engines penalize cloaking with domain-level de-indexing.

Forbid background snapshot materializers for query-parameterized projection routes.

6. Verification & Escalation Protocol

Immediate Verification (T+0 and T+24 Hours)

T+0 (Immediately upon deploy):

curl -I -A "GPTBot/1.2" https://beezy.fyi/ → must return HTTP/2 403 (WAF block, 0 invocations).

curl -I -A "OAI-SearchBot/1.0" "https://beezy.fyi/ev/projections?league=nba" → must return HTTP/2 403 (WAF Rule 2 block).

curl -I -A "OAI-SearchBot/1.0" https://beezy.fyi/ev/projections → must return HTTP/2 200 with Cache-Control: public, s-maxage=60, stale-while-revalidate=300 (once caching PR lands).

curl -s https://beezy.fyi/robots.txt → verify verbatim rules are live at apex.

T+24 Hours (Post-OpenAI robots.txt refresh window):

Vercel Dashboard → AI Traffic (24h): Confirm GPTBot invocations = 0, OAI-SearchBot < 1,500/24h, and 0 requests hitting /ev/projections?*.

Vercel Dashboard → Usage (24h): Confirm total Function Invocations drop below 9,770/day (pre-Dec 8 bridge target).

Cadence & Unmeasured Baseline Fix

Close the human-traffic blind spot immediately: Enable Vercel Web Analytics (free on Hobby, zero extra invocations) and merge PR #202 (anon-traffic beacon) so human page views are separated from bot traffic in logs.

Daily Cadence (Nov 16 – Dec 15, 2026): Check Vercel Usage (24h Invocations, 30-day rolling total, and Fast Origin Transfer) and AI Traffic once daily through Dec 15 (when the Nov 14–15 spike rolls out of the 30-day window).

Weekly Cadence (Post-Dec 15, 2026): Review Vercel AI Traffic, Firewall mitigated counts, and Function Invocations every Monday.

Hard Firewall Escalation Triggers

Escalate immediately to a WAF Deny (403) on the offending User-Agent (or tighten WAF Rate Limit Rule 3 from 30 req / 10 min to 10 req / 10 min across all non-browser traffic) if any of the following triggers fire:

Single-Agent Spike: Any single bot UA exceeds 3,000 invocations in 24 hours or 500 invocations in 1 hour.

Parameter Non-Compliance: Any crawler generates > 50 requests/hour to query-string URLs (/*?*) after T+24h.

Daily Burn Breach: Total project invocations exceed 11,000/day (during Nov 16 – Dec 14) or 28,000/day (post-Dec 15) for 2 consecutive days.

Rolling Cap Proximity: Rolling 30-day Function Invocations reach 900,000 (90% of the 1,000,000 base allowance).
