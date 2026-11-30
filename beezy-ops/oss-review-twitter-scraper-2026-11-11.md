# OSS review — abhisheksom22/Twitter-Scraper (Nov 11, 2026)

VERDICT: SKIP as the coach-speak corpus plan. READ ONLY.

## What it is
- A ~100-line Python wrapper around the `twikit` unofficial X client (X's private web GraphQL endpoints), plus a README. One commit, created and last pushed May 13, 2025; never updated. 2 stars, 0 forks, NO LICENSE. Repo size 4 KB.
- Function: logs in, pages one user's timeline (default up to 5,000 tweets) with randomized 5-10s delays, writes a CSV (id, text, timestamps, engagement). One account per run; full timeline dumps, no keyword filtering.

## The decisive fact: it scrapes under YOUR account
- Auth requires an X username/email/password in config.ini; the script logs in once to mint cookies.json, then scrapes under that authenticated session.
- The README's own Known Limitation: "your account may get suspended if too many requests are made or suspicious activity is detected."
- Run under @Beezy_fyi, this is exactly the exposure Luc ruled out on Oct 19, 2026 (automated X access under his identity; ban/lock risk). It never uses the official API, and X's ToS prohibit scraping.

## Containment version, if Luc ever wants it
- A burner account (never the Beezy login) moves the suspension risk to the burner and the egress IP. Costs: burners get locked/challenged frequently with twikit-style logins; twikit breaks when X changes web endpoints and the wrapper is unmaintained (no version pin), so upkeep is ours.
- Yield fit is poor anyway: the corpus need is restriction-language posts from a modest account set; timeline dumps are ~95% noise vs the official API's server-side filtered full-archive search ($0.005/post returned, Feb 2026 pay-per-use).

## Recommendation of record
Do not run it. Corpus order stands: (1) RotoWire blurb stream (licensed, distilled, spike inventorying the archive now); (2) SportsDataverse official injury-report archive for designations (free, 2018-); (3) only if the minutes spike proves the text layer needs more than blurbs, a priced official-API backfill decision with real account x post counts. Nothing was executed against X in this review.
