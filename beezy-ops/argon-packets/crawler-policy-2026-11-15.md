# Argon consult: crawler policy for beezy.fyi — discovery vs the Vercel invocation cap

Date: Nov 15, 2026. Requested by Luc. Decision needed: a per-agent crawler policy we can implement this week (robots.txt, Vercel Firewall, caching), with numbers, that balances two goals: (1) do not let crawler traffic exhaust the Vercel free-tier Function Invocation allowance and pause the site; (2) preserve AI-search discovery, which is a stated growth goal for a pre-launch product.

## Verified facts (Vercel dashboard, read Nov 15, 2026 ~15:42–15:48 CT; request logs sampled)

- Site: beezy.fyi, Next.js app "mlb-betting" (the team's only project), Vercel Hobby plan. Pre-launch. Pricing $19/mo single-sport, $39/mo all-access, $299/yr, free $0 Explorer tier. Tier gating (ENFORCE_TIERS) is NOT switched on yet.
- Function Invocations, last 30 days (Oct 16 2pm – Nov 15 2pm): 775,253 of the 1,000,000 base free allowance. The limit is temporarily raised 3x to 3,000,000 until **Dec 8, 2026**, then drops back to 1,000,000. Vercel's notice says exceeding the allowance pauses the projects. Standing owner direction: fix usage, do NOT upgrade to Pro (budget rule: no new paid spend pre-revenue).
- The 30-day chart is quiet until a sharp spike on Nov 14–15.
- Last 12 hours: ~71K invocations total. By route: /ev/projections ~68K; /picks/[sport] 4.6K; /picks/[sport]/[system] 931; everything else under 1K each. Home page: 29.
- AI Traffic page, same 12h: GPTBot (OpenAI training crawler) 52K requests / 1.21 GB; OAI-SearchBot (OpenAI search-index crawler) 18K; Applebot 150; ChatGPT-User 38; GPT-Actions 39; all others negligible. AI bots account for essentially 100% of the window's invocations.
- Request logs (sampled, real per-request records): GPTBot requests arrive ~2/second, all GETs to /ev/projections with Next.js RSC parameters enumerating combinations of date, game, league, and market. Each unique combination is a first-time URL, so CDN caching cannot absorb it; each hit invokes the function (~135ms). The crawl pattern is two sustained high bursts with a ~6-hour low trough between, not a steady rate.
- Sustainability math: the 1M/month base allowance is ~33K/day. GPTBot at its burst rate (52K/12h) is roughly triple the entire daily budget by itself. OAI-SearchBot at 18K/12h (~36K/day) would also exceed the whole daily budget if sustained, though its 30-day average is far lower because the bursts are recent.
- Fast Origin Transfer is also over its base (14.3 GB / 10 GB base, covered by the same 3x boost until Dec 8).
- Web Analytics was never enabled on the project. There is NO measurement of human visitors. No evidence of meaningful human traffic in any number read; the product is pre-launch with no marketing push yet.
- A separate mitigation for human-facing polling (slower board polls, in-flight dedupe, OG-image cache headers) is already built as an open PR; it does not affect bot traffic.

## The discovery goal, stated honestly

- An AI search audit (Oct 23, rerun Oct 31) found generic AI discovery of beezy is still zero: the site does not surface when people ask AI assistants generic sports-betting questions. Getting discovered and cited by AI search is an explicit goal.
- Agent roles as we understand them: OAI-SearchBot feeds ChatGPT search indexing (discovery). ChatGPT-User fetches pages on demand when a user asks (tiny volume, high intent). GPTBot is the model-training crawl; it does not directly drive search citations. Applebot feeds Apple search/Siri surfaces.
- Open question embedded below: whether discovery value lives in crawlers indexing the *parameterized* projections space (thousands of date/game/market combinations) or only in canonical pages (home, /picks, the projections landing page without parameters).

## Levers available

1. robots.txt per-agent Allow/Disallow (GPTBot and OAI-SearchBot are documented to honor robots.txt). Cannot express a rate, only access.
2. Crawl-delay in robots.txt: honored by some crawlers, ignored by others; not guaranteed for OpenAI's agents.
3. Vercel Firewall: enforceable rate-limit or block by user agent and path.
4. Caching/ISR on /ev/projections: helps repeat URLs only; the observed crawl is unique URLs, so this alone cannot fix it.
5. URL hygiene: disallow parameterized projections URLs for all crawlers while keeping canonical pages crawlable; or serve crawlers a cheap static snapshot.
6. Doing nothing and absorbing it until Dec 8 is not viable: on Dec 8 the cap falls back to 1M with ~775K already counted in the rolling window.

## Questions to rule on

1. **Per-agent disposition.** For each of GPTBot, OAI-SearchBot, ChatGPT-User, Applebot, and generic/other crawlers: allow, allow-with-rate-limit, or block, and on which paths (site-wide vs /ev/projections and other parameterized app routes vs canonical pages only). Give the ruling as a table we can implement verbatim.
2. **Where discovery value actually lives.** Does AI-search discovery need the parameterized projections space crawlable, or is canonical-page indexing sufficient? If parameterized URLs should be closed to crawlers, say so explicitly and name the pattern (query-parameterized /ev/projections and similar).
3. **Crawl budget.** What sustained requests/day per agent is compatible with a 1M/month cap shared with real product traffic, and which enforcement should be primary (robots.txt access rules, crawl-delay, or firewall rate limit)? Give numbers.
4. **GPTBot specifically.** Is there any discovery or future-brand downside to blocking the training crawler that outweighs its cost, given measured discovery is currently zero? If block, site-wide or app-routes only?
5. **Cheap-serve alternatives.** Is serving crawlers a cached/static snapshot of projections (instead of access control, or alongside it) worth building? Any design you would mandate or forbid here.
6. **Verification.** How should we verify the policy worked and catch recurrence: what to watch (Vercel AI Traffic page, invocation counts), at what cadence, and what threshold triggers escalation to a hard firewall block?

Please rule decisively with implementable specifics. Where a question turns on a fact we have not measured, name the measurement instead of hedging the ruling.
