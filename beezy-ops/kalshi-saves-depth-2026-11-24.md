# Kalshi NHL saves (KXNHLSAVE) depth probe — first pass (Nov 24, 2026)

## Verdict

**A real surface, not a listed-but-empty series — with depth at the touch still to be confirmed by the live pass now running.** The series lists a saves market for essentially every starting goalie on every NHL slate (383 events from Sep 29 to Nov 24, 2026; usually 2 markets per game, one per goalie, at a single strike each), the books are two-sided in 89% of pre-game hours with a median spread of about 3–4 cents, and real money trades: a median of ~478 contracts per market on the last four slates, ~42,800 contracts in total across 53 markets. The old "3 markets / 2 events" figure from Nov 16 was a snapshot-timing artifact of the mapping refresh, not the series' actual coverage. What this pass has not yet measured is resting size at the touch in real time — saves markets are only created on game day, a few hours before puck drop, so the live sampler (below) is collecting that through the Nov 25 slate's pre-game windows and reports its final tally on Nov 26.

## What the series actually is

- One binary market per starting goalie per game: "goalie makes over/under X.5 saves" at a single strike (observed strikes 19.5–27.5). There is no ladder of strikes per goalie.
- Markets are created and opened on game day, roughly 3–13 hours before puck drop (Nov 23 slate: created 16:50–00:21 UTC for evening games). Between slates the series shows zero open markets, which is what makes it look empty to a casual check.
- Coverage by slate (events listed): Nov 21: 14 events, Nov 22: 5, Nov 23: 7, Nov 24: 1 (a one-game night). Per-event markets: 2 in 295 of 383 events, 1 in 60 (one goalie unconfirmed or unlisted), a few with more.
- The plural twin series KXNHLSAVES is genuinely dormant: zero events, confirming the earlier record.

## Book quality, from settled-market history (Nov 21–24 slates, 53 markets)

Source: Kalshi's public hourly candlesticks (bid/ask closes) over each market's open-to-puck-drop window, plus settled-market volume/open interest. Candlesticks give prices, not resting size — that is what the live pass adds.

- Two-sided quotes in 418 of 469 pre-game market-hours (89.1%). By slate: Nov 21: 88%, Nov 22: 87%, Nov 23: 93%, Nov 24: 83%.
- Median spread: 4.0c across markets (Nov 23 slate: 3.0c; the two Nov 24 VGK@EDM markets: 1.5c). 39 of 53 markets had a median spread of 5c or less.
- The wide tail is real: 10 of 53 markets ran median spreads of 20c or more. These are concentrated in markets that opened only ~3–4 hours before the game, whose early hours carry unformed quotes (ask near 99c) before the book tightens. Markets with longer lead time settle into the 2–6c band.
- Traded volume: median 478 contracts per market, only 1 of 53 markets with zero volume (it settled as a scalar void — a goalie who did not start). Two markets on the Nov 23 CBJ@NJD game traded over 4,300 contracts each. Open interest tracks volume closely (median ~575 on a recent 100-market page), so positions are held, not just churned.

## Our model's prices vs Kalshi's (Nov 23 slate, 10 goalies at matched lines)

The saves model's game-day snapshot (the SavesMixture projections banked in the NHL paper track) priced the same goalies at the same lines as 10 of the 13 Kalshi markets that day (Gustavsson and Kuemper had no snapshot row; Skinner's Kalshi strike sat one save below the snapshot line and is excluded). Against Kalshi's final pre-game mid:

- The gaps are large in both directions: Kalshi closed ~15pp above the model on Askarov's over, ~11pp above on Sorokin and Ullmark, ~6pp above on Hellebuyck; ~18pp below on Daccord, ~26pp below on Stolarz; within ~3pp on Cooley, Talbot, and Dobes. Median absolute gap ≈ 11pp.
- The sportsbooks in the same snapshot sat within ~1–8pp of the model on these lines. Kalshi's saves prices wander much further from our number than the book market does, which is precisely the surface a probability-first taker wants: our proven probability against a price that is often well off it.
- Two cautions ride with this: the comparison uses hourly candle closes, not a live touch at a decision moment; and goalie-confirmation news moves these markets legitimately and violently (Cossa's market closed at a 0.12 mid against a 0.54 model price — a starter-news repricing, not free money). Any future taking here needs the starter confirmed before the price is trusted.

## The live pass (running)

- Sampler: `~/workspace/kalshi-saves-probe/sampler.py` (AUT-13 pattern: public GETs only, declared Beezy Research user agent, 429 backoff), driven by cron job `kalshi-saves-probe-sampler` every 15 minutes via `~/workspace/kalshi-saves-probe/run.sh`. First chunk banked 2026-11-25T04:01Z (arming run: 0 open markets, as expected overnight).
- Each banked row records best bid/ask, spread, size at the touch, and depth within 3c on both sides, with the AUT-13 classification (HAS_ASK_25 / HAS_ASK_SMALL / BID_ONLY / NO_BOOK). Banking: `gs://concrete-crow-445205-m4-mlb-data/Kalshi/probe_saves/dt=<ET date>/run-<ts>-<id>.jsonl`, create-only, one object per run, each run carrying a summary row so empty-slate runs are auditable.
- Hard stop in code at 2026-11-26T06:00:00Z; one-shot job `kalshi-saves-probe-stop-nov26` fires Thu Nov 26, 2026, 12:10 AM CT, removes the sampler schedule, and reports the final tally (chunks, rows, two-sided share, median spread, touch and 3c depth, classifications) to the main chat.
- Read-only throughout: no orders, no quotes, no authenticated calls; production keys untouched in Secret Manager. Cost: effectively $0 (public API plus a few hundred KB of bucket storage).

## Bottom line for the lane decision

Kalshi saves passes the existence test easily and the book-quality test on historical prices. The two open items before it can be called quotable/takable are (1) resting depth at the touch, which the live pass settles on Nov 26, and (2) a starter-confirmation guard, because the family's prices reprice hard on goalie news. If the live depth comes back anywhere near the traded volumes, our one proven-edge family has a second venue.
