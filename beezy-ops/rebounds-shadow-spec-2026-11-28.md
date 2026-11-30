# Stage 2 paper shadow — NBA Rebounds, STACK+E rule (approved Nov 28, 2026)

Owner decision (Luc, Nov 28, 15:12 CT): start the 14-day Stage 2 paper
shadow with the STACK+E variant ("most bets").

## The rule (frozen from the improvement build, commit 0301ba9)

STACK+E = Change A consensus-at-open features + Change B line-move
pairs (min3_direct_1 training) + Change E side-aware thresholds
(Over fires at >= 0.75pp predicted gap, Under at >= 2.00pp, 8pp
ceiling), on the clean as-of-open pipeline. Fold 2 read: 204 bets,
6.05/wk, EV-at-close +5.54% [CI lo +3.28%], prob CLV +2.01pp, ROI
+28.04%. No retuning during the shadow. Any change ends the shadow
and starts a new one.

## Design

- Paper only. No orders, no stakes, no serving changes.
- Daily-lag operation: each morning, ingest the previous day's
  BettingPros daily files through the library pipeline; reconstruct
  the day's opening quotes; run the frozen STACK+E model; log every
  fire (player, game, book, line, side, opening price, predicted
  close, gap); grade against the same day's closing panel and the
  official outcomes when they land.
- Live unparsed-injury veto (from RUL-20261128): a fire is voided in
  the log (marked, not deleted) if injury news published before tip
  but after the open was not in the parsed features. Manual review of
  the day's fires against the official report covers this at shadow
  scale.
- Grading bars: the forward-shadow column of the RUL-20261128
  7-layer table, applied cumulatively; report the running grid, not
  just the headline. Minimum read at day 14 (Dec 12, 2026); an early
  read is allowed only if the fire count passes 50 before then.
- Daily output: one line per day in the shadow log (date, fires,
  graded, running EV-at-close with CI, running prob CLV, running
  ROI) plus a per-fire CSV. A short chat summary goes to Luc when a
  day grades, in the beezy side chat, plain language.
- Start: tonight's slate (Nov 28, 2026 games) is shadow day 1; first
  graded report lands the morning of Nov 29.
- Kalshi mapping (added Nov 28, 16:03 CT, owner's "do it all"): for
  every shadow fire, also record the nearest Kalshi KXNBAREB single
  (threshold closest to the sportsbook line), Kalshi's bid/ask at
  fire time from the study's forward capture, our probability
  repriced at the Kalshi threshold, and the mapped contract's
  outcome. The daily grading reports the Kalshi-mapped result
  alongside the sportsbook result: same fires, Kalshi prices. This
  answers whether the edge survives the venue change before any
  pilot is proposed. Mapping is read-only; if no Kalshi market
  exists for a fire's player, the fire is logged as unmapped with
  that fact, never forced.

---

## AMENDMENT — Dec 12 decision read: side split required (owner decision, Nov 29, 2026)

The Dec 12/13 decision read MUST report the shadow's results split by side (overs taken vs unders taken), in addition to the pooled read: bets, EV-at-close, and prob CLV per side, with the pooled figures unchanged as the headline gate numbers. The protocol, fire rule, and gate bars are NOT changed; this is a read requirement only.

Reason: the Matt Downs mining memo (matt-downs-research-mining-2026-11-29.md) measured a structural over tax on NBA props, and our own BettingPros bank cross-check CONFIRMED it for rebounds specifically (95,805 player-games, 2021-2026: overs priced at 49.64% mean no-vig, realized 47.85%, a ~1.79-point tax, positive every season). Combined with the Nov 29 fundamental-rebounds build's conclusion (the edge reads as market microstructure, not model insight), the read must be able to distinguish "the model sees something" from "the shadow is harvesting the over tax." If the edge concentrates on one side, the live design (incl. the Kalshi prop singles desk) must be built for that reality.
