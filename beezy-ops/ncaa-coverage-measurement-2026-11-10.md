# NCAA coverage measurement for Kalshi RFQ combo legs — 2026-11-10

Read-only measurement. No code changed, no PRs, nothing scheduled. One-off probes only.
Question (Luc, Nov 10, 2026): measure BettingPros and ParlayAPI first, then decide whether NCAA gets wired
into RFQ coverage or left out entirely. Scope refinement (same day): coverage is measured **per RFQ leg
demand** (the games/markets that actually appear in Kalshi combo flow), not blanket full-slate; and a
third column, **Kalshi's own odds**, is measured and framed honestly (it cannot be the fair-value anchor).

Method note: the Nov 3 study's corpus file (`combos_full.jsonl`) no longer exists locally (it lived in a
prior session). The demand universe below is therefore two lenses: (a) the Nov 3 study itself
(169,186 settled combos, Oct 16–Nov 1), and (b) a **fresh pull with the repo's own puller**
(`scripts/kalshi_rfq_replay.py pull`, Nov 1–10 closes, all 36 four-hour windows hit the page cap, so it
is a sample of 74,239 traded settled all-sport combos out of 288,000 scanned markets — same sampling
caveat as the original study). Gate math everywhere uses the pricer's actual `leg_gate`
(`ev/kalshi_rfq_pricer.py`): **n_books ≥ 2, dispersion (MAD of per-book de-vigged fair probabilities)
≤ 0.08, row age ≤ 1500 s**, with per-book de-vigs computed by the same helpers `slate_rows` uses
(`ev/kalshi_game_legs._p_home/_totals/_spreads`), DFS books and Kalshi excluded, Kambi clones folded.

---

## 1. The demand universe: what "NCAA coverage" must mean

### Nov 3 corpus (from the study)
NCAA = **241,729 legs (19.4% of all legs), priced 0%**. NCAAF series: `KXNCAAFGAME` 119k,
`KXNCAAFSPREAD` 49k, `KXNCAAFTOTAL` 25k, `KXNCAAFTEAMTOTAL` 8k, `KXNCAAF1HTOTAL` 7k (sum ≈208k; the
residual ≈34k is NCAAB and smaller NCAAF series, not itemized in the study). **Zero NCAA player-prop
series appear anywhere in the leg universe.** The demand is game markets only.

### Fresh pull, Nov 1–10, 2026 (measured today)
74,239 combos, 592,257 legs. **NCAA legs: 130,099 (22.0%).** Combos containing ≥1 NCAA leg: **20,823
(28.1%)**, carrying 24.3M contracts of volume in the sample; their median traded price is 0.126 and 75%
sit at ≤0.35, i.e. inside the pricer's longshot band.

| Leg family | Legs | Distinct events requested | Share of NCAA legs |
|---|---:|---:|---:|
| NCAAB moneyline (`KXNCAAMB/WBGAME`) | 58,010 | 573 | 44.6% |
| NCAAF moneyline | 23,057 | 231 | 17.7% |
| NCAAF spread | 15,533 | 163 | 11.9% |
| NCAAF total | 9,641 | 113 | 7.4% |
| NCAAB spread | 8,674 | 227 | 6.7% |
| NCAAB total | 7,163 | 263 | 5.5% |
| NCAAF team total | 2,778 | 77 | 2.1% |
| NCAAF 1H total | 2,209 | 82 | 1.7% |
| NCAAB 1H (`KXNCAAMB1H`) | 1,074 | 99 | 0.8% |
| NCAAF 1H moneyline (`KXNCAAF1H`) | 679 | 72 | 0.5% |
| NCAAF 1H spread | 663 | 38 | 0.5% |
| NCAAF 1Q total / 1Q ML / 1Q spread | 618 | 12–36 | 0.5% |

Two structural facts drive everything below:

* **The single biggest NCAA family is women's basketball moneyline.** `KXNCAAWBGAME` alone is 32k legs in
  the raw series tally; the NCAAB moneyline bucket's 573 events include **261 women's events** (≈30k of
  the 58k legs — the Nov 3 study's unexplained residual is largely this). Neither candidate source
  carries women's college basketball at all (verified below). Roughly **23% of NCAA legs are unreachable
  by any source in the stack**, before any quality question.
* **The reachable demand is concentrated.** Men's ML/spread/total = 109,908 legs (84.5% of NCAA legs)
  across only ~800 distinct events/week (231 NCAAF + 573 M/W NCAAB event tickers, with spread/total
  events a subset of the ML events). Combo-blocking power: in **20,145 combos (27.1% of all combos)**
  every non-NCAA leg is in an already-covered sport (NFL/NBA/NHL), so NCAA is the *only* coverage
  blocker; in **17,688 (23.8%)** the NCAA legs are exclusively main ML/spread/total. (Upper bounds:
  those combos also still need their covered-sport legs fresh at quote time.)

---

## 2. ParlayAPI (measured live today via one-off Cloud Run job `ev-parlay-probe`)

Probe spent **18 credits total** (2 slate calls × 3, 2 event-props calls × 6), pool 81,413 → 81,398
(headers read per call; raw result banked at `probes/ncaa_coverage_probe_20261110_162526.json`).
Sport keys confirmed in the catalog: `americanfootball_ncaaf`, `basketball_ncaab` (both active; no
women's key exists).

### Game lines — whole slate, one call per sport (3 credits: h2h + spreads + totals)
Current slates: NCAAF 112 events, NCAAB 62 events. Effective books = after the pricer's exclusions.

| Market | Events w/ market | Median eff. books | Min | Gate pass (≥2 books & MAD ≤ 0.08) | Median MAD |
|---|---:|---:|---:|---:|---:|
| NCAAF ML | 105 | 5 | 1 | **78.1%** | 0.0016 |
| NCAAF spread (modal anchor) | 91 | 4 | 1 | **83.5%** | 0.0014 |
| NCAAF total (modal anchor) | 106 | 5 | 1 | **96.2%** | 0.0022 |
| NCAAB ML | 61 | 7 | 1 | **88.5%** | 0.0052 |
| NCAAB spread (modal anchor) | 58 | 5 | 1 | **94.8%** | 0.0024 |
| NCAAB total (modal anchor) | 59 | 5 | 1 | **94.9%** | 0.0011 |

Dispersion is never the binding gate (median MAD ≈ 0.002, forty times under the 0.08 cap; whenever
≥2 books quote, the gate passes). The binding constraint is **book count on far-out games**: the failures
are 1-book events, concentrated in games days from tip/kick (the slate call returns the whole week).
Near game time the counts rise (BettingPros' game-day numbers in §3 show the same shape from the other
side: 15–16 books). Note the denominators are *games with any quote in that market*; ~19% of NCAAF
slate events had no spread anchor at all at probe time (Tuesday, for Saturday games).

Props: the event endpoint bills per (event × market); on the two richest Tuesday NCAAF events, 10
requested markets cost 6 credits and returned almost nothing — one event empty, one with
`player_anytime_td` at 3 books and `player_pass_tds` at 1 book. There are no NCAA prop legs in the
demand universe, so this only confirms there is nothing to buy here. Team totals and 1H markets did not
appear in either the slate or the event responses (not proven nonexistent API-wide; they are not in the
standard market set, and §5 shows the demand for them is small).

### Targeted vs blanket cost (Luc's question)
Blanket slate polling is already nearly free because billing is per market per *slate*, not per event:
3 credits pulls every NCAAF event and book at once. The honest comparison:

| Design | Credits/month | What it buys |
|---|---:|---|
| Blanket, both sports, 25-min cadence (matches the 1500 s gate), 24/7 | ≈ **25,900** (NCAAF season) / ≈ 17,300 (NCAAB-only months) | Full-slate rows always fresh |
| Blanket, game windows only (NCAAF ~70 h/wk; NCAAB ~105 h/wk) | ≈ **15,500** | Same, minus dead hours |
| Targeted: game-day windows + only flow-demanded events (~800/wk) at 25-min cadence | ≈ **12,000–14,000** | Same leg coverage where demand exists |

**Targeting saves only ~20–45%, not an order of magnitude**, because the slate call cannot be partially
billed — the only levers are *when* you call and *whether* you call both sports. The real cost driver is
the 1500 s staleness gate forcing a ≤25-minute cadence. Two cheaper shapes exist: poll at 25 min only in
the hours around actual RFQ flow (the recorder's active windows), or widen the game-line staleness gate
for NCAA (an owner risk call, flagged in the Nov 3 study for game lines generally: the same issue already
makes banked BestBook rows usable only ~25 min/hour). At a 60-minute cadence with a widened gate,
blanket both-sport coverage costs ≈ **7,300 credits/month**.

Freshness is achievable at any of these cadences: a slate call returns in seconds, so rows can be
stamped well inside 1500 s. The staleness risk is scheduling discipline, not the source.

---

## 3. BettingPros (free; measured from the live feed and from the repo's own banked files)

### What the repo banks today
* **NCAAB game lines only**: `ev/ncaab_banker.py` (probed 2026-11-03) crawls /v3 markets 224 ML / 225
  total / 226 spread hourly (Nov–Apr, schedulers ENABLED, verified today) into
  `Odds/bettingpros_live/ncaab/game_lines_latest.json`, joined with Kalshi + BestBook by
  `ncaab_board` into the Game Lines board. **Only a `latest` file exists — no snapshot history**, and
  the banker drops consensus/DFS/sharp-kind books (Novig/ProphetX/Kalshi are kept as rows).
* **NCAAF: nothing is banked.** No banker, no board, no adapter.
* Props history crawler (`bettingpros_props`) covers NFL/NBA/NHL only. Catalog check today: NCAAF *does*
  have a player-props catalog (ids 435–459: passing/rushing/receiving yards, TDs, etc.) and NCAAB has
  points (269) and rebounds (270) — but see the depth check below.

### Measured depth (live feed, today; books counted with the banker's own rules, modal line)
| Slate | ML | Spread | Total |
|---|---|---|---|
| NCAAF Tue Nov 10 (3 MACtion games, game day) | 15–16 books, gate 3/3 | 9–15 books, gate 3/3 | 12–15 books, gate 3/3 |
| NCAAF Sat Nov 14 (118 events, 4 days out) | median 15 books; ≥2 books on 72/101 quoted games; gate 72/101 | 56 games quoted, median 13 books, gate 56/56 | 56/56, median 13 books |
| NCAAB Tue Nov 10 (61 events, game day) | median 15 books, gate 56/56 | median 12, gate 56/56 | median 11, gate 56/56 |

Cross-check from the **banked** NCAAB latest file (fetched 15:37 UTC today, 128 games priced): after
removing the Kalshi rows the file itself contains (they must never enter a consensus — §4), spread
56/56 and total 56/56 gate-pass at medians of 12 and 10 books; ML gate-passes 116/125 but the median ML
game has only 2 qualifying books (the long tail of tonight's 60+ game slate is 1–2 books deep).

Props depth is a catalog mirage: NCAAF pass_yds for Saturday returned 2 offers / 1 event / 1 player;
anytime_td returned offers for 15 events but exactly 1 player each. NCAAB points: 10 events, 1 player
each, books dominated by Fliff (DFS) and ProphetX. **BettingPros NCAA props cannot price a prop leg even
if one existed in the flow** — and none does.

Cost: **$0 and 0 credits**, forever. The price is engineering and cadence: the /v3 offers crawl is slow
by design (paged at 10, ~0.8 s/page) and hourly today, which collides with the 1500 s gate exactly like
BestBook does (rows usable ~25 min/hour unless the banker cadence rises to ≤25 min in game windows).

---

## 4. Kalshi's own odds (third column — measured, with the honest framing)

**What Kalshi cannot do:** supply the fair-value anchor. The pricer's consensus is deliberately
leave-Kalshi-out (the venue being quoted against is excluded in `kalshi_game_legs.EXCLUDED_BOOKS`, and
the BettingPros adapter excludes it for the same reason). A de-vigged "consensus" built from Kalshi's own
book would be circular: it would price our quotes off the counterparty's own market, import its
one-sided longshot padding, and fail the pricer's ≥2 *independent books* premise. Every Kalshi number
below is therefore graded as **telemetry, not fair value**.

**What Kalshi actually offers on these markets (public API, today):**
* Open inventory right now: NCAAF GAME 516 markets / 258 events; SPREAD, TOTAL, TEAMTOTAL and 1H series
  each 900–1,000+ markets (page-capped counts) across 35–67 events per series; NCAAB GAME 366/183,
  SPREAD 739/56, TOTAL 877/56. Kalshi lists **every half-point rung**, which neither other source does.
* Order-book quality on the traded rungs (sampled top-volume markets per series): **main ML/spread/total
  markets are tight and deep** — spreads of 1–2¢ (median 2¢; GAME moneylines 1¢ near tip, sampled today:
  bid/ask 0.51/0.52 Ohio–Miami (OH) with ~189k contracts within 5¢ of best on the YES side) and
  6k–190k contracts of depth within 5¢. Team totals similar (1–2¢, ~20k depth).
* **The tail is not tradeable at size**: 1H totals sampled at 23–89¢ quoted spreads with 87–772 contracts
  of depth; the mass of moneyline markets are one-sided longshot books (0.01/0.99 with huge nominal depth
  at placeholder prices — e.g. 925k contracts stacked at 0.99 on a game that has not started).
* The combo market itself is the RFQ context made public: NCAA-containing combos in the fresh sample
  carried **24.3M contracts** of traded volume, median price 0.126 — this is real, priced flow, and it is
  where markout would be measured. (Authenticated RFQ stream data — request/response rates — is not
  public; the only RFQ tape in existence is the demo tape, per the RFQ audit.)

**Legitimate uses:** (1) **Movement/markout measurement** — Kalshi candlesticks and trade prints are the
ground truth for whether our would-be quotes would have been hit and what happened next (this is the
missing follow-up matcher fix's data source). (2) **Staleness/hot guards** — a Kalshi mid that has moved
hard against a banked consensus row is exactly the pricer's hot-scratch signal. (3) **Dislocation
signals** — Kalshi mid vs an independent consensus (ParlayAPI/BettingPros) is a real, tradeable-shaped
signal (the same shape Argon approved for soccer Direction 2). (4) **Coverage telemetry** — series and
rung enumeration (which strikes exist) for the targeted pull list. **Illegitimate use:** any of it as a
book in the de-vigged consensus, or as a dispersion input.

---

## 5. Gate simulation and unlock math

Per-leg gate pass rates are measured above (ParlayAPI live slate; BettingPros live + banked). They are
*event-level* rates on games carrying the market; flow-weighting uses the leg counts from §1 (legs
concentrate on bigger games, which are deeper — so leg-weighted pass rates should land at or above the
event-level rates; the numbers below use event-level rates, i.e. they are conservative).

| Source × market | Books/event (median) | Gate pass | NCAA legs unlocked (of 130,099 fresh / 241,729 Nov 3) | Combos fully unblocked* |
|---|---:|---:|---:|---:|
| **ParlayAPI** NCAAF ML | 5 | 78% | ≈18.0k fresh (≈93k Nov-3 basis) | — |
| **ParlayAPI** NCAAF spread | 4 | 84% (+interp rungs: modeled, §note) | ≈13.0k (≈41k) | — |
| **ParlayAPI** NCAAF total | 5 | 96% (+interp) | ≈9.3k (≈24k) | — |
| **ParlayAPI** NCAAB ML (men only) | 7 | 89% | ≈24.9k of 28.0k men's (≈—) | — |
| **ParlayAPI** NCAAB spread+total | 5 | 95% | ≈15.0k | — |
| **ParlayAPI subtotal (men's ML/spread/total)** | 4–7 | 78–96% | **≈80k fresh legs (62% of NCAA legs; 13.6% of ALL legs)** | **≈13,500–15,000 of 17,688 main-only-blocked combos** (joint per-leg pass, before freshness on covered legs) |
| **BettingPros** NCAAF ML/spread/total | 13–15 game-day; Sat spread/total quoted on only 56/118 events 4 days out | ~100% where quoted | Same families as ParlayAPI for NCAAF; NCAAB already banked | Same combos, **if** cadence ≤25 min in game windows; at today's hourly banking, freshness cuts the usable fraction to roughly 40% of hours |
| **BettingPros** NCAAB ML/spread/total | 10–15 (banked file, ex-Kalshi) | 93–100% | Already banked for the board; **not wired to the RFQ fair book** | Same, same freshness caveat |
| **Either source** team total / 1H / 1Q | n/a | **0%** (not in ParlayAPI's served set as measured; BettingPros has 1H-result and team-total *game-props* catalog entries — 274/202/209 — but depth was not verified and shapes do not match Kalshi's rung grammar without an adapter) | 0 of ≈8.6k fresh legs | 0 |
| **Either source** NCAA player props | 1 player/game, DFS-heavy | **0%** | 0 (and zero prop legs exist in demand) | 0 |
| **Kalshi** (all NCAA markets) | 1 venue, 1–2¢ spreads on main rungs | **n/a — excluded by design** | 0 as anchor (by construction, not by data) | 0 |

\* "Fully unblocked" = combos whose only uncovered legs are NCAA and whose NCAA legs all pass; other
legs' freshness/pricing at quote time is a separate, already-existing constraint. Nov 3's combo base:
41.3% of combos contained an uncovered-sport leg; NCAA wiring addresses the NCAA share of that.

Note on rungs: Kalshi lists every half-point; books quote 1–2 lines. The repo's interp machinery
(Normal(mu, sd), `GAME_INTERP_MAX_SD = 1.0`, dispersion penalty 0.02/SD) prices neighboring rungs as
`pooled` rows that inherit the thinnest anchor's book count. It needs an NCAA sd entry in `GAME_SD`
(college margin/total sd is larger than the NFL's 13.5/12.0 — a modeling input nobody has fitted here).
The leg shares above count only directly-quoted anchors; interp adds the adjacent-rung legs on top, at
modeled (not measured) quality, and the far rungs fail the dispersion gate by construction.

### The wiring that does not exist yet (any source)
Coverage is not a feed purchase; it is a build: `_COVERED_LEAGUES`/`ADAPTERS` know only NFL/NBA/NHL
(+soccer); `kalshi_game_legs` states NCAA explicitly not covered; `team_code_fn` has no NCAA branch; the
Kalshi code tables for ~130 FBS + ~360 D1 teams must be read from live markets (per-adapter discipline:
codes from the live API, fail closed on unknown); `GAME_SD` needs NCAA entries; and the RFQ daemon's
banked/live loaders (`BANKED_SPORTS = nfl/nba/nhl`) need the new sports registered. The BettingPros NCAAB
banker proves the team-identity problem is manageable (it banks raw source codes + names; there is no
cross-source code map for ~360 teams — the RFQ side needs the Kalshi-side table regardless).

---

## 6. Cost model vs the 100k pool

Current committed budget (`nba/config.py`, verified): NHL accumulator 34,400 + NBA accumulator 34,400
(both pacing ≈20,000) + NFL sweep 29,000 + soccer EPL 600 + UCL 600 + historical/test 500 + reserve
floor 500 = 100,000. **There is no unallocated line; every credit below is a reallocation.**

Argon's data/methods directions (Nov 10) already ruled on this pool: keep ParlayAPI and reallocate —
accumulator surplus (≈14k/mo of headroom at current pace) plus 10,000 credits to a **T-15 closing
snapshot job** (the CLV banker, Data D1), trim early NHL saves polls, and the 1,200 credits of EPL/UCL
game-line banking stay. Any NCAA spend competes directly with the T-15 banker for the same surplus.

| NCAA option | Credits/mo | Fits where |
|---|---:|---|
| ParlayAPI blanket, 25-min cadence, both sports, 24/7 | ≈25,900 (NCAAF months) | Exceeds the identified surplus; would force accumulator cuts or displace the T-15 banker |
| ParlayAPI blanket, game windows only | ≈15,500 | Roughly the accumulator surplus; still competes with T-15 |
| ParlayAPI targeted (flow events, game-day windows) | ≈12,000–14,000 | Same competition, smaller |
| ParlayAPI at 60-min cadence + widened NCAA game-line staleness gate | ≈7,300 | Fits inside surplus with T-15 intact; costs a risk-gate decision |
| BettingPros (extend the existing NCAAB banker pattern to NCAAF + wire both to the fair book) | **0** | No pool impact; costs crawl time and a ≤25-min game-window cadence |

Seasonality: NCAAF demand dies after the Jan championship (the flow's NCAAF legs are a Sep–Jan
phenomenon); NCAAB runs Nov–Apr with the March peak still unmeasured (the replay windows are Oct/Nov).

---

## 7. Recommendations

**ParlayAPI — leave it out as the NCAA anchor (do not wire for blanket polling).** The data is good
(78–96% gate pass, tiny dispersion) but it is the wrong purchase: it spends the scarcest resource in the
stack (the credit pool Argon just earmarked for the T-15 CLV banker) to buy coverage that a free source
matches or beats on game day. Keep the door open for two narrow uses if the free route disappoints:
targeted game-window polling for the ~231 NCAAF events/week the flow actually requests (≈12–14k/mo),
and as the second source where BettingPros' Saturday spread/total quoting is thin 4 days out (it fills
in by game day; RFQ flow concentrates near game time anyway).

**BettingPros — wire it (this is the NCAA route, if NCAA is wired at all).** $0, already in the stack,
already banking NCAAB game lines hourly with the exact quote shape the fair book consumes, game-day
depth of 10–16 books with ~100% gate pass where quoted, and an NCAAF catalog with the same three game
markets. The build is: an NCAAF sibling of `ncaab_banker`, a ≤25-min cadence inside game windows (or the
staleness-gate decision), Kalshi team-code tables for FBS + D1 men's, NCAA `GAME_SD` entries, and
registering the sports in the game-legs adapters. Women's basketball stays uncovered (no source carries
it) — accept losing ≈23% of NCAA legs, all of them moneyline.

**Kalshi — use it, never as the anchor.** Bank its NCAA books/candlesticks as telemetry: hot/staleness
guards against the BettingPros consensus, markout measurement for the shadow tape, and the dislocation
cross-check. Its 1–2¢ main-rung spreads also set the honest bar: on main NCAA rungs Kalshi's own book is
already tighter than the edge the pricer demands (3.5¢ floor), which is consistent with the Nov 3
finding that the lay edge, if it exists, lives in same-game combos and mispriced tails, not in main-line
NCAA legs.

**The leave-it-out case, stated fairly:** wiring NCAA unblocks at most ≈24% of combos (17.7k of 74k in
the fresh sample) and ≈62% of NCAA legs — but the Nov 3 edge study found the would-fill set at −21.5¢
with adverse selection doing the damage, and nothing in this measurement changes the edge picture, only
the coverage picture. If Luc's profitability gate stays closed, NCAA wiring is effort spent enlarging a
funnel whose bottom is unproven. If the production shadow tape ever validates the pricer, BettingPros
NCAA is the cheapest coverage expansion on the table and should be first in line.

---

## Appendix: probe inventory (all one-off, Nov 10, 2026)

* ParlayAPI: Cloud Run job `ev-parlay-probe` execution `ev-parlay-probe-mbtvw`, script banked at
  `probes/ncaa_coverage_probe.py`, result at `probes/ncaa_coverage_probe_20261110_162526.json`.
  **18 credits spent** (pool 81,413 → 81,398 by response headers; the /sports catalog read returned no
  credit headers, consistent with free). No schedule created; the job's standing config is untouched.
* Kalshi public API from this VM with the declared User-Agent: open-market census for 11 NCAA series,
  order books for 33 sampled markets (game-book detail re-sampled after a VM reboot wiped /tmp; saved at
  `~/workspace/beezy/ncaa-probe-kalshi-game-books.json`).
* Combo demand: `scripts/kalshi_rfq_replay.py pull --start 2026-11-01 --end 2026-11-10` (36 windows,
  all truncated at the 8-page cap; 74,239 traded settled combos analyzed).
* BettingPros: /v3 catalog enumeration for NCAAF/NCAAB; live offers for Nov 10 + Nov 14 via the repo's
  own `bettingpros_props` fetchers and `ncaab_banker` parsing rules; banked files
  `Odds/bettingpros_live/ncaab/game_lines_latest.json` (128 games, fetched 15:37 UTC) and
  `Odds/kalshi_live/ncaab/game_lines_latest.json` (123 games, 15:41 UTC) read from GCS.
* Known limits: event-level (not leg-weighted) gate rates for ParlayAPI; spread/total gate measured at
  the modal anchor only (interp rungs modeled, not simulated — the replay harness builds its fair book
  from banked NFL/NBA/NHL feeds and has no source-swap path for a hypothetical NCAA feed); NCAAB demand
  measured in the season's second week, not the March peak; women's events identified from the
  `KXNCAAW` prefix inside the NCAAB moneyline bucket.
