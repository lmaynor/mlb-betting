# Feed Shootout Memo — Nov 30, 2026 (games of Nov 30 US / Dec 1 UTC)

**Verdict, NBA: the league CDN is not a usable gain for the in-play executor from this deployment — it is not reachable at all.** cdn.nba.com answered 0 of 290 attempts across the whole night (every attempt timed out through the egress proxy; the standing league poller has recorded Akamai 403 from this egress since Nov 29). Latency is moot where access is zero: any CDN path would have to run from a different egress (e.g., the home-PC poller architecture), and that path was not measurable tonight. What was measured, freshly and at 3s polling: ESPN's own publication delay (median ~41s all plays, ~44s on scoring plays) and the Kalshi stale window — for the median scoring play, Kalshi's touch had already repriced ~32 seconds *before* ESPN showed the play. ESPN-speed state arrives after the trade is gone on ~89% of scoring plays.

**Verdict, NHL: api-web.nhle.com lost to ESPN tonight, badly, on goals.** Its cache header is real (max-age=19 on the live PBP endpoint), but the origin payload backfilled in batches — whole chunks of plays (in one case an entire period's opening) first appeared at a single instant, 7–45 minutes after ESPN's payload reflected the same goals. On the 10 goals across 3 games, ESPN's payload reflected the goal earlier in 8, by a median of ~7 minutes on the score-state measure. Small sample, one night — but the direction is the opposite of the research hypothesis, and the mechanism (payload batching, fresh cache headers) is directly visible in the raw logs.

## Method

- NBA: ESPN summary polled every 3s for LAL@HOU, BOS@DAL, SAS@MIL, NOP@SAC (the executor's own endpoint and UA convention). NBA CDN scoreboard retried every 60s all night with the declared UA; PBP polling was wired to start automatically if the scoreboard ever answered. It never did.
- Kalshi windows: our own fastml book tape for the same four games. A reprice = first ≥1c move in the yes-mid of either market of the game after the play (play time = ESPN's own event wallclock). Window at ESPN appearance = reprice time − ESPN first-appearance time.
- NHL: api-web PBP polled every 20s (respecting its max-age=19) and ESPN summary every 5s for PHI@TOR, CHI@WPG, MTL@UTA. Goals matched across feeds on game + period + game clock + resulting score; a second, type-independent measure ("score-state arrival") compared the api-web goal row against the first ESPN play of any type carrying the post-goal running score.
- Raw poll and event logs are in `raw/`; the analysis is `analyze.py` → `analysis.json`. Everything is re-checkable from those files.

## NBA numbers

- ESPN publication delay (first appearance − ESPN event wallclock), 4 games, 3s polls:
  - All plays: n=1,834, median **40.9s**, p90 79.4s. Per-game medians 38.7–41.6s.
  - Scoring plays: n=454, median **44.0s**, p90 71.2s. (Tonight's fresh measurement lands on the program's existing ~40s median baseline.)
- NBA CDN: **290 attempts, 0 succeeded** (all read timeouts at 20–31s; the same egress drew Akamai 403s on Nov 29–30 per the standing poller). No CDN first-appearance delta exists to report.
- Kalshi stale window, 405 scoring plays scored (47 excluded tape-dark/tail, 12 in reboot windows, 2 censored with no ≥1c reprice in 180s):
  - Play → Kalshi reprice: median **8.5s**, p90 46.9s.
  - Window left when ESPN first showed the play: median **−31.8s** (already gone), p90 +2.5s.
  - **89.4%** of scoring plays had already repriced before ESPN showed them; **9.6%** left ≥3s of stale window; **5.9%** left ≥10s.
  - Arithmetic bound only (not a measurement): had a feed been 15s faster than ESPN, the ≥3s share rises to 19.8%; 25s faster, to 29.9%. Even a perfect feed at the research's reported CDN speed would leave the large majority of scoring plays already repriced, because Kalshi reprices a median 8.5s after the play itself.

## NHL numbers

- Cache, measured on the live PBP endpoint itself: `cache-control: no-transform, max-age=19, s-maxage=19` on 426 of 427 successful responses (one max-age=18). The `Age` header on responses: median 9s, p90 12s, max 18s (n=400). The 19s cache floor is real — and was not the binding constraint tonight.
- Goal plays: api-web published all 10 goals across the 3 games; ESPN's summary published only 4 goal-typed plays all night. The 3 goal plays matchable on both sides went to ESPN by **410.7s, 1,684.3s, and 2,681.8s** (the last is gap-adjacent, see caveats; a 4th pair, off by 1s of game clock, shows −1,679.1s on the score-state measure).
- Score-state arrival (all 10 goals): median delta (ESPN − api-web) **−428.8s**; api-web earlier on 2 goals (+76.9s, +84.5s, both CHI@WPG), ESPN earlier on 8, by 86s to 2,682s.
- Batching evidence: at PHI@TOR, two 2nd-period goals 13 game-minutes apart share one first-appearance instant (02:18:50Z), and every 3rd-period play — period start included — first appeared at a single instant (03:07:10Z), while the poller was polling every 20s and the responses' Age headers stayed in single digits/low teens. The CDN cache was fresh; the origin payload was stale.

## Caveats

- The VM rebooted three times during the run (~01:33Z, ~03:24Z, ~05:28Z). Pollers and the Kalshi tape poller were relaunched each time (gaps of ~1.5–3.5 min). Events whose play time falls inside reboot windows are excluded from the NBA headline stats (44 delay events, 12 window events); poller restarts re-logged play history, so all first-appearances are computed as the minimum over duplicates in `analyze.py`. One NHL goal's api-web first-seen fell in a re-seed window and is flagged gap-adjacent above.
- NOP@SAC's final ~97 seconds of plays were lost to the 05:28Z reboot; immaterial to the medians (n=405 windows).
- NHL n is small: 3 games, 10 goals, one night. The batching behavior is a tonight-measurement, not a universal property of api-web; it is strong enough to block any assumption that api-web beats ESPN for goals without a re-test.
- ESPN's NBA wallclock is ESPN's own event timestamp; publication delay is measured against it, the same convention as the program's existing ~40s baseline.
- Pollers were fleet-registered (`feed-shootout-nba`, `feed-shootout-nhl`, hard stop 2026-12-01T06:00:00Z). The Kalshi fastml poller (shared infrastructure) was relaunched via its own flock supervisor after the first reboot when the fleet checker had not yet caught it; its tape gap is ~01:33:08–01:36:04Z.

## Files

- `raw/nba_polls.jsonl`, `raw/nba_events.jsonl`, `raw/nba_cdn_attempts.jsonl` — NBA poll log, ESPN first-appearances, CDN attempts.
- `raw/nhl_polls.jsonl`, `raw/nhl_events.jsonl` — NHL poll log (with every cache/Age header) and first-appearances.
- `shootout_nba.py`, `shootout_nhl.py`, `analyze.py`, `analysis.json` — pollers and analysis.
