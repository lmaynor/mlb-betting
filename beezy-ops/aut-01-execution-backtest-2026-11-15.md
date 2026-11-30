# AUT-01 step b: execution backtest for the Autopilot gates — Nov 15, 2026

Step a (aut-01-replay-verification-2026-11-15.md) replayed the ruling's gates over final-state archives and one executor pass. This step runs the deeper backtest step a could not: first-sighting semantics, the executor's own shrunk probability, a computed dispersion gate, fill simulation, and CLV, over every banked intraday source the inventory below supports. Gates per RUL-20261115-autopilot-design §3/§5: net EV floor 1.5% (Novig form; Kalshi 2.30% gross form alongside), EV cap 10%, odds ceiling +300 (ask >= 0.25), consensus anchor n_books >= 4, dispersion <= 0.04. Production shrink (mlb/execution/kalshi/gates.py + config.py): p_hat = p_side − h, h = 0.005 + 0.001/min × max(0, age_min − 5) + 0.5 × disp. CLV definitions per the house's own Novig gate (ev/novig/clv_gate.py): primary = same-book price-ratio CLV, (decimal_entry / decimal_close − 1) × 100; secondary = consensus confirm, (closing leave-venue-out consensus fair / entry price − 1) × 100.

## Verdict

**The eligible stream survives production semantics on volume and on consensus-relative value. It does not survive on the CLV measure the house itself treats as primary, and the NHL half of it has existed for only three days.**

- Volume: 417 first-sighting signals over Nov 1–15 (NHL 120, NBA 297), and 309 of them in Nov 13–15 alone. The Phase 0 volume bar (150 in 14 days) clears on rate in the current feed regime, under every variant computed, including a 15-minute consensus-age shrink (196 signals).
- CLV splits by measure, identically in both designs. Consensus-confirm CLV clears the ruling's +1.50% bar in every market (NHL SOG +3.6% to +4.3%, NBA threes +2.7% to +3.0%, NBA rebounds +1.7% to +2.2%). Same-book price CLV does not (SOG +1.41% reconstructed / +0.85% on the executor's own fills population, threes +1.10% to +1.17%, rebounds +0.78% to +1.58%, medians at or near 0). Novig's own price is sticky into the close snapshot; the consensus says the fills beat the closing fair, Novig's closing quote mostly does not confirm it. Judged as a package against the ruling's bar, **net CLV >= +1.50% is NOT met**.
- The anchor question from step a is answered, and it is the fragile point: on the NHL feed as configured before Nov 13, **zero** candidate evaluations in 12 days had a 4-book consensus — the anchor was unsatisfiable and the NHL stream did not exist. It exists now only because the DEC-08 accumulator's book set changed on Nov 13. Even now, 76% of NHL signals sit at exactly 4 books, the minimum.
- Saves remain negligible: 3 signals in 15 days, price CLV −0.56% (n=3).

## Step 1 — data inventory

Every banked, timestamped intraday source for NHL SOG, NHL saves, NBA threes, NBA rebounds:

| Source | Coverage | Granularity | Fields | Closes for CLV? |
|---|---|---|---|---|
| OddsAccum raw props (DEC-08 accumulator, The Odds API) — `OddsAccum/icehockey_nhl/raw/{day}/props_{HHMM}.json`, `OddsAccum/basketball_nba/raw/{day}/props_{HHMM}.json` | NHL Oct 15–Nov 15, 2026; NBA Oct 16–Nov 15, 2026 | 10 snapshots/day (0001–2231 ET) through Nov 12; Nov 13: 12 NHL / 17 NBA; Nov 14: 48 / 28; Nov 15: 7 NHL (partial day) / 38 NBA — ~5-min in-window cadence after the DEC-08 go-live on Nov 13 | Per-book American Over/Under prices by player/market/point; Novig carried as a book (absent from the NBA pull on some early days, e.g. Nov 5); book set grows over the window (NHL 8 books Nov 5 → 11 Nov 14; NBA 8 → 16). NHL markets include player_saves (1,827 book-market instances feed-wide). **No size/depth anywhere.** The dated-folder CSVs carry only best price + best book + n_books; the raw JSON is the usable form | No dedicated closing pull. Last pre-commence snapshot is the close proxy (same proxy class clv_gate.py specifies for NFL) |
| Novig shadow ledger — `Novig/shadow_ledger/{day}/*.jsonl.gz` | NFL shadow loop: Oct 12 (banked Nov 5), Nov 5, 7, 8, 9, 11, 12, 14, 15 (13–128 chunks/day). NHL: **one pass**, Nov 12 (`20261112T194535Z-1_cd7c8053.jsonl.gz`). NBA: none | NFL loop fires every ~2–3 min on game days; NHL pass is a single 19:43 UTC evaluation | Decision rows record ask, p_cons, p_hat, n_books, and disp + shrink_h + consensus age in inputs_json — the only production-input record that exists. Orders/fills rows record limit price, fill count, filled cost (paper mirror against the production public book). No depth/size. No closing fields | No (the `_verdicts/latest.json` file is the NFL gate's) |
| EVSweep final-state archives — `EVSweep/{nhl,nba}_props/archive/{day}.json` | NHL game days Oct 26–Nov 15; NBA Oct 21–Nov 15 | One final state per day (updated ~02:57 UTC next day) | p_over_model / p_over_market / p_over_blend, best prices + books, n_books, n_sharp. No per-book prices, no Novig-specific price, no dispersion | Yes, as an independent closing consensus (p_mkt_side), ParlayAPI + BettingPros sourced |
| EVSweep dated folders — `EVSweep/{nhl,nba}_props/{day}/book_outliers_{173618,223640}.csv`, `graded.csv` | Same days as archives | 2 snapshots/day (17:36, 22:36 UTC) | The outlier scan's flagged rows only (NHL Nov 12: 18 rows), with p_fair, ev, n_books, disp; graded.csv adds result/profit. Pre-selected population — not a backtest substrate | Settled results for the flagged subset only |
| NHL paper_track — `NHL/paper_track/snapshots/{day}.jsonl`, `settled/` | Nov 1–15, 2026 (settled from Nov 2) | 22 snapshots/day, 30-min cadence (Nov 12: 9,913 rows, 16:11–02:41 UTC) | ts, commence, player, stat, line, p_model, p_mkt, best over/under odds + book, n_books. Stats: assists, points, goals, saves — **no SOG rows**. No per-book prices, no Novig ask unless Novig is best, no dispersion → cannot support the shrunk executor computation. Context for saves only; excluded from the headline | Settled outcomes, not closing prices |
| Novig maker study (NOV-03) — `Novig/maker_study/2026-11-14/`, `2026-11-15/` | Nov 14–15, 2026 | ~2–5-min chunks | NHL SOG maker quotes: p_cons at post, Novig bid/ask at post, p_cons at fill+5m/+30m; p_cons_close null in sampled rows. A maker population (posts, not takes) — excluded from the taker backtest | Not banked in the sample |
| ParlayAPI intraday bank — `EVSweep/nfl_props/raw/**`, `consensus.json`; LAD-01 alt-ladder sink `EVSweep/nfl_props/alt_ladder/` | NFL only, Oct 4, 2026 onward | Sweep cycles | Per-book fairs (the production consensus's own substrate) | **NFL only. `EVSweep/nhl_props/raw/` and `EVSweep/nba_props/raw/` do not exist (verified)** — the production consensus's intraday history is not banked for the eligible markets |
| BettingPros parquet — `Odds/bettingpros_{nhl,nba}/{stat}/{day}.parquet` | Daily files 2022 → Oct 14, 2026 | Daily | Historical odds_history partitions (the corpus the mirror backtest validated) | Historical closes, but the series ends a month before the window |
| BNK-01 CLV banker (PR #221) | Kalshi-side closing ledgers (MLB-era executor) | — | The Novig CLV instrument is ev/novig/clv_gate.py, which reads the shadow ledger + EVSweep raw closes — a substrate that exists only for NFL | No banked Novig-prop closing panel for NHL/NBA beyond the proxies used here |
| NHL/lines/ | Nov 11–14 | Daily | Forward line-combination (lineup) data — not odds. Not used | — |

**Scope consequence.** The backtest rests on two designs. Design B reconstructs the executor's inputs from the OddsAccum raw feed (per-book prices → leave-Novig-out median fair + MAD dispersion → production shrink) at every snapshot, Nov 1–15. Its consensus is computed over the accumulator's book set, which is **not** the production ParlayAPI pack; the gate arithmetic and shrink are production's. Design A replays the one banked production-input record (the Nov 12 NHL executor pass) under the ruling's gates and uses its real paper fills. Where the two designs agree, the finding is cross-validated; where only Design B speaks (NBA, multi-day), it carries the reconstruction caveat.

## Step 2 — method and fill assumptions (stated up front)

- Consensus per snapshot: modal line = the point with the most non-Novig books quoting both sides; per-book fair = 2-way devigged implied prob at that line; p_cons = median of fairs (production's definition), disp = MAD of fairs, n_books = count of contributing books, Novig excluded throughout.
- Evaluation at every snapshot where the side is quoted by Novig at the modal line and the snapshot is at least 10 min before commence (production close_buffer_min). Both sides evaluated, as production does. Headline shrink uses consensus age 0 (fire on a fresh snapshot); a 15-min-age variant is reported as sensitivity (the Nov 12 production pass consumed a 16.4-min-old consensus).
- First-sighting: an intent (event, player, market, line, side) fires at its first gate-passing snapshot; later passes are suppressed. Signals are deduped by event across day folders.
- Fills: no depth is banked anywhere, so every fill is **"assumed at ask"** — the signal fills at the banked Novig ask, which by construction is within the ruling's limit ceiling (signal price + 1.0pp). Reported separately from Design A's real paper fills. A latency stress variant re-prices each signal at the *next* snapshot's Novig quote for the same line: fill if that ask is within the ceiling, at that ask; the slippage distribution of the filled subset is truncated at +1.0pp by construction, so the informative stress statistic is the ceiling-breach rate, not the mean.
- CLV close: the last snapshot for the same event before commence, after the entry, at the same modal line (a moved line = unusable close, counted as coverage loss, mirroring clv_gate's survivorship rule). Two measures per fill: same-book price CLV (Novig's closing quote vs entry) and consensus-confirm CLV (closing consensus fair vs entry). Design A adds the EVSweep archive's final-state consensus as a second, independent close.
- Not applied (production extras the ruling's gate set does not list, or the data cannot support): the lag-signature reject (needs ~60-min lookback pairs at production cadence), the kdev news check (partly proxied by the 10% EV cap), Novig book-state checks (no book state in the feed). Where a dataset cannot support the shrunk computation (paper_track), it is excluded from the headline, per the brief.

## Results

### Funnels (candidate side-evaluations → gate passes)

Design B, Nov 1–15, age-0 shrink:

| Stage | NHL (SOG + saves) | NBA (threes + rebounds) |
|---|---|---|
| Candidate evaluations | 10,644 | 18,600 |
| n_books >= 4 | 1,850 | 8,610 |
| disp <= 0.04 | 1,850 | 8,610 |
| ask >= 0.25 | 1,850 | 8,610 |
| EV >= 1.5% (Novig form) | 223 | 473 |
| EV <= 10% cap → **pass** | **222** | **471** |
| Kalshi form (EV >= 2.30%, capped) | 155 | 294 |
| First-sighting signals | **120** (SOG 117, saves 3) | **297** (rebounds 174, threes 123) |
| Signals at 15-min-age shrink | 98 | 98 |

Design A, Nov 12 NHL executor (recorded production inputs; step-a's endpoint reproduced exactly):

| Stage | Decisions |
|---|---|
| Banked decisions | 182 |
| With a recorded ask + p_hat (65 were rejected before pricing) | 117 |
| n_books >= 4 | 109 |
| disp <= 0.04 | 109 |
| ask >= 0.25 | 109 |
| EV >= 1.5% | 19 |
| EV <= 10% cap → **pass** | **18** (all SOG; Kalshi form 12) |

The binding gates are the anchor and the post-shrink EV floor, in that order. **Dispersion binds on essentially nothing**: across 8,854 snapshot-market records with n_books >= 4 in Design B, dispersion's p50 is 0.0057, p99 is 0.0214, max is 0.0450, and 0.011% exceed 0.04; in Design A it removed 0 of 109 after the anchor. The 0.04 dispersion gate is a real computed gate that the current feeds almost never trip. The +300 band likewise removed nothing beyond the earlier stages in either design (longshot asks fail the EV floor first, because a cheap ask against a fair consensus is exactly what the floor-plus-shrink rejects only when the edge is thin — the band's work is done by the floor at these prices).

### The anchor, by day (the open question from step a)

Share of candidate evaluations with a satisfiable anchor (n_books >= 4):

| Window | NHL | NBA |
|---|---|---|
| Nov 1–12 | **0 of 5,822 (0%)** — zero evaluations at >= 4 books on any of the 12 days | 2,862 of 11,138 (26%), ramping: 8% on Nov 1, 61% on Nov 12 |
| Nov 13–15 (current feed) | 1,850 of 4,822 (38%) | 5,748 of 7,462 (77%) |

Book count at first sighting: NHL signals sit at 4 books (92), 5 (27), 6 (1); NBA at 4 (106), 5 (90), 6 (48), 7 (32), 8 (13), 9 (6), 10 (2). The NHL stream lives at the anchor's minimum. The pre-Nov-13 NHL zero is a feed fact, not an edge fact: the accumulator's NHL pull carried too few both-sides books at the modal line (8 books total, three of them DFS) until betmgm/betrivers/parx/hardrock joined around the DEC-08 go-live on Nov 13. NBA's Novig quote was missing from the pull entirely on some early days.

### Fills and slippage

- Design B: 417 fills, all **assumed at ask** (no depth banked). Latency stress (re-price at next snapshot): NHL 80 filled / 19 ceiling breaches / 21 no-next-snapshot → 81% fill among intents with a next look; NBA 168 / 56 / 73 → 75%. Mean slippage among stress-filled is −0.14pp (NHL) / −0.38pp (NBA), a ceiling-truncated figure reported for completeness, not as a slippage estimate.
- Design A: the 8 intents the shipped gates executed all **filled** in the production-book shadow (fill VWAP = decision ask on all 8; measured slippage **0.000pp**, n=8, one evening, paper mirror). The file's other 8 orders are the paper-sandbox mirror of the same intents and all went NO_FILL against the sandbox book — a different book, reported for completeness, not counted against the shadow fill rate. The 10 passes recovered by the floor move were never attempted; their fills are assumed at ask.

### CLV (per simulated fill with a usable close)

| Market | Design | n | Same-book price CLV | Consensus-confirm CLV |
|---|---|---|---|---|
| NHL SOG | B (accumulator close) | 95 | **+1.41%** (median 0.00, 49% positive) | +4.26% |
| NHL SOG | A (accumulator close) | 12 | **+0.85%** | +4.06% |
| NHL SOG | A (archive close, independent) | 18 | — | +3.59% |
| NHL saves | B | 3 | −0.56% | +5.36% |
| NBA threes | B | 97 | **+1.10%** | +2.72% |
| NBA rebounds | B | 111 | **+1.58%** full window; **+0.78%** Nov 13–15 (n=75) | +2.21% full; +1.69% Nov 13–15 |
| NBA combined | B, Nov 13–15 | 149 | **+0.98%** (median 0.00, 46% positive) | — |
| NBA combined | B signals Nov 12–15 vs archive close (designated-side subset, 58 of 226 matched) | 58 | — | +1.94% (threes +2.74%, rebounds +1.29%) |

Close coverage: NHL 98 of 120 signals (82%); NBA 208 of 297 (70%). Losses: line moved off the entry point (30), Novig unquoted at the close snapshot (44), no later snapshot (37). Sub-window CLV figures are cut at Nov 13 00:00 UTC (the DEC-08 go-live boundary, ET Nov 12 evening onward); per-day counts elsewhere use ET days, so boundary games account for small count differences between the two cuts.

The pattern is consistent across two independent consensus constructions (accumulator feed, ParlayAPI archive) and the production-input pass: the closing consensus fair sits 2–4% above the entry ask, while Novig's own closing quote confirms only about 1%. Novig's price is sticky — the median fill's same-book price move into the close snapshot is exactly zero. Two readings exist and the banked data cannot separate them: Novig's close is stale and the consensus beat is real, or the consensus (built partly from DFS books in Design B) is the stale side. Design A's archive cross-check (+3.59% on the executor's own 18, from the production book pack's final state) weighs against the second reading for SOG, but it is still a consensus measure, not a price measure.

### Phase 0 bars (RUL-20261115-autopilot-design §6), judged

| Bar | Testable? | Result |
|---|---|---|
| >= 150 eligible signals in 14 days | Yes | **PASS on rate.** 309 signals in Nov 13–15 alone (NHL 120 + NBA 189, ET days); 417 over Nov 1–15; 196 at 15-min-age shrink. Regime caveat: the NHL contribution exists only since the Nov 13 feed change, and Nov 15 NHL is a partial day (7 snapshots) |
| >= 50% theoretical fill within 15s / 1.0pp | **No** — no seconds-scale book is banked | Proxies only: 8/8 production-book shadow fills at the ask (Design A, n=8, one evening); next-snapshot stress fill 75–81% at latencies of minutes to ~2h, with 19–25% ceiling breaches. Consistent with the bar; does not establish it |
| Mean simulated slippage <= +0.35pp | Partially | The only seconds-scale measurement (Design A, n=8) is 0.000pp — inside the bar, but it is a paper-mirror fill at the limit price, not a live-book measurement. The stress distribution is ceiling-truncated and cannot be averaged honestly. **Not contradicted; not established** |
| Net CLV >= +1.50% at close | Yes | **NOT MET as a package.** Consensus-confirm CLV passes in every market (+1.7% to +4.3%). Same-book price CLV — the primary measure in the house's own clv_gate — fails in every market (+0.78% to +1.58%, medians ≈ 0) |

### Sensitivity: consensus age is a first-order volume variable

Firing on a 15-minute-old consensus (h +1.0pp) cuts NBA signals from 297 to 98 (−67%) and NHL from 120 to 98 (−18%). NBA edges cluster just above the floor; NHL SOG edges are fatter. A Phase 0 that polls on the sweep's 30–120-min publication cadence instead of firing on fresh snapshots would lose most of the NBA stream before any other gate is consulted. (The Nov 12 production pass consumed a 16.4-min-old consensus and still produced 18 passes — because those were SOG edges.)

## What the banked data cannot test, and the capture that closes it

1. **Fill rate and slippage at production latency (15s).** No source banks Novig's book at seconds scale, and no source anywhere records Novig depth/size — every Design B fill is assumed at ask. The missing capture is the one already identified in step a, now with a sharper purpose: run `novig-paper-executor-nhl` (and an NBA sibling once NOV-02's wiring is provisioned) on a game-day schedule for ~a week. Its decision+fill rows are the only instrument that measures fills and slippage at real latency. The reason is no longer volume (proven) — it is fill/slippage measurement and a real closing record.
2. **A true closing panel for NHL/NBA Novig props.** CLV here rests on the last accumulator snapshot before commence (up to ~2h early in the coarse regime) and on consensus closes. The NFL pipeline has the real thing (EVSweep raw bank + clv_gate closes); the eligible markets do not. The capture that closes it: bank the sweep's per-cycle consensus snapshots for nhl/nba props the way nfl_props/raw is banked (or extract a closing-lines panel from the accumulator's now-5-minute snapshots: last pre-commence Novig quote + consensus per market, banked daily). Until then, same-book CLV is measured against a proxy close that is biased toward zero by Novig's stickiness and by early snapshot timing.
3. **Saves volume.** The feed carries the market, but Novig/consensus alignment at a modal line is rare (3 signals in 15 days, all in the fine-cadence window) and the candidate pool is goalie-confirmation-bound. Only scheduled executor passes on game days grow this sample; no archive mining will.

## Bottom line for the build decision

Proceed on volume — with the regime caveat written into the Phase 0 plan: the stream's existence is contingent on the accumulator's current book set, and Phase 0 should alarm on the anchor-satisfiability rate (share of evaluations at >= 4 books) as a feed-health metric, since that is the gate that silently zeroed the NHL stream for 12 days. Do **not** proceed on the claim that the stream beats the close by the ruling's bar: on the house's primary CLV measure it does not (+0.8% to +1.4%, median zero), and the +1.50% figure survives only on the consensus-confirm measure. Phase 0's instrumentation list from step a (funnel by gate stage) should add: per-fill same-book closing CLV banked from a real closing capture, fill/slippage at production latency from scheduled executor passes, and consensus age at fire time as a logged field — because the age term, not the EV floor, is the largest single volume lever after the anchor.

*Method note: all counts computed in this session from the cited banked objects (downloaded and parsed locally; no production code or data modified). Analysis scripts: ~/workspace/aut01b-scratch/designB.py (feed reconstruction) and designA.py (executor replay + CLV joins); result JSONs alongside them. Gate and shrink definitions: RUL-20261115-autopilot-design §3/§5/§6; mlb/execution/kalshi/{gates,config}.py; ev/novig/{exec,clv_gate}.py in ~/workspace/mlb-betting-main. Step a: aut-01-replay-verification-2026-11-15.md.*
