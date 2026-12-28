# MAK-02 near-fair participation candidate — `mak02_nearfair_participation_v1`

Built Dec 23–24, 2026 under Luc's Dec 22 approval of the build and the $60 envelope,
to Astra's Dec 22 participation ruling
(`~/workspace/beezy/astra-rulings/ASTRA-20261222-rfq-participation.md`).

**The send path is dark.** The engine ships unarmed with a `DisabledTransport`; there
is no code path from this build to a venue. Production access, capital allocation and
deliberate enablement of the frozen manifest are Luc's separate decision at manifest
freeze. Nothing here sends, or can send, a quote.

## What is here

| File | Contents |
|---|---|
| `candidate.py` | The frozen configuration and decision logic: NBA cross-game only, bands 60.3–90c primary / >90–97c secondary, verified-pregame 10–60 min timing, unadjusted consensus pricing (nearest tick, ties down, no deductions or reserves), one-contract quantity discipline, the fee bound, the deterministic component rule, the frozen 80/20 comparator hash split. |
| `journal.py` | The durable own-execution journal (SQLite/WAL): decision → quote ID → execution → position → settlement/cash, intent persisted before any send, uncertain sends reserved, kill switch. |
| `risk.py` | Atomic exposure accounting: $1 per quote incl. fees, $20 concurrent ($2 start lock until the first settled + reconciled execution), $10 shared game/player/component, secondary $10 sub-envelope and $4 concurrent, campaign L + E ≤ $60, evidence-gated release, cap audit. |
| `engine.py` | Orchestration and the venue-event path (accept/last-look, execution stop detectors, cancellation evidence, lifetime and fair-fall cancels, kill switch), behind the triple lock (armed flag + `MAK02_PARTICIPATION_ENABLED=1` + a real transport). |
| `settlement.py` | Settlement reconstruction (NO-buyer payoff; unresolved legs keep maximum-loss treatment) and cash reconciliation. |
| `manifest.py` | `freeze` / `verify`: one sha256 over candidate config + risk config + code file hashes. |
| `manifest.json` | The frozen manifest for this build (hash in the build report). |
| `tests/` | The mechanics fixtures: pricing/eligibility/bands/quantity/fees/components, every risk cap, persist-before-send, uncertain send, ack pause, last-look, wrong-side / unexplained-quantity / fee / cap-breach / premature-release stops, cancel evidence, participation-failure stop, and settlement win/loss/unresolved. |

Run the fixtures:

```
python -m pytest beezy-ops/mak02-participation/tests -q
python beezy-ops/mak02-participation/manifest.py verify
```

## Deliberate non-goals (per the ruling)

No corrected-fair pricing (that is a successor candidate with its own gate), no
same-game anything, no NFL, no in-play, no recorder replacement, no model fitting.
The Dec 20–23 shadow and its configuration of record are untouched by this build.
