# QUARANTINED — ramirobentes stint tables (DO NOT INGEST)

Moved here 2026-11-29 per Neon conformity ruling
RUL-20261129-nba-data-layer-conformity, item 5 (build-blocking).

Contents:
- `season=*/season_type=*/data.parquet` — the ramirobentes
  `lineup_stats` tables for 2022-23 through 2025-26 (regular season +
  playoffs), 321,604 rows, formerly banked at `data/stints/`.
- `holdout_lineup_stats_regular_2027.parquet` — the 2026-27 holdout
  stint table (19,594 rows), formerly in `holdout/ramirobentes/`.

Why quarantined: this source's attached lineups FAILED adjudication
against the raw cdnnba feed. Possession-level five agreement with our
verified reconstruction is only ~14-17%, and on game 22500001 their
fives contradict the raw cdnnba split substitution rows from the
first substitution window while ours match those rows exactly (see
DATA_DICTIONARY.md, Verification). A stint table built on corrupted
lineup attachment has corrupted stints.

Rules:
- These tables MUST NOT be ingested by Phase 2 rotation modeling (or
  any modeling). They are retained for audit only.
- Phase 2 stints will be generated from our own verified lineup table
  (the `possessions/` home_on_court/away_on_court snapshots,
  99.07%/99.29% resolved, cdnnba-corroborated).
- `build_scripts/bank_supplements.py` still writes this source to the
  old `stints/` path if re-run; do not re-run it without redirecting
  its output here.
- The source originals remain in `raw/ramirobentes/` (no license file
  in that repo; internal research use only).
