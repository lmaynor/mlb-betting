# BAL@HOU paper signal backfill — Sun Nov 29, 2026

The owner's requested worked test: the live sniper's paper signal layer
run over the recorded tape of Baltimore at Houston, from kickoff to the
live edge (game still in the second half at run time; the two open
positions are being finished by the live runner and settle with the
game). Paper only. No orders were placed or could be placed by this
layer.

**Machinery.** Fairs come from the committed `nfl/live_sniper` code
(branch `feat/live-nfl-sniper`, HEAD cf2d46f), unmodified: the
fundamental preview (EPA team strength, injury-adjusted; Houston win
probability 0.5064, a coin flip) edited play by play by the market-free
state model. Tape: the measurement lane's `kalshi_snapshots.jsonl`,
`kalshi_books.jsonl`, `espn_events.jsonl`, `espn_scoreboard.jsonl`.
Moneyline markets only (see limits below). Every signal below is also
in `signals.jsonl` with `backfill: true`.

**The setup.** The model and the market disagreed about this game from
the start. Our preview priced it even; Kalshi priced Baltimore at
27/28c (Houston ~72c). Under the stock framing, Baltimore was cheap
against our valuation before a snap was played, and the VALUE class
carried that view into the live window.

## Signals in time order (all times CT)

Mirror note: Baltimore YES and Houston NO are the same economic view
on two tickers. The layer holds one position per market, so both
fired; P&L is stated per contract on each ticker.

| Time | Situation | Class | Signal | Price | Fair | Gap | Depth at touch | Paper P&L |
|---|---|---|---|---|---|---|---|---|
| 12:03:53 | Q1 15:00, 0-0, right after kickoff | VALUE | BUY Baltimore YES | 0.28 | 0.494 | +21.4c | $25,093 | open |
| 12:03:53 | Q1 15:00, 0-0 | VALUE | BUY Houston NO | 0.28 | 0.494 | +21.4c | $5,480 | open |
| 12:53:52 | Q2 13:17, BAL 7 @ HOU 3 | VALUE | SELL Baltimore YES | 0.62 | 0.606 | -1.5c | $36,606 | **+34.0c** |
| 12:53:52 | Q2 13:17, BAL 7 @ HOU 3 | VALUE | SELL Houston NO | 0.62 | 0.606 | -1.5c | $56,482 | **+34.0c** |
| 12:57:35 | Q2 11:39, BAL 7 @ HOU 3 | VALUE | BUY Baltimore YES | 0.54 | 0.612 | +7.2c | $51,541 | open |
| 12:57:35 | Q2 11:39, BAL 7 @ HOU 3 | VALUE | BUY Houston NO | 0.54 | 0.612 | +7.2c | $25,337 | open |
| 13:46:36 | Q3 15:00, BAL 13 @ HOU 6 | VALUE | SELL Baltimore YES | 0.76 | 0.751 | -0.9c | $0 (note 1) | **+22.0c** |
| 13:46:36 | Q3 15:00, BAL 13 @ HOU 6 | VALUE | SELL Houston NO | 0.76 | 0.751 | -0.9c | $0 (note 1) | **+22.0c** |
| 13:47:17 | Q3 14:44, BAL 19 @ HOU 6, Zay Flowers 75-yd TD | EVENT | BUY Baltimore YES | 0.76 | 0.887 | +12.7c | $77,197 | open |
| 13:47:17 | Q3 14:44, BAL 19 @ HOU 6 | EVENT | BUY Houston NO | 0.76 | 0.887 | +12.7c | $54,499 | open |

**Closed paper P&L so far:** +34.0c and +22.0c per contract on each
ticker, +112c summed across the four closed positions (two economic
round trips of +56c per contract if the mirror view is counted once).
Still open: the EVENT pair bought at 0.76 against a fair of 0.887.

**EVENT class accounting.** Six verified events were graded at
T_event + 2.7s (Houston FG 12:09, Baltimore TD 12:25, Baltimore FG
12:58, Houston FG 13:09, Baltimore FG 13:22, Baltimore TD 13:47; the
poller re-printed two early plays at 12:33 and those duplicates are
deduped by play_id). Five produced no signal: a position in that
market was already open each time, and the layer never adds to an open
position. The sixth, the Flowers touchdown, fired cleanly. The book
sat at 75/76 from before the touchdown through at least 85 seconds
after our feed printed it, while the fair jumped to about 89. Because
the book never changed, no fresh print landed inside the grading
window; the grade used the last print at the latency point (7.3s old),
recorded as `grade_basis: last_print_at_latency_point` in the signal
log.

**Injuries.** No tracked starter (either quarterback, either team's
top rusher or receiver) changed status on the ESPN summary injury
blobs all game, so the injury guard never froze this game. The blob
churn that did occur involved non-starters, which the tape cannot
reliably attribute (Gate A's caveat), and v1 prices no defensive
deltas.

## Which class did the work

VALUE did nearly all of it, and it did so in the owner's stock sense
rather than the sniper sense: the engine of the day was a standing
disagreement between our fundamental valuation and the market's price,
present at kickoff (Baltimore at 28c against a 49c fair) and reappearing
on a second-quarter dip (54c against 61c), with both round trips
closing profitably on paper when the market price ground up to our
fair. EVENT, the actual snipe class, fired exactly once, on the one
moment the market genuinely failed to reprice a score for over a
minute, and it could only fire because the VALUE positions had closed
about 40 seconds earlier and freed the markets. One game proves the
mechanics, not the model: the fair is EPA-only and market-free by
design, the market may have known things the preview did not, and
Baltimore happening to win is one draw. What this backfill does
establish is that the signal layer runs end to end on the committed
model, that Kalshi's in-play book can sit still through a touchdown at
real depth ($77k at the stale touch), and that the two classes catch
different things and will be graded separately for exactly that reason.

## Limits and caveats

1. Exit depth on the 13:46 sells recorded $0: the latest order-book
   print held no resting size at the exact exit level, although the
   snapshot bid was 0.76. Treat the exit price as the quoted bid and
   its fillable size as unconfirmed.
2. Touchdown fairs at the event print use the feed's pre-PAT score
   (the Flowers TD graded at 19-6, not 20-6), a small conservative
   bias of roughly one point of scoreboard state on TD events.
3. Moneyline markets only. The state model also produces spread and
   total fairs, but the tape's order-book file covers moneylines only,
   so no depth at touch (a required signal field) exists for spread or
   total markets.
4. Two whitelist classes could not fire: the tape carries no 4th-down
   or explosive-play events at all (the ESPN poller emits only scores,
   turnover candidates, and injury blobs; the ParlayAPI capture is
   match-state frames without play detail).
5. Verified turnovers only: "Fumble Recovery (Own)" and other
   candidate noise are excluded. Both of this game's candidates were
   own-recoveries. Note also that the committed v1 detector path is
   the scoreboard (core) state model, whose fair has no possession
   feature, so a turnover moves this fair only through the clock.
6. Overtime would produce no fairs (the scoreboard fair helper covers
   regulation quarters only).
