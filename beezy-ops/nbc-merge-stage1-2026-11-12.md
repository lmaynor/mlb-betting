# NBC corpus merge, stage 1: done. 185 of 386 players merged; backfill procedure registered.

Thu Nov 12, 2026 (built 23:06–23:20 CT). Luc's direction: "Can we do the beginning of the merge now. And then backfill." The merge's first stage is built entirely from a snapshot, so the still-running pull was never touched: no live ledger, progress file, or driver file was read in place or written to.

**Bottom line:** the 185 players banked at snapshot time are now one merged corpus in exactly the shape the Arm T graded run reads, plus a merged shared ledger the backfill can swap in when the pull completes. Every count reconciles to the item. The graded gate is unchanged: the real loader reports the merged corpus at 185 of 386, complete = False, so `--graded` still refuses until the backfill lands.

## Where things live

All under `~/workspace/beezy/nbc-merge-work/stage1/`:

| Artifact | What it is |
|---|---|
| `snapshot/` | Frozen copies taken 23:06 CT (05:06 UTC): `ledger_checkpoint.json`, all five `shardN_ledger.json` + `shardN_progress.jsonl`, `nbc_pull_progress.jsonl`, `nbc_player_map.csv`, `nbc_resolution.jsonl`. All six ledgers parsed clean; nothing was torn. The merge worked only from these copies plus the GCS export. |
| `gcs_export/` | The banked files as they exist in GCS (`NBA/news/nbcsports_archive/`): 188 parsed files, 157 mentions files, filename-verified against the remote listing. 3 parsed files (ids `10719`, `11306`, `00000188-9cf0-da6b-abd8-fcfdc91d0038`) were banked after the snapshot and are excluded here; the backfill picks them up. |
| `corpus/parsed/` | **The merged corpus**: 185 files, one per merged player, 40,782 records. Records are verbatim banked lines, fields untouched (no cleansing at merge time, per the standing rule). |
| `corpus/mentions/` | 154 files, 3,558 mention-reference rows, verbatim, deduped. This is the cross-player reference form the loader consumes: each row names the item's corpus key and the player it is banked under, and the loader resolves it against the pooled records at case time. |
| `corpus/nbc_player_map.csv` | Copy of the snapshot player map (the loader's third input). |
| `merged_ledger.json` | The six pull ledgers merged into one shared ledger, in the puller's own `CorpusLedger` JSON format: 40,802 seen keys, 185 player_seen ids, counters 5 / 0 / 3,558. Verified by loading it through the puller's real `CorpusLedger.from_jsonable` and re-serializing losslessly. This is the file the backfill swaps in as `ledger_checkpoint.json` when the pull finishes (see procedure below). It was NOT swapped in now: the running drivers seed from the live checkpoint, and moving their floor mid-pull is exactly what stage 1 avoids. |
| `mention_refs_index.json` | Auxiliary index built during the merge: banked-under player id → list of {page player id, corpus key} for every mention reference. The backfill uses it to see which references a delta player resolves. |
| `manifest.json` | The machine-readable accounting: snapshot timestamps, the full merged player list with per-player counts, per-source contributions, the dedupe rule, and the verification block. The backfill diffs against this file. |
| `merge_stage1.py` | The merge script itself, rerunnable against a fresh snapshot/export pair. |

## The reconciliation (all figures traced to the runs above)

Ledger side. The checkpoint held 9,991 items. Each shard ledger was seeded from that checkpoint, so the union is: 9,991 + shard-new keys 6,811 (s1) + 6,373 (s2) + 6,285 (s3) + 5,633 (s4) + 5,709 (s5) = **40,802 merged seen keys**. Cross-check: the six ledgers hold 93,812 seen entries in total; 93,812 − 40,802 = 53,010 duplicate instances, exactly the overlap the merge counted. Merged counters use the same seed logic: checkpoint counters plus each shard's delta over the seed, giving level-3 mentions 3,558, which independently equals the mention rows in the merged corpus.

Records side. The snapshot progress files report 43,837 records across the 185 banked players; the exported parsed files contain exactly 43,837 rows. The merge removed **3,055 duplicate rows**: items two shards each banked under a different player (each shard seeded from the same checkpoint but could not see the others' banking, so a shared feed item was banked twice). That 3,055 is also, independently, the exact number of ownership disagreements between the ledgers, which is the same fact counted from the other side. Ownership rule: earliest banking wins (checkpoint first, then shards 1–5, the puller's own first-writer semantics); a record is written only into its owner's merged file. Zero orphan records (every exported record's key was in some ledger) and zero keys whose owner's file lacked the record. Result: **40,782 unique records**, and the loader's pooled key count is also 40,782.

Mentions side. 3,558 reference rows in, 3,558 out (no duplicates found). Run through the real loader, 3,528 resolve against the pooled records now; 30 cannot resolve at any stage, explained below.

Spot checks (progress / file / merged): Joel Embiid (original run) 802 / 802 / 802. Dennis Schroder (shard 1) 461 / 461 / 461. Garrett Temple (shard 5) 30 in file → 24 merged, his other 6 keys owned by earlier-banked players. Exhaustive version of the same check: seen-owned count equals merged rows for 184 of 185 players; the one exception is Ajay Mitchell, next section.

## The Ajay Mitchell case (looks like data loss; is not)

Ajay Mitchell (player-map id 204917) is genuinely banked with an empty parsed file. His production pull stopped at `all_seen_overlap` with 0 new records and 20 mention references, because every item on his feed had already been banked under other players. His 20 real subject records are in the merged pool inside five teammates' files, and Arm T case slicing finds prose by subject across the whole pool, so his cases are served as designed.

Separately, 20 ledger keys owned by 204917 carry future 2026 timestamps (an "Ajay Mitchell out for Game 7" item and kin) and have no records anywhere: diagnostic-probe items seeded into the shared ledger on Nov 12 before production banking. All 30 unresolvable mention references point at those 20 keys (20 in Ajay's own mentions file, 10 on teammates' pages). They are inert: the loader skips unresolved references, and they sit in the merged ledger only for state fidelity. If Luc ever wants them purged, that is a ledger edit to make deliberately, not a merge behavior.

## Players merged: 185

Per-source banked counts from the snapshot progress files: original run 35, shard 1: 25, shard 2: 28, shard 3: 32, shard 4: 30, shard 5: 35. Nobody was excluded as in-flight: every banked player's parsed file was present and complete in the export. The full per-player list with record counts is in `manifest.json` (`players_merged`); the names by source:

**checkpoint (35):** A.J. Lawson, AJ Green, Aaron Gordon, Aaron Nesmith, Aaron Wiggins, Ace Bailey, Ajay Mitchell, Al Horford, Alec Burks, Aleksej Pokusevski, Alex Caruso, Alperen Sengun, Amen Thompson, Andre Drummond, Andre Iguodala, Andrew Nembhard, Andrew Wiggins, Anfernee Simons, Anthony Black, Anthony Davis, Anthony Edwards, Ausar Thompson, Austin Reaves, Austin Rivers, Ayo Dosunmu, Bam Adebayo, Ben Saraf, Ben Sheppard, Ben Simmons, Bennedict Mathurin, Bilal Coulibaly, Blake Wesley, Bobby Portis, De'Anthony Melton, Joel Embiid

**shard1 (25):** Anthony Lamb, Brandon Clarke, CJ McCollum, Cam Thomas, Cason Wallace, Chris Paul, Coby White, Collin Sexton, D.J. Augustin, Daniel Gafford, Darius Garland, Dean Wade, Dennis Schroder, Derrick White, Devonte' Graham, Donovan Mitchell, Draymond Green, Evan Mobley, Garrison Mathews, Georges Niang, Gradey Dick, Herbert Jones, Isaiah Jackson, Ja Morant, Jaden McDaniels

**shard2 (28):** Bogdan Bogdanovic, Brandon Ingram, Cade Cunningham, Cam Whitmore, Cedi Osman, Christian Braun, Cody Martin, Cooper Flagg, DaQuan Jeffries, Danilo Gallinari, Davion Mitchell, Deandre Ayton, Dennis Smith Jr., Desmond Bane, Dewayne Dedmon, Donte DiVincenzo, Dru Smith, Franz Wagner, Gary Harris, Giannis Antetokounmpo, Grant Williams, Immanuel Quickley, Isaiah Joe, Ja'Kobe Walter, Jae Crowder, Jakob Poeltl, Jalen McDaniels, James Bouknight

**shard3 (32):** Bojan Bogdanovic, Brandon Miller, Caleb Love, Cameron Johnson, Cedric Coward, Christian Wood, Cody Williams, Corey Kispert, Damian Jones, Danny Green, Day'Ron Sharpe, Dejounte Murray, Dereck Lively II, Devin Booker, Dillon Brooks, Dorian Finney-Smith, Duncan Robinson, Fred VanVleet, Gary Payton II, Goga Bitadze, Grayson Allen, Isaac Okoro, Isaiah Livers, Jabari Smith Jr., Jae'Sean Tate, Jalen Brunson, Jalen Smith, James Harden, Jarred Vanderbilt, Jaylen Nowell, Jeff Green, Joe Harris

**shard4 (30):** Bradley Beal, Bruce Brown, Caleb Martin, Cameron Payne, Chet Holmgren, Chuma Okeke, Cole Anthony, Cory Joseph, Damian Lillard, Danuel House Jr., De'Aaron Fox, Delon Wright, Derrick Jones Jr., Devin Carter, Domantas Sabonis, Doug McDermott, Dyson Daniels, Gabe Vincent, Gary Trent Jr., Goran Dragic, Harrison Barnes, Isaiah Collier, Isaiah Stewart, Jabari Walker, Jahmai Mashack, Jalen Duren, Jalen Suggs, Jamir Watkins, Jarrett Allen, Jaylen Wells

**shard5 (35):** Brandin Podziemski, Bryce McGowens, Cam Reddish, Caris LeVert, Chris Duarte, Clint Capela, Collin Murray-Boyles, D'Angelo Russell, Damion Lee, Darius Bazley, De'Andre Hunter, Deni Avdija, Derrick Rose, Devin Vassell, Donovan Clingan, Drake Powell, Eric Gordon, Garrett Temple, George Hill, Gordon Hayward, Haywood Highsmith, Isaiah Hartenstein, Ivica Zubac, Jaden Ivey, Jaime Jaquez Jr., Jalen Green, Jalen Williams, Jarace Walker, Javonte Green, Jaylin Williams, Jeremiah Robinson-Earl, John Collins, Jordan Goodwin, Josh Green, Julian Strawther

The groupings reflect how the work was divided, not anything about the players: the original single driver worked the resolved list in sorted order and banked the A–J range (35 players) before the split; the five shards were then dealt the remaining players round-robin, so each shard's list spans the alphabet.

## The backfill procedure (for the completion step, when the pull reaches 386/386)

1. Snapshot again, the same way: copy the live `ledger_checkpoint.json`, all shard ledgers and progress files, and the player map into a `stage2/snapshot/`; re-export the GCS `parsed/` and `mentions/` prefixes.
2. Diff the new banked set (last status per player across the new progress files) against `stage1/manifest.json` → `players_merged`. At stage-1 time the delta should be 201 players, plus the 3 already-banked-after-snapshot files noted above are inside that count's leading edge. Any player in the stage-1 set but missing from the new set is a red flag to stop on, not to absorb silently.
3. Merge the delta with the same script logic, seeding ownership from **stage 1's `merged_ledger.json`** (not from the raw checkpoint): delta records whose keys already exist in the stage-1 seen set are duplicates and are dropped under stage-1 ownership; new keys take the delta player's ownership by the same precedence (stage-1 ledger first, then the new snapshot's ledgers in checkpoint → shard order).
4. Rebuild mentions for the delta: copy the delta players' mentions files (deduped as here) and append their references to `mention_refs_index.json`. References from stage-1 players that pointed at not-yet-banked items resolve on their own at load time once the delta records are pooled; no stage-1 file needs rewriting for that. (At stage 1 every reference's banked-under player was already merged, so this is a forward-looking note, not a stage-1 gap.)
5. Emit `merged_ledger_final.json` = stage-1 merged ledger ∪ delta ledgers (same precedence and counter rule), round-trip it through `CorpusLedger.from_jsonable`, and run the real loader over the final corpus dirs: completeness must read **386 of 386, complete = True** before anything else proceeds.
6. Only then, with the pull finished and no driver running, swap the final merged ledger in as the shared `ledger_checkpoint.json` in the evidence dir (keeping the pre-swap file as a dated backup), so any future pull work resumes from the true shared state.
7. Write the stage-2 manifest and deliverable the same way, and the Arm T graded run's corpus gate is then satisfiable (its other gates, frame provenance and Luc's go, are separate).

## What did not change

The graded run stays gated: stage 1 changes readiness, not the gate. Nothing in the live pull was touched; the shards and their watchdog are a separate workstream. No record was cleansed, edited, or reworded anywhere in the merge; the only transformations were deduplication by corpus key and file placement by ownership.
