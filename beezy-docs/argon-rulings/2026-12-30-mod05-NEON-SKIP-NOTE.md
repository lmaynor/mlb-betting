# Neon Skip Note: MOD-05 (fundamental engine restart, data foundations — NFL timestamped injury archiver) — Neon half closed by explicit skip

Filed: Dec 30, 2026. This note is the framework-gate artifact for MOD-05's Neon half. It is not a Neon ruling and states no ruling; it records that no per-lane Neon design review is owed for this row, on the reasoning below, and that Luc accepted the skip.

## The skip recommendation (source of record)

Pack: `beezy-docs/retro/neon-queue/2026-12-27-mod05-neon-pack.md` (branch beezy-ops/sonnet-neon-pack-mod05), titled "SKIP RECOMMENDATION (not a consult pack): MOD-05 fundamental engine restart, data foundations (NFL timestamped injury archiver)". Verified in `SONNET-FLEET-VERIFY-BATCH4-2026-12-28.md` (batch 4), verdict MOD-05: "VERIFIED WITH NOTES — Skip recommendation, reasoning stated (archiver, design already ruled by RUL-20261129 Step 1)."

The pack's recommendation, quoted verbatim:

> "Recommendation in one line: close MOD-05's Neon half by explicit skip (nothing is left for a design ruling to decide), and close the comb half by citing the comb that already exists."

The pack's reasoning, quoted verbatim (section "Why no design ruling is needed"):

> "MOD-05 is not a model. It has no probability output, so Brier, log loss, calibration, CLV and every holdout bar in the framework do not apply to it. The row states no bar and no holdout."
>
> "The design was already ruled. The ruling (RUL-20261129, Q3, Step 1, and again in the follow-up's Priority 2) is what ordered the archiver... A second ruling on the same build would have no open design choice to settle."

The explicit skip reason the pack proposes, quoted verbatim:

> "no per-lane design review owed; the design was ruled by RUL-20261129 Step 1 and MOD-05 implements it; the row has no model, bar or holdout"

## Acceptance

Luc accepted this skip on Dec 30, 2026 (card tap, 11:14 AM CT): "Accept the three skips and close them." Batch 4's collected decision item 14 records the same closure as Luc's: "MOD-05: close the Neon half by explicit skip (design already ruled by RUL-20261129)". The MOD-05 registry row now cites this note. The comb half is satisfied by the existing comb, research_notes/mod05-comb/REPORT.md + INVENTORY.md, cited in the row.

## What this does not do

Nothing here promotes, deploys, regrades, or reopens MOD-05. As the pack states, the skip does not verify that the archiver's recurring cron exists or ran, or that Week 13+ captures exist; batch 4 item 14 keeps that as a separate liveness check, not a ruling. The program-level ruling RUL-20261129 remains the only ruling on file for this build.
