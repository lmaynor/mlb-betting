# MOD-51 B1 witness audit — Dec 31, 2026

**Outcome: the family's de-vig witness is settled. Causal Platt stays.** The B1 audit the Dec 31 Neon ruling made a mandatory precondition (RUL-20261231-mod51-design-review.md, Q1) ran the same day: neither challenger shape (proportional, power) beat causal Platt out-of-sample by the ruling's margin on both scored seasons, so causal Platt is confirmed as the single canonical family-wide de-vigged witness for MOD-51, MOD-45, and MOD-45b. Because the witness did not change, the existing blend gains stand exactly as read (Arm A +0.00023, Arm B -0.00036 on the 2024 dev fold) — no restatement addendum is owed, and the MOD-45 / MOD-45b OPS-195 de-vig screen does not need a witness re-run. The 0-snap parity check passed: no arm and no witness filters rows by snap status.

## What was run

Zero-refit audit (script `b1_witness_audit.py` in the ops-200 package; no arm was refit, no grade was re-read, 2026 was excluded at load and asserted absent from every set). Each candidate de-vig shape was fit by NLL minimization against realized TD outcomes on prior seasons only and scored out-of-sample on log loss (grading_protocol, eps=1e-6), with paired game-clustered 95% intervals vs Platt (cluster bootstrap over game_id, reps=1000, seed=42 — the family's own interval code). The Platt candidate is the family's own implementation (ops-183 `band_recalibration.fit_platt` / `apply_platt`), i.e. the incumbent witness itself, not a re-implementation.

Promotion rule (from the ruling): a challenger replaces Platt only if its paired improvement over Platt is >= +0.001 nats with the interval entirely above zero on BOTH scored seasons (2024 and 2025), same direction.

## WR/TE result (primary; governs the lock)

Panel: `lined_panel_ab.parquet` (SHA-256 ff4c1cef4e299de7be5c9bf43cc8d206d6075caa6b78223ba846b472cc630b16), lined WR/TE rows, panel_prob = Yes-only cross-book median q, outcome = anytime_td.

| Scored season | Fit seasons | n (games) | Raw q LL | Platt LL (a, b) | Proportional LL (m); diff vs Platt | Power LL (k); diff vs Platt |
|---|---|---|---|---|---|---|
| 2024 | 2023 | 3,624 (272) | 0.41825 | 0.41648 (-0.2288, 1.0534) | 0.41667 (0.8176); -0.00018 [-0.00112, +0.00076] | 0.41628 (1.1508); +0.00020 [-0.00012, +0.00055] |
| 2025 | 2023+2024 | 3,756 (272) | 0.40788 | 0.40468 (-0.1634, 1.0637) | 0.40493 (0.8477); -0.00025 [-0.00113, +0.00066] | 0.40470 (1.1247); -0.00002 [-0.00016, +0.00011] |

Proportional is worse than Platt on both seasons. Power is a hair better on 2024 (+0.00020, interval spans zero, below the +0.001 floor) and a hair worse on 2025 (-0.00002). Neither challenger comes close to the dual-season bar. Platt is not merely unbeaten — the two challengers bracket it within ±0.0003 nats everywhere, so the witness shape is not where this family's remaining error lives.

Independent spot-check (parent, separate code path): Platt refit via the package's sklearn PlattDevig on 2023 gives a=-0.2289, b=1.0536, 2024 LL 0.41649; a grid-searched power fit on 2023+2024 gives k=1.1250 and the identical 2025 diff (-0.00002). The audit's numbers reproduce.

## Pooled ATTD result (secondary, partial)

Fit on the banked pooled fold A (2024, all positions, vacate_frac < 1.0 filter as in devig_reproduction.py), scored on fold B (2025), n=7,024 / 272 games: raw 0.37138, Platt 0.36402, proportional 0.36526 (diff -0.00124), power 0.36374 (diff +0.00028). Same ordering as WR/TE: power's edge is real but small (+0.00028, below the +0.001 floor) and single-season. Limitation, recorded in the artifact: the pooled run is single-season because no banked 2023 pooled panel_prob fit panel exists (ops-183 crossfold note: no banked OOF predictions for the 2021-2023 training seasons). The WR/TE dual-season test governs the lock per the ruling.

Sanity reproduction: the same Platt fit on fold A applied to fold B reproduces the family's recorded witness numbers to the digit — raw 0.37138, de-vigged 0.36402 (|diff| <= 0.000002) — confirming the audit's pipeline is the family's pipeline.

## 0-snap / DNP parity check

0-snap row := snap_pct == 0 in the lined panel. Counts: 119 of 3,575 (2023, fit fold), 131 of 3,624 (2024, gate fold), 181 of 3,756 (2025, diagnostic fold). Findings:

- `grade_ab.py` contains no snap-based filtering at all (grep for "snap": 0 matches). 0-snap rows are graded, not voided or dropped, in the panel, in Arm A's graded sets (131/131 present in 2024, 181/181 in 2025), and in the witness's graded sets (the witness is computed on the same panel rows each arm grades).
- Arm B's graded sets are the panel inner-merged with the MOD-45 spine predictions. 4 of 131 (2024) and 4 of 181 (2025) 0-snap rows are absent from Arm B — every one of them, and every Arm B absence overall (10 rows in 2024, 26 in 2025), is a position-label mismatch between the panel and the spine file (the merge keeps only rows whose position agrees), never a snap rule. The absent 0-snap row keys are listed in the JSON artifact.
- Verdict: identical treatment = true. No arm and no witness treats a row differently because the player took no snaps; the only exclusion mechanism (spine position agreement, Arm B) is snap-blind and applies to all rows alike.

## Locked witness and what this unblocks

**Locked witness: causal Platt de-vig of panel_prob (logit p = a + b * logit q, fit strictly on prior-season rows), canonical for MOD-51, MOD-45, and MOD-45b on the Yes-only historical panel.** Where native two-way quotes exist on forward BestBook tape, native two-way power de-vig governs those rows instead (per the ruling).

Next steps in the lane (not run here, per the ruling's order): the B3 + B4 read-only triage on 2023-2024 OOF, which names the single Arm B build priority and pre-checks Arm A's Platt transfer test. No refinement grade may be read until that triage is on the ledger; 2026 stays sealed.

## Artifacts

- Script: `~/workspace/mlb-betting-ops-mod51/beezy-ops/ops-200-attd-wrte/b1_witness_audit.py` (agy-written, parent diff-reviewed and independently spot-checked).
- Audit artifact (per-season LLs, fitted params, paired CIs, parity counts and keys, input SHA-256s): `~/workspace/mlb-betting-ops-mod51/beezy-ops/ops-200-attd-wrte/grade_outputs/b1_witness_audit_2026-12-31.json`, SHA-256 a0558bf2736f6afb9aa9f7e5b5902cccf4b041f2b4b32b9c4b7e2258b2772f12.
- Ruling: `~/workspace/beezy/argon-rulings/RUL-20261231-mod51-design-review.md`.
