# AUT-13 — Kalshi liquidity probe: plan and readout frame (Nov 22, 2026)

Step 1 of RUL-20261122-ownbettor-design (adopted by Luc Nov 22, 2026, 12:37 CT).
Registry: AUT-13 kalshi-liquidity-probe. Code: PR #359 (open, unmerged),
worktree ~/workspace/mlb-betting-kalshi-probe, package ev/kalshi_probe/.

## Why this exists

The old paper bettor (AUT-10) recorded 0 fills in 589 signals, mostly
REJ_NO_BOOK — it looked for resting books through a mapping layer and found
none. Before any exchange-first rebuild, this probe measures the thing
directly: in the hours before real NBA games, how much executable size is
actually sitting on Kalshi's books, family by family?

## Design

- Read-only. Public Kalshi API only, user agent "Beezy Research
  (beezy.fyi; research@beezy.fyi)". No orders, no RFQs, no authenticated
  calls.
- Every 15 minutes (Cloud Run job `kalshi-liquidity-probe`, scheduler
  `kalshi-liquidity-probe-15m`), discover open markets in six series whose
  start falls in the T-4h to T-15m pre-game window; fetch each market's
  book; record one row per contract: ticker, family, event, scheduled
  start, sample time, best bid/ask, ask size in contracts and dollars,
  spread, fee fields, source=BOOK, classification.
- Classifications: HAS_ASK_25 (best ask carries at least $25 of size),
  HAS_ASK_SMALL (an ask exists below $25), BID_ONLY, NO_BOOK (no ask).
  The YES ask is derived as 1 − best NO bid, Kalshi's book convention.
- Banking: create-only JSONL, one object per run, never overwritten:
  gs://concrete-crow-445205-m4-mlb-data/Kalshi/probe/dt=<ET date>/run-<ts>-<id>.jsonl

## Families

Probe: KXNBAPTS (NBA points), KXNBAREB (rebounds), KXNBA3PT (threes),
KXNBAGAME (game moneyline), KXNBASPREAD (game spread), KXNBATOTAL (game
total). Cut by the ruling, not probed: NHL shots on goal (no Kalshi series
exists), NHL saves (listed too thinly to bet into).

## The admission bar (from the ruling)

1. Existence: the series lists game-day contracts on at least 50% of
   scheduled games across the 2-day sample.
2. Executable liquidity: at least 50% of sampled contracts show a live
   resting ask or an RFQ quote with at least $25 of size, sampled inside
   the real pre-game window on both days.
3. Spread/fee viability: observed median spread plus the Kalshi fee load
   must leave the family's model edge positive after fees. The probe
   records spreads and fee fields; the edge comparison is made at readout
   (Iggy/Luc), not in the probe.
4. Decision-time pricing coverage: recorded only in this step; no pricing
   is built.

## Schedule and stop condition

- Armed Nov 22, 2026 ~12:44 CT. Covers the Nov 22 and Nov 23, 2026 NBA
  slates (games already in window today were caught by the first runs).
- HARD STOP in code: `HARD_STOP_UTC = 2026-11-24T08:00:00Z` in
  ev/kalshi_probe/sampler.py (test-covered). At or after that instant
  every firing exits 0 with no API calls. A one-shot stop job pauses the
  GCP scheduler on Nov 24. This is a bounded run, not a standing job.
- Readout: after the Nov 23 slate's windows close (early Nov 24), in time
  for the Dec 2 redesign checkpoint. Only families passing the bar earn
  rebuild Steps 2–4; if none pass, the Kalshi prop bettor is not rebuilt
  and effort pivots per the ruling.

## RFQ answer (Kalshi docs, checked Nov 22)

Creating an RFQ does not execute a trade: Kalshi's guide calls it
pre-execution communication; execution requires the requester to accept a
quote and the maker to confirm, and an unaccepted RFQ can be cancelled or
left to expire (auto-close about 3 hours after creation, quotes
cancelled). RFQs are available on any market, so single-leg NBA props are
covered. Two qualifications: creation is authenticated
(POST /communications/rfqs with signed headers), so it cannot be probed
anonymously, and makers price every RFQ they receive — many unaccepted
RFQs raise the creator's write-budget token cost, so inquiry is
non-binding but not consequence-free. Whether funds are reserved at
creation is ambiguous in the docs (insufficient_balance is listed among
RFQ errors without a stage). Sources: docs.kalshi.com/getting_started/rfqs
and the communications API reference (create/delete/accept RFQ).

## First evidence (Nov 22, arming day)

- Out-of-window snapshot at ~T-5h (arming proof, in_window=false): 1,511
  contracts — 729 HAS_ASK_25, 377 HAS_ASK_SMALL, 405 NO_BOOK, 0 BID_ONLY.
- First scheduled in-window run (19:31Z, Detroit at Atlanta): 218
  contracts, 217 with an ask (153 HAS_ASK_25, 64 HAS_ASK_SMALL, 1
  NO_BOOK).
- Caution for the readout: these early books are far fuller than the
  Nov 20–21 REJ_NO_BOOK record implied. Either liquidity genuinely
  arrives by game day (the old bettor judged stale morning snapshots), or
  the old book check was broken. The two-day in-window dataset, not the
  arming snapshot, is the evidence the bar is judged on.
- fee_multiplier was null/absent in every live market payload checked;
  rows also carry Kalshi's own yes_ask_dollars / yes_bid_dollars strings
  for cross-checking.
