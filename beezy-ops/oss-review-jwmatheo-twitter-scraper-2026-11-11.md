# OSS review — JWMatheo/Twitter-Scraper (Nov 11, 2026)

VERDICT: READ — the route is viable where the twikit wrapper was not; it reorders the corpus fallbacks but does not displace blurbs. No code reuse (NO LICENSE).

## What it is
- Small Python CLI (created Aug 30, 2026, single-day commits, 0 stars, no license, has tests) that calls the Apify actor `xquik/x-tweet-scraper` and stores results in local SQLite (dedupe by ID, native retweets excluded, raw_json retained; fields include text, created_at, author — the corpus fields we need).
- Built to feed the author's own tweets into a personal memory layer; single-handle fetch.

## Why this one is different from abhisheksom22/Twitter-Scraper
- NO X CREDENTIALS OF OURS ARE INVOLVED AT ALL. The only secret is an Apify API token; the scraping happens on Apify's infrastructure under the actor's own arrangements. Zero ban/lock exposure for @Beezy_fyi — the exact property that killed the twikit route under Luc's Oct 19, 2026 rule.
- Bounded by design: --max-items and --max-total-charge-usd hard caps per run (README example: 100 items behind a $0.05 cap).
- README states its own limitation honestly: bounded collection, cannot guarantee a complete history. For a calibration corpus (sampling restriction statements), truncation is a coverage caveat, not a blocker.
- Provenance is gray-zone: Apify is a legitimate commercial platform, but this is not the X-sanctioned route (only the official API is). The ToS/enforcement exposure sits with the actor/platform; the buyer's practical risk is minimal (no account to ban, no login). Comfort with gray-zone provenance is Luc's call, same posture as the Kalshi Data Terms flag.

## Caveats
- Single small actor vendor (xquik): actors break, get deprecated, reprice. The actor's current per-item price was NOT verified in this review (pricing page fetch blocked); typical Apify X actors price per 1,000 items well under the official API's $5/1k, but treat any figure as unverified until checked at purchase time.
- No license: do not copy code into the repo. The pattern (actor call + normalize + store) is an hour to write independently if ever adopted; the CLI itself can be run locally as-is for a one-off pull.

## Effect on the corpus plan
Order now: (1) RotoWire blurbs (spike inventorying); (2) SportsDataverse injury-report archive (designations, free, 2018-); (3) IF the minutes spike proves the text layer needs deeper history than blurbs hold: this Apify route as the cheap backfill (bounded, capped, no account exposure), ahead of the official-API backfill on cost. Nothing was run; no Apify account or token exists yet.
