# Framework Skips Closed: MOD-01, MOD-05, MOD-12 Neon Halves (Dec 30, 2026)

Luc's decision (Dec 30, 2026, 11:14 AM CT, card tap): "Accept the three skips and close them." This closes the Neon half of the framework gate for MOD-01, MOD-05, and MOD-12 as accepted skips, on the skip reasoning of the Dec 27, 2026 Sonnet packs as verified by batch 4 (SONNET-FLEET-VERIFY-BATCH4-2026-12-28.md). No model is promoted, deployed, or regraded by this action; nothing else changes.

## Skip artifacts filed (in ~/workspace/beezy/argon-rulings/, cited in each registry row)

- MOD-01: `argon-rulings/2026-12-30-mod01-NEON-SKIP-NOTE.md`. Reasoning (pack beezy-docs/retro/neon-queue/2026-12-27-mod01-neon-pack, branch beezy-ops/sonnet-neon-pack-mod01; batch 4 verdict VERIFIED WITH NOTES): "MOD-01 is an operationalization row, not a model row... There is no forecasting metric, no variant count, no holdout or vault, and no design fork left to adjudicate." Luc's acceptance extends the framework's explicit-skip provision to the Neon half for this row, as batch 4 item 13 said was required. The registry update the pack specified is also recorded in the row: the Nov 25, 2026 lined-saves parity re-sample result (14 of 14 agreeing).
- MOD-05: `argon-rulings/2026-12-30-mod05-NEON-SKIP-NOTE.md`. Reasoning (pack 2026-12-27-mod05-neon-pack; batch 4 verdict VERIFIED WITH NOTES): "no per-lane design review owed; the design was ruled by RUL-20261129 Step 1 and MOD-05 implements it; the row has no model, bar or holdout."
- MOD-12: `argon-rulings/2026-12-30-mod12-NEON-SKIP-NOTE.md`. Reasoning (pack 2026-12-27-mod12-neon-pack; batch 4 verdict VERIFIED WITH NOTES): citation closure, not a skip of review. Neon already ruled on this family (RUL-20261202-E, RUL-20261202-G); the MOD-12 row now cites both ruling files alongside the closure note.

Registry rows updated in WORKSTREAMS.md (MOD-01 line 544, MOD-05 line 549, MOD-12 line 557) to cite the artifacts above. Closures also recorded in FRAMEWORK-BACKFILL-2026-12-18.md (Dec 30, 2026 addendum).

## Checker results

check_framework.py, before: 70 MOD rows (56 active, 14 closed); 12 active rows owed, all OWED-NEON: MOD-01, MOD-05, MOD-12, MOD-45b, MOD-49, MOD-50, MOD-51, MOD-52, MOD-53, MOD-59, MOD-60, MOD-68. Exit 1 (FAIL, as designed while any row is owed).

check_framework.py, after: MOD-01, MOD-05, MOD-12 read OK. 9 active rows owed, exactly: MOD-45b, MOD-49, MOD-50, MOD-51, MOD-52, MOD-53, MOD-59, MOD-60, MOD-68. Exit 1 with 9 violations, all in that expected set.

check_registry.py, after: PASS, 0 violations (501 definition rows, 1,916 cited .md paths). One adjustment during filing: the registry rows reference the Dec 27 packs without a bare .md path (the pack files live on their GitHub branches, not on local disk, and check_registry requires cited paths to resolve locally); the full .md citations are carried in the skip notes themselves.

## Push

Skip notes, WORKSTREAMS.md, FRAMEWORK-BACKFILL-2026-12-18.md, and this report pushed to branch beezy-ops/reference-docs-2026-12-27 (under beezy-docs/) via the Git Data API route, read-back verified. Push tip recorded in the filing lane's completion report.
