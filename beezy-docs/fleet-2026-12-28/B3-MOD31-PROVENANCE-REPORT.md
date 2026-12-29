# B3: MOD-31 serving-table provenance audit (NHL assists weights 0.22 / 0.06 / 0.34)

Date: Dec 28, 2026. Worker: Claude Sonnet 5.5 (fleet item B3). Branch: beezy-ops/sonnet-fleet-b3-mod31-provenance.
Base: origin/beezy-ops/reference-docs-2026-12-27 at 30553be0 (the fetch worked). Code under audit is identical to origin/main at 6f90a2cc for every file cited (merge-base of the two is 6f90a2cc; the docs branch only adds documents).
Scope held: documents only. No weight, flag, wiring, or registry row was changed. Nothing was deployed, merged, or contacted.

## 0. Flags first (things that differ from the item's premise or that you must not miss)

1. **The three numbers are not one number measured three ways. They belong to three different probability models, fit on three different data sets.**
   - 0.22 is the blend weight of the MOD-31 / NHL-12 assists model (expected ice time times a shrunk trailing assist rate, Negative Binomial, Beta-calibrated). It exists only inside the MOD-31 lane folder. No code that serves anything reads it.
   - 0.06 is the weight the served board applies to its own board-engine (hierarchical_v1) NHL assists probability.
   - 0.34 is the weight the served board applies to the NHL trained (XGBoost) assists model, on rows tagged nhl_model == "trained_v1".
2. **Label correction.** The item and the Dec 28 ruling call 0.34 "MOD-02 trained rows". Git does not support "MOD-02 origin". 0.34 was introduced on Nov 2, 2026 (ca394964, PR #166), 22 days before MOD-02 (PR #370, Nov 24). MOD-02 only tested a replacement for it, failed the gate, and left it at 0.34 (6d717ba7 touched the trained-points entry, not assists). "MOD-02 gate-held" is accurate; "MOD-02 trained rows" as an origin is not. Its true origin is the PR #70 trained-model study (docs/analysis/nhl_trained_serving_2026-11-01.md, line 42), shipped as servable models in PR #156.
3. **The 0.22 weight is on a different scale from the other two.** MOD-31 blends in probability space, p = (1-c)*cons + c*model (beezy-ops/mod-nhl-pts-v2/code/build.py:222-223). The serving table uses logit space, logit(p) = logit(mkt) + c*(logit(model) - logit(mkt)) (ev/daily_projections.py:1246, and the study regression mlb_core/odds/model_vs_market.py:8). I computed both forms for three example (market, model) pairs: the two forms land within about 0.003 of each other at the same c (e.g. market 0.40, model 0.50: 0.4220 linear vs 0.4216 logit at c = 0.22). So the scale difference is real but small; it is NOT what separates 0.22 from 0.06 and 0.34. The models and panels are. It still means 0.22 cannot be pasted into the table as if it were the same unit.
4. **Live deployed state is not on git.** The registry (MOD-01 row, "NHL_TRAINED_PROPS=1 on image ...prd04-shadow-20261116", and "1,156 trained + 530 hierarchical rows" on Nov 24) and deploy/setup_daily_projections_job.sh:76 say trained serving is ON. CONTEXT.md:4422 and :4555 (written Nov 2) say OFF and not flipped. The two disagree; the registry is newer and the deploy script's own comment (lines 70-75) states the flag was set on Nov 9. I could not read the running job. Treat "trained serving is live" as REGISTRY-STATED, NOT PROVEN from git. See section 5.
5. **Side finding (points, not assists).** The two hand-kept NHL trained weight tables disagree on points: ev/daily_projections.py:263 has points 0.43 (MOD-02), ev/prd04_officials.py:135 has points 0.175. Assists agrees (0.34 in both), so the assists answer is unaffected, but it shows the table is copied by hand in more than one place. Not acted on.

## 1. Answer in plain language

- **Lane of record for NHL assists on every served surface: the NHL trained skater models (nhl_trained_v1; code nhl/props/trained.py and nhl/props/serve_trained.py), blended at 0.34, falling back to the board engine (hierarchical_v1) at 0.06 only for players the trained scorer did not cover.** That is what the code reads.
- **MOD-31's assists model (0.22) is not on any serving surface.** A repo-wide search of every .py, .ts, .tsx, .sh, .yaml and .json outside its own folder found zero references to it (search terms: mod-nhl-pts, nhl_pts_v2, pts-v2, mod31, MOD-31). Its two git commits (536a6940, 2f7aa3a1, both Dec 3) add only files under beezy-ops/mod-nhl-pts-v1 and v2.
- **The Dec 28 NHL shadow cohort is NOT creditable to MOD-31.** The cohort is stamped only on rows with nhl_model == "trained_v1" (ev/daily_projections.py:334 and ev/model_picks.py:156). Those rows are priced by the trained XGBoost model, not by MOD-31's model. If its results are credited anywhere, they belong to the NHL trained skater lane at c = 0.34, and only after you confirm the live flag state and pull the ledger rows (both UNPROVEN here, section 5). MOD-02 is a recalibration gate, not a model, so the cohort is not MOD-02's either. MOD-04 cluster (c) NHL assists is a separate shadow path that never touches the board or the cohort.
- No decision is needed from this audit to keep things safe: nothing wires MOD-31, so nothing can cross-credit today. The decision needed from you: name the trained lane as the lane of record in the registry (the registry has no row that owns "nhl_trained_v1 serving"; MOD-01 comes closest) before any later attempt to wire MOD-31.

## 2. Surface-by-surface table

"Reads" is the lane that actually produces the probability. "Weight" is the value the code carries (confirmed by running the code, see section 4).

| # | Surface | Lane it reads | Weight on NHL assists | Where the value is set (file:line) | Status |
|---|---|---|---|---|---|
| S1 | Served board, trained rows (p_over_blend, p_blend_side, blend_ev) | nhl_trained_v1 (XGBoost count model, nhl/props/trained.py) | 0.34 | ev/daily_projections.py:263 (BLEND_C_TRAINED), selected at :1195-1200 (blend_c with trained=True), called at :1996 with trained = (nhl_model == "trained_v1") | Traced. Live only if NHL_TRAINED_PROPS is on (:178-181); live state UNPROVEN |
| S2 | Served board, non-trained NHL rows (no trained prediction for the player-game, or flag off) | hierarchical_v1 board engine (nhl.props.hierarchical) | 0.06 | ev/daily_projections.py:243-247 (BLEND_C_BY_SPORT_STAT["nhl"]["assists"]), selected at :1202-1203 | Traced |
| S3 | NHL trained-skater shadow cohort (goals + assists, exchange or soft-book hold < 4.5%) | nhl_trained_v1 only | 0.34 (the cohort row's p_blend is the S1 value) | Cohort gate: ev/daily_projections.py:327-346, ev/model_picks.py:156. Judge constants (2026-12-28 or n=150, ROI >= +2.0%, CLV >= +1.5%): ev/model_picks.py:122-125 | Traced. No code consumes the judge constants (grep shows definitions only); the judging pass is manual, UNPROVEN who runs it |
| S4 | Tracked-picks ledger (ev/model_picks.py, PROPS paper rows) | Whatever the board row's engine was; stores engine and p_blend in notes | Inherits S1 or S2 | ev/model_picks.py:421 ("engine"), :423 ("p_blend"), :424 ("shadow_cohort") | Traced. Assists is not official-eligible (NHL_TRAINED_SIGNAL is saves only, ev/model_picks.py:109), so assists rows are tracked-only |
| S5 | PRD-04 officials shadow pass (ev/prd04_officials.py) | nhl_trained_v1 skater rows (is_trained_skater) | 0.34 | ev/prd04_officials.py:135 (TRAINED_SKATER_WEIGHTS), used at :179; recorded blend_c at :311 via DP.blend_c | Traced. Shadow, behind PRD04_SHADOW (:106-110, default OFF per its docstring) |
| S6 | mlb_core.risk.calibration.market_blend_prob default weight | None (a helper; it receives whatever p_model the caller passes) | 0.06 for ("nhl","assists"); it has no "trained" switch | mlb_core/risk/calibration.py:118-126 reads BLEND_C_BY_SPORT_STAT | Traced. Only caller found: ev/kalshi_rfq_pricer.py:334. Kalshi RFQ prop legs are built with p_model_yes=None (ev/kalshi_rfq_props.py:140), so blend_true_prob returns the consensus and the 0.06 is inert for NHL assists legs. Other kalshi_rfq leg builders not all read (ev/kalshi_game_legs.py is game markets). Inert per the one prop builder checked |
| S7 | MOD-04 cluster (c) NHL assists shadow (assist-split model, engine label mod04_nhl_assists_split_shadow_v1) | mod04c assist-split heads (mod04c/nhl_assists.py) | 0.34 default in board mode; 0.0 in games mode | scripts/mod04c_score_shadow.py:432 (0.34), :435 (0.0); help text :423. Writes only to EVSweep/mod04c/shadow/, never the board (mod04c/README.md, "NO serving weights change") | Traced. Shadow only. NOTE: this 0.34 is a copy of the trained lane's weight applied to a different model |
| S8 | MOD-31 assists split (the 0.22 lane) | MOD-31 / NHL-12 assists model (beezy-ops/mod-nhl-pts-v2) | 0.22 offline c*; 0.00 live | beezy-ops/mod-nhl-pts-v2/outputs/metrics.json:66 (c_star 0.22) and :306 (v1 reference); computed at beezy-ops/mod-nhl-pts-v2/code/build.py:220-238 (51-point grid 0..1 step 0.02, B = 300), applied at :316-321 | Traced. Reached by no serving code |
| S9 | Offline copies of the tables | mirrors of S1/S2 | 0.06 / 0.34 | scripts/mod02_refit_grade.py:38-50 (own copies; 0.34 at :50), beezy-ops/pc-fit-package/scripts/blend_math.py:17-23 (0.06 and 0.34, points 0.175) | Traced, offline harness only, not serving |
| S10 | Frontend and bots (beezy-vip/lib/board-rows.ts, tweet_drafter.py) | Whatever the board row says | None (pass-through of p_blend_side / p_over_blend; no weight constants) | beezy-vip/lib/board-rows.ts:131; tweet_drafter.py:1679 | Traced, no weight carried |
| S11 | Deployed desk state (running daily-projections job, its env, its image, the ledger rows actually written) | unknown from git | unknown | deploy/setup_daily_projections_job.sh:76 defaults NHL_TRAINED_PROPS=1; registry MOD-01 row says ON | UNTRACED (off-git) |
| S12 | contest-app, discord-bot | not searched in depth: grep for p_blend / blend_c / shadow_cohort in contest-app and discord-bot returned no hits | none found | n/a | No weight found; not read line by line |

Tests that pin the live values (all 40 passed when I ran tests/test_mod02_blend_weights.py, test_props_signal_gates.py, test_prd04_slice3_trained.py, test_argon_d3_d4_gates.py with the repo venv): tests/test_mod02_blend_weights.py:12 and tests/test_props_signal_gates.py:60 assert blend_c("nhl","assists",trained=True) == 0.34; tests/test_prd04_slice3_trained.py:71 asserts blend_c == 0.34.

## 3. Where each weight comes from (git history, with shas)

Dates are commit dates from `git log`. PR numbers are from commit subjects or the merge commit.

**0.06 (board engine, S2)**
- eaf5110d (2026-11-01, PR #149): NHL hierarchical engine added.
- fafea3a2 (2026-11-01, PR #151): market harness; its study (docs/analysis/nhl_engine_vs_market_2026-11-01.md, assists row: n 68,763, c +0.06, t 2.7, ROI5 -3.8%) measured the hierarchical engine against BettingPros consensus.
- 686ab3ec (2026-11-02, PR #160): table changed NHL assists 0.12 to 0.06 ("measured blend c"). Verified in the diff of that commit. The value has not changed since (the later table commits 97c914bb, 6d717ba7, ff4335b8 left NHL assists at 0.06).
- Verdict: 0.06 is a measured logit-space coefficient for the hierarchical_v1 engine on BettingPros history. Not from MOD-31, MOD-02, or MOD-04.

**0.34 (trained rows, S1/S3/S5)**
- 12798aaa (2026-11-01, PR #156): servable trained NHL prop models, default OFF. The study behind the number is docs/analysis/nhl_trained_serving_2026-11-01.md:42 ("assists (xG) | 68,898 | 0.6245 / 0.6238 | +0.34 (6.9)", BettingPros 2022-10 to 2026-10, walk-forward refits).
- ca394964 (2026-11-02, PR #166): BLEND_C_TRAINED introduced with assists 0.34 (first appearance of the string, found with git log -S).
- 09f02241 (2026-11-15) then 3d696f75 (2026-11-18): ev/prd04_officials.py TRAINED_SKATER_WEIGHTS added, then reverted to the measured 0.34 after Round 3's invented values were withdrawn (RUL-20261118 per the code comment at ev/prd04_officials.py:135).
- 6d717ba7 (2026-11-24, MOD-02, PR #370): changed trained points .175 to .43, left assists at .34. The code comment at ev/daily_projections.py:261-262 says "assists keeps .34 (both an (a,b) map at fixed c and a c-grid refit to .37 FAILED the holdout gate)". The registry MOD-02 row agrees ("nhl assists both candidates" KILLED, values unchanged).
- Verdict: 0.34 is the PR #70 trained-model measurement, ratified by MOD-02's gate holding it. It is the weight for the nhl_trained_v1 lane.

**0.22 (MOD-31, S8)**
- 2f7aa3a1 (2026-12-03) adds beezy-ops/mod-nhl-pts-v1/BUILD-REPORT.md (line 33 and 135: assists panel c* = 0.22, P = 1.000, n = 43,346). 536a6940 (2026-12-03, OPS-30) adds beezy-ops/mod-nhl-pts-v2/ (code, metrics.json, fitted_params.json, kill_ledger_row.json, BUILD-REPORT.md).
- Panel: the devigged median-pair priced panel, Oct 2024 onward, n = 43,346 (beezy-ops/mod-nhl-pts-v2/outputs/metrics.json "panel" block; BUILD-REPORT.md line 10). Model: BUILD-REPORT.md line 14, "expected ice time times a shrunk trailing assist rate, Negative Binomial, out-of-fold Beta calibration", unchanged from v1. This is neither the trained XGBoost model nor the hierarchical engine.
- Neon ruling (beezy-docs/argon-rulings/2026-12-28-mod31-nhl-points-assists-v2-NEON-RULING.md, Q3) already states: MOD-31's 0.22 does not replace, inherit from, or authorize the 0.06 or 0.34, and the shadow cohort may not be credited to it without this audit. This audit finds the code agrees with that ruling.

## 4. What I actually checked

- Read ev/daily_projections.py:160-345, 1185-1260, 1770-1800, 1885-1905, 1970-2050; ev/model_picks.py:100-200, 296-325, 405-430; ev/prd04_officials.py:100-185, 300-320; mlb_core/risk/calibration.py:110-135; ev/kalshi_rfq_pricer.py:318-336; ev/kalshi_rfq_props.py:140; mod04c/README.md, scripts/mod04c_score_shadow.py:420-440; nhl/props/trained.py and serve_trained.py headers; deploy/setup_daily_projections_job.sh:60-80; beezy-ops/mod-nhl-pts-v2 build.py:1-30, 219-240, 310-322, metrics.json, BUILD-REPORT.md; the Neon ruling in full; registry rows MOD-31, MOD-02, MOD-01, MOD-04, NHL-12 (via cut/fold only).
- Ran the live functions with the repo venv (/Users/lmaynor/mlb-betting/.venv): blend_c("nhl","assists") = 0.06; blend_c("nhl","assists",trained=True) = 0.34; blend_c("nhl","points",trained=True) = 0.43; calibration._unified_blend_c("nhl","assists") = 0.06; prd04_officials.TRAINED_SKATER_WEIGHTS = {goals 0.37, assists 0.34, points 0.175}.
- git log -S searches for "assists": 0.34, BLEND_C_TRAINED, "assists": 0.06, NHL_SHADOW_JUDGE_DATE, TRAINED_SKATER_WEIGHTS, NHL_TRAINED_PROPS default; git show of 686ab3ec, ca394964, 6d717ba7 diffs.
- Repo-wide grep (py, ts, tsx, sh, yaml, json) for MOD-31 name variants and for assists next to 0.22 / 0.34 / 0.06.
- Computed linear vs logit blend values for three (market, model) pairs by hand-run Python (section 0 item 3).

## 5. UNPROVEN (git cannot show these)

1. Whether the running daily-projections job currently has NHL_TRAINED_PROPS on, and which image and bundle version it runs. The only evidence is documents (registry MOD-01, deploy script comment). CONTEXT.md contradicts them (Nov 2 text). To settle: `gcloud run jobs describe daily-projections` (env block) and the latest Models/nhl_props/latest.json, read-only, by you or a worker with cloud access.
2. Whether any shadow-cohort rows exist in the ledger, how many, and what dates. The cohort rows carry engine (nhl_trained_v1 expected) and shadow_cohort inside the pick notes (ev/model_picks.py:421-424), so they are attributable by that field, but the ledger is a database, not in git. To settle: query the PROPS ledger for notes.shadow_cohort not null and group by notes.engine.
3. Whether the Dec 28 cohort judging has been run, by whom, and on what definition of "control-adjusted ROI". The constants exist; no code consumes them.
4. Whether the board's trained-row fraction is large enough for the cohort to reach n = 150 (the registry says 1,156 trained rows on one Nov 24 slate across all stats; assists-only and hold < 4.5% counts are unknown).
5. Whether the Kalshi RFQ path ever carries a model probability for NHL assists (the one prop leg builder I read sets p_model_yes=None; I did not read every builder).
6. The MOD-31 off-git blanks the Neon ruling already lists (graded_rows.parquet, run.log, raw price panels); nothing in this audit depends on them, because MOD-31 reaches no serving code.

## 6. Definition of done check

- One lane of record named, with evidence: NHL trained skater models (nhl_trained_v1) at 0.34 for trained rows, board engine (hierarchical_v1) at 0.06 as fallback. Sections 1-3.
- Every serving surface listed with its weight, tied to file and line: section 2. Untraceable surfaces listed as UNTRACED (S11) or not read in depth (S12).
- Shadow cohort creditable to MOD-31: NO. The cohort gate requires nhl_model == "trained_v1" (ev/daily_projections.py:334, ev/model_picks.py:156), MOD-31's surface is not served, so MOD-31's probabilities cannot have generated cohort fires.
- No weight changed. Wiring decisions stay with you.
