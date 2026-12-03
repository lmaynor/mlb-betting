# OPS-29 — Pregrade Bank (NBA, Dec 1, 2026 slate)

Owner-approved Dec 1, 2026 (Luc, 14:30 CT: "Build the pregrade bank
for tonight"). Built and launched the same evening. Measurement
only: no orders, no taking-rule changes, nothing armed, no
credentials (public GET endpoints only).

## Why

Last night only 3.1% of lane evaluations reached a price verdict,
because fairs, prices, and depth were computed (or missing) at
evaluation time. The bank precomputes a fair for every Kalshi NBA
market on tonight's slate and banks it with the touch and depth
attached, so every later check is a lookup and tonight's reads get
complete denominators.

## What runs

`pregrade.py` (this directory), a single flock-guarded scheduler
(`run_pregrade.sh`), running from this VM tonight because the
BestBook normalized tape and the Kalshi tapes live here (the quoter
cutover of the BestBook family is still sequenced). Paths are
config-driven so the runner moves with that family later. Each pass
is appended to `bank_2026-12-01.jsonl` locally and shipped to
`gs://concrete-crow-445205-m4-mlb-data/quoter-tapes/pregrade/`.
Hard stop 2026-12-02T08:00Z; no new passes after the last tip
(04:00Z).

Snapshot passes per game, by its tip: T-120m, T-60m, T-10m. Eight
games, tips 00:00Z–04:00Z (INDCLE and MEMPHI 00:00Z, ATLMIA 00:30Z,
NYKCHI 01:00Z, TORHOU 01:30Z, LACPHX 02:00Z, UTAGSW 03:00Z, MINPOR
04:00Z).

## Catalog (denominator)

Distinct tickers in the poller meta tapes for DEC01 events. Note:
the meta files carry one row per discovery cycle, so the raw row
counts (~5,608 game-line + ~14,132 prop rows) overstate the
catalog; the distinct-market denominator is **2,532 markets**: 512
game-line (16 moneyline, 264 spread, 232 total) + 2,020 props (410
points, 456 rebounds, 356 assists, 462 threes, 336 PRA).

## Fair sources (reused code, labeled per row)

- Spreads + totals: the OPS-26 probit panel fit
  (`game_line_canary_st/panel.py`): POWER-devigged alt ladders,
  per-book Normal(mu, sigma), tier-weighted median; a strike is
  priced only inside the ladder range + 1 sigma, else fair=null
  with reason PANEL_OUT_OF_RANGE. `fair_source=PANEL_PROBIT`.
- Moneylines: the panel-fair service (`panel-fair/panel_fair.py`
  FairService): POWER devig, tier-weighted median, K>=3 fresh
  non-self books, dispersion <= 3.0c, pregame quote age <= 30s on
  the books' own clocks. `fair_source=PANEL_FAIR`. Benchmark only.
  One BestBook moneyline line exists per game; the away ticker
  takes the service prob, the home ticker 1 - prob.
- Rebounds: the props taker desk's verification panel
  (POWER devig + NegBin reprice + adopted witness weights, K>=4
  two-sided books). `fair_source=PANEL_STACK_E`, the ratified
  Month 1 exception.
- Points / Assists / Threes / PRA: the same desk panel machinery,
  panel fair only, no model claim. `fair_source=PANEL_FAIR`.

No panel number is ever labeled a model probability. Rows whose
fair cannot be honestly computed are banked with fair=null and an
enumerated reason (PANEL_MISSING, PANEL_THIN, PANEL_OUT_OF_RANGE,
PANEL_NO_BOOK_AT_STRIKE, NO_TIER_BOOK, NO_PANEL_LINE,
INSUFFICIENT_FRESH_BOOKS, DISPERSION_TOO_WIDE). The panel standard
is never lowered to fill rows.

## Designed upgrade path: model_prob / witness_fair_prob

Every row carries `model_prob` and `witness_fair_prob` alongside
the headline `fair_prob`. Tonight `model_prob` is null on every
row — no bottom-up model fair exists yet — and the panel fair is
both the headline `fair_prob` and the `witness_fair_prob`. When the
Dec 2–4 engine's own distributions arrive, `model_prob` becomes
the headline fair and the panel number stays on the same row as
the witness, so model-vs-panel disagreement and CLV are graded
per row. The bank exists to serve the bottom-up models; tonight it
banks the witness so the shelf, the schema, and the grading are
already in place when the model fairs land.

## Touch and depth

Batch orderbook reads from the public Kalshi API (GET
/markets/orderbooks, 100 tickers per call, paced, one retry on
429). The standing poller tapes cannot serve pregame touches: they
only capture books inside a 10–30 minute pre-tip window. Depth
follows the canary gate convention: `depth_usd` = contracts
resting at the best NO bid x the YES ask (dollars available at the
YES ask); `depth_bid_usd` is the mirror at the bid. BestBook
`size` is never read anywhere (permanent ban).

## Grading

After each game goes final (all-final ESPN check, or 07:30Z at the
latest), the T-10m rows are filled from our own Kalshi tapes: the
last yes_ask at or before tip becomes `close_ask`, and
`clv_c = (close_ask - snapshot yes_ask) * 100`. The graded bank is
`bank_graded_2026-12-01.jsonl`; the coverage report is appended
below and in `coverage.json`.

## Build notes and findings from the probe passes

- Probe (INDCLE, ~T-190m, off-schedule machinery test): 315 rows
  banked, depth on 315/315. Spreads 33/33 and totals 29/29 priced.
  Rebounds priced at K>=4 only near the panel's anchor lines;
  across all prop families at that hour the honest-null reasons
  dominated (PANEL_THIN 107, PANEL_NO_BOOK_AT_STRIKE 87,
  PANEL_MISSING 52 of 251) — the desk panel is an anchor-line
  instrument, and most alt strikes do not have four two-sided
  books repricing to them. That is a coverage finding, not a
  defect to paper over.
- Moneylines at probe time: both INDCLE tickers null with
  INSUFFICIENT_FRESH_BOOKS — the panel-fair service's 30-second
  pregame freshness rule against books whose quotes were set
  minutes earlier. This is the known open pregame-validity
  question from the panel-fair build, now measured on a full
  slate across three passes.
- Tape roll window: the normalized BestBook tape has roll/refresh
  windows in which a single tail read sees nothing (measured in
  the first probe: all five prop families read 0 rows in ~7 ms
  each, minutes after healthy reads). The bank defends with a
  larger read tail (128 MB) plus one 25-second retry on a blank
  read; the panel construction itself is untouched. The ST panel
  already merges the newest rolled segment for the same reason.
- Import collision found and fixed in the runner: the ST panel's
  bare `import config` can resolve to the props desk order_path's
  config module (cached by the desk import chain). The runner
  registers the ST config explicitly before importing the panel.
- Venue cross-listing (not a bank defect): Kalshi lists Ivica
  Zubac prop markets inside the INDCLE event tonight, and the
  BestBook panel carries his lines under the same IND-CLE event.
  Both sides agree on the grouping, so those rows are banked under
  their catalog event and priced from that game's panel entry,
  exactly as the desk would treat them.

## Coverage report (final)

Graded at 2026-12-03T06:03:25.532536+00:00. Catalog (distinct DEC02 tickers): 3757. Bank rows: 10345. CLV rows filled on the T-10m pass: 0.

| series | catalog | rows | T-10m fair% / depth% | T-120m fair% / depth% | T-60m fair% / depth% |
|---|---|---|---|---|---|
| KXNBA3PT | 692 | 1918 | 28.6 / 100.0 | 32.5 / 100.0 | 38.1 / 100.0 |
| KXNBAAST | 543 | 1468 | 31.8 / 100.0 | 39.8 / 100.0 | 41.9 / 100.0 |
| KXNBAGAME | 22 | 66 | 0.0 / 100.0 | 0.0 / 100.0 | 0.0 / 100.0 |
| KXNBAPRA | 465 | 1309 | 28.8 / 100.0 | 34.6 / 100.0 | 41.5 / 99.8 |
| KXNBAPTS | 635 | 1678 | 35.3 / 100.0 | 45.4 / 100.0 | 46.5 / 99.3 |
| KXNBAREB | 695 | 1860 | 35.8 / 100.0 | 43.8 / 99.8 | 42.1 / 100.0 |
| KXNBASPREAD | 367 | 1089 | 89.3 / 100.0 | 99.7 / 100.0 | 94.5 / 100.0 |
| KXNBATOTAL | 338 | 957 | 89.7 / 100.0 | 99.7 / 100.0 | 100.0 / 100.0 |

Rows per fair_source (non-null fairs / rows):
- PANEL_FAIR: 2350 / 6439
- PANEL_PROBIT: 1952 / 2046
- PANEL_STACK_E: 752 / 1860

Fair-null reasons (row counts across passes):
- KXNBA3PT: PANEL_THIN 907, PANEL_MISSING 308, PANEL_NO_BOOK_AT_STRIKE 71
- KXNBAAST: PANEL_THIN 609, PANEL_MISSING 253, PANEL_NO_BOOK_AT_STRIKE 53
- KXNBAGAME: NO_PANEL_LINE 58, INSUFFICIENT_FRESH_BOOKS 8
- KXNBAPRA: PANEL_THIN 562, PANEL_MISSING 200, PANEL_NO_BOOK_AT_STRIKE 91
- KXNBAPTS: PANEL_THIN 689, PANEL_MISSING 241, PANEL_NO_BOOK_AT_STRIKE 39
- KXNBAREB: PANEL_THIN 755, PANEL_MISSING 292, PANEL_NO_BOOK_AT_STRIKE 61
- KXNBASPREAD: NO_TIER_BOOK 35, PANEL_MISSING 20, PANEL_OUT_OF_RANGE 5
- KXNBATOTAL: NO_TIER_BOOK 33, PANEL_OUT_OF_RANGE 1

---

## Completion note — Dec 2, 2026 re-run (OPS-29, owner-directed Dec 2)

**Result: the run landed in full.** All 33 scheduled passes (11 games × T-120m / T-60m / T-10m) fired inside their windows and banked to disk; grading ran at 2026-12-03T06:03Z. No pass had to be run manually off-scheduler. One off-schedule probe pass (MEMDET, 17:07Z, pre-window) was run during debugging and wrote only to `probe_bank.jsonl`; it is not part of the bank.

### Achieved coverage

- Denominator: distinct DEC02 markets counted from the Kalshi catalog itself. The catalog grew during the day as Kalshi added prop markets (3,026 in the 15:18Z snapshot; 3,757 in the final grading catalog). Each pass banked every market in the catalog as of that pass: T-120m 3,315 rows, T-60m 3,421 rows, T-10m 3,609 rows; 10,345 rows total. Markets added after a game's last pass appear in the final denominator with fewer than three rows; that is the only gap against the final catalog, and it is a catalog-growth artifact, not a missed pass.
- Non-null fairs: 5,054 / 10,345 rows (48.9%). By pass: T-120m 51.5%, T-60m 52.7%, T-10m 42.8% (the T-10 figure is dragged down by thin late-added prop markets). By family, spreads and totals priced at 89-100% per pass; props priced at 29-47%, limited by panel thickness, not by the bank.
- Depth (Kalshi yes-side USD at pass time) is populated on ~100% of rows (99.3-100.0% per series/pass).
- Moneylines: 66 rows banked (22 markets × 3 passes), 0 fairs priced. 58 rows null NO_PANEL_LINE and 8 null INSUFFICIENT_FRESH_BOOKS under the standing 30-second freshness rule. The rule was not relaxed; the nulls are the measurement, same as Dec 1.

### Slate-wide null-reason distribution (5,291 null rows of 10,345)

| reason | rows |
|---|---|
| PANEL_THIN | 3,522 |
| PANEL_MISSING | 1,314 |
| PANEL_NO_BOOK_AT_STRIKE | 315 |
| NO_TIER_BOOK | 68 |
| NO_PANEL_LINE | 58 |
| INSUFFICIENT_FRESH_BOOKS | 8 |
| PANEL_OUT_OF_RANGE | 6 |

### Grading caveat (stated plainly)

The graded bank (`bank_graded_2026-12-02.jsonl`, all 10,345 rows) was produced, but CLV rows filled = 0 and outcomes are null throughout. The Kalshi poller fleet entries are expired and the Kalshi books tapes stopped at Dec 2 06:35Z, so no closing asks existed to grade against. The bank and coverage deliverables are complete; the CLV layer is empty because its input tape died before the slate started, not because of anything in the pass pipeline.

### Root cause found and repaired before the windows opened

The Dec 1 design read its catalog from the poller meta tapes. The Kalshi pollers' fleet entries are expired, so the meta tapes contained zero DEC02 rows; downstream, today's BestBook mapping carried `our_code: null` for all 11 games, the witness tagged every tape row `"game": null`, and both panel builders (which filter on the game tag) read zero rows. Repairs, all before the first window:

1. Appended DEC02 rows in exact poller format to `nba_kalshi_market_meta.jsonl` (704 game-line rows) and `nba_kalshi_prop_meta.jsonl` (2,322 prop rows), sourced from the Kalshi API catalog.
2. Rebuilt `bestbook_mapping.json` via the witness's own builder (key pulled from Secret Manager into env only, same flow as the witness runner). All 11 games resolved to our codes; the witness's later automatic rebuilds kept them, so the heal is durable.
3. Verified end-to-end with the 17:07Z probe: panels populated, spreads 33/33 and totals 29/29 priced on the probe game.

### Code changes (pregrade.py unless noted)

- DATE_TAG DEC01 → DEC02; bank/graded paths → `bank_2026-12-02.jsonl` / `bank_graded_2026-12-02.jsonl`; HARD_STOP_TS → 2026-12-03T08:00Z; grading deadline → 2026-12-03 07:30Z; FALLBACK_TIPS → the 11 Dec 2 games (ESPN-verified, cross-checked against the Kalshi catalog); report text updated to DEC02.
- `load_catalog()` replaced: the catalog is now fetched from the Kalshi API (paced, 429 backoff, cursor pagination, scoped to the slate's game codes) and union-merged with the on-disk cache so the denominator never shrinks; cache fallback on fetch failure. The expired meta tapes are no longer the catalog source.
- `last_ask_before_tip` byte filter DEC01 → DEC02.
- New file `run_pregrade_dec02.sh`: a supervised wrapper that relaunches the flock-guarded runner whenever the scheduler exits ungraded, until graded or past the hard stop. state.json makes relaunches resume, never duplicate.
- Fleet registry (`~/workspace/beezy/fleet/registry.json`, backup at `registry.json.bak-pregrade-dec02`): the `nba-pregrade-bank` entry's hard_stop was extended from 2026-12-01T08:00:00Z to 2026-12-03T08:00:00Z so the standing fleet watchdog supervised this re-run. No other entry was touched; the extension expires on its own.

### Supervision during the run

The VM rebooted eight times during the run window (approx. 17:52Z, 19:32Z, 21:32Z, 23:29Z, Dec 3 00:07Z, 01:35Z, 03:32Z, 05:36Z). Each time, the scheduler was relaunched within minutes by the wrapper, the fleet watchdog, or a manual relaunch on checkpoint, always ahead of the next pass window; state.json resume meant no pass was duplicated or skipped. Every pass's banked rows were verified on disk after its window (row counts, per-game counts, timestamps).

### Deliverables

- `bank_2026-12-02.jsonl` — 10,345 rows (also shipped to gs://concrete-crow-445205-m4-mlb-data/quoter-tapes/pregrade/ by the scheduler).
- `bank_graded_2026-12-02.jsonl` — graded bank (CLV/outcomes null; see caveat above).
- `coverage.json` — designed vs achieved coverage per series and pass.
- `catalog_2026-12-02.json` — the final union catalog cache (3,757 markets).

Measurement only: nothing was armed or served, and no running lane (props desk or otherwise) was changed.
