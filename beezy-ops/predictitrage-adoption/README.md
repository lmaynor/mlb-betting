# Predictitrage Adoption Build Set

Implements Neon ruling **`2026-12-29-predictitrage-adoption-build-set`**. All
modules use Python 3.12 stdlib + PyYAML only and are isolated under
`beezy-ops/predictitrage-adoption/`.

## Components

| Component | Files | Purpose |
| --- | --- | --- |
| **B-J1 Known-non-equivalence registry** | `config/known_non_equivalence.yaml`, `known_non_equivalence.py` | Versioned declarative registry of 6 verified cross-venue settlement divergences plus a pure, deterministic fail-closed classifier (`load_registry`, `Registry.classify`, `Verdict`). |
| **B-J2 Denominator header & linter** | `report_header.py`, `lint_report.py` | Dataclass, markdown renderer, and CLI linter enforcing the line-count conservation identity under `## Join denominators (B-J2)`. |
| **Venue fee engine** | `venue_fees.py` | Verified Kalshi (`round_up_centicent`, taker/maker series fee schedules) and Novig (pregame/live/futures taker, zero maker, LIVE maker credit) fee formulas sourced from `venue-archive/`. |
| **W-P2 recompute tool** | `wp2_recompute.py` | Audits MAK-01 settlement JSON records for per-row taker fee deductions and re-values `UNRECONCILED` DNP rows using supplied `--fvs OID=PRICE` values or `[0, 1]` bounds. |
| **Venue archive** | `venue-archive/` | Captured primary-source fee and FVS docs (`kalshi-series-fee-extract-2026-12-29.csv`, Novig HTML snapshots). |
| **Tests** | `tests/test_*.py` | Settling tests for B-J1, B-J2, venue fees, and W-P2 recompute. |

## B-J1 Governance Process

`config/known_non_equivalence.yaml` is fail-closed: only
`AUDITED_EQUIVALENT_FAMILIES = {"game_winner", "spread", "total"}` may pass as
`EQUIVALENT` when no entry matches. Every other market family returns
`FLAG_NON_EQUIVALENT` with `UNKNOWN_RULE_CLASS` until audited.

- **Tightening an entry** (adding a new class, widening venues/families, or
  moving `FLAG_NON_EQUIVALENT` -> `BLOCK_EQUIVALENCE`): PR with primary-source
  rule text, capture date (`verified_date`), concrete example, unit-test
  fixture, and standard review.
- **Loosening or removing an entry** (removing a class, narrowing
  venues/families, or moving `BLOCK_EQUIVALENCE` -> `FLAG_NON_EQUIVALENT`):
  requires **formal Neon review + Luc sign-off** with primary-source proof that
  the underlying venue rule changed.

## B-J2 Reporting Standard

The B-J2 denominator header binds **every join-derived report**. The block must
appear under `## Join denominators (B-J2)` before conclusions and satisfy:

```text
lines_compared + sum(single_venue_or_unmapped.values()) + blocked_by_BJ1 == lines_total
```

Pre-filtered shards may include an additive `post_filter_qualifiers: N` line;
it never substitutes for the full header.

**Exemption:** `beezy.fyi` retail display cards are exempt from rendering the
B-J2 header block, provided the backend audit report enforcing those cards
includes and passes B-J2 linting.

## Venue-Fee Re-Verification Cadence

Fee schedules in `venue_fees.py` are grounded in `venue-archive/` captures and
re-verified on:

- **Monthly cadence:** scheduled fresh capture of Kalshi series fee extracts
  and Novig fee schedule documentation.
- **Event-driven triggers:**
  1. Fill-fee drift canary exceeding **`0.05c/contract`**.
  2. Any published venue fee changelog or schedule update.
  3. Pre-gate lock within **`72h`** before advancing a trading/eval gate.

## Usage & Verification

```bash
python3 -m pytest beezy-ops/predictitrage-adoption/tests -q
python3 beezy-ops/predictitrage-adoption/lint_report.py <report.md>
python3 beezy-ops/predictitrage-adoption/wp2_recompute.py settlements.json [--fvs OID=PRICE ...] [--out out.json]
```
