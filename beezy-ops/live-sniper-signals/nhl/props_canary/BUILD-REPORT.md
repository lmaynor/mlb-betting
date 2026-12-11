# NHL props canary — build report (Nov 30, 2026)

Built tonight on the owner's explicit direction, in the NBA prop
order path's architecture, shipped LOCKED and running in shadow.
Nothing was armed, nothing was submitted. The owner sees the
candidate list first, as with the other canaries.

## Per-family evidence — what the record actually supports

**Saves — the strongest family, and tonight the least tradeable.**
The OPS-20 saves bank holds 349 graded rows of the 400 its
Dec 21 promotion gate requires; it is the only NHL prop family
with a graded forward bank anywhere near a gate, and the Nov 24
probability-first doctrine named saves the strongest NHL family.
But tonight's BestBook panel for saves is effectively empty: across
the three games still pregame at build time, the panel paired
two-sided quotes for 0–2 goalies per cycle (5 raw rows in the last
cycle, 0 paired players). The K≥4 panel gate therefore refuses
every saves market before price is ever considered. The evidence
supports the family; tonight's panel coverage does not support
trading it. That is a coverage finding, not a family verdict.

**Goals — a real Kalshi market, a thin panel, very wide books.**
Kalshi's KXNHLGOAL listed ~195 markets per game tonight. The
BestBook panel covers only a minority of those players (16 paired
players across three games in the latest cycle; 429 of ~520 listed
markets had no panel entry at all). Where the panel exists it is
often 2 books deep — the only two full gate evaluations so far
(William Nylander 0.5 goals, NO side, twice) aborted at
ABORT_PANEL_BOOKS with exactly 2 books (fd, onyx) against the
K≥4 bar. Kalshi's own books are also extremely wide (samples at
build time: yes bid 0.00 / ask 0.19 on 1+ goal markets; a saves
market at 0.21 / 0.69), so the 4.0c spread gate would refuse most
of what the panel gate lets through. Sweep-era work exists behind
goals, but nothing in the record promotes it past saves.

**Shots on goal — no venue tonight, and a standing refusal to
respect.** Two separate facts. First, Kalshi lists NO NHL
shots-on-goal series at all (full catalog checked Nov 30; shot
series exist only for World Cup / UCL soccer), so there is no
Kalshi SOG market to take at any price — the family runs here as
panel-only measurement (21 paired players in the latest cycle).
Second, the Nov 24 refusal stands and is NOT overridden by this
build: Novig-priced NHL SOG takes lost under every selector and
were refused outright. That population was disagreement-selected
and Novig-priced; a Kalshi-priced, probability-first population
would be a different one — but with no Kalshi SOG market, the
question is moot tonight, and this report does not pretend
otherwise.

**Cross-cutting caveat.** Unlike the NBA desk, there is no NHL
model probability tonight: the gate's p is the POWER-devigged
BestBook panel fair itself. These are consensus-vs-Kalshi
dislocation takes, a thinner-evidenced population than a
model-backed family, sized accordingly (quarter Kelly, $5 cap).

## What was built

`~/workspace/beezy/live-sniper-signals/nhl/props_canary/`

- `panel.py` — BestBook NHL panel (normalized all-leagues tape,
  Kalshi excluded, overround cap 7.5%, POWER devig mirroring
  panel-fair and fixed-point tested against it, Poisson
  line→strike bridge — identity at the quoted line, a stated v1
  approximation off it — IQR dispersion, feed health identical to
  the NBA layer). BestBook `size` is never read.
- `kalshi_side.py` — Kalshi public REST only: markets, orderbook
  touch/depth in the NBA desk's stage-0 semantics.
- `verify.py` — the full gate stack (active market, ≥5 min
  pre-drop, heartbeat ≤5s + zero disconnects 60s, panel ≥4 books,
  dispersion ≤4.0c, anti-steam 60s, REST recheck with drift ≤1.0c,
  spread ≤4.0c, depth ≥$10 at ask from the venue book, ask band
  [0.20, 0.80], EV floor p − ask − exact fee ≥ +2.5c), every
  evaluation audit-appended. Sizing reuses the NBA
  `canary_sizing.kelly_size` verbatim, plus this desk's $5
  refuse-only cap (REFUSED_CAP_5, never trimmed).
- `config.py` — triple lock (NHL_PROP_EXEC_LIVE=1 +
  KALSHI_PROD_QUOTES_ARMED=1 + LIVE.LOCK removed), KILL file,
  caps: $5/market, 3 entries/night, $15/night, −$10 halt, frozen
  bankroll $302.47 (shared record with the NBA canary).
- `shadow.py` — pregame-only runner, 60s cycles, nightly caps
  enforced in evaluation order, `candidates.json` rewritten per
  cycle. This v1 contains NO submission code; wiring a submit path
  behind the lock is the arming step.
- `games_2026-11-30.json` — tonight's slate, hand-verified (ESPN
  drop times; Kalshi event tickers confirmed live for CARNYR,
  CBJPIT, CHIWPG; PHITOR/MTLUTA on the identical suffix
  convention).
- Fleet: registered as `nhl-props-canary`, hard stop
  2026-12-01T06:00:00Z. The runner also exits after the last drop
  + 15 min (MTL-UTA, 02:30Z).

## Tests and reconcile

- 26/26 tests pass (`tests/test_nhl_canary.py`): POWER devig
  fixed points vs panel-fair, Poisson bridge identity/monotonicity/
  roundtrip, exact-fee ceiling property, lock truth table, shipped
  state locked, sizing refusals (NO_EDGE, min lot, REFUSED_CAP_5
  not trimmed, touch minimum, clean candidate under all caps), and
  the gate outcomes (happy path VERIFIED; market status, drop
  window, feed heartbeat, panel books, dispersion, steam, spread,
  depth, ask drift, EV floor, ask band, NO-side complement).
- Read-only reconcile smoke (production-readonly client, refuses
  non-GET at the request layer): PASS — balance $302.4684, zero
  nonzero positions, zero resting orders, exactly the expected
  flat state. Recorded in `reconcile_smoke.json`.

## Tonight's shadow (as of 00:21Z; still running)

Slate reality: CAR-NYR and CBJ-PIT dropped at 00:00Z, before the
build finished, so they were already inside the pregame window
and were never evaluated. PHI-TOR and CHI-WPG (00:30Z drops) were
evaluated from 00:15Z to their 00:25Z gate close; MTL-UTA
(02:30Z) remains.

- Candidates verified: **0** so far.
- Gate evaluations audited: 2, both ABORT_PANEL_BOOKS (Nylander,
  above).
- Funnel, latest cycle: goals — 521 Kalshi markets listed across
  the live games, 429 with no panel entry for the player, 51
  inactive, 41 panel-thin at prescreen, 14 prescreened with no
  edge on either side; saves — 15 markets listed, 0 paired panel
  players; SOG — panel-only, 21 paired players, no venue.
- The live record is `candidates.json` + `verification_audit.jsonl`;
  the shadow keeps cycling through the MTL-UTA drop and this
  section should be re-read from those files at night's end.

## Arming procedure (prepared, NOT performed)

1. Owner reviews the candidate list.
2. A submit path is wired behind the existing triple lock (the
   NBA order path's PropVenue pattern: production client built
   only with KALSHI_PROD_QUOTES_ARMED=1, pre-entry reconciliation
   against this ledger, GTC limits at the verified ask).
3. Fresh read-only reconcile (flat expected) and a refreshed
   frozen bankroll at arming time.
4. Owner turns the three keys. First entry is canary-sized under
   the caps above; KILL file halts new entries immediately.
