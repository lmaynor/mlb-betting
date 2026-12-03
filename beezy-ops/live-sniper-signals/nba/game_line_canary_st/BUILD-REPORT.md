# OPS-26 — NBA spreads-and-totals game-line canary — BUILD REPORT

Built Nov 30, 2026 (Dec 1, ~02:35Z) on the owner's direction
("Spread and totals?"), extending the OPS-25 moneyline canary
(`../game_line_canary/`) to the Kalshi NBA spread (KXNBASPREAD)
and total (KXNBATOTAL) series. **SHIPPED LOCKED. Nothing was
submitted. The moneyline canary, its process, its LIVE.LOCK, and
its files were not touched.**

## What was built

`game_line_canary_st/` — a sibling package mirroring the moneyline
canary's architecture, caps, and gate check-for-check:

- `config.py` — own state/audit/log paths, own triple lock
  (`STC_EXEC_LIVE=1` + `KALSHI_PROD_QUOTES_ARMED=1` + `LIVE.LOCK`
  absent), KILL file, hard stop **2026-12-01T06:00:00Z**, caps
  identical to OPS-25 ($5/market, 3 entries/night, $15/night,
  −$10 night halt, quarter Kelly, ≤50% of touch, refuse-not-trim),
  frozen bankroll read from the same $302.47 canary bankroll file.
- `distfit.py` + `panel.py` — the fair construction (below).
- `gate.py` — the moneyline verification gate mirrored exactly:
  panel K≥4 books / ≥3 tier books, IQR dispersion ≤4.0c, steam
  abort ≥2.0c over the 60s-prior snapshot, synchronous REST
  recheck (quote age ≤3s, ask drift ≤1.0c, spread ≤4.0c, depth
  ≥$10), 5-minute pre-tip cutoff, edge floor
  p_panel − ask − exact fee ≥ +2.5c. A strike the panel cannot
  price aborts as `ABORT_PANEL`; the gate never guesses.
- `sizing.py` — fee-exact quarter-Kelly mechanics mirrored from
  the moneyline lane (Kalshi taker fee from the combined client).
- `_reuse.py` — the moneyline lane's `venue.py` (production Kalshi
  client, submit/reconcile) and `auditlog.py` loaded by file path
  and bound to THIS package's config, so the reused submit path
  enforces this lane's locks, caps, audit, and state files.
- `canary_st.py` — driver (scan / watch / live / reconcile),
  ESPN schedule + Kalshi market discovery (strike from the
  authoritative `floor_strike`), v2 books-tape touches, per-game
  coverage report appended to the audit every pass.
- `run_game_line_canary_st.sh` — flock watch launcher (dry scans
  only; it cannot submit).
- `LIVE.LOCK` — present. The package ships locked.

One structural note for the owner read: the reused venue's
`submit_entry` demands a fully flat account at entry. The two
canary lanes share one Kalshi account, so an open moneyline-canary
position would block a spreads/totals submit (and vice versa).
Conservative by construction; flagged here, not changed.

## Fair construction and the interpolation method

Panel conventions are the panel-fair service's: POWER devig
(reused from the props desk's `verification.py`, never
re-implemented), overround >7.5% rungs dropped, Kalshi excluded
from the panel, tier-weighted median across books (Tier 1/2:
Kalshi-class weight 2.0 for pin/px/polymarket, 1.0 for fd/dk),
dispersion read as the all-books IQR.

The fair at a Kalshi strike comes from a per-book fitted line
distribution, not from nearest-line lookup:

1. Each book's full alt ladder becomes points (threshold, p) with
   p the POWER-devigged P(event beyond threshold). Totals:
   threshold = line, p = P(over). Spreads: threshold = −line in
   team perspective, p = P(team's margin > threshold).
2. Per book, fit a Normal(μ, σ): least squares of Φ⁻¹(p) on
   threshold over usable rungs (p in [0.02, 0.98], deduped,
   spanning ≥1.0), σ = −1/slope, μ = intercept·σ. A fitted σ
   outside the sanity band (spread 6–25, total 8–35) or a
   degenerate ladder falls back to a single-point fit at the
   game-median fitted σ (else the league default: spread 13.5,
   total 20.0).
3. A book prices Kalshi strike K only if K lies within its fitted
   ladder's threshold range extended by 1.0σ; the fair is
   Φ((μ−K)/σ). If no fitted book prices the strike, the panel
   fair is None and the gate refuses (`ABORT_PANEL`).

This is what answers the fair service's Nov 30 replay finding
(only 145 of 1,620 panel total lines resolved to a Kalshi strike
by exact match): the fitted distribution prices every strike in
the ladder's neighborhood, and coverage is measured, not assumed.

## Verification

- **Unit tests: 27/27 passing** (`tests/test_canary_st.py`):
  lock truth table (incl. the moneyline lane's env NOT arming
  this lane) + shipped LIVE.LOCK present, hard stop, reuse
  binding (the loaded venue's config IS this package's config;
  `submit_entry` refuses under the shipped lock before any
  network), distribution fit (exact recovery of known Normals
  for spread and total, single-point fallback, degenerate-ladder
  fallback, monotonic fair, strike-coverage predicate, spread
  threshold convention), panel (pairing, overround drop, Kalshi
  exclusion, tier-weighted median vs all-books median, archive
  merge + age floor), sizing (exact fee, Kelly happy path,
  REFUSED_CAP_5 / REFUSED_SLATE_STAKE / NO_EDGE), and the gate:
  verified pass plus every abort path.
- **Read-only reconcile smoke (live account, ~01:52Z): PASSED.**
  `ok: true`, balance **$302.4684**, zero positions, zero resting
  orders. The armed moneyline canary had taken no position; the
  account was flat and nothing was disturbed.

## Dry scans and coverage (Dec 1, 2026)

Eligible tonight: NOP@SAC only (tips 03:00Z, before the hard
stop). Tomorrow's (Dec 1 ET) slate is discovered and
coverage-reported but gate-ineligible (tips after the hard stop).

**Scan 1 (~01:50Z)** exposed a real blind spot: the BestBook
witness tape had rolled at 01:42:22Z and emits change-only rows,
so the young live segment held **zero** NOPSAC spread rows (vs
322 total rows). Coverage read spread 0/33, total 28/29 priced
but from a single book; funnel ABORT_PANEL ×34,
ABORT_PANEL_BOOKS ×28; rows_used 37. The panel builder was fixed
to merge the newest rolled segment by row timestamp under the
witness's 4h row-age floor (unit-tested); the moneyline canary's
builder reads the live file only and shares this exposure in
principle (moneylines requote more often).

**Scan 2 (~02:13Z, with the merge)** — rows_used 5,561:

| game | spread priced | total priced |
|---|---|---|
| NOPSAC (tonight) | 33/33 (100%) | 29/29 (100%) |
| ATLMIA | 33/33 | 29/29 |
| INDCLE | 33/33 | 29/29 |
| LACPHX | 33/33 | 29/29 |
| MEMPHI | 33/33 | 29/29 |
| NYKCHI | 33/33 | 29/29 |
| UTAGSW | 33/33 | 29/29 |
| MINPOR | 0/33 | 0/29 |

MINPOR had no BestBook spread/total rows in either segment
(witness board gap; coverage-only game, gate-ineligible anyway).
Fit sanity on NOPSAC: 23-book spread panel, team μ ≈ −0.4 with
σ ≈ 12.1 (game-median σ_ref 12.45); totals μ ≈ 231.0–231.9,
σ ≈ 16.4–18.4 across books — on the books' main lines.

**Funnel, scan 2 (62 eligible NOPSAC markets): ABORT_ASK_DRIFT
×61, ABORT_KALSHI_BOOK ×1. Zero verified candidates.** All 61
drift aborts are the same measured cause as the moneyline lane's
tonight: the v2 Kalshi books tape carries **no NOPSAC
spread/total touch rows at all** (it carries them for other
games), so there is no tape touch to anchor the recheck. The one
remaining market (SAC wins-by-27+, a deep tail strike) had an
empty REST book at recheck time.

**Price check behind the plumbing:** an offline sweep at ~02:30Z
compared every NOPSAC market's panel fair to its live REST ask.
Best net edge on the board: **−0.68c** (total strike 199); **0 of
62 markets clear the +2.5c floor.** Kalshi's pregame spread and
total asks sit on the 23-book consensus, exactly as its
moneylines did tonight. Zero candidates is a pricing outcome,
not only a tape outcome.

## Arming procedure (owner step — NOT taken)

Tonight's build carries the 2026-12-01T06:00:00Z hard stop;
tomorrow's slate needs a fresh owner authorization and a new
hard stop. To arm, the owner (or the parent agent on the
owner's tap):

1. `export STC_EXEC_LIVE=1`
2. `export KALSHI_PROD_QUOTES_ARMED=1`
3. `rm game_line_canary_st/LIVE.LOCK`
4. Launch `canary_st.py --mode live` (reconcile runs first;
   entries stop at the hard stop regardless of locks).

Disarm at any time by recreating `LIVE.LOCK` or touching `KILL`.

## Known gaps

- The v2 Kalshi books tape's spread/total coverage is per-game
  uneven (NOPSAC absent tonight). The gate treats a missing
  touch as an abort, so a live ST fire needs the game's ST rows
  on the tape (or a future touch-source change, an owner call).
- MINPOR-class witness gaps: a game missing from the BestBook
  board cannot be priced; the coverage report shows it as 0%.
- Not fleet-registered (not requested for this build).
