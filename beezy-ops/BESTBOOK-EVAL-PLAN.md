# BestBook API evaluation plan (prepared Nov 29, 2026; NOT authorized yet)

Status: AUTHORIZED Nov 29, 2026, 9:37 PM CT. Luc subscribed himself and supplied the key in chat, reopening the Nov 17 BestBook stop and the Nov 27 free-data-only rule for this line item. Key stored in Secret Manager as bestbook-api-key (never on disk). Recorder + evaluation lane dispatched the same evening.

## What it would replace or backstop
- ParlayAPI odds capture (credits per poll; dropped LVCLE from its odds board 5 min after kickoff, Nov 29).
- Hand-rolled per-venue book pollers for the witness layer (Kalshi snapshot cadence measured 55.7s median; Novig/ProphetX pollers in the fleet that kept dying Nov 29).
- Cross-venue line matching (theirs is built in; ours is per-lane glue).

## What it does NOT change
- No play-by-play: the MAK-05 Gate A verdict and the NFL sniper closure stand.
- Modeling doctrine: market data stays witness/benchmark/execution only, never a model input.
- The NBA league-feed problem (cdn.nba.com PBP) is a different layer; BestBook does not solve it.

## Head-to-head test (one NBA slate + one NFL slate, run beside our own tapes)
1. Freshness: for identical lines, compare their exchange book_ts and price-change arrival against our Kalshi/Novig/ProphetX tape timestamps. Pass bar: median arrival at least 10s faster than our Kalshi snapshot cadence, no worse on any venue.
2. Correctness: sample 200 matched lines against the venues' own APIs/pages; count mismatched lines or wrong-side prices. Pass bar: zero wrong-side, <1% stale-by->30s.
3. Coverage: share of our currently-captured lines present in their feed, by league and market family (NBA props families matter most). Pass bar: >=95% of game lines, >=90% of Tier-1 prop lines.
4. Liveness honesty: log live:false episodes and resyncs over 48h; a feed that serves stale prices silently fails — their flag must fire when it should (spot-check against venue tapes during an episode).
5. Uptime: socket stability over 48h vs our fleet's Nov 29 record (5 VM reboots are our problem, not theirs; judge disconnect/reconnect behavior only).

## Cost framing
$22/mo flat vs The Odds API $59/$119 (rejected Nov 27) and vs ParlayAPI credit burn (~30 credits for one partial game, Nov 29). Still paid data: requires Luc to reopen the Nov 27 rule for this line item.

## If it passes
Adopt as the witness/execution price layer: live desk anchor checks, staleness measurement, Gambly best-price routing, maker-lane reference prices. Retire the ParlayAPI capture and the redundant book pollers; keep venue-direct capture for Kalshi books (our execution venue) regardless.
