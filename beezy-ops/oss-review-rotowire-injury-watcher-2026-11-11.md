# OSS review — mariuszalensas-cmd/rotowire-injury-watcher (Nov 11, 2026)

VERDICT: READ + STEAL THE PATTERN (not the code — NO LICENSE). It does not solve historic prose; it proves the forward-capture leg and corroborates RotoWire's surface.

## What it is
- A EuroLeague RotoWire injury watcher: polls https://www.rotowire.com/euro/news.php?view=injuries (plain HTML, requests + BeautifulSoup, browser UA, NO login/API), extracts items (player link, date, full container text), dedupes against seen_injuries.json, posts new items to Slack. GitHub Actions cron every minute; created Sep 15, 2026, pushed today (Nov 11) — actively run for months (state file carries Jun-Nov 2026 entries).
- Forward-looking only: the state file stores IDs/dates, NOT the text; posted text is discarded after the Slack message. NBA not covered (euro path only).

## What it proves for the minutes-restriction program
1. RotoWire injury news is served as unauthenticated plain HTML in a per-league news.php?view=injuries pattern — the access surface for prose banking needs no credentials, no API, no scraper service.
2. Poll-and-snapshot with (player|date|name) dedupe is a proven, ~100-line forward-capture design — exactly the build that banks the longComment-class prose our pipeline currently discards, if the historic-depth check comes back short.
3. Mild depth corroboration: its injuries view retains dated items across months (state entries back to June 2026). This is the rolling injuries page, NOT per-player archives — the historic question still rides on the running verification (rotowire-historic-prose-check-2026-11-11).

## Caveats
HTML scraping of RotoWire is subject to their terms/robots posture (the verification check is reporting that separately); page-layout fragility is the author's own stated caveat. Do not copy code (no license); the pattern is trivial to write fresh.
