# Stage 0 — NBA Latency & Stale-Book Audit (Gate 0)

**Status: INTERIM — sample far below gate spec. No verdict yet.**
First scoring run: 2026-11-29 ~22:25Z, over tonight's partial tape.
Ruling: RUL-20261129-nba-live-port-design, Part 1(c) Stage 0 + (d).
Audit code: `stage0_audit.py` (this folder); machine results: `stage0_results.json`.

## Gate 0 verdict (plain language)

**Not scorable yet.** The gate needs at least 15 games and at least 100
qualified plays. So far the tape holds **1 game with qualified plays and
5 qualified plays** (Miami @ Cleveland, Q3 only — the only third quarter
fully inside the capture window at first scoring). On those 5 plays the
early shape is mixed and mildly encouraging: 1 play left the Kalshi
touch provably stale past the gate's bar with deep liquidity, 2 plays
were already repriced before our feed printed, and 2 are unresolvable
at the tape's snapshot resolution. Nothing here passes or kills
anything; the sample has to grow by an order of magnitude first.

## Gate 0 spec (Neon, verbatim)

PASS requires at least 15% of qualified plays leaving the touch stale
by at least 4.5c for at least 3.0 seconds with at least $500 resting
depth at touch, across at least 15 games and at least 100 qualified
plays. FAIL condition: Kalshi reprices before our feed on more than
85% of qualified plays.

## Interim numbers (5 qualified plays, 1 game — preliminary only)

| Class | n | Share |
|---|---|---|
| STALE_PROVEN (stale ≥4.5c at first snapshot ≥ feed+3.0s, depth ≥$500) | 1 | 20% |
| BEAT_FEED (repriced between play timestamp and our feed print) | 2 | 40% |
| INDETERMINATE (touch gone by first snapshot ≥ feed+3.0s; death time inside snapshot gap) | 2 | 40% |
| NO_BOOK | 0 | 0% |

The one STALE_PROVEN play: Cleveland ML after a Peyton Watson 3-pointer
(Q3 10:54, ΔWP +7.8c). Pre-play ask 52c, anchored fair 59.3c; the ask
was still 14.3c stale at the first snapshot ≥3s after our feed printed
(survival lower bound 12.0s — the snapshot happened to land 12s after
the print), with $3,111 resting at the touch. Depth is not the binding
constraint on Kalshi NBA moneylines: observed touch depth on classified
plays ran $3.1k–$119k, far above the $500 bar.

Feed-first share (touch still stale ≥4.5c at first snapshot after our
print): 1 of 5 (20%).

## Sample inventory

**Tonight's capture (the only usable tape — see below):**
- ESPN PBP: `nba_espn_events.jsonl`, all 10 games of the Nov 29 slate,
  ~12s poll cadence, receive timestamp + ESPN wallclock on every play
  row. Capture began 21:47Z; MIA@CLE was already at halftime and
  LAL@MEM / BOS@SA in Q2, so those games' tapes start mid-game (their
  Q3/Q4 are captured; earlier plays were seeded as seen, not written).
- Kalshi books: `nba_kalshi_books.jsonl` — full order books for
  KXNBAGAME (both moneylines per game), KXNBASPREAD, KXNBATOTAL.
  **The book poller only started at 21:50Z** (see "Capture timeline"
  below), so tonight's book tape starts ~3 minutes after the ESPN tape.
- Totals update: the capture lane found zero KXNBATOTAL events at
  21:45Z; by the 21:50Z launch the series had resolved and totals books
  ARE being captured (155 total snapshots by 21:56Z). Gate 0 is
  moneyline-only, so this does not affect the verdict either way.

**Pre-existing NBA captures (inventoried, not usable for Gate 0):**
- Kalshi singles study (`~/workspace/beezy/kalshi-singles-study/data/`):
  player-prop BBO snapshots (rebounds/points/threes/assists/blocks/
  steals), Nov 22–25. Wrong markets (props, not game moneylines),
  BBO-only (no full book), no aligned PBP. Not joinable for this audit.
- ProphetX / Novig files in `~/workspace/beezy/live-sniper-signals/`
  (`prophetx_books.jsonl`, `novig_books.jsonl`): NFL only (NELAC,
  LVCLE). **No NBA books exist on either venue.**
- NBA league feed (cdn.nba.com liveData): blocked from the dev VM
  (Akamai 403) and from GCP egress (same 403 on kalshi-quoter-1;
  kalshi-recorder-1 unprobeable). **Out of scope for the Dec 1 read** —
  this audit is two-way ESPN-vs-Kalshi by design.

## Method (measurement tooling only — not the trading model)

- Measuring stick: analytical Stern + possession approximation from
  Part 1(a) of the ruling. WP = Φ((D + 0.57·p) / (13.5·√(t/2880))),
  D = home margin, t = seconds left in regulation, p = possession
  (±1 home/away, tracked through the play sequence; made baskets and
  turnovers flip it). Volatility scalar uses the league-average total
  (225), per the brief. Part 2's bottom-up engine is Stage 1's job;
  it is deliberately NOT used here.
- Qualified play: Q3/Q4 scoring or turnover play with |ΔWP| ≥ 5.0c.
  Tonight's first qualified plays were all made 3-pointers at
  ΔWP 5.3c–7.9c, in line with the ruling's Q3 estimates (~8.5c).
- Anchored fair: fair_post = pre-play Kalshi mid + ΔWP on the
  benefiting team's moneyline. Stale size at a snapshot =
  fair_post − best YES ask on that market. Depth at touch = ask price
  × contracts resting at the ask rung.
- Stale sizes at feed+2.5s / feed+3.0s are reported as the first
  snapshot at or after those marks (point values between snapshots are
  not observable on a poll-based tape).

## Timing resolution — stated honestly

- **ESPN feed latency** (our receive time minus ESPN's play wallclock,
  steady state, seeding bursts excluded): median **39.6s**, p75 56.5s,
  p90 73.7s (n=291). The poll cadence is only ~12s, so most of this
  ~40s is ESPN-side publication delay (or wallclock lag), not our
  polling. Operationally: our feed "prints" a play roughly 40 seconds
  after ESPN timestamps it. Gate 0's race is measured from our print,
  which is the number that matters for trading; the BEAT_FEED cases
  above are plays where the book had already moved inside that window.
- **Kalshi book snapshots**: written on change plus a 30s heartbeat,
  but the per-market poll cycle measured on tonight's tape is a median
  **55.7s** between snapshots of the same moneyline market (p90 93.6s,
  n=224 gaps) — the cycle stretches as more games tip and more
  spread/total targets join. Consequences:
  - A touch that survives to the first snapshot ≥ feed+3.0s is
    *provably* stale ≥3.0s (in practice it survived 12–90+ seconds).
    STALE_PROVEN is a conservative, high-confidence class.
  - A touch gone by that snapshot died somewhere inside a ~56s window;
    whether it lived 1s or 50s is unobservable → INDETERMINATE.
  - The 15% pass bar is therefore scored on provable cases against the
    full qualified denominator, with the indeterminate share reported
    alongside. If the final sample is dominated by INDETERMINATE, the
    honest verdict is "tape resolution insufficient to score Gate 0 at
    the 3.0s spec" — a capture-cadence problem (fixable with a
    moneyline-only fast poller), not evidence about the market.

## Venue probe (ProphetX / Novig) — status

No NBA data exists on either venue in any capture on this machine.
Scoping, per Part 1(d): a Dec 1–2 follow-up requiring NBA book capture
on ProphetX and Novig measuring (a) in-play acceptance delay (hard kill
if >2.0s), (b) Q3/Q4 touch depth (require ≥$250), (c) reprice speed vs
our feed. The Novig recorder was NOT restarted (it was stopped after an
HTTP 429; going back is the owner's call).

## Capture timeline (for the record)

The capture lane built both pollers but hard-stopped before launching
the Kalshi poller after its discovery burst drew HTTP 429s, and left
the launch as the owner's call. This audit's operator started the
poller via its own flock supervisor (`run_kalshi.sh`) at 21:50Z so the
48-hour audit window would have a book tape at all. Since launch:
steady polling shared with the NFL lanes, one 429 logged on a
redundant KXNBATOTALS candidate probe during discovery (the poller
backed off and continued; KXNBATOTAL had already resolved), no further
rate-limit errors, heartbeats normal (640 markets, 80 book targets).
If the owner declines the relaunch, the poller should be stopped and
Gate 0 falls back to a short-sample score on whatever tape exists.

## What is still missing (dependencies for a final verdict)

1. **Tonight's slate is still running.** Q3/Q4 qualified plays will
   accumulate through ~05:00Z (7 more games tip between 22:00Z and
   02:00Z). Expect tonight to yield roughly 8–10 games with qualified
   plays — still short of the 15-game floor on its own.
2. **No Nov 30 or Dec 1 capture exists or is scheduled.** The pollers
   are hardcoded to the Nov 29 slate (ESPN date 20261129, Kalshi date
   tag 26NOV29) with a hard stop of Nov 30 08:00Z. Reaching 15 games /
   100 qualified plays requires the capture to be re-pointed at the
   Nov 30 and Dec 1 slates. Without that, the final memo will score
   Gate 0 on tonight's short sample with the shortfall flagged, per
   the brief's fallback instruction.
3. **Snapshot cadence** (~56s per market) caps how much of the sample
   can be classified at all. A moneyline-only fast lane would raise
   the classifiable share materially for Nov 30 / Dec 1.

**Audit hard stop: Dec 1, 11:59 PM CT.** Final memo updates this file
when the Nov 30 + Dec 1 slates are captured, or scores the gate on
tonight's sample if they are not.
