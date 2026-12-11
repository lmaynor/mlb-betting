# Beezy context pack — AI Studio smoke consult, Nov 19, 2026

You are reviewing for Beezy (beezy.fyi), a quantitative sports-betting engine. The attached MISSION.md is the governing document. Standing rules for your answer: cite work items by their registry ID (e.g. AUT-12); if a fact you need is not in this pack or the mission, write "not in pack" instead of inventing it; do not invent numbers.

## Where things stand (verified Nov 19, 2026)

- AUT-12: a paper trading bot is running on Kalshi's demo exchange. First night it priced 554 live quote requests, fired 0 quotes (the pricer's own freshness gates rejected nearly all of them at ~2 AM). Demo balance unchanged. This proves execution mechanics only; demo prices are simulated.
- Window 1 (Kalshi production measurement): all code is merged and the read-only recorder is verified ready. The ONLY blocker is the owner creating read-only production API keys. Once keys exist, a 14-day measurement clock starts. No orders are placed in Window 1; it only watches the real quote stream.
- RES-17: a shadow test of BetMGM unders (NBA assists, NHL assists/points) is deployed; its first cohort starts Nov 24, 2026. Judged Dec 9 (early read) and Dec 29 (backstop).
- AUT-01: a shadow betting test that ran Nov 16–30 is scored Dec 1, 2026.
- RES-11: a shadow test judged Dec 13, 2026.
- PRD-04: a model change under shadow measurement; reads due Nov 24 and Dec 16, 2026.
- NHL saves: the one proven edge so far; a promotion decision is due Dec 21, 2026 at n=400.
- BNK-13: a slow backfill of a BettingPros odds library is running at a ceiling of about 7,200 requests/day; priority tiers land in ~10–14 days.
- ProphetX: the owner's keys are saved but not yet loaded into the runtime; that step needs the owner at his own machine.
- Revenue today: $0 in subscriptions; the site has a free tier and paid tiers ($19/$39 per month) but no paid subscribers yet.

## The question

Given the mission's binding hurdle (combined net profit of at least $500/month sustained for 2 consecutive months by Feb 14, 2027) and the state above, rank the three moves that most directly produce revenue or a validated, promotable edge before Dec 15, 2026. For each: the registry ID, why it ranks there, and the first concrete step. Then answer this check question exactly from the pack: what is the backfill's daily request ceiling, and on what date does the RES-17 cohort start?
