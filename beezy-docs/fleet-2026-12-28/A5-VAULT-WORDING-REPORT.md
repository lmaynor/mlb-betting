# A5 report: MOD-65 and MOD-68 vault wording update (Dec 28, 2026)

Branch: beezy-ops/sonnet-fleet-a5-vault-wording. Base: origin/beezy-ops/reference-docs-2026-12-27 at 30553be0. Only file edited: beezy-docs/WORKSTREAMS.md (MOD-65 row, line 611). The MOD-68 row (line 615) was NOT edited.

## Flags first (read these)

1. WORDING MISMATCH, ruling vs fleet list. The Dec 28 MOD-39 ruling file (beezy-docs/argon-rulings/2026-12-28-mod39-nba-game-lines-ot-mixture-NEON-RULING.md, line 44) has an em dash after "hypothesis selection" (before "the 4.72% OT rate"). The fleet list's verbatim text has a colon in that spot. Every other character is identical (checked with a programmatic diff). I used the fleet list version (colon), because the brief forbids em dashes. The substance is the same; the ruling file itself keeps its em dash and was not touched.
2. No literal "wholly untouched" string exists on either row. MOD-65 does carry the equivalent claim: "vault (1,314 games, 2025-10-21..2026-06-13) NOT touched and stays sealed until the dev gate passes". The ruling says the vault is no longer "wholly untouched" or "strictly sealed", so I treated that clause as the wording to supersede and added a dated note after it (original kept). This is my judgment call; if you want only a literal "wholly untouched" replaced, revert this one line.
3. MOD-68: NO EDIT. The row says only "MOD-39 sealed vault excluded" (a walk-forward scope statement: the vault is excluded from the settling test). That is not an untouched claim and is accurate as an exclusion, so I did not invent an edit. The ruling says the mandatory wording is "required on MOD-39, MOD-65, MOD-68, and all downstream reports"; if the owner wants it on MOD-68 anyway, that is a separate decision (suggested: append the same dated note after "MOD-39 sealed vault excluded"). Not done here.
4. MOD-65 already acknowledges the exposure elsewhere in the same row (Astra review: "the untouched-vault claim needs an exposure audit"; correction note: "the vault remains sealed, with the exposure history recorded in the correction"). Left as is; those are history, not an untouched claim.
5. check_registry.py is NOT runnable in this checkout: it imports a sibling module `common` that is not in the repo (beezy-docs/text-audit/checks holds only check_registry.py), and it needs ~/workspace paths absent on this Mac. The one-line diff is the evidence.

## Before and after (MOD-65 row, excerpt around the change)

BEFORE:
...a8; spread coverage 1,268/1,315, total 1,143/1,315; fit n=2,622, sigma_reg0 margin 13.6863 / total 18.2134, OT total increment +23.7092 / sd 8.8838); vault (1,314 games, 2025-10-21..2026-06-13) NOT touched and stays sealed until the dev gate passes. FROZEN BAR (Dec 17, 2026): dev gate slope [0.85, 1.15], ECE <= 0.02, CDF green, then MOD-39's keep b...

AFTER:
...a8; spread coverage 1,268/1,315, total 1,143/1,315; fit n=2,622, sigma_reg0 margin 13.6863 / total 18.2134, OT total increment +23.7092 / sd 8.8838); vault (1,314 games, 2025-10-21..2026-06-13) NOT touched and stays sealed until the dev gate passes. [DATED NOTE Dec 28, 2026, mandatory post-audit vault wording per the MOD-39 Neon ruling (beezy-docs/argon-rulings/2026-12-28-mod39-nba-game-lines-ot-mixture-NEON-RULING.md); the preceding Dec 17 clause is kept as detail and is SUPERSEDED, it must not be read as wholly untouched or strictly sealed: UNGRADED / PARTIALLY EXPOSED FINAL VAULT (1,314 games, 2025-10-21 to 2026-06-13): zero vault games graded; however, vault-inclusive aggregates leaked into hypothesis selection: the 4.72% OT rate, five T1 full-holdout baseline statistics, and the 269-game archive OT denominator were all computed on a dev-plus-vault frame. All MOD-39 fitted parameters and keep-bar inputs were fit-only or dev-only, so the verdict and fitted parameters do not change; the vault was not graded, but it must not be described as wholly untouched.] FROZEN BAR (Dec 17, 2026): de...

MOD-68 row, relevant clause (unchanged): "...2026, so T1 stands). SETTLING TEST (frozen in the lane PREREG): walk-forward on the NBA bank (archive 2022-23..2025-26, MOD-39 sealed vault excluded, n ~ 3,700), paired MAE/RMSE vs..."

## Verification
- Edit made by Python exact-string replace; the old string occurred exactly once (asserted).
- Full-file comparison against the pre-edit file: 735 lines before and after, only line 611 differs. git diff --stat: 1 file, 1 insertion, 1 deletion. Line 615 (MOD-68) is byte-identical.
- Table-row pipe count on line 611 unchanged (7 before, 7 after); the inserted wording contains no pipe character.
- Inserted wording is the fleet-list text copied programmatically, ASCII only, no em dash.
