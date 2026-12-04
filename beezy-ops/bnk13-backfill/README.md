# BNK-13 BettingPros historical backfill drip

Luc's direction (Nov 19, 2026): backfill the whole non-futures catalog, very
slowly, over days. This directory is the drip; the BNK-13 daily banker
(PR #347) owns forward banking after its deploy.

## How it runs

- Cron `bnk13-backfill-drip` fires every 30 min; each firing runs
  `run_chunk.sh` once: one bounded chunk (<=150 BettingPros requests,
  >=0.85s between requests enforced in `runner.py`, on top of the crawl
  modules' own 0.8s page sleeps), then exits. No long-running process.
- `plan_units.jsonl` is the work list (140,310 units, tiers T1a-T4,
  newest-first within a tier). `make_plan.py` regenerates it from the live
  catalog + exact bucket banked sets + measured retention starts.
- `progress.jsonl` is the ledger: one line per completed unit
  (banked / marker / preexisting). Copies of the ledger, `state.json`, and
  `plan_summary.json` are uploaded to
  `gs://concrete-crow-445205-m4-mlb-data/Odds/bettingpros_library_backfill/`
  at the end of every chunk.
- Idempotent: a unit whose partition already exists in the bucket is
  recorded "preexisting" and costs no request, so the daily banker's
  writes are never redone.
- Blocked (401/403/CAPTCHA-shaped) latches `state.json` status=blocked and
  stops the drip; a human must review and clear it. The cron removes
  itself when the ledger completes.

## Pace knob

`BNK13_MAX_REQUESTS` in `run_chunk.sh` plus the cron interval. Current:
150 requests / 30 min (~7,200/day ceiling). At that pace the priority
tiers (T1a gap closure + T1b six NBA markets, ~74k requests) land in
~10-14 days and the full plan (~499k requests upper bound) in ~10 weeks.

## Formats

Exactly the crawl modules' own: props via `mlb_core.odds.bettingpros_props`
into `Odds/bettingpros_{sport}/{slug}/{date}.parquet`; game markets via
`mlb_core.odds.bettingpros_games` into
`Odds/bettingpros_{sport}_games/{folder}/{date}.parquet` (core labels
moneyline/spread/total; other game-prop markets use their catalog slug as
the folder with the same schema). 0-row parquet = "crawled, nothing there"
marker. Raw is never deleted.

## Exclusions (measured, Nov 19, 2026)

- All 97 futures markets: prices were never captured historically;
  forward weekly snapshots are the build lane's job (PR #347).
- All 49 draft specials: 0 events on NFL draft days 2025-04-24/25/26 and
  NBA draft days 2025-06-25/26, so no offers ever attach.
- MLB: 0 units. Its 16 uncollected markets are all futures; its 29
  collected markets live in the frozen wide bank.
- Soccer props do not exist on BP's API.

## Retention (measured by probe, Nov 19, 2026)

NBA/NFL/NCAAB to fall 2021; NHL to Oct 2022; NCAAF game markets to
Sep 2022; NCAAF props 2026 season only; WNBA props 2025+, games 2024+;
UFC to Jan 2022. See `inventory.json`, `inventory.py`, `microprobe.py`.
