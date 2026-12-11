# Backfill Grade — Nov 30, 2026: was there money on the table in the missed pregame window?

Read-only grade of the screener's banked strict episodes against the OPS-25
game-line canary's own gates, caps, and sizing code. Sources:
`kalshi-staleness/episodes_nba_pregame_2026-11-30.jsonl`,
`kalshi-staleness/episodes_nba_live_2026-12-01.jsonl`, the canary's own
`sizing.py` / `gate.py` / `config.py` in
`live-sniper-signals/nba/game_line_canary/` (imported and run, not
re-implemented), finals from `live-sniper-signals/nba/nba_espn_events.jsonl`.

**Assumed-fill convention (read first):** the canary's live synchronous REST
recheck cannot be rerun retroactively. Every "fill" below is an assumed fill
at the episode's flagged Kalshi ask (`kalshi_price_open_c`), sized by the
canary's own `kelly_size` (quarter Kelly on the devigged panel fair against
the frozen $302.47 bankroll, exact taker fee from
`mlb.execution.kalshi.fees.taker_fee` at the canary's multiplier 1.0, caps
refuse rather than trim: $5/market, 3 entries, $15 total). Where an episode
lacks a field a gate needs, that gate is counted **not checkable**, never a
pass — and candidates that fail that test are reported in a separate
"depth-unverifiable" line, not as canary candidates.

**Bottom line:** the afternoon held **zero** candidates that clear every
OPS-25 gate checkable from banked data — the depth gate is unverifiable for
all 319 strict pregame episodes (the screener banked no depth for any of
them). Behind that wall, the deduped, edge-passing set was real: 74
candidates cleared the +2.5c net edge floor, and the first three the canary's
caps would have taken (all deep alt-spread longshots, 06:44Z) would have made
**+$17.29 on settlement** (+$4.48 marked to episode close, net of fees) on
$7.24 of stake. One longshot hitting is not a proven edge; the CLV was
positive on all three, which is the part worth believing.

---

## 1. Pregame — the 319 strict episodes

Strict = the autopsy's bar on the episodes' own logged fields
(`gap_devig_open_c` ≥ 3c and > `fee_c_at_open` + 1c), game lines only.
Composition: **207 spreads + 112 totals + 0 moneylines**, all live-origin,
opens 2026-11-30T05:03:48Z → 23:50:43Z. Note the surface mismatch: OPS-25
itself trades only moneylines (series KXNBAGAME), of which the strict set
contains none; this section grades the spread/total set (the OPS-26 surface)
at OPS-25's gate values and caps, as assigned.

### Dedup first (paper desk v2 discipline, `kalshi-staleness/PAPER-DESK-V2.md`)

Chronological simulation: max 1 entry per (game, market_type, strike, side)
per 15-minute cooldown; max 1 concurrent open position per (game,
market_type), occupying until episode close.

| Stage | Count |
|---|---|
| Raw strict episodes | 319 |
| Suppressed: concurrent position | 158 |
| Suppressed: 15-min cooldown re-fire | 37 |
| **Deduped candidates** | **124** |

Dedup removed 195 of 319 (61.1%) before any gate ran — the same correlated
re-fire inflation that collapsed the paper desk's v1 124 claimed trades to
17 real ones.

### OPS-25 gates on the 124 deduped

| Gate | Result |
|---|---|
| Net edge: devigged fair − ask − exact fee ≥ +2.5c | **74 pass / 50 fail** |
| Ask band | No band exists on this lane (`gate.py`: "there is no over/under band on this lane") — not applicable |
| Depth at flag ≥ $10, order ≤ 50% of touch | **Not checkable: 124 of 124** (`depth_usd_at_flag` is null for all 319 raw episodes; `depth_note`: no_tape_coverage 280, no_kalshi_market 38, no_kalshi_ticker 1) |
| **Candidates clearing every checkable gate** | **0** |

So at the canary's own gates, strictly read, the afternoon produced **zero
certifiable candidates** — not because prices failed, but because the depth
evidence the gate requires was never banked for this surface. This is the
same failure the live lanes hit all night (165 of 165 "ask drift" aborts
were absent touches, per the funnel autopsy): the measurement layer, not
the market, is what zeroes the funnel.

### What was behind the depth wall — assumed fills on the 74 edge-passers

Sizing the 74 chronologically under the canary caps (touch clip not
applicable — no touch banked — so sizes are unclipped Kelly lots): 1 refused
REFUSED_CAP_5 (Kelly stake above the $5 cap, refused not trimmed), **3
fills**, and the remaining 70 edge-passers were never reached because the
3-entry cap was already consumed — by 06:44:44Z, on the first three
candidates of the day. All three fills are deep alt-spread longshots at
4–8c asks; the lane has no price band, so they pass its gates as written,
but they are not the moneyline surface the canary was built for.

Finals used (ESPN tape, home–away): BOS 125 @ DAL 101 · SAS 125 @ MIL 132 ·
OKC 109 @ BKN 101.

| Open (UTC) | Candidate | Ask | Fair | Edge | Contracts | Stake | Fee | CLV/contract | Settlement |
|---|---|---|---|---|---|---|---|---|---|
| 06:44:43 | BOSDAL spread, BOS −21.5, yes | 8c | 11.19c | +2.67c | 25 | $2.00 | $0.13 | +3.76c | **Win** (BOS by 24) **+$22.87** |
| 06:44:44 | SASMIL spread, SAS −32.5, yes | 8c | 11.86c | +3.34c | 32 | $2.56 | $0.16 | +3.47c | Loss (SAS lost by 7) −$2.72 |
| 06:44:44 | OKCBKN spread, OKC −31.5, yes | 4c | 7.89c | +3.62c | 67 | $2.68 | $0.18 | +4.33c | Loss (OKC won by 8) −$2.86 |

| Aggregate (3 assumed fills) | |
|---|---|
| Record | 1 win / 2 losses / 0 pushes |
| Total stake / fees | $7.24 / $0.47 |
| CLV vs `consensus_close_c` | **+$4.95** gross (+$4.48 after entry fees, marked to episode close) |
| Settlement P&L at canary sizing | **+$17.29** |

The settlement figure is one 25-contract longshot landing (Boston covered
−21.5 by 2.5 points). The sturdier read is the CLV: all three candidates'
consensus closes moved toward the taken side (+3.5c to +4.3c per contract),
so the panel really had been ahead of Kalshi on these lines at 06:44Z — and
the canary, armed only from 00:09Z that night on a different surface, was
never awake for any of it.

---

## 2. In-play spreads/totals — the 143 strict episodes (separate section)

Source: `episodes_nba_live_2026-12-01.jsonl` (317 live-origin rows; the
2026-11-30 live file is entirely Nov 29 replay origin and is not tonight).
Strict spread/total subset: **143** (85 totals, 58 spreads; NOPSAC and
BOSDAL). No live lane covered this surface; this section answers only "what
was on the table," graded at the same assumed-fill convention and caps, as
its own slate. Two caveats from the autopsy stand: all 317 episodes opened
in a 3-minute burst, 03:29:25Z–03:32:23Z, immediately after the 03:23:11Z
boot — a screener restart catch-up signature — and NOPSAC was still in
progress at the freshest ESPN tape row (Q2, 03:52:55Z), so **no in-play
fill below can be settlement-graded yet**; CLV only. (This also corrects
the assignment premise: six of seven games are final; NOPSAC is live, with
the armed in-play executor on it.)

| Stage | Count |
|---|---|
| Raw strict episodes | 143 |
| Suppressed: concurrent position | 121 |
| Suppressed: 15-min cooldown re-fire | 9 |
| **Deduped candidates** | **13** |
| Net edge ≥ +2.5c | 12 pass / 1 fail |
| Depth ≥ $10 checkable among edge-passers | 6 pass / 6 not checkable (null depth) |
| Sizing under caps (touch clip applied where depth banked) | 5 refused REFUSED_CAP_5 |
| **Certified assumed fills** | **1** |

The one certified fill: **NOPSAC total 218.5, side no (under)** — opened
03:30:41Z, ask 28c, devigged fair 32.65c, edge +3.23c, banked depth
$3,646.58, 11 contracts, $3.08 stake, $0.16 fee. CLV **+5.90c/contract
(+$0.65; +$0.49 marked to episode close after fees)**. Settlement pending
(game in progress).

Two further edge-passers would have filled under the caps if their depth
had been verifiable (both NOPSAC total overs, 250.5 yes @ 10c and 252.5 yes
@ 9c; combined CLV +$3.82); their `depth_usd_at_flag` is null
(no_tape_coverage), so they are not counted as candidates. Side convention
for totals, per Kalshi market construction: yes = over, no = under.

---

## 3. Honest bottom line

- **Real candidates the afternoon held:** 124 deduped pregame candidates
  from 319 strict episodes; 74 of them (59.7%) cleared the canary's +2.5c
  net edge floor. **Zero** can be certified at every OPS-25 gate, because
  the depth gate is unverifiable for 319 of 319 — a banking gap in the
  screener's depth source for spread/total tickers, not a price verdict.
- **What they would have made at canary caps:** the 3-entry cap binds
  almost everything — it was consumed at 06:44Z by three alt-spread
  longshots that returned **+$17.29 settlement / +$4.48 close-marked** on
  $7.24 staked (1–2 record; the profit is one longshot, the CLV was
  positive on all three). 70 further edge-passers were unreachable under
  the cap no matter what.
- **What the dedup and gates removed:** dedup −195 (61.1% of the 319);
  the edge floor −50 of the remaining 124 (40.3%); the depth gate removed
  nothing on price and everything on evidence — 124 of 124 uncheckable.
- **In-play:** 143 strict episodes collapse to 13 deduped and exactly 1
  gate-certified candidate (+$0.49 close-marked, settlement pending). The
  burst timing (post-boot catch-up) means even that one should be read as
  "banked evidence of a lag," not proof of a tradeable moment.
- Net answer to "was there money on the table this afternoon": **yes on
  price, unprovable on execution.** The panel-vs-Kalshi gaps were real and
  the closes confirm them; at canary caps the reachable slice was worth
  roughly +$4.50 in expectation terms (close-marked) with a lucky +$17.29
  settlement outcome — and the operation as built could not have taken any
  of it, because the lanes were unarmed in the afternoon, on the wrong
  surface (moneylines) in the evening, and blind on depth throughout.
