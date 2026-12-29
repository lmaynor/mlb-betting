# B5: MOD-39 side-finding dev-only recompute - BLOCKED

Date: Dec 28, 2026. Branch: beezy-ops/sonnet-fleet-b5-mod39-recompute, based on origin/beezy-ops/reference-docs-2026-12-27 (sha 30553be0). `git fetch origin` succeeded.

## Top line (plain language)

The recompute was NOT run. The data it needs (the T1 per-game total predictions, the closing-total strikes and prices, the 1,315-game dev-holdout definition, and the vault game-id list) is not on this Mac, not in git, and not in the read-only GCS bucket. No number below the "Recorded finding" heading is a recompute. Nothing was fabricated. The 0.729 finding therefore remains UNPROVEN as dev-only: neither confirmed nor changed.

What this means: the Dec 28 MOD-39 ruling (Q4) says 0.729 must not be cited as a binding lane-level fact until this recompute lands. That condition is still unmet. It stays "high strategic weight, warning only".

Decision needed: Luc (or whoever has the VM/desktop) runs the spec in section 4 on the machine that holds the engine-build outputs, or supplies the missing inputs to a Mac worker.

## 1. What I checked (and found)

Ruling text, read from beezy-docs/argon-rulings/2026-12-28-mod39-nba-game-lines-ot-mixture-NEON-RULING.md (15,475 bytes):
- Q4 states the finding as "T1 total LL 0.729 vs. ln 2 = 0.6931, w_blend = 0.00 under both consensus constructions". It "MUST be recomputed strictly dev-only (1,143 dev games) before being cited as a binding lane-level fact". Scope is limited to T1 game-level totals at closing strikes, zero bearing on T1's player-props trunk role.
- Q4 item 1: "Git does not confirm whether 0.729 was one of the five vault-inclusive T1 full-holdout baseline statistics audited on Dec 19. Recompute T1 total LL and w_blend strictly on the 1,143 dev-only games with closing totals."
- Q4 item 2: "Impact of 13.1% uncovered total games (172 / 1,315)... Log the missingness profile (e.g., dates and teams of the 172 uncovered games) alongside the dev-only recomputation."
- The ruling's own "unresolved reconciliations" list repeats that the 0.729 provenance (dev-only or vault-inclusive) is an off-git blank.

Arithmetic check (done by me): 1,315 - 172 = 1,143; 172 / 1,315 = 13.08%; 0.729 - ln 2 (0.693147) = 0.0359 nat. All consistent with the ruling text.

Registry (beezy-docs/WORKSTREAMS.md row MOD-39, nba-game-lines-ot-mixture, line 584, read with grep only): the row records the SIDE FINDING with the same numbers, states dev-holdout 1,315 games with fold_hash 10f68b233b0f3d61d76737d73c9d772c6ed951973c80040d8c6e6a1c270d3aa8 and parent_hash e33362ca89f2acd065bdb86297ec190da3e1a02f3013f99e8e2e42c19485234b "over the T1 artifact set", and lists these lane files, every one tagged [PENDING GIT COMMIT]: PREREG.md, BUILD-REPORT.md, hillclimb_step_manifest.json, outputs/scorecards.json, vault_game_ids.json, decision.tsv, MOD-65-VAULT-EXPOSURE-AUDIT-2026-12-19.md, MOD-65-PREREG-CORRECTION-2026-12-19.md. Ruling and registry agree with each other; no premise contradiction found.

Premise status: the item's premise (ruling Q4 requires this recompute; recorded numbers 0.729 / ln 2 / w_blend 0.00; 1,143 covered and 172 uncovered of 1,315 dev games) is confirmed against the ruling and registry. What is not confirmable is the data.

## 2. Where I looked for the data (bounded search) and what was there

- This Mac: no ~/workspace and no ~/workspace/beezy. Searched all 138 worktrees under /Users/lmaynor/mlb-betting/.claude/worktrees/, ~/Desktop, ~/Downloads, ~/Documents and the session scratch dirs (maxdepth 6) for names matching ot-mixture, vault_game_ids, hillclimb, t1_total, closing_totals, nba*closing, possessions*bank. Only hits: copies of the ruling file itself.
- Git (origin/beezy-ops/reference-docs-2026-12-27): beezy-ops/trunk-forward-extension/work/stages/ has common.py, stage1_priors.py, stage2_t1.py, stage3_t2.py and t1_params.json (global T1 params only: hca 2.5094, sigma_global 13.7239, sigma_tot 11.7834, sigma_pace 4.9023, p_2ot 0.1241, c_ot 2.0196, chosen_halflife 25.0; these are fit parameters, not per-game predictions). common.py shows the engine data roots are ~/workspace/beezy/engine-build (outputs, receipts.json), ~/workspace/beezy/live-sniper-signals/nba/data and /home/hatch/workspace/beezy/trunk-forward-extension/work/staged_tables, with FIT_CUTOFF 2024-10-01 (holdout after). All are VM paths. None of the lane files listed above exist in git.
- GCS, read-only (gs://concrete-crow-445205-m4-mlb-data, gs://beezy-cache): listed top level, NBA/, NBA/raw, NBA/training, NBA/hoopr, desktop-mirror/{modeling-build1-cache, mod48-inputs, mod60-inputs}, Research, scratch, Analysis, deploy-artifacts. Found NBA/games_master.csv (final scores and quarter points, 2019 onward, no closing totals; header read) and NBA/training/full_dataset_clean.parquet (not opened). No T1 prediction table, no closing-total strikes/prices frame, no MOD-39 lane directory, no vault id list. A full recursive listing of the bucket was started and stopped by me (too slow); that is a gap: an unlisted deep path could exist, so "not in GCS" is true for the paths listed, not proven for the whole bucket.
- Not checked: Neon/Gemini, the VM, the desktop (unreachable from here by design).

## 3. Recorded finding, with dev-only columns left empty

| Statistic | Recorded (source: ruling Q4, registry MOD-39 row) | Dev-only recompute (1,143 covered games) |
|---|---|---|
| T1 total log loss at closing strikes | 0.729 (frame not stated; provenance dev-only vs vault-inclusive UNPROVEN) | NOT RUN |
| ln 2 reference | 0.6931 | n/a (constant) |
| w_blend (both consensus constructions) | 0.00 | NOT RUN |
| Covered games n / covered rows n | not stated in git | NOT RUN |
| Uncovered dev games | 172 of 1,315 (13.1%) | profile NOT RUN (dates, teams) |

## 4. Exact dev-only recompute spec for the machine that has the data

Run on the VM/desktop holding engine-build outputs and the MOD-39 lane directory. Read-only on all banked inputs. Never open the vault.

Frame filter:
1. Dev-holdout = the 1,315 games identified by fold_hash 10f68b23...3d3aa8 (lane artifact hashing the game-id list; verify the recomputed hash of the game-id list equals this before proceeding; stop on mismatch). Fit window is game_date < 2024-10-01; holdout is after (common.py FIT_CUTOFF). Whether the 1,315 are exactly the 2024-25 season is UNPROVEN (my inference only); use the lane's own list.
2. Exclude every game id in nba-game-lines-ot-mixture/vault_game_ids.json (1,314 games, 2025-10-21 to 2026-06-13). Assert zero overlap with the 1,315 dev ids and assert that no game dated after the dev window end is in the frame. Do not read any vault game's outcome or price. Count only; log the assert result.
3. Covered = dev games with a closing total strike and prices available (the lane's own coverage rule, same as used for the recorded 0.729; take the rule from PREREG.md). Expected covered n = 1,143 and uncovered n = 172. If the count differs, report the actual count and stop interpreting (that itself is a finding).
4. Confirm the parent_hash e33362ca...485234b over the T1 artifact set so the T1 predictions used are the registered ones.

Statistics (use the exact definitions in PREREG.md, which is off-git; do not re-derive a new definition):
- T1 total log loss: mean over covered games of the binary over/under log loss of T1's P(over) at the closing strike, against the realized OT-inclusive final total (the registry says settlement parity uses OT-inclusive finals). Treatment of pushes/integer strikes must follow PREREG.md and be stated. Report n games and n rows (rows may exceed games if several strikes per game).
- Reference ln 2 = 0.693147.
- w_blend: the weight on T1 in the blend of T1 and the vig-free closing consensus that minimizes log loss, under BOTH consensus constructions the original run used (the two constructions are not named in git; take them from BUILD-REPORT.md/scorecards.json). Report each w_blend with n, and the grid or optimizer used, so a rerun is identical.
- Also, for provenance, compute the same two statistics on the dev-plus-vault frame ONLY IF the original scorecards.json already holds a vault-inclusive value to compare against; do not generate new vault-touching statistics. Preferred route: read scorecards.json and the WRONG-LIST of the five vault-inclusive T1 baseline statistics and state whether total LL was among them.

Missingness profile of the 172 uncovered dev games:
- List every uncovered game id with date, home team, away team (use tricodes as in the bank; mind the PHO/NOR/UTH-style tricode traps in other lanes), plus a table of counts by month and by team (appearing as home or away), with the denominator for each team (games that team played in the 1,315).
- Test and state plainly whether missingness is random or structured (counts per stratum; for example a chi-square on team counts and a by-month count; report the numbers, not a verdict adjective alone). Q4 item 2 says a 0.036-nat deficit is too large to be an artifact of 13.1% missing unless missingness is pathologically non-random, so also report the log loss of the uncovered group's baseline (where T1 total predictions exist) vs the covered group, if T1 predictions exist for uncovered games.

Verification: rerun the whole script twice; the printed LL, w_blend, n and the uncovered id list must be byte-identical. Record the input file hashes.

Expected outputs (what the returned report must contain): dev-only total LL with n; both w_blend values with n; the uncovered-172 table; the assert results (hash match, zero vault overlap); a one-line verdict: the 0.729 finding STANDS as dev-only (value within rounding of 0.729 and w_blend 0.00), CHANGES (give new values), or CANNOT BE REPRODUCED (give reason). Decision rule I am not setting: how close counts as "stands" is for the ruling owner; report the raw numbers beside 0.729 and let the ruling decide.

## 5. Owed / blocked

- Owner supplies: the VM/desktop run (above), or copies of these off-git files into git or a Mac path: nba-game-lines-ot-mixture/{PREREG.md, BUILD-REPORT.md, outputs/scorecards.json, hillclimb_step_manifest.json, vault_game_ids.json, decision.tsv} plus the T1 per-game total predictions and the dev closing-total frame. (Item A1 is the rescue sweep for the lane files.)
- No registry edit made. No vault file touched or read. No GCS write. Nothing merged or deployed.
