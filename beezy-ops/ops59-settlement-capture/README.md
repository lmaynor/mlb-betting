# OPS-59 — settlement-outcome capture

Nightly capture that banks one settlement row per desk fire from official
box scores, so forward fires grade on settlements instead of closing-line
value alone. Built Dec 5, 2026 from
`proactivity/SETTLEMENT-OUTCOME-CAPTURE-SPEC-2026-12-04.md`.

- `resolve_settlements.py` — the nightly resolver. Collects desk VERIFIED
  rows, family FIRE rows, and NHL goals fires; refreshes the GCS box-score
  masters first; resolves each fire from official box scores in the spec's
  order (sportsleader game-logs parquet, then the GCS-refreshed NBA master,
  then the NHL skater master). Append-only bank keyed by
  (ticker, side, population); resolved rows are never overwritten;
  UNRESOLVED rows retry for 7 days, then freeze. Nothing is imputed.
- `grade_settlements.py` — grades banked settlements at the verified ask
  net of fee, reproducing the shard hunt's slice grading. The existing
  `grade_verified.py` is untouched.
- `spot_audit.py` — the acceptance audit: hand re-derives banked rows from
  the raw sources.
- `backfill_2026-11-30_2026-12-04.py` — the one-off backfill that seeded
  the bank (Nov 30 to Dec 4, 2026).

Live state (not in git): the bank lives in
`~/workspace/beezy/settlement-bank/`; the cron
`settlement-capture-nightly` runs daily 05:00 America/Chicago from
Dec 6, 2026. The Dec 7 rebounds race is the first protected slate.

Verification (build report: `~/workspace/beezy/OPS59-BUILD-REPORT.md`):
Dec 1 re-derivation from the bank alone is EXACT; spot audit 23/23;
backfill resolved 175 of 178 fires. A player who did not play banks
UNRESOLVED/DID_NOT_PLAY_UNVERIFIED (Kalshi's terms settle those markets
at an exchange-set price, not a void), never PUSH_VOID from a box score.
Three Dec 4 NHL goals fires wait on the skater master passing Dec 4.
