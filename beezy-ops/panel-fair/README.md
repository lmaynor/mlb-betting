# panel-fair — Provisional v1 Maker Fair service (RUL-20261129 Q1)

Shared fair-value service for maker quoting across the beezy stack.
Given a venue and a market, it returns the panel fair probability
with the venue's own prices strictly excluded, built from the
BestBook websocket bank exactly as ruling
`RUL-20261129-bestbook-panel-maker-sequencing` specifies:

- **Power devig** on every two-way market (multiplicative devig is
  never used; the ruling prohibits it outside 35–65c).
- **Tiers** (BestBook tape codes): Tier 1 (weight 2.0) = `kalshi`,
  `px`, `polymarket`, `pin`; Tier 2 (weight 1.0) = `fd`, `dk`;
  everything else is excluded, including unrecognized codes. Circa
  and Bookmaker/CRIS are named Tier 1 in the ruling but do not
  appear on this feed. Novig is excluded (not in the ruling's named
  Tier 1 set); for a Novig fair, self-exclusion would remove it
  anyway. Full table: `BUILD-REPORT.md` and `panel_fair.BOOK_NAMES`.
- **Self-exclusion**: `fair(venue, ...)` never reads the venue's own
  rows (`kalshi`, `novig` incl. `novigp`, `prophetx`, `polymarket`,
  or a raw book code).
- **Aggregation**: weighted median of devigged YES probabilities.
- **Validity**: ≥ 3 fresh non-self books (quote age ≤ 30s pregame /
  ≤ 60s in-play, on the book's own `since` clock) and cross-book
  dispersion ≤ 3.0c, else `valid=False` with the reason named.
  Books are dropped for one-sided quotes or overround > 6.5%
  pregame / > 8.5% in-play.

## Use

```python
import panel_fair as pf

svc = pf.FairService(line_filter=None)     # or a meta predicate
svc.set_start(bb_event, start_epoch)       # phase registry
for pos, rec in bq.iter_records(pos):      # bestbook_query bank
    svc.apply_record(rec)
f = svc.fair("novig", bb_event, bb_line_id, as_of=recv_t)
# {"prob", "valid", "reason", "books_used", "dispersion_c",
#  "as_of", "phase", "n_fresh_books"}
```

Venue logic is parameterized throughout (`venue_self_codes`,
tier tables), so a new venue is a table entry, not a code change.
Replay is deterministic: the same bank folded through a fresh
service reproduces identical fairs.

**Provisional**: the ruling gates final game-line weights on an
empirical derivation (7 banked slates, per-book Brier + lead-lag)
before live money on MAK-03/MAK-04. This service ships the
provisional weights only.

First consumer: `kalshi_shadow_quoter/` (paper-only Kalshi shadow
quoter). Tests: `tests/` (27 tests: devig, tiers, self-exclusion,
validity gates, replay determinism, quoter triggers and fills).
