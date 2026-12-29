# Gate audit map: the 8 unproven rows (narrowed deliverable)

Dec 27, 2026. Read-only. Scope was narrowed after beezy-docs/GATE-AUDIT-MAP-PREMISE-CHECK-2026-12-27.md showed all 10 corrupt gates were already fixed. What remains from the Dec 26 audit (S2-GATE-INTEGRITY-AUDIT-2026-12-26.md) is the 8 UNPROVEN rows. Code read at tip 2156057 of beezy-ops/ops-223-mak02-nearfair-participation-live. Three parts, written in parallel; each part was written by a separate reader and none ran tests or touched the VM, so every VM-side proof is marked unproven.

| Part | Rows | One-line finding |
|---|---|---|
| rows-29-31.md | 29 strike decoding; 31 source_ts semantics | Row 29: convention proven for spread and total; points, rebounds, threes have second-hand venue evidence (propmap, 1,281 entries, 0 rejects, not re-run); 8 prop families, team totals and 1H/1Q markets still unproven; tests only assume it. Row 31: source_ts is the tape receive time `t`, not the book's quote time; the book-side fields (`quote_ts`, `book_ts`) have been in the rows since OPS-217 but nothing in mak02-participation reads them. |
| rows-32-43-34.md | 32 and 43 ESPN snapshot age; 34 timing_known | No snapshot age is read in the control, S1 or S2 (poller keeps serving the last snapshot on failure); fail-closed TipoffGate exists but only the older fill-test quoter uses it. Row 34: `s2_runner.py:506` `timing_known = bool(starts)`; metadata only, decision itself fails closed. **UPDATE Dec 28, 2026: rows 32 and 43 are PROVEN (B6 traced case: a 7,200 s snapshot produced a quote and a transport send in both real runners) and FIXED the same night on Luc's order: both runners abstain on a snapshot older than 180 s and journal the snapshot fetch time and age on every decision. See the Resolution section in rows-32-43-34.md and beezy-docs/GATE-32-43-FIX-2026-12-28.md. Row 34 unchanged.** |
| rows-36-40-44.md | 36 band; 40 caps; 44 Jan 17 stop | Band and caps code correct and never exercised live; frozen-file hashes match the manifest. Row 44: there is no stop anywhere in the control's code (S1 and S2 have one); the only written ownership is "Luc's call" in the registry. |

## Where the readers differ from the audit (disagreements flagged, not averaged)

1. Row 29: partly proven, not wholly unproven (three of eleven strike-bearing prop families have propmap evidence).
2. consensus_tape.py:45-50 still claims props, team totals and period totals were verified against 13,838 catalog entries; the audit and the build report say the check covered spread and total only.
3. Row 31: the audit's burst window "23:41Z" is the segment roll stamp; the burst `t` range is 23:37:25Z to 23:39:19Z. The audit also conflates rotation with reprint (in the witness source a roll only renames the file). The "missing data" in the audit's proof list is not missing (the fields exist).
4. Row 32: "TipoffGate is used by no runner" is true of the three arms but not of the older fill-test quoter. The unaged snapshot is also read by last-look, the schedule map and the CLV sweep, so an age check at leg build alone would not cover them. S2's window is 10 to 840 minutes, not the control's 10 to 60, so its exposure to a rescheduled game is wider.
5. Rows 36 and 40: the $1 per-quote cap cannot bind for this candidate (max loss on one in-band contract is 97.21c, and the only test of that rejection uses a 99c price it cannot emit); caps are less tested than "code proven" suggests; the $2 start lock releases only on settled and reconciled.
6. Row 44: service_guard.py restarts an inactive control service every 5 minutes, so a plain stop is undone unless the guard is also retired or the kill switch tripped; final_read.py:1368 sets the read's end to now, so post-Jan-17 quoting would be silently included in the Jan 20 read.

## Decisions that are Luc's
- Row 44: accept an operational stop for the frozen control, or amend it (the frozen files need a dated amendment). The part does not recommend.
- Rows 32 and 43: DECIDED by Luc Dec 28, 2026, 9:44 PM CT (add the age abstain to both runners, before any freshness-guard change). Done the same night; see the Resolution section in rows-32-43-34.md.
