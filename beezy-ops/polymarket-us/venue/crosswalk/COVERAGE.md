# Polymarket US <-> Kalshi crosswalk coverage

Window (ET dates): 2026-11-30, 2026-12-01
Built: 2026-12-01T03:12:55.513791+00:00

- NBA: 12 of 15 Kalshi game events have a Polymarket US counterpart; 12 of 12 PMUS game events (with a moneyline) matched.
- NFL: 1 of 1 Kalshi game events have a Polymarket US counterpart; 1 of 1 PMUS game events (with a moneyline) matched.
- NHL: 12 of 15 Kalshi game events have a Polymarket US counterpart; 12 of 12 PMUS game events (with a moneyline) matched.
- CBB: 41 of 68 Kalshi game events have a Polymarket US counterpart; 41 of 57 PMUS game events (with a moneyline) matched.

Ambiguous (blocked, listed in the JSON): 0
PMUS game events without a moneyline market: 0
PMUS date-inconsistent (slug vs ET start): 0
Kalshi tickers unparseable: 3

## Caveats (read before quoting the numbers)

- The six unmatched Nov 30 NBA/NHL Kalshi events (OKC-BKN, WAS-CHA,
  DEN-DET, CBJ-PIT, CAR-NYR, OTT-NSH) are a build-timing artifact,
  not a venue gap: this crosswalk was built after those games
  ended, and Polymarket US delists settled markets from its active
  catalog, so the recorder's post-game discovery no longer carried
  them. A pre-tip catalog snapshot from the same evening does list
  them (e.g. aec-nba-okc-bkn-2026-11-30). All Dec 1 (tomorrow)
  events were still listed at build time: NBA coverage for Dec 1
  is 8 of 8, NHL 12 of 13 before the SJ/NJ alias fix, 13 of 13
  after (see below).
- Venue data inconsistency, worked around by alias: Polymarket US's
  slug for the Dec 1 Sharks-Devils game is aec-nhl-sj-nj (Kalshi's
  codes) while its own market sides abbreviate the teams SJS/NJD.
  The crosswalk's alias table maps SJS->SJ and NJD->NJ; the
  recorder tape carries the sides' forms, so tape consumers must
  normalize too.
- CBB is exact-code-only tonight: the venues use systematically
  different school codes (PMUS hofst/stmry/chist/evans vs Kalshi
  HOF/SMC/CHS/EVAN). 41 of 68 matched on exact codes; the
  near-miss lists in the JSON are the audit trail for a future
  alias pass. True CBB overlap is higher than 41/68; we report
  only what matched conservatively.
- Kalshi lists far more CBB games than Polymarket US carries in
  this window (68 vs 57 events), so sub-100% Kalshi-side coverage
  is partly catalog breadth, not matching failure.
