# MOD-03 Comb Reconciliation: Inventory of What Was Examined

Date: Dec 28, 2026. Companion to REPORT.md in this directory.

Checker and registry sources:

- ~/workspace/beezy/text-audit/checks/check_framework.py: read in full. Comb credit logic: COMB_TOKEN_RX = substring "comb" (case-insensitive) matched against each cited .md path token; credit when the token also resolves to an existing file (direct path, then basename index under the beezy root and ~/workspace/research_notes). Skip-note path: SKIP_NOTE_RX.
- ~/workspace/beezy/WORKSTREAMS.md rows: MOD-03 (definition row), MOD-36, MOD-37, OPS-72.
- Token-level re-run of the checker's own functions against the MOD-03 row: exactly one comb-matching token, beezy/MOD-03e-COMBOS-REBUILD-BRIEF.md, resolving to ~/workspace/beezy/MOD-03e-COMBOS-REBUILD-BRIEF.md. SKIP_NOTE_RX: no match on the row.
- ~/workspace/research_notes listing: comb directories exist for the wave-2 rows (mod01-comb, mod04-comb, and so on); no mod03-comb existed before this note.

Local artifacts:

- ~/workspace/beezy/mod03e/: BUILD-REPORT.md, code/, data/, outputs/.
- ~/workspace/beezy/MOD-03e-COMBOS-REBUILD-BRIEF.md (the false-crediting citation).
- ~/workspace/beezy/mod03-combo-joint-results.json, mod03-nfl-match-results.json, mod03-points-minutes-results.json (cited in the MOD-03 row).
- ~/workspace/beezy/argon-rulings/2026-12-27-mod03-phase3-design-review-NEON-RULING.md (the Dec 27, 2026 Neon ruling; Questions 1 and 7 prescribe this note).

GitHub (via the Git Data / REST API helper, read-only):

- PR #372 [MOD-03] (b-i) NFL outcome matching: closed, merged 2026-11-25T10:24:13Z, head feat/mod-03-measurement.
- PR #373 [MOD-03] (b-ii) All-rows probability banking store: closed, merged 2026-11-25T10:24:40Z, head feat/mod-03-all-rows-store.
- PR #374 [MOD-03] (a) NBA combo joint model: closed, merged 2026-11-25T10:24:57Z, head feat/mod-03-combo-joint.
- PR #375 [MOD-03] (d) Feature study 1, NBA points minutes/usage: closed, merged 2026-11-25T10:25:12Z, head feat/mod-03-feature-points.
- PR #401 OPS-72 MOD-37 generator-side rung calibration in nba-pra-pricing: OPEN, not merged, head beezy-ops/ops-72-mod37-generator-side.

Not examined / limits:

- No external GitHub model comb was run for MOD-03 in this reconciliation; the note records why none exists under this ID and where the successor lineage's comb input (RES-49, round-2 comb feeding MOD-37) sits.
- mod03e/ code, data, and outputs were inventoried by directory listing, not re-graded.
