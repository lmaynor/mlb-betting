# Neon Skip Note: MOD-12 (mod-nhl-gl-v1, NHL game lines) — Neon half closed by citation, no new consult

Filed: Dec 30, 2026. This note is the framework-gate artifact for MOD-12's Neon half. It is not a new Neon ruling; it records that no new Neon consult is owed for this row because Neon already ruled on this family, and that Luc accepted the closure.

## The skip recommendation (source of record)

Pack: `beezy-docs/retro/neon-queue/2026-12-27-mod12-neon-pack.md` (branch beezy-ops/sonnet-neon-pack-mod12), titled "SKIP RECOMMENDATION (citation closure): MOD-12 mod-nhl-gl-v1 needs no new Neon consult; two Neon ruling files on this family already exist on git and the row does not cite them". Verified in `SONNET-FLEET-VERIFY-BATCH4-2026-12-28.md` (batch 4), verdict MOD-12: "VERIFIED WITH NOTES — Skip recommendation (citation closure), reasoning stated. Both ruling files it relies on confirmed on git (RUL-20261202-E-neon-shard-taxonomy.md, RUL-20261202-G-neon-nhl-gl-v2-design.md). Note: the closure is a registry citation action, not a consult."

The pack's reasoning, quoted verbatim:

> "Nothing is pending a design call." (The Dixon-Coles full spec was KILLED Dec 2, 2026 under RUL-20261202-E's own mechanical rule, and NHL game lines are killed for Month 1; "Applying a written rule left no discretion.")
>
> "Neon has already ruled on the forward path." (RUL-20261202-G sets the Go Conditions for any MOD-NHL-GL-v2 work.)
>
> "The Neon leg closes without a new consult by citing RUL-20261202-E and RUL-20261202-G as the row's ruling files. That is a citation repair, not a skip of review: Neon did review this family."

Batch 4's collected decision item 15 states the same closure: "MOD-12: close the gate by citation: two Neon ruling files for this family exist on git and the row cites neither; a registry citation edit, no consult (parent, on Luc's word)."

## Acceptance and citation

Luc accepted this closure on Dec 30, 2026 (card tap, 11:14 AM CT): "Accept the three skips and close them." The MOD-12 registry row now cites this note and the two ruling files it relies on: `argon-rulings/RUL-20261202-E-neon-shard-taxonomy.md` and `argon-rulings/RUL-20261202-G-neon-nhl-gl-v2-design.md` (both on disk in ~/workspace/beezy/argon-rulings/). The comb half is satisfied by research_notes/mod12-comb/REPORT.md, cited in the row.

## What this does not do

Nothing here promotes, deploys, regrades, or reopens MOD-12 or NHL game lines. As the pack states honestly: RUL-20261202-G (Dec 2, 2026) predates RES-37, MOD-40 and RES-38, so that later evidence has had no independent Neon read; the closure accepts that because RUL-20261202-G ties any reopening to forward capture (the >=300-game gate), not to the archive tests.
