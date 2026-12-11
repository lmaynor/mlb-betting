# RFQ taker grading on the full banked pull (2026-11-18)

Widened run of the taker harness (PR #345) over the whole banked settled-combos
pull, plus the gating analysis and leg-frequency measurements Luc directed
(~16:00–16:02 CT). Analysis only: no bars, caps, code behavior, schedulers, or
deployments were changed. All runs used the harness exactly as built
(`scripts/kalshi_rfq_taker_replay.py`, settled mode, CLI defaults, snapshot
max age 120 min, stores = EVSweep NFL cycle frames + OddsAccum raw props for
nfl/nba/nhl + NBA/NHL game lines, GCS-backed).

## Bottom line

The banked flow holds more decision-grade evidence than the first 400-combo
slice suggested, and what it shows is mildly favorable to the taker bars — but
the wall Luc suspected is real, and it is not mainly the missing families.
Across all 18 close days: **2,068 combos fully evaluated, 533 fires, 188
admitted after caps, graded mean +0.127 per contract, +23.1% aggregate ROI on
collateral (ask + taker fee), NO takes won 127 of 188.** The sample is spread
over 15 close days (top day = 21.9% of P&L), so it is not one hot afternoon.
What still gates everything is point-in-time pricing density inside the
*covered* families: of 208,272 traded combos, only 3,980 (1.9%) can be fully
priced at creation. The single largest blocker is covered-family legs failing
to price (63,340 combos blocked by nothing else), ahead of every missing
family combined by two orders of magnitude.

## 1. The widened harness run

Population (stated once, used throughout): traded combos from
`~/workspace/argon-evidence/combos_full.jsonl` (load_combos filter: volume > 0,
result yes/no) with **2–4 legs, every leg in an NBA/NHL/NFL full-game prop or
game-line series** — the first run's population in the memo's words, with the
series list made explicit in `rfq-fullbank-run/families.py`. Disclosure: that
list yields 3,582 combos in the Oct 24–25 window vs the first run's recorded
2,085; the first run's exact series list was not saved anywhere and could not
be reproduced from the count (thousands of series subsets produce 2,085), so
exact slice-for-slice comparability with the first run is limited. The
machinery cross-checks exactly where the definitions overlap (see §3).

Funnel (close days Oct 16 – Nov 2, 2026):

| stage | n |
|---|---|
| evaluable-population fixtures | 35,491 |
| passed the store prefilter (≥1 leg bankable) | 30,398 |
| fully evaluated (every leg priced at creation) | **2,068** |
| died on an unpriced leg | 28,330 |
| fires at the Module 5 bars | **533** |
| admitted after Blade 4 caps | **188** |

Grading (harness formula: pnl = (0 if YES else 1) − ask_no − taker fee at
mult 1.0; bid_yes = last traded YES price, a proxy, not a recorded quote):

- Admitted fires: n=188, mean **+0.1267/contract**, aggregate ROI **+23.1%**
  on collateral, mean ask_no 0.536.
- All 533 fires graded hypothetically (caps ignored): mean +0.2388/contract,
  aggregate ROI **+39.7%**. The caps admitted a *worse* subset than the fire
  set as a whole — admission is first-come in time order, so early fires eat
  the $75/player and $150/game caps and later, better fires are refused.
  Oct 23 is the extreme: 195 fires, only 14 admitted.
- Fire reasons: ROI_BELOW_0.030 on 1,503 evaluated, EDGE_BELOW_0.025 on 1,423,
  GAME_TOO_CLOSE 156, cannibalistic 12. **500 of 533 fires carried a Blade 1
  rotten-leg flag** (an annotation; it does not block).
- The scanner's ex-ante numbers are not calibrated: mean `roi_no_taker` on
  admitted fires was **8.44** (i.e. +844% claimed) against +23.1% realized.
  The bars sort; the magnitudes behind them are far too confident.

By close day (population / attempted / evaluated / fires / admitted /
admitted mean pnl): yield swings with banking cadence, not with the market —
0.0% evaluated on Oct 17 and Oct 19, 28.8% on Oct 28, 18.8% on Oct 23.
Admitted P&L by day was positive on 12 of 15 days; the negative days were
small (Oct 24: −0.40, n=2; Oct 29: −0.18, n=9; Nov 1: −0.29, n=2). The first
run's Oct 24–25 slice (9 evaluated, 5 admitted, −0.3517) sits inside this
picture as a thin, negative slice of a much larger, net-positive window
(this run, same window: 86 evaluated, 17 fires, 14 admitted).
Clustering: the 188 admitted fires rest on 98 distinct game events; the top
game touches 29 admitted legs. Rows are not independent and no t-stat is
claimed.

## 2. Family mix of the full pull (208,272 combos, 1,532,121 leg occurrences)

| family | legs | leg share | combos touched | combo share |
|---|---|---|---|---|
| NFL full-game props (covered) | 417,768 | 27.3% | 63,698 | 30.6% |
| NCAA football | 324,409 | 21.2% | 57,717 | 27.7% |
| NBA full-game props (covered) | 218,956 | 14.3% | 25,251 | 12.1% |
| Soccer (UCL/EPL/Serie A/LaLiga/Bundesliga) | 192,453 | 12.6% | 27,707 | 13.3% |
| NFL game lines (nominally covered) | 117,041 | 7.6% | 35,470 | 17.0% |
| NBA game lines (covered) | 69,968 | 4.6% | 25,036 | 12.0% |
| NHL game lines (covered) | 49,293 | 3.2% | 15,284 | 7.3% |
| NBA period (1Q/1H) | 43,696 | 2.9% | 13,655 | 6.6% |
| MLB | 32,167 | 2.1% | 10,280 | 4.9% |
| NFL period (1Q/1H) | 22,176 | 1.4% | 7,964 | 3.8% |
| NHL full-game props (covered) | 21,204 | 1.4% | 5,643 | 2.7% |
| NBA specials (race-to, stock) | 14,702 | 1.0% | 4,361 | 2.1% |
| MLS | 6,007 | 0.4% | 1,846 | 0.9% |
| Big-3 specials (first TD/goal, win margin) | 1,590 | 0.1% | 1,108 | 0.5% |
| NCAA basketball | 691 | 0.0% | 81 | 0.0% |
| **Non-sports** | **0** | **0%** | **0** | **0%** |

Coarse cuts: full-game props 43.0% of legs; game lines 15.4%; first-quarter
series (NBA/NFL/NCAAF 1Q) 2.3% of legs (35,014); college football 21.2%.
Covered families are 58.4% of leg occurrences — but combos stack across
families, so only 17.0% of combos are 2–4-leg all-covered, and only 1.9% are
fully priceable at creation. **Non-sports legs are zero in this pull by
construction** — the pull itself filtered to all-sports legs. Luc's rule
(non-sports stay gated, no defaults) is unaffected; it binds live flow, not
this bank.

## 3. Gating analysis — which missing markets gate a quote

Every traded combo classified against the same store and 120-min age the
harness uses (per-leg `book.get` at creation). Cross-check: the 2–4-leg
"evaluable" count from this independent path is **2,068 — identical to the
harness run's evaluated count.**

All 208,272 combos:

| outcome | n | share |
|---|---|---|
| fully priced (evaluable) | 3,980 | 1.9% |
| no banked leg at all (store can price no leg of the combo, ever) | 96,078 | 46.1% |
| no snapshot within 120 min before creation | 19,557 | 9.4% |
| blocked by exactly one family (below) | 65,708 | 31.5% |
| blocked by a combination of families | 22,949 | 11.0% |

Marginal unlock ranking — combos blocked *solely* by family X (every other
leg priced; covering X unlocks exactly these), with X's appearances inside
combination blocks alongside:

| rank | family | blocked solely | also in combinations |
|---|---|---|---|
| 1 | **covered-family legs that failed to price** | **63,340** | 22,343 |
| 2 | NCAA football | 1,024 | 10,197 |
| 3 | NBA period (1Q/1H) | 756 | 6,371 |
| 4 | NBA specials | 188 | 1,590 |
| 5 | Soccer | 140 | 1,824 |
| 6 | MLB | 134 | 3,213 |
| 7 | NFL period (1Q/1H) | 74 | 3,058 |
| 8 | MLS | 29 | 519 |
| 9 | Big-3 specials | 23 | 615 |
| 10 | NCAA basketball | 0 | 34 |

Read: NCAAF is 21% of all legs but unlocks only 1,024 combos outright,
because NCAAF legs mostly ride in combos that also fail on a covered leg, or
in combos with no covered leg at all (the 96,078). **Fair-book extension
priority from measurement: (0) covered-leg point-in-time density — worth 62×
the largest family; (1) NCAA football; (2) NBA period markets; (3) the rest
are rounding errors until 0–2 move.** Note the live fair book already prices
NCAAF game lines from BettingPros ladders — what does not exist is banked
*point-in-time history* for them (the banker keeps only a latest file), so
NCAAF is a banking gap, not a pricing gap.

## 4. The wall, named — snapshot sources and leg-level failure modes

Banked snapshot inventory (objects per day folder, counted Nov 18):

- **OddsAccum NBA raw props:** first folder Oct 16; **2 snapshots/day
  Oct 16–29**, 5 on Oct 30, 10/day Oct 31–Nov 2. Game lines: 3/day, then 6.
- **OddsAccum NHL raw props:** first folder Oct 15; same cadence (2/day →
  10/day from Oct 31).
- **EVSweep NFL cycle frames:** game days only, and not all of them —
  present Oct 4 (117), 5 (1), 12 (73), 14 (4), 17–19, 21–26, 28–Nov 2;
  **absent Oct 6–11, 13, 15, 16, 20, 27** (including the Oct 15 Thursday
  game). Combos created Oct 3–14 are nearly unpriceable (Oct 16 close day:
  3 evaluated of 2,131 attempted).
- **EVSweep NFL raw props:** degenerate as a point-in-time source — the
  loader keys snapshots to GCS `updated` stamps and clusters within 300 s;
  the whole window collapses to **1 snapshot**, so NFL pricing rides on the
  cycle frames alone. (NBA/NHL raw, keyed the same way, yields a sane
  53–61 snapshots; the NFL prefix's stamps do not reflect capture time.)
- **NFL game lines: never banked for replay.** Leg audit hit rate 0.0% —
  the harness's game-line stores exist only for NBA/NHL. Any combo carrying
  an NFL moneyline/spread/total leg (117,041 leg occurrences) cannot fully
  price today.
- The BettingPros NCAA ladder store exists in the maker module but is
  latest-only (one snapshot stamped at fetch time); it prices nothing in
  October point-in-time and is not part of the harness's store construction.

Leg-level outcomes over all 1.53M occurrences (maker replay's `audit_legs`,
same store): only **10.7% of leg occurrences price at all**. Inside the
covered families, the failure modes in order: **NO_SNAPSHOT** (no snapshot
within 120 min — NBA props 129,093 legs, NFL props 101,131), **MISS_no_stat
on the NFL "PROT" alt-ladder series** (TDPROT 25,706; RECYDSPROT 18,937;
PASSYDSPROT 15,821 — these series are not stats in the prop index),
**STARTED** (leg's game already tipped at combo creation — 46k+ covered prop
legs; NBA points alone 15,513; a pre-game book structurally cannot price
in-play legs, so this share is a permanent cap on this flow, not a banking
gap), then ordinary rung/player misses. Covered hit rates by family: NFL
props 25.2%, NBA game lines 28.7%, NHL game lines 14.9%, NHL props 15.0%,
NBA props 13.1%, NFL game lines 0.0%.

## 5. Empirical leg frequencies for the missing families (defaults input)

Method: per-leg market results derived from the pull itself by constraint
propagation — a YES-settled combo proves every leg's side hit; a NO-settled
combo whose other legs are all proven-hit proves the last leg missed;
iterated to fixpoint. Resolved 22,483 of 69,745 distinct leg markets (32%).
Validation: on the 4,210 tickers also present in the Nov-10 study's
API-pulled leg results, agreement is **4,210 / 4,210**. Two rates per family
× market type: the **market YES rate** (share of resolved markets whose YES
side won; for totals, YES = over; for spreads, YES = named team wins by more
than the rung; for moneyline, YES = named team wins) and the **selected-side
hit rate** (share of resolved leg *occurrences* whose combo-selected side
hit — the population defaults would actually price). Resolution is not
random: legs that appear in YES combos resolve first, so both rates are
biased upward, most where resolution is low. For shading a default *against*
the taker (assume the leg hits more often), the bias is in the safe
direction; the n's and resolution shares are printed so the shade can be
sized. Frequencies only — no defaults were set.

| family / type | occ. n | occ. resolved | side-hit rate | markets resolved | market YES rate |
|---|---|---|---|---|---|
| NCAAF moneyline | 185,623 | 86.0% | **0.882** | 680 | 0.801 |
| NCAAF spread | 75,747 | 82.8% | 0.671 | 3,087 | 0.373 |
| NCAAF total | 51,248 | 78.9% | 0.788 | 2,723 | 0.517 |
| NCAAF team total | 11,791 | 70.6% | 0.741 | 970 | 0.642 |
| Soccer moneyline | 79,394 | 72.7% | 0.786 | 229 | 0.511 |
| Soccer total | 58,977 | 76.5% | 0.745 | 520 | 0.560 |
| Soccer BTTS | 15,070 | 65.8% | 0.830 | 94 | 0.553 |
| Soccer spread | 8,449 | 53.8% | 0.683 | 169 | 0.243 |
| Soccer corners | 5,979 | 16.2% | 0.975 | 40 | 0.875 |
| Soccer team total | 2,421 | 26.1% | 0.929 | 15 | 0.800 |
| NBA period moneyline (1Q/1H winner) | 16,930 | 45.4% | 0.344 | 98 | 0.714 |
| NBA period total | 16,498 | 42.3% | 0.425 | 414 | 0.384 |
| NBA period spread | 10,268 | 49.2% | 0.338 | 321 | 0.280 |
| NBA specials (race/stock) | 14,702 | 57.0% | 0.317 | 81 | 0.654 |
| NFL period total | 7,944 | 57.5% | 0.516 | 190 | 0.626 |
| NFL period moneyline | 6,107 | 63.8% | 0.599 | 50 | 0.720 |
| NFL period spread | 6,555 | 64.6% | 0.431 | 131 | 0.435 |
| NFL period team total | 1,570 | 40.5% | 0.476 | 50 | 0.620 |
| MLB player props (hits/HR/RBI/K/TB…) | 23,524 | 76.8% | 0.626 | 456 | 0.316 |
| MLB total | 2,192 | 79.9% | 0.968 | 95 | 0.621 |
| MLB spread | 1,155 | 80.3% | 0.945 | 59 | 0.085 |
| MLB team total | 1,386 | 92.1% | 0.753 | 42 | 0.476 |
| MLB moneyline | 3,910 | 83.0% | 1.000 | 15 | 1.000 |
| MLS moneyline | 3,142 | 58.4% | 0.757 | 57 | 0.544 |
| MLS total | 2,105 | 51.9% | 0.860 | 120 | 0.592 |
| Big-3 specials | 1,590 | 27.0% | 0.447 | 89 | 0.281 |
| NCAA basketball (all types) | 691 | 5–31% | 1.000 | ≤2/type | thin — do not use |

Patterns worth Luc's eye: creators stack NCAAF moneyline favorites (side-hit
0.882) and NCAAF totals on the over side (0.788 vs a 0.517 raw over rate —
they pick their spots or pick shaded lines); soccer spread YES rungs almost
never clear (0.243) but creators mostly take the NO side (0.683 side-hit);
NBA period legs as selected hit *below* a coin flip (0.34–0.43) despite
favorable market YES rates on 1Q/1H winners (0.714) — creators are taking
the wrong side of quarter markets, on the thinnest resolution in the table
(42–49%), so treat those three rows as provisional. MLB moneyline and all
NCAAB rows rest on a handful of resolved markets and should not anchor
anything.

## 6. Verdict on the Module 5 bars

**What the widened sample supports:** the bars as specced (fire at
ROI_no_taker ≥ +3.0% and per-contract edge ≥ 0.025, caps $75/$150/$15) let
through a fire set that was profitable after taker fees across the full
banked window — +23.1% aggregate ROI on the admitted subset, +39.7% on all
fires, positive on 12 of 15 days with admitted fires. Nothing in 208k banked
combos falsifies the bars, and the earlier n=5 all-lost read is superseded:
it was a thin, cadence-starved slice (Oct 24–25, first 400 attempted), not
the flow's verdict.

**What it does not support:** any change to the bars in either direction, and
any trust in the scanner's ex-ante magnitudes. The graded sample is
cadence-selected (evaluation yield 0–29% by day, driven by which snapshots
happened to be banked), the bid is a last-traded-price proxy rather than an
executable RFQ quote, the pull itself is a page-capped sample (all 102 API
windows truncated), and rows cluster on shared games. Two questions the
sample *raises* but cannot settle: (a) cap admission order — first-come
admission realized 23.1% where the uncapped fire set realized 39.7%, so the
caps as sequenced cost money in this window; (b) the rotten-leg flag — 94%
of fires carried one and the set still profited, so either the flag is too
loose to mean anything or rotten legs are not what loses money here.

**The wall:** still point-in-time snapshot density — named in §4 — not the
missing families and not the scanner. Until covered-leg pricing at creation
time rises above ~2% of flow (denser NBA/NHL banking, NFL game-line banking,
PROT-series index coverage), every taker measurement on banked flow will be
a cadence-selected slice, and the production recorder remains the only path
to an unselected sample. That step is unchanged and still Luc's call.

## Artifacts

All under `~/workspace/beezy/rfq-fullbank-run/`: `evaluable_combos.jsonl`
(population), `evaluable_records.jsonl` (30,398 harness records),
`gating_results.json`, `leg_audit_results.json`,
`leg_results_derived.json` (22,483 derived leg outcomes), `families.py`
(taxonomy), and the driver scripts (`prep_and_mix.py`, `gating.py`,
`leg_audit.py`, `leg_outcomes.py`, `freqs.py`, `post_analysis.py`,
`census.py`). Harness and gating logs alongside. No repo files were touched;
the worktree is clean at 9c2d58a.
