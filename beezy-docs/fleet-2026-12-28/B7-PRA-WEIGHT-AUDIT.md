# B7: PRA serving-weight audit input (ev/daily_projections.py, pra c = 0.06)

Date: Dec 28, 2026. Branch: beezy-ops/sonnet-fleet-b7-pra-weight-audit. Worker: Claude Sonnet 5.5.
Audit input only. No code, weight, flag, or deploy was changed. The cleanup is Luc-authorized only.

## Premise check (top of report, per contract)

No premise is contradicted. Everything the item states checked out against the files:
- `ev/daily_projections.py` still carries `"pra": 0.06` (line 244 on both origin/main and the docs branch).
- The Dec 27 exact-strike addendum does say "MOD-02 holds combo weights at 0 until MOD-03's joint model earns weight back"
  (`beezy-docs/argon-rulings/2026-12-27-exact-strike-prot-anchored-ladder-NEON-RULING.md` line 153).
- The Dec 28 MOD-36 ruling does flag this as an audit input (Q2, line 35 of
  `beezy-docs/argon-rulings/2026-12-28-mod36-nba-pra-refinement-NEON-RULING.md`) and says PRA has not earned c = 0.06.

One thing the item did not know, and Luc should: **an earlier ruling already decided this.** The Dec 27 MOD-03 Phase 3 ruling,
Question 4 (`beezy-docs/argon-rulings/2026-12-27-mod03-phase3-design-review-NEON-RULING.md`, lines 81-91), says in so many words that
`"pra": 0.06` "should be retired to 0.00 as a standalone hygiene fix when Luc authorizes the next serving-table cleanup, without
waiting for a replacement model", and that the 0.06 "is an artifact of MOD-02's gate killing the demotion commit, not evidence of a
validated joint model." That ruling also says the cleanup PR is "not authorized by this ruling" and asks for a check that the deployed
revision matches git. So the open item is Luc's go/no-go, not a design question. The deployed check is in section 2.

## 1. Plain-language answer

The repo carries pra c = 0.06 at `ev/daily_projections.py` line 244. The live NBA board published Dec 28, 2026 at 7:56 PM CT is
still pricing PRA with exactly that weight, so repo and deployed agree (inferred from the published board, section 2). The 0.06 does
not drive any Official pick: PRA is not on the official allowlist. What it does touch is the "blended" probability shown on PRA prop
cards, the paper-ledger sizing of any tracked PRA pick, and the archive rows that offline grading reads. On the one live snapshot I
read, switching to 0.00 moves a typical PRA blended probability by about a quarter of a percentage point, and no PRA row crosses zero
EV or the 3.5% Official floor. Setting it to 0.00 needs a 1-line code change, 4 test assertions updated, and a deploy of the
daily-projections job. The only evidence that ever supported a non-zero PRA weight is thin (section 3), and every ruling since Nov 10
points the same way.

Decision needed from Luc: authorize or decline the cleanup (section 6 has the exact change list). I recommend nothing beyond what the
Dec 27 MOD-03 ruling already ruled.

## 2. Repo value, deployed value

### Repo value (quoted from the file at a named commit)

Commit: origin/main `6f90a2cc5f67937282044870daa74ec59ca3b74b`, and the docs-branch base `30553be01713b11a959d056f33067682fb0b823d`.
`ev/daily_projections.py` is byte-identical on both (blob `9eb3fcc8a4453910e933372afc7b749a4024220a`). Lines 243-247:

```
BLEND_C_BY_SPORT_STAT = {
    "nba": {"threes": 0.07, "rebounds": 0.14, "assists": 0.00, "ra": 0.00, "pr": 0.00, "pa": 0.00, "pra": 0.06,
            "points": 0.06, "steals": 0.00, "blocks": 0.03},
    "nhl": {"sog": 0.29, "saves": 0.15, ...
```

Resolution path: `blend_c(sport, stat, trained=False)` at line 1195 reads this table (`table.get(stat, ...)`, line 1202-1203), and
`blend_p_over` at line 1212 calls it when no explicit `c` is passed (line 1236-1237). The only board caller is line 1996
(`blend_p_over(p_model_over, p_mkt_over, sport=sport, stat=stat, ...)`). pr, pa and ra are already 0.00 in the same table, so PRA is
the one combo family carrying weight.

Line history (`git log -S'"pra": 0.' -- ev/daily_projections.py`, then checked per commit with `git show <sha>:ev/daily_projections.py`):

| Date | Commit | pra c | Why (from the commit and its comments) |
|---|---|---|---|
| Nov 1, 2026 | 9040688f | 0.12 | NBA hierarchical engine adds the entry (display constant, not measured) |
| Nov 2, 2026 | 686ab3ec | 0.02 | "measured blend c": the ship_noabs figure from `docs/analysis/nba_engine_vs_market_2026-11-01.md` |
| Nov 11, 2026 | aa1d0e8e | 0.06 | "Argon D3/D4 ... NBA walk-forward blends": set from Argon props direction D3 (Nov 10) |
| Nov 24, 2026 | 6d717ba7 (MOD-02) | 0.06 (unchanged) | MOD-02 comment: "pra c=0 failed", so 0.06 kept (section 3) |
| since | none | 0.06 | No commit touches the pra entry after Nov 24. Last commit to the file: ff4335b8 (MOD-04, Nov 25, NFL only) |

No branch in the repo carries a pra value of 0.00 (`git log --all -S'"pra": 0.00' -- ev/daily_projections.py` returns nothing), so
there is no pending cleanup branch to collide with.

### Deployed value

Checkable. The repo's deploy config does not pin a weight (no env var overrides it: `deploy/setup_daily_projections_job.sh` sets only
GCP_PROJECT, GCP_REGION, NFL_ENGINE, NFL_HIER_LAYERS, NFL_HIER_WEATHER, NHL_TRAINED_PROPS; a search of deploy/ and all *.sh/*.yaml for
`BLEND_C` finds nothing). The weight is code, so it is whatever the image running the `daily-projections` job (`python -m
ev.daily_projections --all --write-gcs`, every :25 and :55) contains. I did not describe the Cloud Run job or image. Instead I read the
board that job published, read-only, and solved for the weight it used:

- Object: `EVSweep/nba_props/projections_latest.json` in the project data bucket (list time 2026-12-29T01:56:57Z, payload `ts`
  2026-12-29T01:56:22.692474+00:00, i.e. Dec 28, 7:56 PM CT; `engine` hier_v1, `status` live, 1,335 rows, 137 of them PRA).
- Method: for each row with both probabilities, `c = (logit(p_over_blend) - logit(p_mkt_over)) / (logit(p_over_model) -
  logit(p_mkt_over))`, using the board's own stamped fields (`p_mkt_over` derived from `p_mkt_side` and `side`), model/market clipped to
  [0.01, 0.99] as `blend_p_over` does, skipping rows where the logit gap is under 0.2 (rounding noise). This is the exact inverse of the
  blend formula at lines 1236-1248, with (a, b) = (0, 1).
- Result, median implied c (rows used, min to max): pra 0.0600 (36 rows, 0.0594 to 0.0611); points 0.0600; rebounds 0.1400; threes
  0.0699; blocks 0.0297; pr, pa, ra, assists, steals 0.0000. These match the repo table row for row.

Verdict: **deployed pra weight = 0.06, same as the repo.** Residual uncertainty, labeled: (a) this is the daily-projections JOB's
output; the web service can recompute a board if the stored file is missing or stale (module docstring line 15), and I did not check
the web service image, so that fallback path is UNPROVEN; (b) one snapshot in time, not a revision history; (c) it tests the weight,
not the image digest, which is all that matters here.

## 3. Evidence trail for the 0.06 (what supports it, what does not)

1. Source of the number. The 0.06 came from Argon props direction D3 dated Nov 10
   (`beezy-ops/profitability/argon-props-directions-2026-11-10.md` line 7): "Update blend constants to empirical walk-forward values
   (rebounds .14, threes .07, assists .03, points .06, pra .06)." The same sentence says "Points/pra stay out of official eligibility
   (display only)." I searched the repo for a result file holding a PRA walk-forward c of 0.06 and found none (searched
   `docs/analysis`, `beezy-ops/*.md`, `beezy-ops/*.json`, the profitability packs). The number is carried by the direction text and the
   Nov 15 PRD-04 round 2 table (`beezy-ops/profitability/argon-prd04-round2-VERBATIM-2026-11-15.md` line 125, "the Nov 10 walk-forward
   table"). Its measurement artifact is UNPROVEN from this checkout.
2. The only PRA blend measurement in the repo (`docs/analysis/nba_engine_vs_market_2026-11-01.md`, line 162, `ship_noabs`, the closest
   variant to the live pricer): PRA, all seasons, n = 60,719 props, market LL 0.6924, engine LL 0.7466 (engine worse than the market by
   0.0542), blend c +0.02 (t +1.6), which is below the report's own t >= 2.5 bar. The report's line 22-23 lists "pra +0.02" among the
   figures that show the display constants overstated the information.
3. Forward result: PRA forward audit ROI -26.5% is cited by the Nov 10 data-methods direction
   (`beezy-ops/profitability/argon-data-methods-VERBATIM-2026-11-10.md` line 171, "permanently excluded") and again in the Nov 27
   modeling-architecture ruling (`beezy-ops/argon-rulings/RUL-20261127-modeling-architecture-verbatim.md` line 154, "NBA combos ...
   settled negative-EV failure modes"). I did not re-derive the -26.5%; it is quoted from those rulings (UNPROVEN here).
4. MOD-02 refit, Nov 24 (`beezy-ops/mod02-refit-results.json`, key `props_families` / `nba:pra`; harness `scripts/mod02_refit_grade.py`,
   spec line 559, mode `fixed_zero`). Fit window Nov 2-15, holdout Nov 16-24, holdout n = 580. I read the JSON directly. The candidate
   was c = 0.00 against the served blend (c = 0.06). Holdout log loss: candidate (= market) 0.691668, served blend 0.691332. Paired
   difference (candidate minus blend) +0.000336, SE 0.000581, z +0.58, so the blend was nominally better but nowhere near significant.
   Gate result `FAIL (no_loss_improvement, slope=0.347, ece=0.0950>0.0933)`. In plain words: the harness asked "does c = 0 beat the
   current blend?", the answer was "no", and that is why 0.06 survived. Not "0.06 earned its place". The code comment at
   `ev/daily_projections.py` line 239 says "pra c=0 failed" and the MOD-03 Phase 3 ruling calls the survival "an artifact of MOD-02's
   gate killing the demotion commit". I agree with that reading. Two more numbers from the same file (n = 1,571 across both windows,
   `replication_checks/A_audit_match/nba:pra`): blend LL 0.692579 vs market LL 0.692168, so over the whole window the blend is
   WORSE than the market by about 0.0004; by my arithmetic from the reported means, that makes the fit window worse by about 0.0008 and
   the holdout better by about 0.0003. Net: no demonstrated benefit either direction. The model alone has LL 0.7428 and slope -0.109.
5. MOD-36 clean rebuild (Dec 28 ruling, Q1 and Q2): the pregame-pool PRA candidate is BELOW BAR on B1 (+0.00061 +/- 0.00035,
   LB95 -0.00005 against the +0.0008 bar) and B3 (slope 0.631 against [0.88, 1.12]), and the earlier MOD-03e "combos beat the panel"
   headline is superseded. The ruling concludes PRA "has not earned c = 0.06 (or any non-zero weight)". I have not recomputed any
   MOD-36 figure: its PREREG/BUILD-REPORT/decision.tsv are off git (the ruling itself marks them REGISTRY-ATTESTED, OFF-GIT PENDING
   COMMIT), so those numbers are as the ruling states them.

Direction of all rulings, in date order, all consistent with c = 0: Nov 10 (PRA "permanently excluded", D3); Nov 15 PRD-04
(Tier 3 blocked); Nov 24 sota-models ruling ("Keep combo serving weight at c = 0.00 (eliminating PRA's lingering c = 0.06 upon
replacement)", `beezy-ops/argon-rulings/RUL-20261124-sota-models-verbatim.md` line 369); Dec 27 exact-strike addendum (combos at 0);
Dec 27 MOD-03 Phase 3 Q4 (retire to 0.00 now, amending "upon replacement"); Dec 28 MOD-36 Q2 (no non-zero weight earned). I found no
ruling or measurement that supports keeping a non-zero PRA weight.

## 4. Downstream readers of pra c (found by search, not memory)

Search terms run over the whole checkout (`git grep -n`): `BLEND_C_BY_SPORT_STAT`, `blend_c(`, `BLEND_C_TRAINED`,
`BLEND_PRIOR_PENDING`, `blend_p_over(`, `market_blend_prob`, `_unified_blend_c`, `p_over_blend`, `p_blend_side`, `blend_ev`, `p_served`,
`pBlend`, `"pra"` / `'pra'` (ev/, beezy-vip/, scripts/, tests/). Each hit below was opened and read.

### A. Direct readers of the weight

| Reader | Location | What it does with pra c | Effect of 0.00 |
|---|---|---|---|
| `blend_c()` | `ev/daily_projections.py:1195-1203` | table lookup | returns 0.00 |
| `blend_p_over()` | `ev/daily_projections.py:1212-1248` | uses it when `c` is None | blend equals market probability for PRA |
| board assembly | `ev/daily_projections.py:1996-1997` | stamps `p_over_blend`, `p_blend_side`, `blend_ev` (then `blend_ev_shrunk`, line ~2000-2005) on every NBA row | those four fields move for the 137 PRA rows |
| `prd04_officials.shadow_verdict` | `ev/prd04_officials.py:311, 319` | records `blend_c` and `blend_c_zero` in the shadow record; PRA is Tier 3 (blocked), docstring line 18 | shadow record shows `blend_c` 0.0 and `blend_c_zero` True; PRA stays blocked either way |
| `_unified_blend_c` / `market_blend_prob` | `mlb_core/risk/calibration.py:118-150` | default c for the RFQ pricer's `blend_true_prob` (`ev/kalshi_rfq_pricer.py:322-336`) | none today: Kalshi RFQ prop legs are built with `p_model_yes=None` (`ev/kalshi_rfq_props.py:140`), so `blend_true_prob` returns the market for PRA already. Becomes 0.00 if anyone ever passes a PRA model probability |
| Offline research scripts | `beezy-ops/nba05-work/fwd_analyze.py:74`, `hist_analyze.py:105` (`DP.blend_c("nba", stat)`) | read live c for replays | replays of PRA would use 0.00 |

### B. Readers of the fields the weight shapes (`p_over_blend`, `p_blend_side`, `blend_ev`, `blend_ev_shrunk`)

| Reader | Location | Does PRA reach it? | Effect of 0.00 |
|---|---|---|---|
| Frontend prop cards | `beezy-vip/lib/board-rows.ts:131` (`pBlend`), `beezy-vip/components/picks/prop-card.tsx:22,30` | Yes: PRA is a listed market (`beezy-vip/lib/sports.ts:114`, `pick-systems.ts:172`) | the "fair" price and "blend %" on PRA cards move toward the market (card shows market fair). No frontend code change needed |
| Tracked-picks ledger | `ev/model_picks.py:267-300` (`qualifies`), `374-390` (`kelly_pct_of`, `ledger_stake`) | PRA is NOT official-eligible (`PROPS_SIGNAL_ALLOWLIST`, line 101: nba = threes, rebounds only), but a PRA row that passes the base criteria is tier `tracked` and is Kelly-sized on `p_blend_side`. Tracked rows are still logged and settled | PRA tracked picks would size off the market probability, so they size to 0 units unless a price beats the no-vig market (zero-stake monitoring row, still graded). Live snapshot: 2 PRA rows with confluence and positive `blend_ev` (below) |
| Shadow Official gate | `ev/prd04_officials.py` (`prd04_blend`, line 165-177 returns the stamped blend for non-skater rows), `ev/prd04_openers.py:176,227` | PRA is Tier 3, blocked | stamped blend_ev changes by the same small amounts; verdict unchanged |
| Archive of all rows | `ev/all_rows_store.py:220` (`p_served` = `p_over_blend`) | Yes, every priced row is banked | rows banked after the deploy carry p_served equal to the market for PRA; rows before keep 0.06. Any grader that mixes both sees a regime change on the deploy date |
| Offline graders reading the archive | `mod04/score_clustera.py:81-90`, `scripts/mod03_combo_joint_grade.py:224` (reads `p_over_blend`; `COMBO_STATS` includes pra, line 35), `scripts/mod02_refit_grade.py:266,416-419` | Yes | a post-deploy MOD-03 or MOD-02 grade of PRA "served" is a market control by construction; segment by date. See the mod02 copy caveat below |
| Tweet drafter | `tweet_drafter.py:1679` (`ENGINE_FIELDS` includes `p_over_blend`) | Only if a PRA play is drafted | none material |
| Novig NBA executor | `ev/novig/nba_snapshot.py:47` (`STATS = ("threes", "rebounds")`) | No, PRA is excluded | none |

### C. Tests that pin the value (would fail on the change, so must be edited with it)

- `tests/test_argon_d3_d4_gates.py:59` (`assert nba["pra"] == 0.06`) and `:61` (the `("pra", 0.06)` pair in the `blend_c` loop)
- `tests/test_prd04_officials.py:65` (the tuple `(0.07, 0.14, 0.06, 0.06)` includes pra)
- `tests/test_mod02_blend_weights.py:14` (`assert blend_c("nba", "pra") == 0.06`)
- `tests/test_nba_props_hierarchical.py:330` (`assert dp.blend_c("nba", "pra") == 0.06 and ...`)

I could not run the suite here (no pytest in this Mac's python); the list above is by reading, and these four are the only test hits
for a pra 0.06 assertion.

### D. Stale copies and documentation (not live readers, listed so nothing is a surprise)

- `scripts/mod02_refit_grade.py:38-49` carries its OWN replica of the table ("replicated verbatim"), with pra 0.06. It is already out of
  sync with live (it still has sog 0.30 and blocks 0.00; live is 0.29 and 0.03), so it is frozen at the pre-Nov-24 table. Changing it is
  optional; leaving it means a rerun of its "Check B" recompute would not match served PRA rows banked after the change.
- `beezy-ops/pc-fit-package/scripts/blend_math.py:17`, `beezy-ops/pc-fit-package/build/AGY_SPEC.md:40`: package copies, already stale
  (points trained 0.175 vs live 0.43). Not touched by a cleanup.
- Comment block at `ev/daily_projections.py:217-241` narrates the pra history (0.12 to 0.02 to 0.06, "pra c=0 failed"). A cleanup
  should add a dated note rather than rewrite it.
- `CONTEXT.md:2175` still says "pra .02" (already wrong against the 0.06 live; a docs-only fix).
- `docs/solutions/conventions/nba-hierarchical-props-engine-unvalidated.md:40` mentions pra (0.12), stale.

## 5. Size of the effect on the live board (one snapshot, derived by me)

From the same Dec 28, 7:56 PM CT board, 76 PRA rows have a line and a blend. For each, I recomputed the c = 0 outcome: side
probability equals `p_mkt_side` (exact for (a, b) = (0, 1), which no clamp touches), and the price multiplier is backed out of the
board's own `blend_ev` and `p_blend_side` (decimal = (blend_ev + 1) / p_blend_side). Check on the method: for the one row below, c = 0
gives 0.0432 against the board's own `market_ev` of 0.0431.

- Change in PRA blended side probability: median 0.28 percentage points, max 2.36.
- Change in `blend_ev`: median 0.52 percentage points, max 4.51 (a large negative-EV row).
- Rows that cross 0 or the 3.5% Official floor when moving to c = 0: **0**.
- Rows with positive `blend_ev` and confluence, the only ones that could become tracked picks: LaMelo Ball over 34.5
  (`blend_ev` 0.0468 now, about 0.0432 at c = 0, `n_books` 8) and Rudy Gobert under 24.5 (0.0058 now, about 0.0048, `n_books` 9).
  Both stay positive, because their edge is line shopping against the consensus, not the model. PRA could not be Official in any case
  (not on the allowlist).

This is a single snapshot, not a history of picks; I did not query the paper ledger, so how many PRA tracked picks have been logged,
and their results, is UNPROVEN here.

## 6. Exactly what a cleanup to 0.00 changes

Minimum change set (files):

1. `ev/daily_projections.py`: line 244, `"pra": 0.06` to `"pra": 0.00`. Add a dated comment line to the provenance block (lines 217-241)
   citing the MOD-03 Phase 3 Q4 and MOD-36 Q2 rulings. No other constant changes. (`blend_c` falls back to the table value; 0.00 is a
   valid explicit entry, as for pr/pa/ra.)
2. The four test assertions in section C, 0.06 to 0.00 for pra only.
3. Optional, docs only: `CONTEXT.md:2175`; the frozen replica `scripts/mod02_refit_grade.py:41` if Luc wants it to match.

Deploy surface: the `daily-projections` Cloud Run job image (feeds image) must be rebuilt and the job re-pointed, per the CLAUDE.md
deploy rules (feeds image only via `gcloud builds submit --config=cloudbuild.yaml --substitutions=_IMAGE=<feeds image>`, never
`deploy/build_all_images.sh`; job via `deploy/setup_daily_projections_job.sh`). The main Cloud Run service imports the same module for
its fallback board path, so it would also carry the old 0.06 until `deploy/deploy_service.sh` runs; whether to deploy the service
immediately is Luc's call (the job-published board is what the frontend reads in steady state). The next :25 or :55 run after the job
update publishes the new board. No env flag is involved, no scheduler change, no migration.

Runtime changes after the deploy, and only these:
- PRA rows' `p_over_blend`, `p_blend_side`, `blend_ev`, `blend_ev_shrunk` equal the market-based values (section 5 sizes it).
- PRA prop-card "fair"/"blend" figures follow the market.
- Tracked PRA picks size off the market probability (mostly zero-stake monitoring rows).
- `p_served` in the all-rows archive changes for PRA from the deploy date forward (a date break for any PRA grader).
- Shadow records show `blend_c_zero` true for PRA.
Not changed: Official picks (PRA is not eligible), the board's `edge`, `confluence`, Beezy Score, `proj_*` projections, any other stat,
Novig executor (PRA not wired), Kalshi RFQ pricing (no PRA model input today), pr/pa/ra, the exact-strike/combos RFQ block.

Verification Luc or a worker can run after a cleanup: read `EVSweep/nba_props/projections_latest.json` and re-run the implied-c method in
section 2; expect pra 0.0000 across all rows (rows where p_model and p_mkt differ).

Rollback: restore 0.06 (or revert the commit) and redeploy; no data is lost, the archive simply carries two regimes by date.

## 7. Adjacent items noticed, not acted on

- NBA points is also at 0.06 and the same Dec 27 MOD-03 ruling (lines 115 and Q4 text) calls it a "lingering non-zero points weight"
  mismatched with MOD-02's LEVEL-ONLY label, "for the same hygiene cleanup pass". The MOD-02 grade has points c = 0 as the LEVEL-ONLY
  candidate (`fixed_zero_plus_ref`); the Nov 24 sota-models ruling line 213 says the same. A PRA-only cleanup leaves points at 0.06;
  Luc may want to decide both in one pass. The four test files above also pin points 0.06 (`test_argon_d3_d4_gates.py:58`,
  `test_mod02_blend_weights.py:13`, `test_prd04_officials.py:65`, `test_nba_props_hierarchical.py:330`).
- The MOD-36 ruling Q2 also asks for a leak-provenance check of MOD-17 (mod-ddtd-v1); out of scope here.

## 8. What I checked, and what I did not

Checked directly: the repo file at two commits (same blob), per-commit value history, the MOD-02 JSON, the nba_engine_vs_market
tables, every cited ruling line, every reader listed (opened and read), deploy scripts for env overrides, and the live board object
(read-only GCS read, one file, no credential or secret touched; the board file itself was kept in the session scratch area and is not
committed).

Not checked: the Cloud Run job or image digest (inferred from output instead); the web service fallback image; the paper-ledger
contents; the -26.5% PRA forward ROI and the MOD-36 numbers (quoted from rulings, source artifacts off git or not located); the origin
of "pra .06 walk-forward" beyond the Argon direction text; test execution (pytest unavailable on this Mac's python).
