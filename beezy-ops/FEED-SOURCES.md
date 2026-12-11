# FEED-SOURCES.md — Live and archive data sources: what is verified, what is closed

Canonical reference. Check this file before probing any feed or reporting a source as
untested. Every claim carries its evidence and date. If a probe contradicts an entry
here, the entry's underlying memo wins until a new measurement is banked and this file
is updated in the same turn.

Last updated: Dec 2, 2026 (created after a same-night re-probe contradicted the Dec 1 record).

## Live play-by-play / score feeds (measured Dec 1, 2026)

Evidence: `~/workspace/research_notes/pbp-candidates-shootout-2026-12-01/report.md`
(final memo, supersedes interim reads) and `~/workspace/beezy/feed-shootout-2026-11-30/MEMO.md`.
Measured as absolute lag from play occurrence, NBA scoring plays, ESPN itself at 38.7s median.

| Source | Status | Measured latency | Notes |
|---|---|---|---|
| Fox Sports (Bifrost API) | PRIMARY live feed, adopted Dec 1 | 12.5s median; ahead of ESPN on 99% | Free with the site's public key; ~99-100% HTTP 200 at 4s polling; live cache max-age=5. Free-throw plays are slow even on Fox (43-69s); tail behavior unsettled. Working route: `api.foxsports.com/bifrost/v1/{sport}/event/{event_id}/data` with the public key; reference poller at `~/workspace/research_notes/pbp-candidates-shootout-2026-12-01/scripts/poller2_fox.py`. |
| CBS (PBP + scoreboard) | Verified second source | 12.0s median; ahead of ESPN on 99% | Keyless. |
| ESPN scoreboard | Verified (score state only) | 16.0s median | No play detail; beats ESPN's own PBP document. |
| ESPN summary (PBP document) | Confirming second ping under the two-ping gate | 38.7s median (44.0s in the Nov 30 run) | The witness, not the trigger. See TWO-PING-GATE.md (game-clock-anchored form, RUL-20261202). |
| theScore box score | Verified, usable as a witness | 25.6s median; ahead of ESPN on 74% | Fetches failed 51-64% from this egress, which inflates its numbers. |
| theScore play-by-play | BANNED (too slow) | 92.1s median; ahead on 23% | Do not use. |
| NCAA.com (henrygd/ncaa-api) | CLOSED for CBB | ~10s behind ESPN (43.7s vs 32.9s) | ESPN-class-minus; measured on 4 games. |
| NHL api-web | Weak | Batching at origin; ESPN beat it to the post-goal state on 8 of 10 goals (Nov 30) | Cache floor max-age=19s confirmed; payload arrives in batches. NHL evidence overall is thin (n=4 goals in the Dec 1 run: Fox 36.0s, CBS 33.1s, api-web 216.6s). |

Not measured on Dec 1, with reasons (do not report these as "blocked" or "slow"):
Yahoo (keyless endpoints decommissioned, 404 all night); FanDuel (no keyless event-ID
discovery); Kambi/BetRivers (429 from this egress); Apple Sports (endpoint carries
metadata only, no score fields); Real Sports (JS shell; websocket gateway rejected the
polling handshake; plausibly fast, no pollable surface).

## League feeds (NBA.com): unreachable from our egress, closed

- cdn.nba.com liveData: 290 attempts / 0 successes on Nov 30 (egress timeouts); the
  standing league poller has drawn Akamai 403s from this egress since Nov 29. Matches
  the Oct 14, 2026 probe documented in `mlb-betting-main/nba/data/espn_players.py` and
  the Nov 15, 2026 evaluation (recommendation against, at Luc's ask).
- Home-PC route: endurance test FAILED Dec 1 (2,349 requests, 25.67% HTTP 200/304,
  74% 403). The home connection is bot-scored, not clean. Route closed as tested; do
  not retry per the runbook.
- swar/nba_api's live module reads the same cdn.nba.com feed; it is a fallback client
  for a residential context only, not a new route.

## ESPN access (archive capture and witness): monitored

- ESPN is the source for the nightly play-by-play bank (BNK-25), trunk top-up
  validation, canary slate identity, and fantasy pulls.
- Declared-UA rule: any User-Agent containing "@" gets a 403 from ESPN. Use
  `bayesratings-models/0.1 Beezy Research` (see AGENTS.md).
- Probe: cron `espn-access-probe` runs every 6 hours from this VM (added Dec 2, 2026):
  yesterday's scoreboard must return 200 with valid JSON and at least 1 event; the
  Dec 1, 2026 summary event 401910068 must return 200 with more than 400 plays.
  Silent on success; one recheck, then a plain-language alert naming the dependents.
- Verified working from this VM on Dec 2, 2026 (scoreboard 200 with 11 events;
  summary 200 with 473 plays). A Twitter report the same day said ESPN tightened
  security against some VPS scraping; our egress was unaffected as of that check.
- ESPN reachability from inside Cloud Run (Google egress): PROVEN Dec 2, 2026 by
  OPS-41 (PR #397). The BNK-25 capture now runs as Cloud Run Job `nba-pbp-capture`
  (us-central1) on a Cloud Scheduler daily 04:30 America/Chicago fire, writing to
  `gs://concrete-crow-445205-m4-mlb-data/NBA/pbp/espn/2026-27/` (raw/<YYYYMMDD>/
  <event_id>.json, games.jsonl, plays.jsonl, capture_log.jsonl). Five manual
  executions all succeeded with real payloads (Dec 1 slate: 8 games, 3,874 plays;
  Dec 2 slate closed 11/11 games, 5,418 plays, failures none). If ESPN blocks
  datacenter IPs later, the job fails loudly (blocked fetches land in the failures
  list, execution exits 1). The local nightly capture cron was retired Dec 3, 2026
  after this proof; the local bank (311 games through Dec 1) stays as the
  historical copy.

## Archive / box-score sources

- llimllib/nba_data (GitHub, verified Nov 23, 2026): DuckDB catalog at
  basketball-data.billmill.org; player_box (ESPN per-player per-game, 2019-2027),
  player_game_logs (stats.nba.com, 1997-2027), rosters, schedule, injuries. One URL,
  parquet per season, no scraping. Production/value data only, no prices.
- Banked in-house archives are listed in the BNK registry rows in WORKSTREAMS.md
  (BNK-13/17/24 BettingPros library, BNK-18 MoneyPuck, BNK-25 ESPN PBP, and the rest).

## Open questions (genuinely untested, as of Dec 2, 2026)

1. Fox box-score endpoint as a clean archive of final player lines for settlement
   grading and backfill. Yesterday's shootout measured Fox's live score/PBP surface
   only; this archive use was never tested. (A Dec 2 probe of the public scores-page
   segment endpoint with a wrongly extracted key returned 401; that is a probe error,
   not evidence about Fox, whose working route is the Bifrost API above.)
2. (Resolved Dec 2, 2026) ESPN reachability from Cloud Run egress: proven by OPS-41,
   see the ESPN section above.

## Two-ping gate (context)

Live in-play firing requires Fox (first sighting) plus ESPN (confirmation), under the
game-clock-anchored freeze rules in TWO-PING-GATE.md as amended by RUL-20261202.
Gate A arithmetic still needs re-running against Fox/CBS timestamps before any MAK-05
reopening question is live; not decided.
