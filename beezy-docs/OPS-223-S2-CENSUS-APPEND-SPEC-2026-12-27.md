# S2 census completion pass: the append spec for the VM side

Dec 27, 2026. A specification, not a run. Nothing here was executed and no data was read. The funnel stores live on the Beezy VM, not on git.
Document being completed: OPS-223-S2-CENSUS-2026-12-28.md (registry: OPS-223 mak02-nearfair-participation and OPS-226 mak02-nearfair-participation-s2-target-cost; Neon ruling OPS-223-SUPPLY-SCOPE-NEON-RULING-2026-12-25, track 3).

## 1. Plain language first

**Does the census document already fully specify its own completion? No.** It says what is owed ("the completion pass appends [Dec 27-28 rows] here on Dec 28 and this status line is replaced" and "the same extraction reruns on the retained store for the full Dec 26-28 days") and it defines most of its terms. But it does not name the funnel columns, does not give the size-bucket edges completely (its buckets "2 to 10" and "11 to 25" leave gaps at 10 to 11 and 25 to 26), does not say which store to read after the retention change, and its working scripts are in /tmp, which it says may be wiped. So this spec exists, and it is written so the first step proves the new code reproduces the published Dec 24-25 numbers before any new row is trusted.

**One thing changed since the document was written, and it matters.** The document's biggest caveat is that the funnel never stored the target-cost dollar amount, so every December budget figure was a composite with November's tape. The live code now stores it. The funnel's `funnel_rfqs` table has `target_cost_dollars` and `target_cost_excludes_fees` columns, added in commit bf7da20a (Dec 26, 04:02Z, "funnel target_cost banking fix (census 3.1)") on branch beezy-ops/ops-223-mak02-nearfair-participation-live. So rows banked after that code was running carry the real budget, and the completion pass can replace the composite with a December-native measurement for those rows. When the column first filled in each store is knowable only from the data (section 4, step 3).

**One premise mismatch.** The item text says the data is "journal" data. The census population is the funnel store (`funnel_rfqs`), not S2's decision journal. The journal records S2's decisions on baskets, which is a different question. This spec reads the funnel. Flagged in case Luc meant otherwise.

**What this spec produces:** the exact rows to append to the existing tables for Dec 26, Dec 27 and Dec 28 (through the pass's cut time), a December-native target-cost budget table, a refreshed supply curve, and the edits to the status line and the banking-defect section. Decision needed from Luc: none, unless the reproduction step (section 4, step 2) fails, in which case stop and report.

## 2. Population and store

- Store: the retained funnel, `~/workspace/beezy/mak02-participation/funnel.sqlite3`, opened read-only (`file:...?mode=ro`). The Dec 24-25 reference population is the WAL-paired copy `~/workspace/beezy/mak02-participation/gapdb/funnel.sqlite3` (the document warns that the renamed `funnel.sqlite3.pre-retention` is unreadable past about three-quarters of its rows because its WAL has a mismatched name; do not use the bare renamed file).
- Tables used: `funnel_rfqs` (verbatim rows) and `funnel_class_counts` (per-minute counters for rows not kept verbatim).
- Retention rule (from `retention_protected` in funnel.py): a row is kept verbatim iff `cross_game = 1` AND `consensus_coverage = 1` AND `band_hypothetical IS NOT NULL`. `band_hypothetical` is `primary`, `secondary`, or `out` whenever a hypothetical price exists. So every covered cross-game basket with a price, including out-of-band ones, is verbatim and survives. A covered basket with no price is not protected and is only in the counters. State this in the report.
- Other arms: S1 and S2 have their own funnel and journal stores. They are not the census population. Where the control's funnel and an arm's funnel disagree on a daily count, report both and do not average.

## 3. Definitions (copy into the report so the append is self-describing)

All as in the document's Method section, made exact:

- Day: UTC day of `first_seen_ts` (the document's by-day table uses UTC days; Dec 25 is its one full day). Report the hours of coverage per day from the first and last `first_seen_ts` in that day, and flag any gap over 10 minutes (the runner was restored from a disk-quota kill at Dec 26, 01:57Z, and was restarted on Dec 27 at about 01:46Z, 01:54Z, 02:04Z, 02:13Z and 03:12Z per the gate-audit reports).
- Covered cross-game: `cross_game = 1 AND consensus_coverage = 1`.
- Quantity kind: `quantity_status = 'unknown_target_cost_only'` is target-cost only; `'resolved'` is resolved; `'missing'` is neither. Resolved exactly 1: `resolved_quantity = 1.0`.
- Band: `band_hypothetical` in {primary, secondary, out}.
- Time to start: `tts_bin` (past, 0-10, 10-30, 30-60, 60-90, 90-120, 120+, unknown). The frozen window share is `10-30` plus `30-60`.
- Worst case for a NO quote of C contracts at price p (p is `hypothetical_price`): `C*p + fee`, `fee = ceil_to_centicent(0.07*C*p*(1-p))`.
- Implied contracts for budget T at NO price p: `C = ceil(T / (1 - p))`.
- Budget ceiling for a basket and a cap: the largest T for which the worst case above is at most the cap. Solve per row by bisection on T to the cent. Percentiles p10, p25, median, p75, p90 per band and cap in {$5, $15, $25}.
- Resolved-size buckets: the document's edges are incomplete, so reproduce them rather than guess. Start from: under 1; at least 1 and under 2; at least 2 and at most 10; above 10 and at most 25; above 25 and at most 100; above 100. If step 2's reproduction does not match, adjust edges until it does and record the edges used.

## 4. Procedure

1. **Find or rebuild the scripts.** Check whether /tmp/census_scan2.py, /tmp/census_pass2.py, /tmp/census_nov_tape2.py and the /tmp/census_*.json extracts still exist. If they do, read them and prefer them. If not, rebuild from section 3.
2. **Reproduce before extending.** On the gapdb Dec 24-25 population, compute and match the published figures exactly: 9,909,619 NBA-scoped rows; 316,523 covered cross-game; 175,313 primary, 71,480 secondary, 69,730 out; 301,138 target-cost only; 15,385 resolved; 357 exactly 1; 15,028 not exactly 1; bucket counts 60 / 35 / 835 / 1,173 / 3,393 / 9,532; in-band 2-to-25 of 1,480 (primary 1,025, secondary 455) and Dec 25 count 747; section 2.1 fit shares; section 3.2 percentiles. Any mismatch beyond rounding: stop and report which figure and by how much. The append is only valid if the reproduction is.
3. **Find when the budget column filled.** For each day Dec 26 to the cut, report the count of covered target-cost rows with `target_cost_dollars IS NOT NULL` and the timestamp of the first non-null row. Report the share non-null per day. If the share is below 100% after the first non-null row, say why (restart boundaries). Only rows with a non-null budget enter the December-native budget table.
4. **Extract for the new days** (Dec 26 full UTC day, Dec 27 full UTC day, Dec 28 through the cut time), per day and in a combined row:
   - Section 1 table rows: NBA-scoped rows (from `funnel_minutes` plus the verbatim rows plus `funnel_class_counts`, stating how it is assembled and flagging that post-retention the scoped total is a reconstruction from counters), covered cross-game, primary / secondary / out, target-cost only, resolved, exactly 1, not exactly 1.
   - Section 2: the six size buckets (all bands), the 2-to-25 class total and in-band count and per-full-day rate (primary and secondary), time-to-start split of the not-exactly-1 flow, and the fit table by cell (primary and secondary, 2-10, 11-25, 26-100, 100+; share fitting $5, $15, $25).
   - Section 3: target-cost covered count per band; the `tts_bin` share (120+ and inside the frozen window); the budget-ceiling percentile table (3.2) recomputed on the new days' prices.
   - New 3.3b, December-native budget distribution from non-null rows: n, median, and the document's nine budget bands (up to $1; $1-5; $5-10; $10-25; $25-50; $50-100; $100-250; $250-1,000; over $1,000), mean and max, plus the share that state `target_cost_excludes_fees = 1`.
   - 3.4 composite replacement: for each covered in-band target-cost row with a non-null budget, the exact fit is `target_cost_dollars <= ceiling_row`. Report the share fitting at $5, $15, $25 by band, with n. Report the old composite beside it. Per-day eligible counts for each cap are share times that day's in-band target-cost count.
   - Excludes-fees: the share of target-cost rows in excludes-fees mode, and the corrected implied-contracts bound for them (`T / p` per the document's section 4.4; the document notes the funnel did not record the mode, which is now false for non-null rows).
5. **Cross-check against the counters.** For each new day, the sum of verbatim covered rows should equal what `funnel_class_counts` would give for the protected classes, within the audit-sample treatment (the 1% deterministic audit sample is in `audit_sample`; exclude `audit_sample = 1` rows from covered counts unless they are also protected, and state the rule). Report any disagreement.
6. **Doc edits.**
   - Replace the status line with "FINAL through <cut time> UTC".
   - Add Dec 26, Dec 27, Dec 28 columns or rows to the section 1 tables; keep Dec 24-25 unchanged (they are final).
   - Replace section 5 (Dec 26 partial) with the full-day supplement.
   - In section 3.1, record that the banking defect is fixed (commit bf7da20a, Dec 26, 04:02Z), the first non-null timestamp per store, and that the pre-fix budget figures remain a composite.
   - Leave section 6's recommendations as written except where the December-native fit shares move the $5, $15 or $25 numbers by more than 3 percentage points; then add a dated note saying so, and do not edit the original wording.
7. **Commit only the document** (and this spec if wanted). Keep the extracts, scripts' outputs and any database copies local. No funnel rows, no tape files and no journal text go to git.

## 5. Checks the VM side should report

- The reproduction table from step 2 (published versus recomputed, every figure).
- The coverage hours and gaps per day.
- The non-null budget share per day (step 3).
- The cross-check from step 5.
- Anything the document says that the data contradicts.

## 6. What I did not check

- No store, script, extract or tape was read; the funnel column list is from funnel.py on the live code branch, and the paths are as written in the document.
- I did not verify when each runner started on the code carrying the banking fix (the Dec 27 restart times are from the gate-audit reports, taken as reported). Step 3 settles it from the data.
- Whether the control's funnel or an arm's funnel is the intended population is my reading of the document; the item text says journal.
- The 2-to-25 and other bucket edges are not fully given in the document; step 2 exists to pin them.
