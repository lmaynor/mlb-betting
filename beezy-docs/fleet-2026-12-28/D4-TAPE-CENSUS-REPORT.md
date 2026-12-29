# D4 tape store census: BLOCKED (VM-only data), run sheet and sizing template prepared

Item D4, branch beezy-ops/sonnet-fleet-d4-tape-census, based on origin/beezy-ops/reference-docs-2026-12-27 at 30553be0. Written Dec 28, 2026.
Inventory only. Nothing was listed, deleted, moved, compressed or changed anywhere. No census numbers exist in this report, and none are invented.

## 0. Read this first: status and premise flags

**BLOCKED.** The tape stores are on the Beezy VM, not on this Mac, and no copy of them is reachable from here. The census (per-roll names, sizes, compression state, ages, totals, sized retention options) cannot be produced from this machine. Section 4 is the exact read-only script for the VM and section 5 is the sizing template plus a Mac-side summarizer that sizes every retention option from the same listing.

**Premise flag: the "roughly 111 GB" figure is UNPROVEN and does not match any figure in git.** The git docs give these store sizes:

| Date | Figure | Source (in this branch) |
|---|---|---|
| Dec 25 | live-odds-measurement 75 GB (BestBook tape bank: 2,178 gzipped segments + live file + 9 uncompressed rotations) | beezy-docs/DISK-QUOTA-REMEDIATION-2026-12-25.md, inventory table |
| Dec 25 | live-sniper-signals 41 GB ("MAK-05 work area", whole directory, not only the tape) | same table |
| Dec 25 | bestbook-eval 27 GB (witness stream segments, live) | same table |
| Dec 28 03:49Z | "stores 173G + 52G" (after the Dec 27-28 uncompressed rotations of 66.0, 39.7 and 10.0 GB appeared) | beezy-docs/WITNESS-COMPRESSION-FIX-2026-12-27.md, addendum "Space" paragraph |

75 + 41 = 116 GB and 173 + 52 = 225 GB; neither is 111. 111 GB may be a later or differently scoped number (for example after the sweep retired the large rotations, or a sum of only the tape files). I did not find its source. The census in section 4 measures the number directly, so the parent should treat 111 GB as unverified until it runs.

**Scope ambiguity the owner should settle before the census runs.** The item says "the BestBook witness store and the live-sniper-signals store". The git docs name the two tape stores that way in WITNESS-COMPRESSION-FIX-2026-12-27.md ("Scans both tape stores"): `live-odds-measurement/` (BestBook witness tape) and `live-sniper-signals/nba/` (sniper tape). But two other readings exist: `bestbook-eval/` is also called the "witness stream segments" store in DISK-QUOTA-REMEDIATION, and `live-sniper-signals/` as a whole (41 GB on Dec 25) holds more than the tape (possessions bank, canary banks, props desk banks). The script below covers all three as stores A, B, C and splits tape files from non-tape files inside each, so any reading can be read off one run.

**Tension with the standing tape rule, flagged not resolved.** BESTBOOK-V2-STREAM-CUTOVER-2026-12-27.md (open items) calls the 66 GB rotation `live-odds-measurement/bestbook_books.jsonl.20261228T021121Z.jsonl` "a livelock duplicate of banked segments, not unique data" and suggests "compress or delete when the quota allows". The standing rule for this fleet (and DISK-QUOTA-REMEDIATION, "Near-miss") is that a rotated .jsonl is the only complete copy and is never treated as a duplicate. I did not verify the duplicate claim (no data here). The census must therefore treat every ROLL_JSONL_UNCOMPRESSED row as "sole copy until a full-decompress hash check says otherwise", and the retention template below does the same. The doc itself states WITNESS-COMPRESSION-FIX's sweep (tape_compress_sweep.py) verifies a .gz by full decompress plus hash before retiring the .jsonl, so a verified .gz is the canonical copy; that sweep was running on the VM as of the Dec 28 03:49Z addendum, so rotations change state during any census (see 4.3).

## 1. Plain language: what this item is and what I did

**Asked:** list every roll in both tape stores with name, size, compression state and age, total each store, and size the options a retention rule could use, so Luc can decide the rule. Delete and compress nothing.

**Did:** read the git docs for what the stores are, where they live, how rolls are named and what state they were in on Dec 28; searched this Mac and read-only GCS for any copy of the stores; found none; wrote the VM run sheet, the Mac-side summarizer (tested on a synthetic listing only, not on real data), and the options template.

**What it means:** the census is a 10-minute read-only job on the VM. Once its output is copied back, the summarizer in section 5 produces the totals, the reconciliation and every retention option in bytes, from the same listing.

**Decision needed:** (1) someone with VM access runs section 4 once and returns the TSV, (2) the owner confirms which stores count as "the two tape stores" (section 0), and (3) the retention rule itself stays Luc's call (not part of this item).

## 2. What I searched, and what is not reachable

- This Mac: no ~/workspace and no ~/workspace/beezy (confirmed: `ls ~/workspace` fails). A bounded `find / -xdev` for names matching *witness*, *sniper*signal*, *bestbook*tape* returned only source and report files under an app git-shadow cache and repo worktrees (prop-witness-weights, witness-feed, bestbook_witness.py and similar), no tape files. ~/Desktop, ~/Downloads, ~/Documents listing showed no tape stores.
- Read-only GCS (`gcloud storage ls`, names only, no downloads, no sizes read, authenticated account on project concrete-crow-445205-m4): buckets visible are gs://beezy-cache, gs://concrete-crow-445205-m4-mlb-data, and three Cloud Build buckets. gs://beezy-cache holds `fundamental/` and `witness/panel_witness/<date>/<hash>/{data.parquet,meta.json,_SUCCESS}`, which is a derived panel cache, not the tape store. gs://concrete-crow-445205-m4-mlb-data top level (about 60 prefixes) has Kalshi/rfq_tape/demo (a different, older RFQ demo tape from Oct 2026), desktop-mirror/, OPS/, probes/ and the MLB/NBA/NFL/NHL banks; a name filter for bestbook, witness, sniper, live-odds and tape across those two buckets produced only the Kalshi RFQ demo tape and the panel_witness cache. No BestBook tape rolls and no live-sniper-signals rolls are in GCS. (I did not complete a full recursive listing of the mlb-data bucket; the recursive name search was cut off by the tool time limit after the hits above, so "none in GCS" is for the top-level prefixes and the hits returned, not a proof over every object. UNPROVEN beyond that.)
- Result: the only copies of the tapes are on the VM. This also means there is no off-VM second copy of any .jsonl rotation, which is why the census must not assume safety of retiring anything.

## 3. What git docs say the tape stores are (cited, not verified against data)

| Store | VM path (all under ~/workspace/beezy/) | Contents per the docs | Source |
|---|---|---|---|
| A: BestBook witness tape | `live-odds-measurement/` | `bestbook_books.jsonl` (live tape) plus rotations `bestbook_books.jsonl.<UTC stamp>.jsonl` and their `.gz` twins; Dec 25: 2,178 gzipped segments + live file + 9 uncompressed rotations, 75 GB | DISK-QUOTA-REMEDIATION-2026-12-25.md; WITNESS-COMPRESSION-FIX-2026-12-27.md |
| B: live-sniper-signals tape | `live-sniper-signals/nba/` | same file family `bestbook_books.jsonl[.<stamp>.jsonl[.gz]]`; the directory also holds game_line_canary_st/, props_taker_desk/, the possessions bank under `nba/data/possessions/` etc. (whole `live-sniper-signals/` = 41 GB on Dec 25) | WITNESS-COMPRESSION-FIX; OPS-232-CUTOVER-2026-12-27.md; WORKSTREAMS.md OPS-26/OPS-61; BAYESRATINGS-BORROWS-PLAN (possessions path) |
| C: raw stream segments (scope to confirm) | `bestbook-eval/` | recorder segments (256 MB roll cadence, `.gz` and plain forms, index numbers, 48h retention rule with a >= 327 exemption since Dec 3); 27 GB on Dec 25 | WORKSTREAMS.md OPS-53; DISK-QUOTA-REMEDIATION |
| (not a store) | `bestbook-witness-rs/live/` | the Rust follower's output dir; its two tape files there are symlinks to the production tape paths in A and B, so do not double count them | OPS-232-CUTOVER-2026-12-27.md |

Facts that change how the census must be read:

- Tape-safety rule: rotated .jsonl files are the only complete copies; a .gz twin can be truncated. On Dec 27-28 every .gz twin the sweep checked (13 of 13 that existed) failed verification; 14 truncated twins (232,269,572 bytes) were deleted by Luc-approved action the same night (WITNESS-COMPRESSION-FIX addendum). A `.truncated-<stamp>` name in the listing means a preserved partial copy; none should remain, and any that do are a finding.
- Compression is now done by tape_compress_sweep.py (gzip -1, verify by decompress + sha256, then retire the .jsonl). Of five quota-blocked rotations, odds 030925Z was retired by the sweep at 03:48Z; the four still queued at the Dec 28 03:49Z addendum were odds 025317Z (10,048,076,720 B), odds 220141Z (39,729,122,415 B), odds 021121Z (66,042,647,924 B), sniper 025334Z (5,267,194,453 B), plus new rolls as they appear. Those sizes are quoted from the doc; the current state is unknown from here.
- Hard roll ceiling is 2 GiB per tape (live_supervisor.sh after the Dec 27 fix), so any live tape larger than about 2 GiB or any rotation far above ~2 GiB uncompressed is an anomaly worth reporting.
- Quota: the limit that bites is a per-user storage limit on /home/hatch (btrfs subvolume, compress-force=zstd:3), not device free space (WITNESS-COMPRESSION-FIX addendum, "Quota verdict"). This means on-disk bytes (st_blocks), not apparent bytes, may be what a retention rule actually returns toward the quota; the census records both for that reason. Which one the platform's limit counts is UNPROVEN.

## 4. The VM run sheet (read-only)

### 4.1 What it does and does not do

Uses only `date`, `hostname`, `find`, `du`, `wc`, `awk`, `echo`. No reads of file contents, no `gzip -t`, no writes inside any store, no deletes, no renames. Writes to stdout only. If you save the output on the VM, save it under /tmp (tmpfs), never under ~/workspace (quota). The output is one line per file (a few MB at most for store B with its work area; store C is small-file heavy).

### 4.2 The script (census.sh)

```bash
#!/usr/bin/env bash
# D4 tape census. READ-ONLY: uses only date, hostname, find, du, wc, awk, echo.
# Writes ONLY to stdout. Do not redirect into ~/workspace (quota). If you must save on the VM, use /tmp.
# Suggested: bash census.sh > /tmp/d4_census.tsv   (a few MB at most), then copy the file to the Mac.
set -u
W="${W:-$HOME/workspace/beezy}"
NOW=$(date -u +%s)
echo "#CENSUS_START_UTC	$(date -u +%Y-%m-%dT%H:%M:%SZ)	epoch=$NOW	host=$(hostname)"
for spec in "A:$W/live-odds-measurement" "B:$W/live-sniper-signals/nba" "C:$W/bestbook-eval"; do
  store=${spec%%:*}; dir=${spec#*:}
  if [ ! -d "$dir" ]; then echo "#STORE	$store	$dir	MISSING"; continue; fi
  echo "#STORE	$store	$dir	present"
  # One row per file or symlink. type, apparent bytes, st_blocks (512 B units, on-disk), mtime epoch, path relative to the store.
  find "$dir" \( -type f -o -type l \) -printf "R\t$store\t%y\t%s\t%b\t%T@\t%P\n"
  echo "#DU_APPARENT_BYTES	$store	$(du -sb "$dir" 2>/dev/null | cut -f1)"
  echo "#DU_ONDISK_BYTES	$store	$(du -s --block-size=1 "$dir" 2>/dev/null | cut -f1)"
  echo "#FILE_COUNT	$store	$(find "$dir" -type f | wc -l)"
  echo "#DIR_COUNT	$store	$(find "$dir" -type d | wc -l)"
done
echo "#CENSUS_END_UTC	$(date -u +%Y-%m-%dT%H:%M:%SZ)"
```

Run once: `bash census.sh > /tmp/d4_census.tsv`, then copy /tmp/d4_census.tsv to the Mac. The first output line records the census start time as UTC and epoch; the last line records the end. Those two lines, the hostname, and "find -printf over ~/workspace/beezy store paths" are the method statement the item requires; add the run date to this report when the TSV arrives.

### 4.3 Run notes

- Run it once, at one time, over all three stores, so the listing is a single snapshot (the script does stores back to back; the whole run is metadata only and should take a minute or two).
- The compression sweep, the roll logic and the live recorder keep working while you run. A rotation can be retired, or a new roll created, mid-census. Reconciliation is within the single listing (section 5), which is exact for that listing; expect small differences if you re-run later. If the sweep is actively compressing, `.gz.part` files and a half-written .gz may appear: they are classed ROLL_GZ_PART_IN_PROGRESS and must not be counted as completed rolls.
- Symlinks appear as `l` rows and are excluded from byte totals (they are not files). A symlink inside A, B or C that points at a tape in another store would otherwise double count.

## 5. The Mac-side summarizer and reconciliation (summarize.awk)

Run: `awk -F'\t' -v NOW=<epoch from the first line of the TSV> -f summarize.awk d4_census.tsv`

Classes it assigns, by file name only: LIVE_TAPE (`bestbook_books.jsonl`), ROLL_JSONL_UNCOMPRESSED (`bestbook_books.jsonl.<stamp>.jsonl`, treat as sole copy), ROLL_GZ (`...jsonl.gz`), ROLL_GZ_PART_IN_PROGRESS (`*.gz.part`), TRUNCATED_TWIN_PRESERVED (`*.truncated-*`), OTHER_GZ (any other .gz, for example store C stream segments), NON_TAPE (everything else). Age is NOW minus mtime, in days. A .gz that exists is "compressed" but is NOT shown as verified complete by this census (that needs a decompress and hash, which is outside the find/stat/du/wc allow-list); a ROLL_GZ whose size is far below ~8% to 12% of its neighbours' compressed size, or whose .jsonl twin still exists, should be queued for a verification run by the VM owner. That verification is not part of D4.

```awk
# Usage (on the Mac, after copying the TSV): awk -F'\t' -v NOW=<epoch from #CENSUS_START_UTC> -f summarize.awk d4_census.tsv
# Classifies tape rolls by file name; prints per-roll table, per-store x class totals, reconciliation, and retention-option sizes.
function cls(p,   b) {
  b = p; sub(/.*\//, "", b)
  if (b == "bestbook_books.jsonl") return "LIVE_TAPE"
  if (b ~ /^bestbook_books\.jsonl\.[0-9TZ]+\.jsonl$/) return "ROLL_JSONL_UNCOMPRESSED"
  if (b ~ /^bestbook_books\.jsonl\.[0-9TZ]+\.jsonl\.gz$/) return "ROLL_GZ"
  if (b ~ /\.gz\.part$/) return "ROLL_GZ_PART_IN_PROGRESS"
  if (b ~ /\.truncated-/) return "TRUNCATED_TWIN_PRESERVED"
  if (b ~ /\.gz$/) return "OTHER_GZ"
  return "NON_TAPE"
}
$1 == "R" && $3 == "f" {
  st = $2; sz = $4; ob = $5 * 512; age = (NOW - $6) / 86400; c = cls($7)
  n[st, c]++; s[st, c] += sz; d[st, c] += ob; tot[st] += sz; totd[st] += ob; ftot[st]++
  if (c != "NON_TAPE") { printf "ROLL\t%s\t%s\t%s\t%d\t%d\t%.2f\n", st, c, $7, sz, ob, age
    # age buckets for retention sizing, per store, per class family
    split("1 3 7 14 30 60 90", T, " ")
    for (i in T) if (age > T[i]) { ob_older[st, c, T[i]] += sz; od_older[st, c, T[i]] += ob; cnt_older[st, c, T[i]]++ } }
  stores[st] = 1; classes[c] = 1
}
$1 == "R" && $3 == "l" { sym[$2]++; symlist[$2] = symlist[$2] " " $7 }
/^#DU_APPARENT_BYTES/ { dua[$2] = $3 }
/^#DU_ONDISK_BYTES/ { dud[$2] = $3 }
/^#FILE_COUNT/ { fc[$2] = $3 }
/^#DIR_COUNT/ { dc[$2] = $3 }
END {
  print "\n=== TOTALS BY STORE x CLASS (files, apparent bytes, on-disk bytes) ==="
  for (k in n) { split(k, a, SUBSEP); printf "TOTAL\t%s\t%s\t%d\t%d\t%d\n", a[1], a[2], n[k], s[k], d[k] }
  print "\n=== RECONCILIATION (sum of listed regular-file sizes vs du -sb; du also counts directory inodes) ==="
  for (st in stores) printf "RECON\t%s\tlisted_files=%d\tlist_count_vs_find=%s\tsum_listed_apparent=%d\tdu_apparent=%s\tdiff=%d\t(dirs=%s, so a small positive diff of about 4096 per dir is expected)\tsum_listed_ondisk=%d\tdu_ondisk=%s\tsymlinks=%d%s\n", st, ftot[st], fc[st], tot[st], dua[st], dua[st]-tot[st], dc[st], totd[st], dud[st], sym[st]+0, symlist[st]
  print "\n=== RETENTION SIZING: bytes returned if every roll OLDER than N days (by mtime) in the class were retired ==="
  split("1 3 7 14 30 60 90", T, " ")
  for (k in n) { split(k, a, SUBSEP); if (a[2] == "NON_TAPE" || a[2] == "LIVE_TAPE") continue
    for (i = 1; i <= 7; i++) printf "OPTION\t%s\t%s\tolder_than_%dd\trolls=%d\tapparent_bytes=%d\tondisk_bytes=%d\n", a[1], a[2], T[i], cnt_older[a[1], a[2], T[i]]+0, ob_older[a[1], a[2], T[i]]+0, od_older[a[1], a[2], T[i]]+0 }
}
```

Test status: `bash -n census.sh` passes. summarize.awk was run only on a 5-line synthetic listing (one gz, one uncompressed roll, one live tape, one non-tape file, one symlink) and produced the expected classes, totals, symlink handling and option rows. It has NOT been run on real data. One thing the synthetic test showed: du reports directory inodes in its totals, so the reconciliation line prints the difference and the directory count; a diff of about 4096 bytes per directory is expected and is not an error. Reconciliation passes when (a) the summarizer's listed file count equals the script's `#FILE_COUNT`, and (b) `sum_listed_apparent` plus the directory overhead equals `du_apparent`.

### Census report tables to fill (once the TSV exists)

Per-roll table (one row per roll; the summarizer's ROLL lines are exactly these columns): store, class (compression state), file name, apparent bytes, on-disk bytes, age in days.

Per-store totals table:

| Store | Class | Files | Apparent bytes | On-disk bytes |
|---|---|---|---|---|
| A | LIVE_TAPE / ROLL_JSONL_UNCOMPRESSED / ROLL_GZ / ROLL_GZ_PART_IN_PROGRESS / TRUNCATED_TWIN_PRESERVED / NON_TAPE | (from TOTAL lines) | | |
| B | same | | | |
| C | same | | | |
| Store totals | all | | (sum equals RECON sum_listed_apparent) | |

Method line to add: listing source (`find -printf` on the VM, store paths above), host, census start and end UTC from the TSV, who ran it.

## 6. Retention options template (sized from the same listing, not estimated)

The summarizer's OPTION lines give, per store and per class, the number of rolls and the bytes returned if every roll in that class older than N days were retired, for N = 1, 3, 7, 14, 30, 60, 90, in both apparent and on-disk bytes. Cutoffs are a grid, not a recommendation, and no rule is assumed to be chosen. Candidate rule families to size (each row is filled from OPTION lines; the "safety condition" column is what must be true before any roll in that row could be retired, and none of this is authorized by D4):

| Option | Rule it assumes | Rolls it would retire | Bytes returned (apparent / on-disk) | Safety condition (not met by D4) |
|---|---|---|---|---|
| R1 | Retire ROLL_GZ rotations older than N days, store A and B | OPTION rows class ROLL_GZ, per store | FILL FROM CENSUS | The .gz must first be verified complete (full decompress + sha256), and a second copy or an explicit decision to discard the raw tape must exist; no second copy exists in GCS (section 2) |
| R2 | Retire ROLL_GZ rotations older than N days in store B only (sniper tape, MAK-05 lane stopped Nov 29 per WORKSTREAMS MAK-05; check consumers before use) | OPTION rows, store B | FILL | Same as R1 plus a consumer check for the props desk witness panel (OPS-61, OPS-187 cursor) |
| R3 | Keep only the newest K GiB of rolls per store | sort ROLL_GZ by age, take the oldest rolls until the remaining sum is under K GiB (a small extension of the summarizer; same listing) | FILL | As R1 |
| R4 | Move rolls older than N days off the VM (cold copy elsewhere), then retire the local copy | same set as R1 | Local bytes returned FILL; off-VM cost and where it goes are not sized here (no price or destination was assumed) | Verified copy at the destination first; this is a storage-location decision, not a deletion |
| R5 | Retire TRUNCATED_TWIN_PRESERVED files | rows of that class | FILL (expected 0: 14 twins, 232,269,572 B, were deleted Dec 28 per the doc; verify none remain) | Already approved once; confirm none left |
| R6 | Retire ROLL_JSONL_UNCOMPRESSED files after their .gz is verified (this is what the sweep already does) | rows of that class | FILL (shows the pending sweep backlog; per the Dec 28 doc it was about 121 GB of apparent bytes across five rotations at 03:49Z, quoted not verified) | The sweep's own verify step; do not hand-delete |
| R7 | Higher compression of existing .gz (for example gzip -9 or zstd) | not sizable from a file listing | Cannot be sized without reading file contents; the Dec 28 doc says gzip -1 files run 10 to 15 percent larger than the old default level, which is the only datum and is not a measurement of savings | Outside D4's inventory-only method; mark as unsized |

Store C (bestbook-eval stream segments) has its own existing retention (48h rule, >= 327 exemption, per OPS-53); size R1-style options for it only if the owner confirms store C is in scope.

For each filled row, the report should state the rule in one line, the roll count, the apparent bytes, the on-disk bytes, and which census class and cutoff produced them, so the numbers can be re-derived from the TSV by running the summarizer.

## 7. What is blocked and what is owed

- BLOCKED: the census itself. Owner action: run census.sh on the VM once and return /tmp/d4_census.tsv (or paste the output; it contains only paths, sizes and times, no file contents and no secrets). After that, the summarizer fills sections 5 and 6 in minutes on the Mac, or a worker can be re-dispatched with the TSV in the repo scratch area.
- Owed to the owner: confirm the scope of "the two tape stores" (A and B; C optional).
- Not run, not proven: the 111 GB figure, the duplicate claim for the 66 GB rotation, whether any .gz twin is complete now, and which quota measure the platform counts.
- Nothing in this item changed any tape file, store, schedule, or service. The retention rule is Luc's decision.
