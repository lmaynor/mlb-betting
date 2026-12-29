# A1 Artifact Rescue Report (Dec 28, 2026)

Branch: beezy-ops/sonnet-fleet-a1-artifact-rescue (based on origin/beezy-ops/reference-docs-2026-12-27, sha 30553be01713b11a959d056f33067682fb0b823d; `git fetch origin` completed).
Status: BLOCKED. Zero lane files found, zero lane files committed.

## Top of report: premise contradiction

The item's premise is that some of the off-git lane files are "reachable from the Mac checkout". They are not. After a bounded search of this Mac (all 138 worktrees under /Users/lmaynor/mlb-betting/.claude/worktrees/, the main checkout, all of /Users except Library, /private/tmp, /tmp, /Volumes, /opt, /usr/local, /var/folders), every git ref on this clone (774 local and remote refs, full history), and read-only listings of the project GCS buckets, not one of the lane files named in the item exists anywhere reachable. The files live only on the VM or desktop paths the registry rows name, and those machines are not this Mac. Per the fleet brief, this report is the contract-compliant BLOCKED report. Nothing was invented, copied from a lookalike, or reconstructed.

No credential-looking content was encountered (no lane file was opened because none exists). The committed report contains no secret.

## Plain-language result

What was tested: whether any of the 40-odd named lane files (PREREG, BUILD-REPORT, decision.tsv, scorecards, manifests, ruling and exposure-audit files) are on this laptop or in this clone's git history. What happened: none are. The only thing found near them is source code and ruling text that was already in git: the MOD-33 preserve branch holds the drive-sim v2 source code but none of the lane documents, and the OPS-72 branch holds the deployed PRA pricing app (mod37_calibration.py, mod37_rung_maps.json) but not the MOD37-GENERATOR-SIDE write-up or its scripts. What it means: the [PENDING GIT COMMIT] tags on MOD-29, MOD-32, MOD-33, MOD-34, MOD-35, MOD-36 and MOD-39 cannot be discharged from this Mac, and the same is true of the untagged but equally off-git files for MOD-37, MOD-41, OPS-71 and OPS-72. What decision is needed: the owner must supply the files (see "What the owner must supply").

## Manifest (one row per lane)

Committed count: 0 lane files. Verified read-backs of lane files: 0. (Committed count 0 equals verified read-backs 0. The only file this branch commits is this report; its read-back is recorded at the end.)

| Lane (registry row) | Lane dir named by registry | Files expected | Found on Mac | Committed | Still missing |
|---|---|---|---|---|---|
| MOD-29 (mod-blk-v2, rim) | mod-blk-v2/ | RIM-EXPOSURE-REPORT.md; outputs/rim_kill_ledger_row.json | none | 0 | both (these two are item A3's artifacts; A3 will hit the same wall) |
| MOD-32 (nfl-drive-sim) | nfl-drive-sim/ | PREREG.md; BUILD-REPORT.md; outputs/kill_ledger_row.json | none | 0 | all 3 |
| MOD-33 (nfl-drive-sim-v2) | nfl-drive-sim-v2/ | PREREG-AMENDMENT.md; BUILD-REPORT.md; decision.tsv | none | 0 | all 3 |
| MOD-34 (nhl-sog-v2-refinement) | nhl-sog-v2-refinement/ | PREREG.md; BUILD-REPORT.md; outputs/gate_grade.json | none | 0 | all 3 |
| MOD-35 (nhl-sog-v2-refinement-2) | nhl-sog-v2-refinement-2/ | PREREG.md; FENCED-DATES.md; BUILD-REPORT.md; model_params.json; outputs/stage2.json | none | 0 | all 5 |
| MOD-36 (mod-pra-refinement) | mod-pra-refinement/ | PREREG.md; BUILD-REPORT.md; JOINT-SCOPING.md; decision.tsv | none | 0 | all 4 |
| MOD-37 (mod-pra-refinement-2) | mod-pra-refinement-2/ | BUILD-REPORT.md; PREREG.md; decision.tsv (registry row cites these, no PENDING tag) | none | 0 | all 3 |
| MOD-39 (nba-game-lines-ot-mixture) | nba-game-lines-ot-mixture/ | PREREG.md; BUILD-REPORT.md; hillclimb_step_manifest.json; outputs/scorecards.json; vault_game_ids.json; decision.tsv; plus MOD-65-VAULT-EXPOSURE-AUDIT-2026-12-19.md; MOD-65-PREREG-CORRECTION-2026-12-19.md | none | 0 | all 8 |
| MOD-41 (nfl-qb-anchor) | nfl-qb-anchor/ | BUILD-REPORT.md; PREREG.md; hillclimb_step_manifest.json; decision.tsv; outputs/scorecard.json | none | 0 | all 5 |
| OPS-71 (live-models-neon-consult) | live-models-consult/ ; argon-rulings/ | live-models-consult/NEON-PACK.md; live-models-consult/DIGEST.md; argon-rulings/RUL-20261207-live-models-consult.md | none | 0 | all 3 |
| OPS-72 (mod37-generator-side) | beezy/ (per registry) | beezy/MOD37-GENERATOR-SIDE-2026-12-07.md; beezy/mod37-generator-side/{materialize_maps.py, acceptance_local.py, cloud_parity.py, outputs/} | none | 0 | the write-up, the 3 scripts, and outputs/ (the pra-pricing app files the row also cites ARE in git, see below) |

Path note: in git, lane directories live under beezy-ops/ (for example beezy-ops/mod-blk-v2/ and beezy-ops/mod-ddtd-v1/ exist). If the files had been found they would have been placed at beezy-ops/<lane>/..., which is where the registry's shorthand lane paths resolve for lanes already in git. None of the lane directories above exist on the docs-lineage tree.

## Exact paths and sources searched (for every missing file)

1. Whole-Mac filename and directory-name search (find, case-insensitive, run twice: once with name patterns, once as a full file and directory index of 886,806 entries) over /Users (excluding /Users/lmaynor/Library and /Users/lmaynor/OneDrive, plus node_modules and .git directories), /private/tmp (includes the session scratchpad), /tmp, /Volumes, /opt, /usr/local, /var/folders. Patterns: RIM-EXPOSURE, VAULT-EXPOSURE, PREREG-CORRECTION, live-models-consult, GENERATOR-SIDE, hillclimb_step_manifest, vault_game_ids, rim_kill_ledger, JOINT-SCOPING, FENCED-DATES, NEON-PACK, PREREG-AMEND, pra-refinement, qb-anchor, ot-mixture, nfl-drive-sim, nhl-sog-v2-refinement, mod37, mod-65. Only hits were the Dec 28 ruling files and the neon-pack files (all already in git) and the `.git/logs` ref name beezy-ops/ops-72-mod37-generator-side.
2. Home directory top level listed: /Users/lmaynor/{Applications, Desktop, Documents, Downloads, Library, Movies, Music, OneDrive, Pictures, Public, card-flipper, contest_history, feeds-build, league-analytics, market-maker, mlb-betting}. Desktop, Documents and Downloads contain no lane files (personal and unrelated documents only). There is no ~/workspace and no ~/workspace/beezy.
3. Spotlight (mdfind -name) for each of the 18 lane and file names above: no hits.
4. All 138 worktrees under /Users/lmaynor/mlb-betting/.claude/worktrees/ and the main checkout /Users/lmaynor/mlb-betting/: covered by search 1. They hold git content only; the lane directories nfl-drive-sim, nfl-drive-sim-v2, nhl-sog-v2-refinement, nhl-sog-v2-refinement-2, mod-pra-refinement, mod-pra-refinement-2, nba-game-lines-ot-mixture, nfl-qb-anchor, live-models-consult, mod37-generator-side do not exist in any of them.
5. Git: `git log --all --name-only` over the full clone (774 refs, 9,251 distinct paths ever touched) grepped for the lane names above. No path matches any of the missing lane files. Specific checks: origin/preserve/mod33-drive-sim-v2-20261207 (commit 0af6d9c5b5b0d7501ade1cfa27a52d9e0a92b106, Dec 7, 2026) contains source only (nfl/drive_sim/*.py, nfl/drive_sim_v2/*.py, docs/analysis/nfl_drive_simulator_2026-11-05.md); no nfl-drive-sim/ or nfl-drive-sim-v2/ lane documents. origin/beezy-ops/ops-72-mod37-generator-side (commit a983025c) adds 7 files, all under beezy-ops/cloud-model-migration/pra-pricing/ (Dockerfile, app/entrypoint.py, app/mod37_calibration.py, app/mod37_rung_maps.json, deploy_nba_pra_pricing.sh, requirements.txt, verify_probs.py); it does not contain MOD37-GENERATOR-SIDE-2026-12-07.md or the mod37-generator-side scripts. `git branch -r --contains a983025c` lists only that branch, so the deployed-app source is on an unmerged branch (checked, not assumed). No ref name contains mod-pra-refinement, nfl-qb-anchor, ot-mixture, nfl-drive-sim, or RIM-EXPOSURE.
6. GCS, read-only (`gcloud storage ls`, project concrete-crow-445205-m4): buckets gs://concrete-crow-445205-m4-mlb-data/ (top level, plus listings of desktop-mirror/, desktop-runner/{outputs,results,claimed,code}/, OPS/, Research/, scratch/, Analysis/, NBA/), gs://beezy-cache/ (top level). desktop-runner and desktop-mirror hold MOD-48/55/58/59/60/61/68 and other jobs, not any lane above. CORRECTION (added after the report was first pushed): the recursive wildcard search of gs://concrete-crow-445205-m4-mlb-data/ did in fact finish. Patterns *PREREG*, *decision.tsv, *RIM-EXPOSURE*, *hillclimb_step*, *VAULT-EXPOSURE* matched no objects. *BUILD-REPORT* matched only quoter-tapes/pregrade/BUILD-REPORT.md (unrelated lane). *vault_game_ids* matched one object: gs://concrete-crow-445205-m4-mlb-data/desktop-runner/inputs/mod-68/vault_game_ids.json (13,140 bytes, dated 2026-12-24T22:57:27Z), next to grading_frame.parquet, team_game.parquet and a possessions/ folder in the MOD-68 runner inputs. I did NOT download or read it (downloading needs owner permission, and it is a data-shaped file). Whether it is the same list as nba-game-lines-ot-mixture/vault_game_ids.json is UNPROVEN; it is a MOD-68 input copy, not a lane directory file. The owner or parent can decide whether to pull it. The other two buckets and the bucket's other prefixes covered by that search are otherwise negative for every lane file in the manifest. Earlier statement that the search was incomplete is withdrawn. Unlisted buckets: gs://628109313129-global-cloudbuild-logs/, gs://concrete-crow-445205-m4_cloudbuild/, gs://run-sources-concrete-crow-445205-m4-us-central1/ were not searched (build-log and source-upload buckets, not lane storage).
7. Other branches named by the rulings: origin/beezy-ops/sonnet-comb-mod3x, sonnet-neon-pack-mod3x and sonnet-fleet-* refs carry research_notes and neon-queue documents (already in git). They are not lane files and were not copied.

## What the owner must supply

The source machine (the VM or desktop that holds the lane directories named in the registry rows; this Mac has no ~/workspace/beezy) must provide, per lane, the files in the manifest table above. A zip or rsync of the named files is enough; this item can then commit them to beezy-ops/<lane>/ and run the blob-hash read-back. Specifically for MOD-39 the manifest includes vault_game_ids.json: that is a game-ID list, not credentials, but it is data-shaped; whether it belongs in git is a policy call for the parent (the item scope says "no data files", the item also names it explicitly). I did not decide that.

## Broader inventory sweep (heuristic, UNPROVEN as a precise count)

To meet the "inventory every MOD, OPS, RES lane" scope as far as a laptop can, I parsed the artifact column (last column) of every MOD-, OPS- and RES- row in beezy-docs/WORKSTREAMS.md at the base sha (360 rows), extracted path-like tokens ending .md .json .tsv .py .sh .csv (504 tokens), and tested each against the tracked tree under the prefixes '', beezy-ops/, beezy-docs/, beezy-docs/research_notes/, beezy-ops/argon-rulings/ and beezy-docs/argon-rulings/. Result: 275 tokens in 96 rows did not resolve. This is a screening heuristic, not a verified inventory: some tokens are written with other prefixes (beezy/, workspace/beezy/, ../), some are shorthand, and some are in git on another ref. I then tested every unresolved token against (a) the whole-Mac file index by basename plus parent directory and (b) the all-refs path list. Result: (a) every apparent Mac match was a tracked file reached through a different prefix (or another worker's scratch copy of a tracked test file), no genuinely off-git file was found; (b) 17 tokens are in git on some ref but not on the docs-lineage tree (listed below). The remaining 258 tokens are on neither the Mac nor any ref. The full token list for the lanes in the manifest table is in the manifest above; the other lanes follow. These other lanes are NOT claimed as "off-git" with certainty; the registry may spell the paths differently.

### Tokens that resolve on some other git ref (already in git, not on the docs-lineage tree)

- OPS-13: `deploy/relaunch_mlb_schedulers.py` is in git at `deploy/relaunch_mlb_schedulers.py` on some other ref (not on the docs-lineage tree)
- OPS-52: `kalshi_shadow_quoter/quoter.py` is in git at `beezy-ops/panel-fair/kalshi_shadow_quoter/quoter.py` on some other ref (not on the docs-lineage tree)
- OPS-62: `integrity-layer/tests/test_invariants.py` is in git at `beezy-ops/integrity-layer/tests/test_invariants.py` on some other ref (not on the docs-lineage tree)
- OPS-62: `integrity-layer/tests/replay_dec6_coverage.py` is in git at `beezy-ops/integrity-layer/tests/replay_dec6_coverage.py` on some other ref (not on the docs-lineage tree)
- OPS-69: `polymarket-us-api-path/PREP-REPORT.md` is in git at `beezy-ops/polymarket-us-api-path/PREP-REPORT.md` on some other ref (not on the docs-lineage tree)
- OPS-69: `polymarket-us-api-path/API-RECON.md` is in git at `beezy-ops/polymarket-us-api-path/API-RECON.md` on some other ref (not on the docs-lineage tree)
- OPS-69: `polymarket-us-api-path/OWNER-STEPS.md` is in git at `beezy-ops/polymarket-us-api-path/OWNER-STEPS.md` on some other ref (not on the docs-lineage tree)
- OPS-69: `polymarket-us-api-path/WHAT-WOULD-TRADE.md` is in git at `beezy-ops/polymarket-us-api-path/WHAT-WOULD-TRADE.md` on some other ref (not on the docs-lineage tree)
- OPS-69: `polymarket-us-api-path/SUBMIT-PACKAGE.md` is in git at `beezy-ops/polymarket-us-api-path/SUBMIT-PACKAGE.md` on some other ref (not on the docs-lineage tree)
- OPS-72: `app/entrypoint.py` is in git at `beezy-ops/cloud-model-migration/pra-pricing/app/entrypoint.py` on some other ref (not on the docs-lineage tree)
- OPS-72: `app/mod37_calibration.py` is in git at `beezy-ops/cloud-model-migration/pra-pricing/app/mod37_calibration.py` on some other ref (not on the docs-lineage tree)
- OPS-72: `app/mod37_rung_maps.json` is in git at `beezy-ops/cloud-model-migration/pra-pricing/app/mod37_rung_maps.json` on some other ref (not on the docs-lineage tree)
- OPS-73: `ops55-cloud-batch-runner/panel-witness/app/entrypoint.py` is in git at `beezy-ops/ops55-cloud-batch-runner/panel-witness/app/entrypoint.py` on some other ref (not on the docs-lineage tree)
- OPS-48: `tests/test_claude_md_docs_consistency.py` is in git at `tests/test_claude_md_docs_consistency.py` on some other ref (not on the docs-lineage tree)
- OPS-223: `tests/test_control_quotes_stop.py` is in git at `beezy-ops/mak02-participation/tests/test_control_quotes_stop.py` on some other ref (not on the docs-lineage tree)
- MOD-47: `outputs/item7_screen_reclassification.json` is in git at `beezy-ops/ops-185-nba-reb-ast/outputs/item7_screen_reclassification.json` on some other ref (not on the docs-lineage tree)
- MOD-47: `outputs/item7_dev_oof.json` is in git at `beezy-ops/ops-185-nba-reb-ast/outputs/item7_dev_oof.json` on some other ref (not on the docs-lineage tree)

### Other lanes with unresolved tokens (heuristic; not on the Mac, not on any git ref)

- OPS-12: paid-service-sample/SAMPLE-BRIEF-2026-12-20.md
- OPS-13: OPS/cost-audit-2026-11-16/mlb_schedulers_fresh_2026-11-16.json
- OPS-34: rebounds-shadow-arms/proof_dec1.py; rebounds-shadow-arms/race_day.py; rebounds-shadow-arms/reb_row_builder.py
- OPS-40: trunk-forward-extension/work/bridge_report.json
- OPS-46: live-sniper-signals/nba/props_taker_desk/GENERATOR-AND-TICKER-FIX-2026-12-03.md; live-sniper-signals/nba/props_taker_desk/WIRING-STL-BLK-2026-12-03.md
- OPS-47: tape-layer/MIGRATION-2-SCREENER.md
- OPS-51: beezy/anti-clamp-audit/REPORT.md
- OPS-52: beezy/tape-layer/MIGRATION-4-PANEL-FAIR.md; tests/test_tape_panel.py
- OPS-53: beezy/bestbook-eval/bestbook_recorder.py; beezy/tape-layer/FIX-RECORDER-SEGMENT-INDEX.md
- OPS-54: beezy/time-audit/REPORT.md
- OPS-55: beezy/ops55-cloud-batch-runner/BUILD-REPORT.md; beezy/ops55-cloud-batch-runner/cloud_cache.py; beezy/ops55-cloud-batch-runner/compare_panel.py; beezy/ops55-cloud-batch-runner/ops48_probes.py
- OPS-56: beezy/time-audit/WATCHDOG-REWIRING.md
- OPS-57: beezy/fleet/registry.json; beezy/kalshi-staleness/screener_config.json; beezy/time-audit/RETIREMENTS-2026-12-04.md
- OPS-58: live-sniper-signals/nba/props_canary/EXECUTOR-FEED-FIX-BUILD-REPORT.md; live-sniper-signals/nba/props_taker_desk/order_path/build_executor_feed.py; live-sniper-signals/nba/props_taker_desk/order_path/tests/test_feed_builder.py
- OPS-59: settlement-bank/BACKFILL-2026-12-04.md; settlement-bank/grade_settlements.py; settlement-bank/resolve_settlements.py; settlement-bank/spot_audit.py
- OPS-60: proactivity/ops60-pr/contest/bestbook.py; proactivity/ops60-pr/tests/test_contest_bestbook.py
- OPS-62: argon-rulings/RUL-20261206-integrity-layer-consult.md; integrity-layer/BUILD-REPORT.md; live-sniper-signals/nba/props_taker_desk/order_path/preflight.py
- OPS-63: beezy/EFFICIENCY-REVIEW-2026-12-06.md
- OPS-69: argon-rulings/POLYMARKET-NEON-RULING-2026-12-17.md
- OPS-68: prophetx-api-path/CANARY-DESIGN.md; prophetx-api-path/FINAL-GO-BRIEF-2026-12-11.md; prophetx-api-path/OWNER-STEPS.md; prophetx-api-path/PREP-REPORT.md; prophetx-api-path/client/README.md
- OPS-82: ui-smells-fix-consult/DIGEST.md
- OPS-93: workspace/research_notes/first-basket-comb/INVENTORY.md
- OPS-101: bettingpros-first-basket-2026-12-07/COVERAGE-NOTE.md
- OPS-102: astra-rulings/FIRST-BASKET-ASTRA-2026-12-20.md; model-packets/FIRST-BASKET-ASTRA-2026-12-20.md
- OPS-103: maxodds-2026-12-07/part1_witness_rows.csv; maxodds-2026-12-07/part2_witness_rows.csv; maxodds-2026-12-07/part3_first_basket_moves.csv
- OPS-104: workspace/beezy/BETTINGPROS-LIBRARY-CATALOG-2026-12-07.md
- OPS-145: beezy/nfl-wind-study/code/build_dataset.py; outputs/player_games.csv
- OPS-182: goals/every-market-on-a-thick-model/hidden_files/DISPATCH-STATE.md
- OPS-96: argon-rulings/RUL-20261207-first-basket-architecture-agy.md; argon-rulings/RUL-20261207-first-basket-architecture-webui.md; first-basket-architecture-consult/PACK.md
- OPS-70: hillclimb-landing-2026-12-05/UNDERS-FORWARD-PREREG.md; nhl-sog-v2-refinement-2/code/shadow_run.py
- OPS-202: rebounds-shadow/OPS-202-REBOUNDS-SHADOW-WIDENING-2026-12-12.md
- OPS-193: backtests-dec11-lane6/nba_ev_results.json; backtests-dec11-lane6/rebounds_results.json
- OPS-195: backtests-dec11-lane6/td_extension_results.json; live-sniper-signals/nba/props_taker_desk/SETTLED-GRADE-2026-12-11.md
- OPS-198: live-sniper-signals/nba/props_taker_desk/SETTLED-GRADE-2026-12-11.md
- OPS-191: live-sniper-signals/nba/props_taker_desk/SETTLED-GRADE-2026-12-11.md; live-sniper-signals/nba/props_taker_desk/grade_settled.py; nhl-sog-v2-refinement-2/OUTCOME-GRADE-2026-12-11.md; nhl-sog-v5/forward_bank/README.md
- OPS-209: retro/neon-queue/2026-12-13-bug-to-property-test-program-design.md
- OPS-210: integrity-layer/BUILD-REPORT.md; retro/neon-queue/2026-12-13-implicit-invariant-sweep-design.md
- OPS-211: sog-book-channel/CAPTURE-DIAGNOSIS-2026-12-12.md; sog-book-channel/CAPTURE-FIX-BUILD-2026-12-13.md; sog-book-channel/CAPTURE-FIX-VERIFY-WINDOW-ADDENDUM-2026-12-13.md; sog-book-channel/card_2026-12-12.md
- OPS-213: argon-rulings/MASTER-RESOLVER-NOTEBOOKLM-RULING-2026-12-13.md
- OPS-217: argon-rulings/POLYMARKET-NEON-RULING-2026-12-17.md
- OPS-225: astra-rulings/OPS-225-S1-ASTRA-RESIGNOFF-2026-12-26.md; astra-rulings/OPS-225-S1-ASTRA-ROUND3-2026-12-26.md; astra-rulings/OPS-225-S1-ASTRA-SIGNOFF-2026-12-26.md; model-packets/OPS-225-OPS-226-CONSOLIDATED-ASTRA-PACKET-R2-2026-12-26.md; model-packets/OPS-225-OPS-226-CONSOLIDATED-ASTRA-PACKET-R3-2026-12-26.md; model-packets/OPS-225-S1-ASTRA-RESIGNOFF-PACKET-2026-12-26.md; model-packets/OPS-225-S1-ASTRA-ROUND3-PACKET-2026-12-26.md; retro/neon-queue/2026-12-25-rfq-supply-scope.md
- OPS-226: argon-rulings/OPS-223-SUPPLY-SCOPE-NEON-RULING-2026-12-25.md; model-packets/OPS-225-OPS-226-CONSOLIDATED-ASTRA-PACKET-R2-2026-12-26.md; model-packets/OPS-225-OPS-226-CONSOLIDATED-ASTRA-PACKET-R3-2026-12-26.md
- OPS-228: argon-rulings/RUL-20261226-witness-speed-neon.md
- OPS-231: glue/readback.py; proof/prove.py
- OPS-232: argon-rulings/RUL-20261226-rust-witness-improvements-neon.md; argon-rulings/RUL-20261226-witness-speed-neon.md
- OPS-233: parity/compare.py
- OPS-234: shadow/executable_snapshots_rust_shadow.json; shadow/executable_snapshots_rust_shadow_coverage.json; shadow/full_stats.json
- RES-12: beezy/rfq-prelock-staging-2026-11-24.md; beezy/rfq-tape-storage-design-2026-11-24.md; beezy/rfq-vm-egress-test-2026-11-25.md; concrete-crow-445205-m4-mlb-data/Kalshi/rfq_tape/production/2026-11-25/044159_00001.json
- RES-17: workspace/beezy/res17-alias-fix-decision-2026-11-22.md
- RES-40: astra-rulings/EDGE-HUNT-ASTRA-2026-12-18.md; nfl-wind-study/outputs/results.json
- RES-41: nhl-sog-borrow-lab/BUILD-REPORT.md; nhl-sog-borrow-lab/PREREG.md; nhl-sog-borrow-lab/decision.tsv; nhl-sog-borrow-lab/outputs/exp1.json; nhl-sog-borrow-lab/outputs/exp2.json; nhl-sog-borrow-lab/outputs/exp3.json; nhl-sog-borrow-lab/outputs/exp5.json
- RES-42: nba-lag-analysis/DEPTH-ADDENDUM.md; nba-lag-analysis/REPORT.md
- RES-43: nhl-sog-depth-grade/REPORT.md; nhl-sog-depth-grade/outputs/inventory.csv
- RES-44: nba-lag-analysis/DEPTH-ADDENDUM.md; nba-lag-analysis/DESIGN.md; nba-lag-analysis/REPORT.md
- RES-45: nhl-openness-screen/PREREG.md; nhl-openness-screen/REPORT.md; nhl-openness-screen/outputs/grade_record.json
- RES-46: nhl-sog-depth-grade/REPORT.md; nhl-sog-venue-grade/REPORT.md; nhl-sog-venue-grade/outputs/novig_sog_grade.csv; nhl-sog-venue-grade/outputs/prophetx_sog_ever_nearmoney.json; nhl-sog-venue-grade/outputs/prophetx_sog_markets.csv; nhl-sog-venue-grade/outputs/prophetx_sog_summary.json
- RES-47: luc-book-ledger/README.md; luc-book-ledger/ledger.csv; luc-book-ledger/summary.md; sog-book-channel/README.md; sog-book-channel/card_2026-12-04.md; sog-book-channel/data/outputs/counts_2026-12-04.json
- RES-48: ../custom-skills/github-model-comb/SKILL.md; ../research_notes/nfl-brier-comb/INVENTORY.md; ../research_notes/nfl-brier-comb/REPORT.md; ../research_notes/nhl-sog-predictor-comb/REPORT.md; ../research_notes/nhl-sog-predictor-comb/SWEEP-ADDENDUM.md
- RES-49: ../research_notes/hillclimb-round-2-comb/INVENTORY.md; ../research_notes/hillclimb-round-2-comb/REPORT.md
- RES-50: ../research_notes/game-lines-comb/INVENTORY.md; ../research_notes/game-lines-comb/REPORT.md; overnight-2026-12-04/MORNING-TRIAGE.md
- RES-51: hillclimb-landing-2026-12-05/REPORT.md; hillclimb-landing-2026-12-05/ROOT-CAUSE.md
- RES-53: edge-hunt-2026-12-07/cell-ledger.csv
- MOD-24: astra-rulings/NHL-SOG-ASTRA-REVIEW-2026-12-18.md; astra-rulings/NHL-SOG-CONTROL-DESIGN-ASTRA-2026-12-21.md; model-packets/NHL-SOG-CONTROL-DESIGN-2026-12-21.md; nhl-sog-v5/model_params.json; nhl-sog-v5/outputs/sanity_results.json; nhl-sog-v5/sog_v5_build.py; nhl-sog-v5/sog_v5_model.py
- MOD-25: cbb-props-model-v2/outputs/kill_ledger_rows.json; cbb-props-model-v2/outputs/metrics.json
- MOD-38: nhl-points-derivation/BUILD-REPORT.md; nhl-points-derivation/PREREG.md; nhl-points-derivation/decision.tsv; nhl-points-derivation/outputs/metrics.json
- MOD-40: nhl-game-lines-empty-net/BUILD-REPORT.md; nhl-game-lines-empty-net/PREREG.md; nhl-game-lines-empty-net/decision.tsv; nhl-game-lines-empty-net/hillclimb_step_manifest.json
- MOD-42: argon-rulings/RUL-20261210-MOD-42-nhl-points-agy.md; consult-packs/MOD-42-consult-pack.md; mod-42-nhl-points/PREREG.md
- MOD-43: argon-rulings/RUL-20261210-MOD-43-nba-threes-agy.md; consult-packs/MOD-43-consult-pack.md; mod-43-nba-threes/PREREG.md
- MOD-44: argon-rulings/RUL-20261210-MOD-44-nhl-pp-points-agy.md; consult-packs/MOD-44-consult-pack.md; mod-44-nhl-pp-points/PREREG.md
- MOD-45: argon-rulings/RUL-20261210-MOD-45-attd-v2-agy.md; consult-packs/MOD-45-consult-pack.md
- MOD-46: argon-rulings/MOD-46-agy-hydrogen-ruling-2026-12-10.md; consult-packs/MOD-46-consult-pack.md; mod-46-nba-points/PREREG.md
- MOD-47: argon-rulings/RUL-20261210-MOD-47-nba-reb-ast-agy.md; consult-packs/MOD-47-consult-pack.md
- MOD-54: outputs/stage1r_holdout_seal_record.json
- MOD-55: workspace/beezy/argon-rulings/MOD-55-REVIEW-NOTEBOOKLM-RULING-2026-12-18.md
- MOD-56: workspace/beezy/MOD-56-BORROW-EXPERIMENT-PREREG-2026-12-18.md; workspace/beezy/MOD-56-SLOPE-CONVENTION-CHECK-2026-12-18.md; workspace/beezy/argon-rulings/MOD-56-REVIEW-NOTEBOOKLM-RULING-2026-12-18.md; workspace/beezy/astra-rulings/MOD-56-ASTRA-REVIEW-2026-12-18.md; workspace/beezy/astra-rulings/MOD-56-ASTRA-REVIEW-ROUND-2-2026-12-18.md; workspace/beezy/model-packets/MOD-56-FULL-SPEC.md; workspace/beezy/model-packets/MOD-56-ROUND-2.md; workspace/research_notes/nba-futures-comb/INVENTORY.md; workspace/research_notes/nba-futures-comb/REPORT.md
- MOD-57: workspace/beezy/argon-rulings/MOD-57-REVIEW-NOTEBOOKLM-RULING-2026-12-18.md
- MOD-58: live-nba-model/ablation_config.json; live-nba-model/generate_full_manifest.py; nba-pbp-2026-27/mod58_eval_banking_manifest_2026-12-19.json; workspace/beezy/MOD-58-HILLCLIMB-ROUND-2-REPORT.md; workspace/beezy/MOD-58-PBP-BANKING-2026-12-19.md; workspace/beezy/MOD-58-REPLACEMENT-BUILD-2026-12-20.md; workspace/beezy/MOD-58-REPLACEMENT-PREREG-2026-12-20.md; workspace/beezy/MOD-58-REPLACEMENT-PREREG-AMENDMENT-1-2026-12-21.md; workspace/beezy/MOD-58-REPLACEMENT-SD-BLOCKER-2026-12-20.md; workspace/beezy/MOD-58-REPLACEMENT-SD-COMPUTATION-RECORD-2026-12-21.md; workspace/beezy/MOD-58-SD-COMPUTATION-2026-12-21.md; workspace/beezy/NBA-LIVE-OVERREACTION-STUDY-2026-12-20.md; workspace/beezy/astra-rulings/MOD-58-OPTIMIZATION-ASTRA-ULTRA-2026-12-20.md; workspace/beezy/astra-rulings/MOD-58-SD-DEFINITION-ASTRA-2026-12-21.md; workspace/beezy/astra-rulings/NBA-OVERREACTION-ASTRA-2026-12-21.md; workspace/beezy/model-packets/MOD-58-OPTIMIZATION-ULTRA-2026-12-20.md; workspace/beezy/model-packets/NBA-OVERREACTION-ASTRA-2026-12-21.md; workspace/mlb-betting-mod58-replacement.muse-github-snapshot-sync.json
- MOD-61: workspace/beezy/argon-rulings/MOD-61-REVIEW-NOTEBOOKLM-RULING-2026-12-18.md
- MOD-62: workspace/beezy/MOD-62-FUNDAMENTALS-RECONCILIATION-2026-12-19.md; workspace/beezy/argon-rulings/MOD-62-REVIEW-NOTEBOOKLM-RULING-2026-12-18.md; workspace/beezy/astra-rulings/MOD-62-ASTRA-REVIEW-2026-12-18.md; workspace/beezy/model-packets/MOD-62-FULL-SPEC.md
- MOD-66: workspace/beezy/argon-rulings/MOD-66-REVIEW-NOTEBOOKLM-RULING-2026-12-18.md; workspace/beezy/astra-rulings/MOD-66-ASTRA-REVIEW-2026-12-18.md
- MOD-45b: backtests-dec11-lane6/run_td_extension.py; backtests-dec11-lane6/td_extension_results.json
- MOD-68: mod-68-nba-pace-efficiency-totals/PREREG.md

Of these, the lanes whose lane directory is entirely absent (PREREG/BUILD-REPORT/decision.tsv style files, and so most likely true off-git cases) include MOD-38 (nhl-points-derivation), MOD-40 (nhl-game-lines-empty-net), MOD-24 (nhl-sog-v5 extras), MOD-42/43/44/46/68 (PREREG files), RES-41 (nhl-sog-borrow-lab), RES-43/46 (nhl-sog-depth-grade, nhl-sog-venue-grade), RES-45 (nhl-openness-screen), RES-42/44 (nba-lag-analysis), and MOD-56/58/62 (workspace/beezy documents). They were not part of the item's named examples and were not worked.

## Verification

- Lane-file committed count: 0. Verified lane-file read-backs: 0. Counts match.
- This report is the only file on the branch beyond the base. Its read-back (git blob hash from `git hash-object` versus `gh api repos/lmaynor/mlb-betting/contents/<path>?ref=<branch>` sha) is recorded in the final message to the parent, because the blob hash cannot be embedded in the file it describes.
- Not done, by design: no merge, no deploy, no deletion, no registry edit, no contact with anyone.
