# SKIP RECOMMENDATION (citation closure): MOD-12 mod-nhl-gl-v1 needs no new Neon consult; two Neon ruling files on this family already exist on git and the row does not cite them

Date: Dec 27, 2026. Registry: MOD-12 mod-nhl-gl-v1 (MOD-NHL-GL-v1), NHL game lines. Related IDs as the registry names them: MOD-40 (nhl-game-lines-empty-net), RES-37 (nhl-goalie-inversion-diagnostic), RES-38 (rocketgt-opener-replication), RES-34 (rocketgt-nhl-model-dig), BNK-23 (nhl-goalie-confirmation-archive), RUL-20261202-E (neon-shard-taxonomy), RUL-20261202-G (neon-nhl-gl-v2-design). Worker recommends; Iggy and Luc decide. This file is a recommendation, not a pack: it asks Neon nothing and states no ruling.

Decision this unblocks: whether the framework gate for MOD-12 (comb or skip note, Neon ruling file, build/grade report, registry row; FRAMEWORK-BACKFILL-2026-12-18.md) can be closed without a new Neon consult.

## READ FIRST (contradictions with the item text and the row; flagged, not averaged away)

1. **The item text calls MOD-12 an "owed-Neon row". The backfill file lists it OWED-BOTH** (neither comb nor Neon cited), and a Neon ruling already exists for it. RUL-20261202-E (Case 1: NHL game lines, the 4-axis shard read and its pass bar) and RUL-20261202-G (the NHL-GL v2 design consult: "Month-1 Kill Stands") are both on git (beezy-ops/argon-rulings/, saved verbatim per their provenance notes). The row's artifact column cites only `gl-wave3/BUILD-REPORT.md; gl-wave3/outputs/kill_ledger_rows.json`. Its status text names "RUL-20261202-E shard read" and "the ruling's condition" but gives no ruling file path, and never mentions RUL-20261202-G. Whether check_framework.py credits a bare RUL id in status text is unproven (the script is not on git).
2. **The row is stale against the registry.** It stops at the Dec 2 shard read. Later registry rows on the same family are not cited in it: RES-37 (Dec 2 goalie-inversion test: H2 confirmed, H1 failed, H3 partial), RES-38 (Dec 2 opener replication, totals), MOD-40 (Dec 4 empty-net layer on the engine rates: REVERT_TO_REFINEMENT). None contradicts the row's numbers. I re-checked every figure in the row against beezy-ops/gl-wave3/BUILD-REPORT.md and beezy-ops/shard-diagnosis-2026-12-02/REPORT.md: they match.
3. **Wording gap, not a number gap.** The row says "A1 goalie heterogeneity real but inverted". The shard report's A1 axis p is 0.0168 raw and 0.0505 Holm-adjusted (it misses the 0.05 bar by 0.0005), the CONFIRMED_STARTER bucket's q_bh is 0.275, and it is one season (1,394 games). RES-37 later records a mechanism proof on the archive (below). Also, RUL-G says "KEEP NHL GAME LINES CLOSED THROUGH MONTH 1-2 (Dec 14 - Feb 14, 2027)" while the row and RUL-E say "Month 1" (RUL-G defines Month 1 as Dec 14 - Jan 14, 2027).
4. **Not on git:** the gl-wave3 graded parquets (the row's artifact list says they live in ~/workspace/beezy/gl-wave3/outputs/), the MOD-40 artifacts (nhl-game-lines-empty-net/ is not in beezy-ops/), any forward goalie-confirmation logger output, check_framework.py. Evidence from MOD-40 below is from its registry row only (unproven beyond that).

## Why no ruling is needed (evidence)

- **Nothing is pending a design call.** Status per the row: Dixon-Coles full spec KILLED Dec 2, 2026; "NHL GAME LINES ARE KILLED COMPLETELY FOR MONTH 1 per the ruling's condition"; "nothing served". The kill came from RUL-20261202-E's own mechanical rule ("If none of the 4 clears, kill NHL game lines completely for Month 1"). Read 1 verdict (shard-diagnosis REPORT.md): A1 Holm p 0.0505 (bar 0.05; best bucket BACKUP_STARTING gain +0.0040, z 1.14 vs the 2.50 bar), D3 p_axis_het 0.7052 (row: p=0.71), C1 p_axis_het 0.8250 (row: p=0.82), E3 not gradeable on this bank. Applying a written rule left no discretion.
- **Neon has already ruled on the forward path.** RUL-20261202-G: zero MOD-NHL-GL-v2 modeling hours before ALL FOUR Go Conditions clear (Month 1 closed cleanly; historical mechanism proof; >=300 forward NHL games of passive shadow plus goalie-confirmation logger evidence clearing one of three gates; >=2 seasons validation floor), a pre-registered kill criterion, and a ranked candidate list. Dixon-Coles and M10 xG form "permanently" dead.
- **The remaining next steps are gated by the calendar and by forward capture, not by a design question.** Month 1 ends Jan 14, 2027; the forward gate needs >=300 games.
- **The comb adds nothing that needs a ruling.** beezy-docs/research_notes/mod12-comb/REPORT.md (branch beezy-ops/sonnet-comb-mod12): no contradiction with the row, "Pass on adoption", nothing public beats the engine rates. Its three borrows (settling test in parentheses): (1) post-puck-drop line audit of the closing bank (count of rows captured at or after scheduled start; re-scored market LL 0.6808 and engine-vs-market paired differences excluding them); (2) rolling same-stream temperature scaling on engine ML probabilities (paired LL vs uncalibrated engine and vs the close, day-clustered bootstrap, variant count stated); (3) shrunk empirical OT/SO split vs the Weibull tie-boost (paired ML LL, interval must exclude zero to swap). Borrows 2 and 3 are modeling steps that sit behind RUL-G's Go Conditions. Borrow 1 is a data audit; whether the HF closing file carries capture times at all is not documented on git (BUILD-REPORT says the file ships devigged fair probabilities and no raw odds).

## Landed evidence (all from git; labels as the sources give them)

| Item | Number | Source |
|---|---|---|
| Dixon-Coles full spec, ML LL vs close (historical walk-forward, 1,394 games 2025-26, HF close) | 0.6972 vs 0.6808; paired -0.0164 [-0.0245, -0.0085]; ECE 0.075; slope 0.424; bias +1.54pp; no blend uplift | gl-wave3/BUILD-REPORT.md |
| M10 xG form, out of window (paired vs Weibull variant) | ML -0.0045; totals -0.0778 | same |
| Weibull tie-boost vs constant map | +0.0013 [+0.0006, +0.0021] | same |
| Goals-engine rates baseline, ML | 0.6812 vs 0.6808; paired -0.0004 [-0.0065, +0.0055]; ECE 0.0230; slope 0.886-0.887; bias +0.54pp | same; shard REPORT (pooled check) |
| Goals-engine rates baseline, totals (n 1,317, push-excluded) | 0.6929 vs 0.6894; paired -0.0035 [-0.0106, +0.0033] | BUILD-REPORT |
| Shard A1 CONFIRMED_STARTER (n 427) | gain -0.0113, z -2.12, bias +3.69pp, slope 0.688 vs consensus 1.119 | shard REPORT |
| Shard A1 BACKUP_STARTING (n 947) | gain +0.0040, z 1.14, consensus slope 0.788 | shard REPORT |
| RES-37 H2 (backup overreaction), same archive, HISTORICAL_DIAGNOSIS_ONLY | backup consensus slope 0.788 (bar <0.85); reversion slope -0.211, t -2.88 (bar abs t >=2.0) | goalie-diagnostic/DIAGNOSTIC-REPORT.md |
| RES-37 H1 (market prices goalies better) | GSAx residual t 5.65 but injection worsens shortfall -0.0113 to -0.0124 and slope 0.688 to 0.648; H1 fails its prongs | same |
| MOD-40 empty-net layer (Dec 4; registry row only) | ML paired -0.00004 (z -0.31); puck line paired -0.0015; totals paired -0.0032 (vs close -0.0089, z -2.09); REVERT_TO_REFINEMENT | WORKSTREAMS.md row, artifacts not on git |

Forward numbers (live or paper) for NHL game lines: none on git.

## What closing the gate by explicit skip would mean

- The comb leg closes on the existing mod12-comb REPORT.md and INVENTORY.md once the row cites them (the row does not yet; registry edit owed, not made here).
- The Neon leg closes without a new consult by citing RUL-20261202-E and RUL-20261202-G as the row's ruling files. That is a citation repair, not a skip of review: Neon did review this family. The honest cost: RUL-G (Dec 2, 22:30Z) predates RES-37 (which then recorded its Section 4B mechanism proof as satisfied), MOD-40 and RES-38, so that later evidence has had no independent Neon read. Iggy and Luc may judge that acceptable because RUL-G ties any reopening to forward capture (the >=300-game gate), not to the archive tests.
- The build/grade report leg is already met on git (gl-wave3/BUILD-REPORT.md, plus the shard and goalie diagnostics).
- Nothing is reopened, served, weighted, or ordered by closing the gate.

## If Iggy prefers a consult instead (questions only, not asked of anyone)

- Q1. Does RUL-G's "zero MOD-NHL-GL-v2 modeling hours" cover the comb's borrow 1 (a read-only data audit of the closing bank, no model fit)? Evidence: RUL-G Section 5 limits December to "Passive Capture Only"; borrow 1 reads the existing HF file only; borrows 2 and 3 fit or compare models.
- Q2. Does the RES-37 mechanism proof (H2 route, backup consensus slope 0.788 and reversion t -2.88, one season, 1,394 games, A1 built from realized starter identity not price-time confirmation) change which Go Condition evidence the forward logger must collect? Evidence: table above and the A1 caveats in DIAGNOSTIC-REPORT.md.

## What I did not check

- check_framework.py and how it credits citations; the forward goalie-confirmation logger (existence or output); anything on the VM or desktop (gl-wave3 parquets, MOD-40 artifacts); whether the HF closing file has capture timestamps; PR bodies. No search was made for rows after Dec 4 beyond the registry greps named above. I changed no file other than this one.
