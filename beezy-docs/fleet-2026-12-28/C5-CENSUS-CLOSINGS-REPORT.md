# C5: S2 census final append and NFL RFQ census verdict (BLOCKED, run sheet delivered)

Dec 28, 2026. Fleet item C5. Worker: Claude Sonnet 5.5. Branch beezy-ops/sonnet-fleet-c5-census-closings, based on origin/beezy-ops/reference-docs-2026-12-27 at 30553be0 (fetch succeeded). Spec read from origin/beezy-ops/sonnet-s2-census-spec at 43882040. Nothing was run against any funnel or capture store, no number below comes from banked decision data, and nothing about S2, S1, the control arm, or the NFL capture was touched.

## 0. Read this first

**STATUS: BLOCKED on both closings. No census numbers and no verdict are written, because the stores that hold the numbers are not on this Mac.**

1. **Core input unreachable.** The S2 final append needs the funnel store `~/workspace/beezy/mak02-participation/funnel.sqlite3` (read-only). The NFL verdict needs the completed capture bank under `~/workspace/beezy/nfl-rfq-capture/` and its `census.py`. Both are VM-side paths. This Mac has no `~/workspace`. Searched (bounded, about 15 minutes):
   - `/Users/lmaynor/workspace` (does not exist); `/Users/lmaynor/mlb-betting` main checkout and every worktree under `.claude/worktrees/` (find for `funnel*.sqlite*`, `*nfl-rfq-capture*`, `census_*.json`, `*.sqlite3`, `census_scan2.py`, `census_pass2.py`): only unrelated files (`census_2026-11-28.json` of the Novig singles study, `res12` run2 census files). No funnel store, no capture bank, no `/tmp/census_*` extracts or scripts.
   - `~/Desktop`, `~/Downloads`, `~/Documents` listed: nothing census related.
   - Whole-disk `find / -xdev` for the funnel and capture names: nothing.
   - GCS, read-only listing only. Buckets: `gs://beezy-cache` (fundamental, witness), `gs://concrete-crow-445205-m4-mlb-data` (top-level prefixes; `desktop-mirror/`, `desktop-runner/outputs/`, `quoter-tapes/`, `Kalshi/rfq_tape/`). Grepped `desktop-mirror/` recursively for funnel, mak02, nfl-rfq-capture, census, OPS-223: no match. `desktop-runner/outputs/` holds only `mak02-cashflow-rebuild/` among mak02/census names. No funnel or capture artifact in GCS.
2. **What the owner must supply:** shell access to the VM that holds `~/workspace/beezy/mak02-participation/` (funnel and gapdb copy) and `~/workspace/beezy/nfl-rfq-capture/` (bank plus `census.py`), or a read-only copy of the funnel store and the capture bank plus the BestBook tape segments the NFL replay needs. Then run section 3 (S2) and section 4 (NFL) below, in order.
3. **A lead I did not use.** GCS holds a different recorder's production RFQ tape: `gs://concrete-crow-445205-m4-mlb-data/Kalshi/rfq_tape/production/2026-12-25` through `2026-12-29` (Dec 26 folder: 6,323 objects, 3.84 GiB, with a `day_summary.json`). Its Dec 26 `day_summary.json` reports 939,088 evaluated RFQs and a family split that includes `NFL_PROP` 36,765. It is a different recorder, schema (tape_schema 2), and classification from the funnel and from the NFL capture, so it is not the registered census population and I did not substitute it. It may be worth a look as a cross-check source for NFL flow volume. UNPROVEN as to whether it carries NFL cross-game combos or the legs needed for the bar.
4. **Contradictions and problems found in the written record (details in sections 5 and 6):**
   - The S2 census text says the frozen campaign's exactly-one supply is "about 8/day" (357 in 46.1 h). The arithmetic is about 7.7 per HOUR, about 186 per day all bands (about 157 per day in band). The "roughly a thousand times" comparison for the $5-cap target-cost arm is therefore about 40 to 48 times, not 1,000.
   - The NFL interim report says the pre-retention funnel and "the census lane's WAL-paired copy" are both absent from disk. The S2 spec treats that same gapdb copy as the reference population for its mandatory reproduction step. If the copy is gone, step 2 of the S2 spec cannot be done from the store and has to fall back to the `/tmp/census_*.json` extracts (also possibly gone). The VM operator must check this before anything else.
   - The Neon ruling file cited for the NFL bar (`argon-rulings/OPS-223-SUPPLY-SCOPE-NEON-RULING-2026-12-25.md`) is not in git on any beezy-ops or docs branch I listed. The bar's wording is checked below against the registry's paraphrase only, not against the ruling itself.
   - More small items in section 5.

## 1. Plain language

Two closing pieces were owed: the final numbers for the S2 census (Dec 26, 27, 28 rows added to the Dec 24-25 tables) and the verdict on whether the Dec 26 NFL slate cleared Neon's bar of at least 25 clean NFL requests. Both need counting rows in databases that live on the VM. I could not reach them from this Mac, so I did not write any number. Writing "the final census" or "the NFL verdict" from memory or from the interim text would be inventing results.

What I did instead: (a) read the S2 append spec and the interim documents in full, (b) checked every claim in those documents that git can settle (code, schemas, schedule arithmetic, the registry), with results below, (c) wrote the exact run sheet in the spec's format so the VM operator can finish both closings in one sitting, and (d) listed the places where the written record already disagrees with itself. Nothing here changes any live arm.

Decision needed from Luc: someone with VM access runs sections 3 and 4. No other decision.

## 2. What was read

- S2 append spec: `beezy-docs/OPS-223-S2-CENSUS-APPEND-SPEC-2026-12-27.md` on origin/beezy-ops/sonnet-s2-census-spec (43882040).
- S2 census interim: `beezy-docs/OPS-223-S2-CENSUS-2026-12-28.md` on the docs lineage (30553be0), in full.
- NFL RFQ census interim: `beezy-docs/NFL-RFQ-CENSUS-2026-12-26.md` on the docs lineage, in full. It is in the repo, so the verdict would be appended there; since there is no verdict to write, that file is left unchanged on this branch (its section 5 stays PENDING).
- Registry rows OPS-223, OPS-225, OPS-226 in `beezy-docs/WORKSTREAMS.md` (read by fold and grep, not dumped).
- Live-code branch `origin/beezy-ops/ops-223-mak02-nearfair-participation-live` (head 7dad7311): `funnel.py`, `candidate.py`, `s1_config.py`, `s2_config.py`, `runner.py` (via git show and git grep), and commit bf7da20a.

## 3. Part 1: S2 census final append: run sheet (not run)

Population and definitions are exactly as the spec's sections 2 and 3 (they check out against code, see section 5). Everything below is read-only: open stores as `sqlite3 "file:<path>?mode=ro" ` or with `?mode=ro&immutable=1` on a copy. Keep extracts and scripts' outputs local; only the census document gets committed (spec step 7).

**Step 0: store check (do first).**
```
ls -la ~/workspace/beezy/mak02-participation/ ~/workspace/beezy/mak02-participation/gapdb/
ls /tmp/census_*.json /tmp/census_scan2.py /tmp/census_pass2.py /tmp/census_nov_tape2.py
PRAGMA table_info(funnel_rfqs);    -- expect target_cost_dollars, target_cost_excludes_fees, audit_sample
SELECT count(*), min(first_seen_ts), max(first_seen_ts) FROM funnel_rfqs;
```
Record whether gapdb exists (the NFL interim says it was absent as of Dec 25, about 10:35 PM CT). If gapdb and the /tmp extracts are both gone, the spec's step 2 (reproduction) cannot be completed: stop and report that the reproduction gate failed for lack of the reference population, do not append unverified rows.

**Step 2: reproduction on the gapdb Dec 24-25 population (gate).** Compare recomputed vs published for every figure:

| Figure | Published value | Recomputed | Match |
|---|---|---|---|
| NBA-scoped rows | 9,909,619 | (to fill) | |
| Covered cross-game | 316,523 | | |
| Primary / secondary / out | 175,313 / 71,480 / 69,730 | | |
| Target-cost only / resolved | 301,138 / 15,385 | | |
| Resolved exactly 1 / not exactly 1 | 357 / 15,028 | | |
| Buckets (under 1 / 1-2 / 2-10 / 11-25 / 26-100 / 100+) | 60 / 35 / 835 / 1,173 / 3,393 / 9,532 | | |
| In-band 2-to-25 (primary, secondary) | 1,480 (1,025, 455) | | |
| Dec 25 in-band 2-to-25 | 747 | | |
| Target-cost per band (primary, secondary, out) | 168,345 / 66,952 / 65,841 | | |
| Covered by UTC day (Dec 24 / Dec 25 / Dec 26 tail) | 160,849 / 147,000 / 8,675 | | |
| Section 2.1 fit shares, section 3.2 percentiles | (document tables) | | |

Query for the covered table (run per UTC day and pooled; day = `strftime('%Y-%m-%d', first_seen_ts, 'unixepoch')`):
```
SELECT strftime('%Y-%m-%d', first_seen_ts,'unixepoch') AS d,
  count(*) AS covered,
  sum(band_hypothetical='primary')   AS primary_n,
  sum(band_hypothetical='secondary') AS secondary_n,
  sum(band_hypothetical='out')       AS out_n,
  sum(quantity_status='unknown_target_cost_only') AS tc_only,
  sum(quantity_status='resolved')                 AS resolved_n,
  sum(quantity_status='resolved' AND resolved_quantity=1.0) AS exactly_1,
  sum(quantity_status='resolved' AND resolved_quantity<>1.0) AS not_1
FROM funnel_rfqs
WHERE cross_game=1 AND consensus_coverage=1 AND band_hypothetical IS NOT NULL
GROUP BY d;
-- audit rule: rows with audit_sample=1 count only if they are also protected (the WHERE above already enforces that);
-- state the rule in the report. Also count covered rows with band_hypothetical IS NULL (unpriced): these are counter-only after retention.
```
Resolved-size buckets (all bands and per band), for the not-exactly-1 population. **Edge note:** the spec lists "at least 1 and under 2" as bucket 2. That would include the 357 exactly-1 rows, and the published six buckets sum to 15,028, which is the not-exactly-1 total. So use 1 < q < 2 for bucket 2 and expect the sum to equal 15,028:
```
SELECT CASE WHEN resolved_quantity<1 THEN '<1'
            WHEN resolved_quantity<2 THEN '1<q<2'
            WHEN resolved_quantity<=10 THEN '2-10'
            WHEN resolved_quantity<=25 THEN '>10-25'
            WHEN resolved_quantity<=100 THEN '>25-100'
            ELSE '>100' END AS bucket,
       band_hypothetical, count(*), sum(resolved_quantity)
FROM funnel_rfqs
WHERE cross_game=1 AND consensus_coverage=1 AND band_hypothetical IS NOT NULL
  AND quantity_status='resolved' AND resolved_quantity<>1.0
GROUP BY bucket, band_hypothetical;
```
Add the same split by `tts_bin` (past, 0-10, 10-30, 30-60, 60-90, 90-120, 120+, unknown; bin edges confirmed in funnel.py).

**Step 3: when the budget column filled (per store, Dec 26 to the cut).**
```
SELECT strftime('%Y-%m-%d', first_seen_ts,'unixepoch') AS d,
  count(*) AS tc_rows,
  sum(target_cost_dollars IS NOT NULL) AS nonnull,
  min(CASE WHEN target_cost_dollars IS NOT NULL THEN first_seen_ts END) AS first_nonnull_ts
FROM funnel_rfqs
WHERE cross_game=1 AND consensus_coverage=1 AND band_hypothetical IS NOT NULL
  AND quantity_status='unknown_target_cost_only'
GROUP BY d;
```
Report share non-null per day and the first non-null timestamp (convert to UTC; expected near commit bf7da20a, Dec 26 04:02:36Z, plus the control-arm restart time, which this Mac cannot see). If share is under 100% after the first non-null row, explain with restart boundaries (Dec 27 restarts at about 01:46Z, 01:54Z, 02:04Z, 02:13Z, 03:12Z per the spec, taken as reported, UNPROVEN here). Only non-null rows enter the December-native budget table.

**Coverage hours and gaps per day (spec section 3 and 5).** From verbatim rows (low flow can mimic a gap, so also use the minute counters):
```
WITH t AS (SELECT first_seen_ts ts, strftime('%Y-%m-%d',first_seen_ts,'unixepoch') d FROM funnel_rfqs),
g AS (SELECT d, ts, ts - LAG(ts) OVER (PARTITION BY d ORDER BY ts) gap FROM t)
SELECT d, min(ts), max(ts), (max(ts)-min(ts))/3600.0 AS hours, sum(gap>600) AS gaps_over_10m, max(gap) AS max_gap_s
FROM g GROUP BY d;
-- liveness proxy: minutes present in funnel_minutes (written by the prefilter every minute the socket runs)
SELECT strftime('%Y-%m-%d',minute_ts,'unixepoch') d, count(*) AS minutes_present, sum(non_nba_count) FROM funnel_minutes GROUP BY d;
```
Flag any gap over 10 minutes. Known restart: disk-quota kill restored at Dec 26 01:57Z.

**Step 4: new-day rows (Dec 26 and Dec 27 full UTC days, Dec 28 through the cut).** Use the covered-table query above for the section 1 rows, the bucket query for section 2, and `tts_bin` splits for the 120+ and frozen-window shares (frozen window share = bins `10-30` plus `30-60`). NBA-scoped total post-retention is a reconstruction: verbatim rows + `funnel_class_counts` sums (`SUM(n)`) + the audit sample, and the report must say so. Pull counters with:
```
SELECT strftime('%Y-%m-%d',minute_ts,'unixepoch') d, cross_game, quantity_class, coverage, band_class,
       has_target_cost, target_cost_excludes_fees, sum(n)
FROM funnel_class_counts GROUP BY 1,2,3,4,5,6,7;
```
Ceiling and fit surfaces (percentiles p10/p25/median/p75/p90 per band and cap in $5, $15, $25; and the 3.4 replacement fit shares) are computed in Python over the covered target-cost rows, per spec section 3:
```
def worst(T, p):                 # NO quote, budget T, NO price p
    C = math.ceil(T / (1 - p)); fee = ceil_to_centicent(0.07 * C * p * (1 - p)); return C * p + fee
# row fits cap iff worst(target_cost_dollars, p) <= cap   (equivalent to target_cost_dollars <= ceiling_row because
#   worst() is nondecreasing in T; bisect on T to the cent only for the ceiling percentiles)
# use mlb/execution/kalshi/fees.py _ceil_centicent for ceil_to_centicent
```
**Excludes-fees mode note (spec/document disagreement).** The spec step 4 says to use "T / p per the document's section 4.4" for excludes-fees rows. The census document's section 4 item 4 says in that mode the count is the full T / (1 - p), at or under Neon's ceil bound (T / p would be the wrong side of the trade for a NO quote at price p). Use T / (1 - p) and flag the spec line as a probable typo; do not apply T / p.

**Step 5: cross-check.** For each new day, verbatim covered count vs the protected classes implied by `funnel_class_counts` (state the audit-sample rule); report any disagreement.

**Step 6 edits to the census doc (spec step 6):** replace the status line with "FINAL through <cut time> UTC"; add Dec 26, 27, 28 rows; replace section 5 with the full-day supplement; record in section 3.1 that the banking defect is fixed (bf7da20a, Dec 26 04:02Z, verified in git, section 5 below), the first non-null timestamp per store, and that pre-fix budget figures remain a composite; leave section 6 as written unless a December-native fit share moves $5, $15 or $25 by more than 3 percentage points, in which case add a dated note without editing the original wording.

**Final table shell (spec format), to be filled by the VM run. All cells empty on purpose:**

| Row (UTC day) | Dec 26 | Dec 27 | Dec 28 through cut | Combined |
|---|---|---|---|---|
| Hours of coverage; gaps over 10 min | | | | |
| NBA-scoped rows (reconstruction flagged) | | | | |
| Covered cross-game | | | | |
| Primary / secondary / out | | | | |
| Target-cost only / resolved | | | | |
| Resolved exactly 1 / not exactly 1 | | | | |
| Six size buckets (all bands) | | | | |
| 2-to-25 class: total, in-band, per full day (primary, secondary) | | | | |
| Not-exactly-1 flow by time-to-start | | | | |
| Fit by cell (primary/secondary x 2-10, 11-25, 26-100, 100+) at $5, $15, $25 | | | | |
| Target-cost covered per band; 120+ share; frozen-window share | | | | |
| 3.2 budget-ceiling percentiles (new-day prices) | | | | |
| Non-null budget share; first non-null ts | | | | |
| 3.3b December-native budget table (n, median, nine bands, mean, max, excludes-fees share) | | | | |
| 3.4 fit shares at $5/$15/$25 by band with n, beside the old composite | | | | |

**Reconciliation required (this item's verification).** Final totals must reconcile to the banked decision counts: decisions in (the funnel's row and counter totals per day), quotes (control and S1 journals; the S2 doc says 0 quotes and 0 executions as of Dec 26, 35,417 decisions), fills (journals). The VM report must print these three beside the census totals.

## 4. Part 2: NFL RFQ census verdict: run sheet and structure (not run)

Verdict structure, in the interim report's own section 5 layout (to replace "PENDING", in `beezy-docs/NFL-RFQ-CENSUS-2026-12-26.md`):

1. Replay integrity: tape span actually covered, any segment gap found, capture start and stop (expected 04:14Z Dec 26 start, hard stop Dec 27 02:30Z), policy changeovers v1/v2/v3 from the service log, and the store size vs the 2.5 GB guard.
2. Clean counts per slate under the three timing cuts: frozen (10-60 min, span at most 6 h), S1 wide (10-840 min, span at most 14 h), Neon's cut (120-840 min plus staleness at most 10 min on the stalest leg). Each count with its denominator ladder: NFL RFQ rows banked, cross-game, covered, resolved exactly 1, in-band, inside the timing cut, staleness passed.
3. Population tables mirroring the S2 census (quantity kinds, resolved-size buckets, target-cost budget buckets, bands, time-to-start bins, coverage rate).
4. Plain pass/fail against 25 clean RFQs per slate, citing the count it rests on. State which cut is Neon's literal cut. **Definitional point the verdict must state:** the registry and the interim paraphrase the bar as "1-contract, 120+m, covered cross-game, staleness at most 10m", with no upper time bound, but the census Neon cut is 120-840 minutes and verbatim retention only reaches 900 minutes out. Anything beyond 840 minutes is counters-only. That is probably harmless (S1 cannot quote beyond 840) but it narrows the literal bar.
5. Interim claims the final numbers contradict (section 5 list is the checklist).
6. Owed cleanup after the verdict (guard cron self-removal, unit disable): reported only, not done by this item.

Run steps on the VM (read-only on the bank; do not restart the capture, it is hard-stopped): in `~/workspace/beezy/nfl-rfq-capture/` read the README for `census.py` usage (invocation not in git, UNPROVEN), confirm the capture ended at the 02:30Z stop, run the census replay once on the completed bank (the interim estimates about an hour, with an NFL pre-filter via `zcat | grep` over the BestBook tape segments), and record the tape span covered. Do not alter the frozen OPS-223 package (the interim says hashes are recorded in the lane dir; re-verify manifest hashes before and after and print both).

Verdict shell (empty on purpose):

| Cut | Banked NFL RFQs | Cross-game | Covered | Exactly 1 | In band | In timing cut | Staleness ok (clean) | vs 25 |
|---|---|---|---|---|---|---|---|---|
| Frozen 10-60 | | | | | | | | |
| S1 wide 10-840 | | | | | | | | |
| Neon 120-840 | | | | | | | | |

## 5. Claims in the written record checked against git (results)

Checked means compared with the file, code, or arithmetic named. Not checkable from git means it depends on VM data.

| # | Claim (source) | Check | Result |
|---|---|---|---|
| 1 | Funnel columns `target_cost_dollars`, `target_cost_excludes_fees` added in bf7da20a, Dec 26 04:02Z (spec) | `git show bf7da20a`: author date Sat Dec 26 04:02:36 2026 +0000, message "...plus funnel target_cost banking fix (census 3.1)"; `funnel.py` schema carries both columns and ALTER TABLE migrations | VERIFIED. The commit is on the live branch ref I read. Which stores run code with it, and since when, is not checkable here |
| 2 | Retention rule: kept verbatim iff cross_game=1, consensus_coverage=1, band_hypothetical not null (spec) | `funnel.py` `retention_protected()` | VERIFIED |
| 3 | quantity_status values, tts_bin edges, band labels (spec) | `funnel.py` `quantity_status_for`, `tts_bin`, `band_hypothetical` | VERIFIED: `unknown_target_cost_only` / `resolved` / `missing`; bins past, 0-10, 10-30, 30-60, 60-90, 90-120, 120+, unknown; bands primary / secondary / out |
| 4 | Fee bound 0.07*C*p*(1-p) ceiled to centicent, 2c per contract cap (census, spec) | `candidate.py` fee_rate 0.07, max_fee_per_contract 0.02; same values in `s1_config.py` | VERIFIED |
| 5 | Frozen window 10-60 min with span at most 6 h; S1 10-840 min with span at most 14 h; 10-minute leg staleness (NFL interim) | `candidate.py` max_start_span_hours 6.0; `s1_config.py` timing_max_minutes 840.0, max_start_span_hours 14.0, max_leg_input_age_sec 600.0; `control_window` comment 10-60m | VERIFIED (the 10-minute lower bound is stated in the s1_config comment and registry; I did not read the field line) |
| 6 | Live runner discards non-NBA RFQs unrecorded, keeping only a per-minute count (NFL interim) | `runner.py` classifier returns `'non_nba'` unless event_ticker starts with `KXNBA`; `WSEventPrefilter` drops and bumps `funnel_minutes.non_nba_count` | VERIFIED |
| 7 | Campaign funnel 355,672 rows, zero NFL (interim) | not in git | Not checkable. Plausibility only: 316,523 covered (Dec 24-25) + 31,858 covered (Dec 26 to 03:00Z) = 348,381, leaving 7,291 for audit samples and unpriced rows, which fits a retained store |
| 8 | Slate Sat Dec 26, 2026; starts 3.5 h apart (3:30 PM and 7:00 PM CT) | Calendar: Dec 26, 2026 is a Saturday, Dec 25 a Friday. 7:00 PM minus 3:30 PM = 3.5 h, inside both 6 h and 14 h spans | VERIFIED arithmetic. The game list itself (CIN-IND, WAS-MIN) is not checkable from git |
| 9 | 840 minutes before the first kickoff is 1:30 AM CT; capture population from 900 minutes out; first minutes ~17 h before kickoff | 3:30 PM minus 14 h = 1:30 AM; minus 15 h = 12:30 AM; 10:14 PM Dec 25 to 3:30 PM Dec 26 = 17 h 16 min | VERIFIED arithmetic |
| 10 | Capture live since 10:14 PM CT = 04:14Z; v2 at 04:18Z, v3 at 04:25Z | CT is UTC-6 in December: 22:14 CT = 04:14Z; v1 "first ~4 min" matches 04:14 to 04:18 | VERIFIED arithmetic. Also v1 ~145 MB/min x ~3.6 min = about 520 MB, which matches the quoted flat ~519 MB store |
| 11 | "The unfiltered firehose would have eaten ~90 GB over the window" (v1 ~145 MB/min) | Window 04:14Z Dec 26 to 02:30Z Dec 27 = 1,336 min; 1,336 x 145 MB = about 194 GB. Even to the first kickoff (17 h 16 min = 1,036 min) it is about 150 GB. 90 GB equals only about 10.3 hours at that rate | DOES NOT REPRODUCE from the stated rate. The conclusion (storage had to be bounded) stands; the figure is understated or assumes a different rate or window. UNPROVEN which |
| 12 | "~59,000 NFL frames/min, ~78% same-game baskets" and, in section 5, "resolved-quantity share of NFL flow about 78% in the opening sample" | not in git | The same 78% appears for two different quantities. Possible transposition. UNPROVEN, flag for the VM run to re-measure both |
| 13 | Neon's bar, quoted verbatim in the interim section 4 | The ruling file `argon-rulings/OPS-223-SUPPLY-SCOPE-NEON-RULING-2026-12-25.md` is cited by OPS-225 and OPS-226 registry rows but is not present in git on any beezy-ops or docs branch I listed. Registry paraphrase: ">= 25 clean NFL RFQs/slate (1-contract, 120+m, covered cross-game, consensus staleness <= 10m)" | Interim text matches the registry paraphrase. The quote is UNPROVEN against the ruling itself |
| 14 | S2 census: 316,523 = 175,313 + 71,480 + 69,730; = 301,138 + 15,385; 15,385 = 357 + 15,028; six buckets sum to 15,028; target-cost bands 168,345 + 66,952 + 65,841 = 301,138; 2-to-25 = 835 + 1,173 = 2,008 (13.4% of 15,028); in-band 1,025 + 455 = 1,480; Dec 26 partial 25,207 + 6,651 = 31,858 | Recomputed | VERIFIED, all internally consistent |
| 15 | S2 census day split 160,849 + 147,000 + 8,675 = covered total | Recomputed: sums to 316,524, one more than 316,523 | Off by 1, likely rounding of 147,000. Minor. The VM run should print exact per-day counts |
| 16 | "Frozen campaign's exactly-one supply is about 8/day (357 exactly-one covered baskets in 46.1 h, of which 302 in band)"; target-cost arm at $5 cap is "roughly a thousand times" that | 357 / 46.08 h = 7.7 per hour = about 186 per day (302 in band: about 157 per day). Registry OPS-225 says Dec 25 had 74 in-band exactly-one baskets, which fits neither 8/day nor 157/day | **WRONG as written.** The 7.7 is per hour. Redone ratio: 7,500 / 157 = about 48 times (7,500 / 186 = about 40). The "thousand times" and the "8/day" should be corrected; the direction of the finding (target-cost supply far exceeds exactly-one supply) stands. The 74 vs 302 difference (Dec 25 vs 46 h pooled) should be reconciled in the final per-day table |
| 17 | S2 census headline: "a $25 budget in the primary band implies roughly $38 of worst-case loss" | Section 3.2 median ceiling at a $25 cap is $6.81, which implies NO price near 0.79; a $25 budget there implies about $92 of worst case. $38 corresponds to NO price near the band's lower edge (about 0.60) | INCONSISTENT with the census's own table 3.2 at the median basket. Unclear which figure the headline means. The fit shares themselves (blended 7% / 14.5% / 26.5% recomputed from table 3.4 and the 0.716 / 0.284 band mix) do reproduce the headline 7 / 15 / 26 |
| 18 | OPS-226 registry row: target-cost is "97.0% of covered cross-game flow per the census"; census section 1 shows 95.1% (301,138 / 316,523), and the census headline says "the 97%" | Recomputed 95.14% | Mismatch between registry and census table (97.0% vs 95.1%). Likely a Dec 24 pricing-analysis figure carried forward. Flag; the final append should state which population each applies to |
| 19 | S2 census: 46.1 hours (Dec 24 03:51Z to Dec 26 01:56Z); Dec 24 a 20.2-hour day | 48 h minus 1 h 55 min = 46 h 5 min; 03:51 to 24:00 = 20.15 h; 20.15 + 24 + 1.93 = 46.08 | VERIFIED arithmetic |
| 20 | Spec premise: item text says "journal" data, census population is the funnel | Spec section 1 flags it; `funnel_rfqs` and journal are separate stores in the live tree | CONFIRMED as a premise note. I followed the spec (funnel) and did not read S2's decision journal either |
| 21 | NFL interim: pre-retention funnel and the gapdb copy "both absent as of tonight" vs S2 doc and spec using gapdb as the reference | Both documents are in git; the S2 doc says it read gapdb on Dec 26, the spec (Dec 27) names it as the reference store | CONTRADICTION in the record: timeline or a later deletion. VM operator checks existence first (section 3, step 0) |
| 22 | Spec: "A covered basket with no price is not protected and is only in the counters" | `retention_protected` requires `band_hypothetical IS NOT NULL` | VERIFIED. Consequence: counters carry only quantity classes (`one`/`larger`/`other`/`unknown`), no six-bucket detail, so unpriced covered baskets cannot appear in the bucket tables after retention |

Not checked at all (VM data, tapes, or live systems): every count of rows, frames, bytes, rates, decisions, quotes, and fills; the Dec 25 game list; the claim the capture was "proven harmless" (decisions 35,448 to 35,470, manifest verify True, hashes); the 3.5 GB / 108-segment tape size; Nov bank sizes (29,978 records, 446 of 448 segment files); any restart timestamp; whether S1/control runners carry bf7da20a.

## 6. Interim claims the final numbers may contradict, to re-test on the VM

Ordered by consequence:
- S2 census "8/day" exactly-one supply and "a thousand times" (item 16): already contradicted by its own figures.
- S2 census "$38 of worst-case loss" (item 17) and the 97% vs 95.1% target-cost share (item 18): fix in the final append, with population named.
- NFL interim "~90 GB" firehose (item 11) and the repeated 78% (item 12).
- NFL interim statements that depend on VM stores and that the final pass should re-measure: 355,672 retained rows and zero NFL, the 72.9M / 104.3M / 178.1M dropped-frame counters (CT vs UTC day difference of about 31M should be reconciled with funnel_minutes by hour), and "~1,700 per minute" Dec 26 slate cross-game flow.
- The S2 census Dec 26 partial shows resolved at 20.9% of covered rows (6,651 of 31,858) against 4.9% for Dec 24-25. The census attributes this to Christmas-slate residue; the full-day rows should confirm or refute that.

## 7. Verification of this report

- Census totals reconcile to banked decision counts: NOT DONE (data unreachable). Reconciliation is specified in section 3.
- Verdict cites census numbers: NOT DONE for the same reason; the verdict shell and decision rule are in section 4.
- What was verified: section 5 (code, schema, commit, arithmetic, registry). The commit hash of this report is recorded by the branch tip and checked with `git ls-remote` after push.
- Mutations: none outside this branch. No store opened for write, no runner touched, no scheduler, no GCS write. GCS and filesystem access was read-only listing plus one read of a `day_summary.json` (aggregate counters, no credentials). One `day_summary.json` contained hashed creator ids; none are reproduced here.
