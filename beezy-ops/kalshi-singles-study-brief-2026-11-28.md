# Kalshi straights price study — rebounds and all relevant systems (Nov 28, 2026)

Owner directive (Luc, Nov 28, 15:16 CT): run the Kalshi singles price
study for "Rebounds and all relevant systems." Read-only. No orders,
no quotes posted, no enablement, no money moved.

## Question

For every model system we operate that maps to a Kalshi single
(non-combo) market: does Kalshi price that market off the sportsbook
close (nothing to earn), off the open (our predicted close is a
fair-value edge), or independently (retail flow we can make against)?

## Systems in scope (every one we actually have)

1. NBA close predictors, all 10 sweep-tested families (rebounds is
   the proven one; the rest are measured too, labeled with their
   sportsbook gate status, because the Kalshi question is different
   from the sportsbook question).
2. The served MOD-02 outcome-model blend, for the families it covers.
3. The NHL saves outcome model (OPS-20 Lane 2), if Kalshi lists
   goalie saves singles.
4. NFL prop close predictors from the sweep, if Kalshi lists NFL
   player prop singles with real books.
Any other system discovered during the census that we operate and
that maps to a listed single: include it and say so.

## Work

1. CENSUS: enumerate Kalshi's single sports markets (NBA/NHL/NFL
   player props and any other singles our systems map to): tickers,
   thresholds, settlement rules, and live liquidity (volume, open
   interest, best bid/ask, spread, depth). Markets that do not exist
   or are empty are recorded as such, per system.
2. RETROSPECTIVE JOIN (immediate read): for recently settled markets
   in scope, pull Kalshi price history (candlesticks/trades) and
   join against our banked sportsbook panels and as-of model outputs:
   sportsbook open, sportsbook close, our predicted close, our
   outcome probability where it exists. Metrics per system: where
   Kalshi's price sat on the open-to-close path (lag ratio), the
   gap between Kalshi's price and our fair value at comparable
   times, and the hypothetical result of (a) taking when the gap
   exceeded Kalshi fees plus a threshold, (b) making at our fair
   value with a stated shade. Fees: use Kalshi's actual published
   fee schedule for these markets, cited.
3. FORWARD CAPTURE: a small poller that snapshots the in-scope
   Kalshi books on an interval through Dec 2, 2026, banked locally,
   so the retrospective read gets a live confirmation. Polling only;
   authenticated reads only if the public endpoints cannot return
   the book; absolutely no order endpoints.
3b. PAPER QUOTING (added Nov 28, 16:03 CT, owner's "do it all"):
   on top of the forward capture, simulate resting maker quotes on
   in-scope singles: post (on paper) 1c inside the touch on books
   with spreads >= 5c, priced from our fair value (predicted close
   for close-predictor systems, outcome probability for outcome
   systems), in the pregame window only. Grade every paper quote:
   would it have filled (did the market trade at or through our
   price, and did the queue ahead plausibly clear), and the
   post-fill markout (where the price sat 15 and 60 minutes after
   the hypothetical fill, and at settlement). Report fill rate,
   markout distribution, and net-of-fees paper P&L per system.
   This is the evidence that settles whether resting quotes on
   single props make or bleed. Paper only: nothing is posted.
4. VERDICT MEMO: per system — market exists?, liquidity real?,
   price relationship (mirrors close / lags toward open /
   independent), estimated edge net of fees for taking and for
   making, and a recommendation (candidate for a maker shadow /
   dead / needs more data). Plain language first.

## Neon review amendments (RUL-20261128-kalshi-singles-review, Nov 28,
## verbatim at ~/workspace/beezy/argon-rulings/
## RUL-20261128-kalshi-singles-review-verbatim.md) — BINDING on this study

N1. The lag ratio is DEMOTED to a descriptive statistic. The primary
    retrospective metric is SYNCHRONIZED EXECUTABLE EDGE: at matched
    timestamps, our repriced fair value vs Kalshi's live top-of-book
    bid/ask (size-weighted) and the concurrent sharp sportsbook line.
    Grade executable EV vs the sharp sportsbook close and BBO
    lead/lag. Never grade on midpoint or last-trade prices.
N2. Paper quoting runs TWO separate books with separate grades:
    (a) edge-only resting (post only where the model has net positive
    EV) and (b) two-sided spread capture. A fill counts under BOTH
    the trade-through rule AND a pessimistic touch-fill rule (fill
    whenever the opposing Kalshi quote or the sharp sportsbook fair
    crosses our posted price). Markout is graded against the sharp
    sportsbook de-vigged fair at +5m, +15m, +60m, and the close, net
    of fees. The simulator is a rejection filter: a loss here kills;
    a win here does not by itself approve live quoting.
N3. Settlement and conversion audit BEFORE grading: confirm the
    KXNBAREB (and each in-scope series) DNP / 0-minute resolution
    rule from Kalshi's own rulebook; backtest the main-line to
    integer-threshold conversion on historical box scores and report
    its calibration error in cents. Questionable/Doubtful players
    (and teammates of questionable high-usage starters) are excluded
    from paper quoting unless DNP probability is modeled.
N4. Horizon: Dec 2 is census + pipeline verification + early kill
    checks ONLY. Results are not final, and no pilot is proposed as
    final, until the 14-day Rebounds sportsbook shadow passes AND
    forward paper quoting reaches >= 10 slates or >= 100 simulated
    fills across distinct games.
N5. Kill gates (any one kills the route): mean paper markout
    < +0.5c net vs sharp close (below +1.5c = presumptive kill);
    synchronized BBO shows Kalshi tracking or leading the sharps;
    threshold-conversion error + DNP risk consuming > ~1.5c of the
    ~2.3c net edge budget; census capacity too small to justify the
    stack; the upstream sportsbook shadow failing.
N6. Forward capture should stream (WebSocket book + trades) rather
    than poll where the Kalshi API allows, so cancel latency and
    trade sequencing are measurable; if polling is used, the interval
    is recorded as a stated limitation on every fill grade.

## Constraints

- Standalone workspace: ~/workspace/beezy/kalshi-singles-study/.
  Do NOT work in ~/workspace/mlb-betting-modeling (another build is
  active there); read its artifacts read-only where needed.
- Kalshi market data via the public API with the declared agent
  User-Agent (Beezy Research (beezy.fyi; research@beezy.fyi)).
- Nothing goes live. A positive verdict is a candidate for the
  owner's separate decision, under the own-account pattern (shadow
  first, then explicit enablement).
