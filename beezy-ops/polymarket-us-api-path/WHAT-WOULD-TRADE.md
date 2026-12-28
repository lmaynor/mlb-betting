# What would actually trade on Polymarket US — admission analysis (OPS-69)

The honest answer today is: **nothing automated, and that is a
structural finding, not a tuning gap.** This file states what the
catalog supports, what our stack has and has not earned there, the
exact evidence that would admit a lane later, and the one live use
that exists in the meantime.

## What the catalog supports today

Verified three ways by OPS-43 (Dec 2, 2026) against the OPS-27
recorder tape (195,826 market-meta rows, Dec 1-3 window; 40-60k
active sports markets in the OPS-27 census):

- **Game markets**: full-game moneyline, spreads, totals for NBA,
  NFL, NHL, CBB (every ladder strike is its own market).
- **Futures**: league/season futures across those sports.
- **Player props: zero.** In every league, in every row. There is no
  SOG market, no rebounds market, no player market of any kind.

## What our stack has — and has not — earned there

- Our two proven edges cannot trade here. The NHL SOG landed
  configuration (RES-51) and the NBA rebounds canary (OPS-42) are
  player-prop lanes; the venue lists no player props. This is the
  Dec 4 catalog verdict and it has not changed.
- Our own-model probability inventory for the OPS-43 window was
  1,398 rows and **all of them were player props**. No own-model
  game-line probability rows existed to join against the 339+ games
  already on tape. Joinable pairs: **0**. The OPS-43 frame (blend
  heavily to market, last pre-tip touch, flat $10, gross PMUS taker
  fee netted) is specified and rerunnable — it runs the day either
  side moves.
- Game-line models have never beaten the market head-on in any
  sport (fleet backtest record). Pricing PMUS game lines off the
  BestBook market panel is excluded as a probability source by
  doctrine. So even where the catalog and a game coincide, we hold
  no earned fair to trade against it.
- Fees are not the blocker: the API taker fee (Θ = 0.0695, ≈ $1.74
  per 100 contracts at p = 0.50) is a hair under Kalshi's. The
  blocker is the absence of a priced edge, not the cost of taking.

## Evidence that would admit a PMUS lane in the future

Any one of these, verified, reopens the question — none is assumed:

1. **Props appear.** A re-run of the OPS-43 census over fresh
   recorder tape shows player-prop market types > 0 in any league
   our models price. The recorder already banks the meta tape this
   census reads; the check is cheap and rerunnable.
2. **A futures edge.** A graded study on banked tape showing our
   fundamental futures fairs beating PMUS futures prices net of the
   gross taker fee, on the OPS-43 frame or its successor.
3. **A game-line model earns rows.** The NBA game-line paper shadow
   (or any successor) emits own-model probabilities that grade
   positive-EV against PMUS game lines on tape. The OPS-43 frame
   reruns mechanically at that point.
4. **Post-Nex catalog change.** The Dec 14, 2026 regime break (Nex;
   US applicability unconfirmed — see API-RECON.md) or any later
   catalog expansion changes what is listed. The census in item 1
   gets a scheduled re-run after Dec 14 for exactly this reason.

Until one of those lands, there is no canary to design: a canary
without an admitted family would be a bankroll parked in front of
unproven prices, which is the failure mode the admission bar exists
to prevent.

## The one live use until then: owner-initiated manual one-offs

Single orders the owner chooses and places himself, outside any
automated lane — the standing example in the record is the UFC
lightweight-championship future, slug
**aachc-ufc-lightw-2026-12-31-champ-jusgae** (Justin Gaethje to hold
the title on Dec 31, 2026). The pattern:

- The owner picks the market and the price; Iggy can fetch the live
  book/BBO and the fee math on request (read-only, no keys needed
  for the book).
- The owner runs the order himself through the one-command submit
  package (SUBMIT-PACKAGE.md — design only in this prep; the working
  pieces, `pm.py preview` and `submit_order.py` in
  ~/workspace/polymarket-us/, are already owner-run today).
- One-off results count toward the mission hurdle only when the
  owner reports the placement, per the standing Luc-placed channel
  rule, and are recorded in ~/workspace/beezy/luc-book-ledger/.

That is the entire live surface: manual, owner-sized, owner-run.
Everything else in this directory is optionality — so that if an
admission event ever lands, the path from evidence to a funded,
keyed, tested lane is days, not a build cycle.
