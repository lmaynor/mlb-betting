# Full-Data Argon Review Packet: PR #209 and PR #210

## Gemini prompt (copy-ready)

```text
You are Argon, the approving reviewer and final technical decider for two pull requests in lmaynor/mlb-betting. Nothing merges without your approval. Do not defer to the packet author, a PR body, or Luc's prior choice where the implementation or the evidence does not support approval. This packet contains each PR body verbatim, each complete diff, and all three evidence appendices. Decide from that record. If evidence needed for a finding is absent, identify the missing evidence rather than inferring it.

For EACH PR, return exactly this structure:

PR #<number>: <title>
VERDICT: APPROVE or REQUEST CHANGES
MERGE PRECONDITIONS: State the conditions that must be satisfied before merge, or "None".
REQUIRED FIXES: Provide a numbered list. For each fix, name the file and the exact change required. Write "None" if there are no required fixes.
OPTIONAL NOTES: Mark every nonblocking note with "Optional:". Write "None" if there are no optional notes.
EVIDENCE BASIS: Cite the diff file or appendix section and table that support the verdict.

After both PR reviews, print exactly one line:
RECOMMENDED MERGE ORDER: <sequence and reason>

Known test baseline: 6 failures in tests/test_edge_cockpit.py are pre-existing and identical on unmodified main. Do not count them against either PR unless you identify a causal path from a diff to those failures.

Review charges for PR #209:
1. Evaluate the implementation. Determine whether CONFLUENCE_MIN_SCORE is applied only to the intended confluence path, whether the MLB validated path still requires 68, whether the displayed Beezy Score is unchanged, whether constants and comments are accurate, and whether the boundary and updated tests genuinely pin the behavior.
2. Independently evaluate the calibration evidence in Appendix A, including the original calibration and the 34 to 38 extension. Luc selected 40 after seeing that extension, but that selection is not an instruction to approve. Decide whether the evidence supports mechanism (a) at cut 40 as built. Assess the score distribution, sample sizes, settled records, marginal bands, the very small post-stack sample, and the stated rejection of mechanism (b). If the evidence supports another cut, another mechanism, or no change better than the PR as built, return REQUEST CHANGES and specify the exact data-supported alternative.
3. State any merge precondition created by the interaction with PR #210 or by post-merge heartbeat verification.

Review charges for PR #210:
1. Judge whether the hierarchical evidence standard justifies provisional admission of rec_yds and pass_tds. Scrutinize the log-score and Brier evidence, standard errors or z values, sample sizes, holdout confirmations, admission thresholds, and the fact that neither stat has a forward settled record in Appendix B.
2. Decide whether the hierarchical-only restriction is airtight in the code and tests. Inspect the actual engine matching semantics and every path by which a legacy engine row or another engine row could pass. Verify that rejected stats and engines remain rejected, NBA behavior is unchanged, and the trained NHL signal set remains intact. If any leak exists, specify the exact code and test fix required.
3. Judge the provisional label and revisit triggers. State whether they are concrete enough to remove either stat if its forward record turns negative.
4. Treat Appendix C as operating context for NHL trained serving. PR #210 does not flip the NHL_TRAINED_PROPS flag and does not admit board-engine NHL stats. Do not approve or reject PR #210 as if it made either change.

Merge preconditions must distinguish code changes required before merge from monitoring required after merge. Do not relabel post-merge monitoring as a reason to withhold approval unless the PR itself makes that monitoring a condition of safe rollout.
```

## Factual header

- Open pull requests verified live on Nov 9, 2026: PR #209 and PR #210 only.
- PR #209: branch fix/daily-play-score-gate; head e08ee975e49cea3ef56f8ae31724cbcf4a173d3b.
- PR #210: branch feat/nhl-nfl-signal-allowlist; head 25589c8d6dd0d50157e4d67901ea9240e17a4fd4.
- Base for both PRs: main at ec341e66d44f8ce78374c42180bfe5fc63088289; each merge base is the same commit.
- PR #206 status: merged on Nov 9, 2026 and verified live; it is not under review in this packet.
- NHL trained status: NHL_TRAINED_PROPS was flipped on Nov 9, 2026 and verified; 585 of 1,111 NHL board rows are now sourced from trained_v1.
- Standing trap: deploy/setup_daily_projections_job.sh uses --set-env-vars and will drop NHL_TRAINED_PROPS on a future run unless NHL_TRAINED_PROPS=1 is present in the script environment.

## PR #209: fix(daily-card): recalibrate confluence score gate 68 -> 40

Branch: fix/daily-play-score-gate  
Head: e08ee975e49cea3ef56f8ae31724cbcf4a173d3b  
Base and merge base: main at ec341e66d44f8ce78374c42180bfe5fc63088289  
URL: https://github.com/lmaynor/mlb-betting/pull/209

### PR body (verbatim)

## Diagnosis

The Nov 2-3 gate stack made the backend official tier the definition of a Daily Play, and its Tier-1 score gate (`beezy_score >= 68` in `ev/daily_card.py`) is structurally unreachable for prop rows: the score's edge input is `min(model_edge, market_ev)`, and `market_ev` (line-shopping value) is itself capped at 10% by the gate's own EV band. Measured outcome: exactly 1 official pick ever (Nov 2), and 0 officials Nov 4-9 against 450-696 tracked picks/day. The pipeline and candidate supply are healthy; qualification was zero.

## Calibration (Nov 4-9 archived boards, 12,481 rows; 145 rows pass every Tier-1 condition except the score gate)

Full write-up: `daily-play-calibration-2026-11-09` (workspace copy; conclusions summarized here).

Score distribution of otherwise-qualifying rows, current basis: min 18, median 42, p90 50, **max 63**. No row in six days reached 68.

Mechanism (a): lower the cut, current score basis (pre-stack = Tier-1/day, post-stack = officials/day after the allowlist + sharp + blend stack, unchanged):

| cut | Tier-1/day | officials/day | pre-stack settled record |
|---|---|---|---|
| 68 (current) | 0.00 | 0.00 | n/a |
| 45 | 7.83 | 1.17 | n=29, ROI -2.6% |
| 42 | 12.17 | 1.50 | n=49, ROI +7.6% |
| **40 (chosen)** | **15.17** | **2.00** | **n=62, WR 51.6%, ROI +7.0%** |
| 38 | 17.50 | 2.50 | n=74, ROI +2.2% |
| none | 24.17 | 4.00 | n=106, ROI -11.1% |

Post-stack settled record at 40: n=8, 6-2, ROI +61.1% (small sample, directional only).

Mechanism (b), recomputing the score on `model_edge` alone, was tested and rejected: its pre-stack settled record is negative at every cut (-5.7% to -27.2%, n=22-86), because it admits the winner's-curse rows the `min()` basis discounts, and it would change the displayed Beezy Score everywhere. Details in the calibration write-up.

## The change

One constant: `is_confluence_play` now uses `CONFLUENCE_MIN_SCORE = 40` (new named constant in `ev/daily_card.py`, with the calibration rationale in the comment). Two stale test pins updated (a score-65 confluence row now passes the score check; `test_model_picks` used score 50 as "below the floor", now 39), plus a new boundary test.

## Deliberately out of scope

- The PR #166 measured-signal allowlist: with the stack unchanged, every post-stack qualifier in the calibration window is NBA (NHL dies on saves-only/board-engine coverage and trained-models-off; NFL on hierarchical rush_yds coverage). Widening it is a coverage policy call, not part of this fix.
- The `blend_ev >= 0.025` floor and the sharp-book check: untouched.
- The MLB validated-systems gate keeps its own 68 cut (different row population), and the displayed Beezy Score and its tiers are unchanged. This change is props/confluence-scoped only.

## Tests

- `tests/test_daily_card.py`, `tests/test_model_picks.py`, `tests/test_beezy_score_port.py`, `tests/test_daily_projections.py`: 119 passed. New test pins the boundary (40 passes, 39 fails, 65 passes) and that MLB still requires 68 (67 fails).
- Wider adjacent sweep (all suites importing daily_card/model_picks): 231 passed, 6 failed in `tests/test_edge_cockpit.py` — identical 6 failures on unmodified main (NBA form parsing, unrelated).

## Post-merge verification

Watch the `model_picks` heartbeat (`ModelPicks/last_run.json`, per-sport official counts): expect officials to go from 0/day to roughly 2/day (NBA only until the allowlist question is decided). If officials print 0 for 2+ days while tracked volume is >100/day, the choke has moved, not cleared.

### Full diff (merge base to head, default context)

```diff
diff --git a/ev/daily_card.py b/ev/daily_card.py
index 3301393..cd9bd30 100644
--- a/ev/daily_card.py
+++ b/ev/daily_card.py
@@ -7,7 +7,9 @@ Official Card Gate (Tier 1):
       n_books >= 4 (thick reference consensus)
       0.030 <= market_ev <= 0.100 (sweet-spot EV; cuts out adverse selection traps > 10%)
       model_edge >= 0.015 (at least +1.5% model probability edge)
-      beezy_score >= 68
+      beezy_score >= 40 (CONFLUENCE_MIN_SCORE, calibrated 2026-11-09; the old 68 sat above the
+        observed maximum score of any otherwise-qualifying prop row -- see
+        docs/analysis write-up daily-play-calibration-2026-11-09)
   - MLB Validated Systems:
       validated is True (or validated system)
       0.030 <= edge <= 0.100
@@ -49,6 +51,13 @@ log = logging.getLogger("ev.daily_card")
 
 _CT = ZoneInfo("America/Chicago")
 
+# Score cut for the confluence (props) path of the Tier 1 gate. Calibrated 2026-11-09 on the
+# Nov 4-9 archived boards: otherwise-qualifying prop rows scored 18-63 (median 42), so the old
+# 68 admitted none of them; at 40 the would-have-qualified rows ran +7.0% flat ROI (n=62
+# settled) and the full official stack yields ~2 plays/day. The MLB validated-systems path
+# keeps its own 68 cut in is_mlb_validated_play -- its rows are a different population.
+CONFLUENCE_MIN_SCORE = 40
+
 OFFSHORE_BOOKS = {
     "bovada", "betfair", "pinnacle", "betonline", "betonlineag",
     "mybookie", "bookmakereu", "heritagesports", "lowvig",
@@ -132,7 +141,7 @@ def is_confluence_play(r: dict[str, Any]) -> bool:
         return False
 
     score = parse_beezy_score(r)
-    if score < 68:
+    if score < CONFLUENCE_MIN_SCORE:
         return False
 
     return True
@@ -195,7 +204,7 @@ def is_dislocation_fallback_play(r: dict[str, Any]) -> bool:
 def is_official_card_play(r: dict[str, Any], allow_dislocation: bool = False) -> bool:
     """
     Tier 1 gate: checks whether a row qualifies as an Official Card Play.
-    - NFL / NBA / NHL Projections: confluence=True, n_books>=4, 3%-10% EV, model_edge>=1.5%, score>=68.
+    - NFL / NBA / NHL Projections: confluence=True, n_books>=4, 3%-10% EV, model_edge>=1.5%, score>=40 (CONFLUENCE_MIN_SCORE).
     - MLB Bets: validated=True, 3%-10% edge, score>=68.
     - Pure Market Dislocations: only when allow_dislocation=True (slate has < 2 confluence plays).
     """
diff --git a/tests/test_daily_card.py b/tests/test_daily_card.py
index e41916b..f8bae6f 100644
--- a/tests/test_daily_card.py
+++ b/tests/test_daily_card.py
@@ -85,11 +85,24 @@ def test_official_card_gate_requires_confluence():
     row_thin_edge = _proj_row(model_edge=0.010)
     assert not is_official_card_play(row_thin_edge)
 
-    # beezy_score < 68 rejected
-    row_low_score = _proj_row(beezy_score=65)
+    # beezy_score below the calibrated confluence cut (40) rejected
+    row_low_score = _proj_row(beezy_score=39)
     assert not is_official_card_play(row_low_score)
 
 
+def test_official_card_gate_confluence_score_boundary():
+    # Calibrated 2026-11-09: the confluence (props) score cut is 40, not 68. On the
+    # Nov 4-9 archived boards, otherwise-qualifying prop rows scored 18-63 (median 42),
+    # so 68 admitted zero of them in six days; rows at >= 40 ran +7.0% flat ROI (n=62).
+    assert is_official_card_play(_proj_row(beezy_score=40))
+    assert is_official_card_play(_proj_row(beezy_score=65))
+    assert not is_official_card_play(_proj_row(beezy_score=39))
+
+    # The MLB validated-systems path keeps its own 68 cut: the recalibration is props-scoped.
+    assert not is_official_card_play(_mlb_row(beezy_score=67))
+    assert is_official_card_play(_mlb_row(beezy_score=68))
+
+
 def test_official_card_gate_rejects_unvalidated_game_engine_rows():
     # NBA/NHL game-line engine rows (system NBA_ML / NHL_TOTAL ...) are never Official Card plays unless validated
     assert is_official_card_play(_proj_row())
diff --git a/tests/test_model_picks.py b/tests/test_model_picks.py
index b4c4a40..ba9ce4b 100644
--- a/tests/test_model_picks.py
+++ b/tests/test_model_picks.py
@@ -37,7 +37,7 @@ def test_rejections(kw):
 
 def test_official_tier_needs_the_cards_own_gate():
     assert MP.qualifies(row()) == "official"                       # ev 8.65%, model edge 5%, 6 books, score 72
-    assert MP.qualifies(row(beezy_score=50)) == "tracked"          # below the card's score floor
+    assert MP.qualifies(row(beezy_score=39)) == "tracked"          # below the card's score floor (40 since the 2026-11-09 calibration)
     assert MP.qualifies(row(n_books=3)) == "tracked"               # below the card's 4-book floor
 
 
@@ -48,7 +48,7 @@ def test_official_tier_also_needs_the_market_anchored_blend_to_clear_the_bar():
     r = row()
     r.pop("blend_ev")
     assert MP.qualifies(r) == "tracked"
-    assert MP.qualifies(row(blend_ev=0.5, beezy_score=50)) == "tracked"      # the card's own gate still applies first
+    assert MP.qualifies(row(blend_ev=0.5, beezy_score=39)) == "tracked"      # the card's own gate still applies first
 
 
 def test_under_side_uses_the_under_quote():
```

## PR #210: feat(model_picks): admit hierarchical rec_yds + pass_tds to the signal allowlist (provisional)

Branch: feat/nhl-nfl-signal-allowlist  
Head: 25589c8d6dd0d50157e4d67901ea9240e17a4fd4  
Base and merge base: main at ec341e66d44f8ce78374c42180bfe5fc63088289  
URL: https://github.com/lmaynor/mlb-betting/pull/210

### PR body (verbatim)

## Why

Luc, 2026-11-09: "we should be doing NHL and NFL." Since #166, every post-stack Daily Play qualifier has been NBA: the measured-signal allowlist (`ev/model_picks.py`) admits only NBA {threes, rebounds, assists}, NHL {saves} on the board engine, and NFL {rush_yds} on the hierarchical engine. This PR widens NFL coverage on measured evidence, reports honestly that the forward data admits **no** new board-engine NHL stat, and scopes the real NHL lever (the trained-models deploy flag) as a recommendation. It does **not** flip any production flag.

Measurement: funnel = `qualifies()` official path minus the allowlist, PR #209 score basis of 40, replayed over archived boards Oct 27 – Nov 9, 2026; verified row-for-row against the repo code on the Nov 7 NHL board (13 survivors, same stat split).

## The change (one line of policy)

`NFL_HIER_SIGNAL`: `{rush_yds}` -> `{rush_yds, rec_yds, pass_tds}` — hierarchical engine only; the `"hierarchical" in engine` check is unchanged. Plus the evidence comment above it, and tests. NBA untouched. NHL code untouched (see below for why).

## Measurement: what earned it, what did not

Forward window: NHL 14 board days, NFL 6 board days. Settled = joined to the public ledger by `row_key`, flat 1u at logged odds (public API exposes only `kelly_triggered` rows, so settled samples are the joinable subset).

**Included (provisional):**

| stat | source | forward candidates | forward settled | repo evidence |
|---|---|---|---|---|
| NFL rec_yds | hierarchical | 2 | 0 | d_logscore +0.1766 (se 0.0129), Brier z 2.31 at real lines, n=3,329; holdout confirm +0.1709 (n=658) |
| NFL pass_tds | hierarchical | 1 | 0 | d_logscore +0.0237 (se 0.0067, z ~3.5), Brier z 2.73 at real lines, n=1,075; confirm +0.026 (n=208) |

There is no forward record for these two yet — the live data cannot support a verdict either way. Inclusion rests on the hierarchical engine's own evidence gate (`nfl/props/hierarchical_allowlist.json`: log-score z >= 2.81 and Brier z >= 1.65 at real book lines, better in the required seasons, holdout-confirmed), the same rule that decides which stats the engine may price at all and that admitted rush_yds. Both are labelled PROVISIONAL in the code comment: if the forward record turns, they come back out.

**Excluded, with numbers:**

| stat | source | candidates | settled | record | why |
|---|---|---|---|---|---|
| NHL points | board | 11 | 5 | 4–1, ROI +22.4%, avg CLV −0.87% | study blend c +0.03, under the c >= 0.08 bar; 5 settled bets with negative CLV cannot overturn the study |
| NHL sog | board | 15 | 11 | 1–10, ROI −77.4% | largest forward sample here, decisively negative; never measured on real lines |
| NHL assists | board | 4 | 2 | 0–2, ROI −100%, CLV −4.73% | study c +0.06, also under the bar |
| NHL goals | board | 0 | 0 | — | study c +0.03; zero funnel candidates in 14 days |
| NHL blocked_shots / pp_points | board | 0 | 0 | — | unmeasured |
| NFL interceptions / receptions | legacy engine | 2 / 1 | 0 | — | unmeasured, and not the engine the evidence was measured on |
| NFL rush_yds | hierarchical | 0 | 0 | — | already eligible; produced zero funnel candidates in the window |

## NHL: the lever is a deploy flag, not this code

NHL skater eligibility for the trained models **already exists** (`NHL_TRAINED_SIGNAL`: goals / assists / points / saves, on the Nov 1 walk-forward: c +0.37 t 5.8, +0.34 t 6.9, +0.175 t 3.5, saves +0.75 t 7.3 — "information, not money"; the blend_ev gate still applies). Zero trained rows appear on any board because `NHL_TRAINED_PROPS` is off. It was left off on 2026-11-02 because four preconditions in `docs/analysis/nhl_trained_serving_2026-11-01.md` could not be confirmed that day. Status now: the score jobs have been scheduled 3x daily since Nov 2 (~21 runs), the first Sunday retrain fell on Nov 8, and the paper tracker has snapshotted since Nov 2 — but run cleanliness, the retrain, and a first read of the paper report are operator checks in Cloud Console / GCS that cannot be verified from the review environment.

**Recommendation (not done here):** verify preconditions 1, 2 and 4, then `gcloud run jobs update daily-projections --region=us-central1 --update-env-vars NHL_TRAINED_PROPS=1`, and pass `NHL_TRAINED_PROPS=1` on every future `setup_daily_projections_job.sh` run (its `--set-env-vars` full replace silently drops a flag set only via `--update-env-vars`). Revert = remove the variable. On the Nov 1 test run, 176 of 454 board rows (39%) were served from the trained models, so this flag, not any allowlist edit, is what creates NHL skater volume.

## Interaction with PR #209

Independent: branched from current `main` (`ec341e6`), touches none of #209's code. The measurement used #209's score basis (cut 40) so the numbers describe the funnel as it will exist once both land. Estimated officials/day with both merged: NBA ~2.0 (per #209's calibration), NFL ~0.5 per NFL board day (3 eligible candidates / 6 board days), NHL ~0.07/day from board saves, plus trained-model volume that **cannot be measured** until the flag flips (no trained rows exist to replay).

## Tests

- `tests/test_model_picks.py`: new `test_measured_signal_allowlist_by_sport_stat_and_engine` (every admitted stat/engine passes the allowlist step; every rejected one still fails; NBA unchanged; trained NHL set intact) and `test_nfl_hierarchical_rec_yds_and_pass_tds_can_be_official` (qualifies-level: official on hierarchical, tracked on legacy, NHL board points still tracked).
- `tests/test_props_signal_gates.py`: the test that pinned "only rush_yds" updated to the new evidence-gated set, same engine restriction.
- Results: targeted (model_picks, daily_card, props_signal_gates) **64 passed**. Adjacent suites importing the gate (daily_projections, beezy_score_port, game_models_real_shapes, nba_props_hierarchical, nfl_sim, deploy_scripts_iam): **257 passed**, plus 6 failures in `test_edge_cockpit.py` that fail identically on unmodified `main` (NBA form parsing, unrelated; verified by running that suite on a clean stash).

## Post-merge verification

Watch the `model_picks` heartbeat (`ModelPicks/last_run.json`, already written per run): per-sport official counts should show NFL officials appearing on game days (~0.5/board day expected) with NBA unchanged at ~2/day once #209 is also in. NHL officials stay saves-only until the trained flag decision above. If NFL officials run materially above the estimate, or the settled forward record on rec_yds / pass_tds turns negative over the first few dozen, the provisional admission gets revisited.

### Full diff (merge base to head, default context)

```diff
diff --git a/ev/model_picks.py b/ev/model_picks.py
index 6a57416..9c86d51 100644
--- a/ev/model_picks.py
+++ b/ev/model_picks.py
@@ -70,14 +70,20 @@ OFFICIAL_MIN_BLEND_EV = 0.025
 #   NBA threes +0.19 (t 8.4), rebounds +0.13 (t 9.4), assists +0.09 (t 5.7)      nba_engine_vs_market_2026-11-01.md, `ship_noabs`
 #   NHL saves  +0.48 pooled on the board engine (-0.23 / +0.84 / +0.19 by season: regime-dependent)   nhl_engine_vs_market_2026-11-01.md
 #   NFL rush_yds +0.25 (t 2.9) -- measured on the HIERARCHICAL engine only, so only rows that engine priced
+#   NFL rec_yds / pass_tds (2026-11-09, PROVISIONAL): no forward Daily Play record yet (3 funnel candidates, 0 publicly settled in the
+# Oct 27-Nov 9 replay, docs in the PR / nhl-nfl-allowlist-measurement-2026-11-09); admitted on the hierarchical engine's own evidence
+# gate (nfl/props/hierarchical_allowlist.json: log-score and Brier gains at real book lines, holdout-confirmed -- rec_yds d_logscore
+# +0.1766, n=3,329; pass_tds +0.0237, n=1,075), the same rule that gated the engine's pricing and admitted rush_yds. Legacy-engine
+# NFL rows stay excluded whatever the stat.
 # EXCLUDED on evidence: NBA points +0.02 / pra +0.02 (forward audit -9.5% / -26.5%), NHL goals +0.03 / assists +0.06 / points +0.03 on the
-# board engine. NOT measured at all (no real lines to test them on): NBA pr / pa / ra / steals / blocks, NHL sog / blocked_shots on the
-# board engine, every other NFL stat -- unmeasured is not allowed, whatever a prior says.
+# board engine (the Oct 27-Nov 9 forward replay agrees: board points 4-1 on n=5 settled with negative CLV cannot overturn the study;
+# board sog 1-10, -77.4% ROI, the largest forward sample). NOT measured at all (no real lines to test them on): NBA pr / pa / ra /
+# steals / blocks, NHL sog / blocked_shots on the board engine, every other NFL stat -- unmeasured is not allowed, whatever a prior says.
 PROPS_SIGNAL_ALLOWLIST = {
     "nba": frozenset({"threes", "rebounds", "assists"}),
     "nhl": frozenset({"saves"}),
 }
-NFL_HIER_SIGNAL = frozenset({"rush_yds"})
+NFL_HIER_SIGNAL = frozenset({"rush_yds", "rec_yds", "pass_tds"})
 # NHL rows served from the TRAINED models (NHL_TRAINED_PROPS on): measured c goals +0.37, assists +0.34, points +0.175, saves +0.75
 # (docs/analysis/nhl_trained_serving_2026-11-01.md). Information, not money -- the blend_ev gate still has to clear.
 NHL_TRAINED_SIGNAL = frozenset({"goals", "assists", "points", "saves"})
diff --git a/tests/test_model_picks.py b/tests/test_model_picks.py
index b4c4a40..551e3fb 100644
--- a/tests/test_model_picks.py
+++ b/tests/test_model_picks.py
@@ -51,6 +51,38 @@ def test_official_tier_also_needs_the_market_anchored_blend_to_clear_the_bar():
     assert MP.qualifies(row(blend_ev=0.5, beezy_score=50)) == "tracked"      # the card's own gate still applies first
 
 
+def test_measured_signal_allowlist_by_sport_stat_and_engine():
+    sig = MP.has_measured_signal
+    # NBA: unchanged by the 2026-11-09 NHL/NFL expansion
+    assert sig(row())                                                   # rebounds, board engine
+    assert sig(row(stat="threes")) and sig(row(stat="assists"))
+    assert not sig(row(stat="points")) and not sig(row(stat="pra"))
+    # NHL board engine: saves only; the forward replay kept every skater stat out
+    assert sig(row(sport="nhl", stat="saves"))
+    for stat in ("goals", "assists", "points", "sog", "blocked_shots", "pp_points"):
+        assert not sig(row(sport="nhl", stat=stat)), stat
+    # NHL trained rows: the trained allowlist applies (behind NHL_TRAINED_PROPS in production)
+    for stat in ("goals", "assists", "points", "saves"):
+        assert sig(row(sport="nhl", stat=stat, nhl_model="trained_v1")), stat
+    assert not sig(row(sport="nhl", stat="sog", nhl_model="trained_v1"))
+    # NFL: the hierarchical engine's evidence-gated stats, that engine only
+    for stat in ("rush_yds", "rec_yds", "pass_tds"):
+        assert sig(row(sport="nfl", stat=stat, engine="hierarchical_v1")), stat
+        assert not sig(row(sport="nfl", stat=stat, engine="empirical_ewm_v2")), stat
+    # NFL stats outside the hierarchical evidence gate stay out on either engine
+    for stat in ("pass_yds", "receptions", "interceptions", "anytime_td"):
+        assert not sig(row(sport="nfl", stat=stat, engine="hierarchical_v1")), stat
+
+
+def test_nfl_hierarchical_rec_yds_and_pass_tds_can_be_official():
+    assert MP.qualifies(row(sport="nfl", stat="rec_yds", engine="hierarchical_v1", line=62.5)) == "official"
+    assert MP.qualifies(row(sport="nfl", stat="pass_tds", engine="hierarchical_v1", line=1.5)) == "official"
+    # the same stats priced by the legacy engine are tracked only
+    assert MP.qualifies(row(sport="nfl", stat="rec_yds", engine="empirical_ewm_v2", line=62.5)) == "tracked"
+    # and an NHL board-engine points row is still tracked only after the expansion
+    assert MP.qualifies(row(sport="nhl", stat="points", line=0.5)) == "tracked"
+
+
 def test_under_side_uses_the_under_quote():
     p = MP.to_pick(row(side="under", best_under_odds=-110, best_under_book="betmgm"))
     assert (p["side"], p["book"], p["american"]) == ("under", "betmgm", -110)
diff --git a/tests/test_props_signal_gates.py b/tests/test_props_signal_gates.py
index 367f9ec..b6f8151 100644
--- a/tests/test_props_signal_gates.py
+++ b/tests/test_props_signal_gates.py
@@ -116,10 +116,13 @@ def test_nhl_rows_served_from_the_trained_models_carry_the_measured_trained_sign
     assert MP.qualifies(row(sport="nhl", stat="sog", nhl_model="trained_v1")) == "tracked"
 
 
-def test_nfl_only_rush_yds_priced_by_the_hierarchical_engine_counts():
-    assert MP.qualifies(row(sport="nfl", stat="rush_yds", engine="empirical_ewm_v2+hierarchical_v1")) == "official"
-    assert MP.qualifies(row(sport="nfl", stat="rush_yds", engine="empirical_ewm_v2")) == "tracked"       # c was not measured on it
-    for stat in ("pass_yds", "rec_yds", "pass_tds", "anytime_td", "receptions", "pass_attempts"):
+def test_nfl_only_the_hierarchical_evidence_gated_stats_priced_by_that_engine_count():
+    # 2026-11-09: rec_yds / pass_tds admitted (provisional) on the hierarchical engine's own evidence gate
+    # (nfl/props/hierarchical_allowlist.json) -- the stats that engine is allowed to price, priced by it.
+    for stat in ("rush_yds", "rec_yds", "pass_tds"):
+        assert MP.qualifies(row(sport="nfl", stat=stat, engine="empirical_ewm_v2+hierarchical_v1")) == "official", stat
+        assert MP.qualifies(row(sport="nfl", stat=stat, engine="empirical_ewm_v2")) == "tracked", stat   # not measured on the legacy engine
+    for stat in ("pass_yds", "anytime_td", "receptions", "pass_attempts"):
         assert MP.qualifies(row(sport="nfl", stat=stat, engine="empirical_ewm_v2+hierarchical_v1")) == "tracked", stat
```

## Appendix A: Daily Play calibration

# Daily Play score-gate calibration — 2026-11-09

## Question

The Tier-1 Daily Play gate (`ev/daily_card.py`) requires `beezy_score >= 68`. Since the
Nov 2–3 gate stack landed, exactly one official pick has ever passed (Nov 2), and
Nov 4–9 produced 0 officials against 450–696 tracked picks/day. Which change to the
score gate restores a sane Daily Play volume: (a) lower the cut on the current score
basis, or (b) recompute the score on `model_edge` alone instead of
`min(model_edge, market_ev)`?

## Method

- Dataset: archived boards (`/api/projections?sport=&date=`, full boards incl.
  per-market refetch where the 1,200-row cap truncated), Nov 4–9, 2026:
  12,481 rows (NBA 6,180, NHL 5,117, NFL 1,184; NFL boards exist only on game days,
  3 of the 6 days).
- Candidate set: rows passing every Tier-1 condition except the score gate, plus the
  `ev/model_picks.qualifies()` preconditions (has_line, side, confluence, not
  edge-capped, best book not offshore/DFS). 145 candidates (24.2/day): NBA 63, NHL 73, NFL 9.
- Post-stack = candidates that also pass the rest of the existing stack unchanged:
  PR #166 measured-signal allowlist, sharp-book check, `blend_ev >= 0.025`.
  Stack attrition with no score gate at all: 145 → allowlist 35 → sharp 24 → blend 24
  (the blend floor removed nothing further in this window). Ceiling with the score
  gate deleted entirely: 4.0 officials/day.
- Settled record: candidates joined to the ledger via the public `/api/picks`
  (PROPS, `row_key` from pick notes); 140 of 145 joined. ROI is flat 1u at logged
  odds (win pays the price, loss −1, void/pending excluded).

## Score distribution of otherwise-qualifying rows

| basis | min | p25 | median | p75 | p90 | p95 | max |
|---|---|---|---|---|---|---|---|
| current: `min(model_edge, market_ev)` | 18 | 37 | 42 | 45 | 50 | 54 | **63** |
| model-edge only | 18 | 39 | 51 | 65 | 79 | 82 | 89 |

No row in six days reached 68 on the current basis. The cut sits above the observed
maximum of the population it gates.

## Mechanism (a): lower the cut, current score basis

| cut | Tier-1/day (pre-stack) | officials/day (post-stack) | pre-stack settled record | post-stack settled record |
|---|---|---|---|---|
| 68 (current) | 0.00 | 0.00 | — | — |
| 60 | 0.67 | 0.00 | n=3, ROI +39.3% | — |
| 55 | 1.17 | 0.17 | n=4, ROI +4.5% | n=0 settled |
| 52 | 2.00 | 0.17 | n=6, ROI −5.3% | n=0 settled |
| 50 | 2.83 | 0.17 | n=10, ROI −25.5% | n=0 settled |
| 48 | 3.83 | 0.17 | n=13, ROI −23.9% | n=0 settled |
| 45 | 7.83 | 1.17 | n=29, WR 48.3%, ROI −2.6% | n=4, 3–1, ROI +56.6% |
| **42** | **12.17** | **1.50** | **n=49, WR 53.1%, ROI +7.6%** | **n=6, 4–2, ROI +34.2%** |
| **40** | **15.17** | **2.00** | **n=62, WR 51.6%, ROI +7.0%** | **n=8, 6–2, ROI +61.1%** |
| 38 | 17.50 | 2.50 | n=74, WR 48.6%, ROI +2.2% | n=11, 7–4, ROI +37.2% |
| none (0) | 24.17 | 4.00 | n=106, WR 41.5%, ROI −11.1% | n=17, 8–9, ROI +2.8% |

## Mechanism (b): score recomputed on `model_edge` alone

| cut | Tier-1/day (pre-stack) | officials/day (post-stack) | pre-stack settled record | post-stack settled record |
|---|---|---|---|---|
| 68 | 5.83 | 0.50 | n=22, ROI −22.1% | n=1 |
| 60 | 7.50 | 0.67 | n=30, ROI −27.2% | n=2 |
| 55 | 10.33 | 1.00 | n=40, ROI −16.3% | n=2 |
| 50 | 12.83 | 1.50 | n=51, ROI −22.5% | n=5, ROI −9.2% |
| 48 | 14.17 | 1.67 | n=58, ROI −17.7% | n=6, ROI +5.5% |
| 45 | 15.50 | 2.00 | n=63, ROI −14.2% | n=8, ROI +32.8% |
| 42 | 17.00 | 2.00 | n=72, ROI −5.7% | n=8, ROI +32.8% |
| 40 | 18.00 | 2.33 | n=76, ROI −7.6% | n=9, ROI +43.2% |
| 38 | 19.83 | 2.83 | n=86, ROI −7.6% | n=12, ROI +25.8% |

## Reading

- The current-basis score sorts realized value where it matters: the full candidate
  pool returns −11.1% (n=106), and the 38–45 band turns positive on the largest
  samples available (+2.2% to +7.6%, n=49–74). Above 45 the samples shrink to noise
  and the record degrades; at 48–52 it is outright negative.
- The model-edge basis does not sort value at any cut: its pre-stack record is
  negative everywhere (−5.7% to −27.2%, n=22–86). It admits exactly the
  winner's-curse rows the `min()` basis was designed to discount: big model-vs-market
  gaps the market does not corroborate. Its fine-looking post-stack samples are
  n ≤ 12 and are the allowlist/blend stack doing the work, not the score.
- Mechanism (b) also has the larger blast radius: `score_inputs` feeds the stamped
  `beezy_score` displayed on every board and used by the alerts and free-play
  pickers. Mechanism (a) changes one constant in one gate function.
- Post-stack settled samples are tiny everywhere (n ≤ 11) and are directional only.
  The pre-stack samples carry the actual signal, and they point the same way at
  40 and 42.

## Recommendation

**Mechanism (a), cut 68 → 40, in `is_confluence_play` only** (the props/confluence
path). Expected effect on this window: 15.2 Tier-1 rows/day, **2.0 officials/day**
post-stack (vs 0.0 today; the no-gate ceiling is 4.0). Cut 42 is the conservative
alternative (1.5 officials/day, marginally better pre-stack ROI on a smaller
sample); 40 is chosen because its pre-stack evidence base is the largest of the
positive cuts (n=62) and 2/day is the low end of a sane Daily Play card. The MLB
validated-systems gate keeps its 68 cut; the displayed Beezy Score and its tiers
are untouched.

## What this does NOT fix

- The PR #166 allowlist's structural exclusion: with the stack unchanged, every
  post-stack qualifier in this window is NBA. NHL candidates (73) die on
  saves-only/board-engine coverage and trained-models-off; NFL candidates (9) die
  on hierarchical rush_yds coverage. Widening that is a coverage policy decision
  for Luc, deliberately out of scope here.
- The blend floor and sharp check are untouched. In this window the blend floor
  removed nothing after the sharp check; the allowlist and sharp check are the
  binding post-score constraints (35 and 24 survivors of 145).

## Caveats

- Archived boards are each day's last pre-game state; the `mins_to_start >= 30`
  live gate cannot be replayed on them and is excluded from the funnel. The live
  ledger corroborates the headline (0 officials Nov 4–9).
- `/api/picks` exposes only `kelly_triggered = true` ledger rows, so the settled
  record covers the joinable subset (140/145 candidates). Zero-stake monitoring
  rows are settled in the DB but not visible through the public API.
- Nov 9 games were largely unsettled at analysis time; settled samples skew to
  Nov 4–8. All post-stack records are small samples and are flagged as such.

## Extension — cuts 34–38 for Luc's 3–10 plays/day target

This extension reran the identical Nov 4–9 dataset and funnel. It reproduced
the original calibration exactly: 12,481 board rows, 145 candidates, 140
joined to settled picks, and the original cut-40 / cut-38 / no-gate records.
The stack below is the current stack on main: PR #166 allowlist, sharp check,
and `blend_ev >= 0.025`. The PR #210 column expands only the NFL hierarchical
allowlist to `rec_yds` and `pass_tds`. NHL trained volume is excluded because
no trained rows exist in this window to replay.

| Beezy Score cut | Tier-1 pre-stack: total (/day; NBA/NHL/NFL) | Officials post-stack: total (/day; NBA/NHL/NFL) | Officials with PR #210: total (/day; NBA/NHL/NFL) | Cumulative settled pre-stack record | Marginal band admitted by the step down |
|---:|---:|---:|---:|---:|---:|
| 40 (reference) | 91 (15.17; 36/47/8) | 12 (2.00; 12/0/0) | 14 (2.33; 12/0/2) | n=62, WR 51.6%, ROI **+7.0%** | — |
| 38 | 105 (17.50; 43/54/8) | 15 (2.50; 14/1/0) | 17 (2.83; 14/1/2) | n=74, WR 48.6%, ROI **+2.2%** | scores 38–39: 14 rows, settled n=12, WR 33.3%, ROI **−22.5%** |
| 37 | 110 (18.33; 47/55/8) | 18 (3.00; 17/1/0) | 20 (3.33; 17/1/2) | n=78, WR 47.4%, ROI **−0.2%** | score 37: 5 rows, settled n=4, WR 25.0%, ROI **−45.0%** |
| 36 | 114 (19.00; 50/56/8) | 18 (3.00; 17/1/0) | 20 (3.33; 17/1/2) | n=80, WR 47.5%, ROI **−0.1%** | score 36: 4 rows, settled n=2, WR 50.0%, ROI **+3.0%** |
| 35 | 115 (19.17; 51/56/8) | 18 (3.00; 17/1/0) | 20 (3.33; 17/1/2) | n=81, WR 48.1%, ROI **+1.1%** | score 35: 1 row, settled n=1, WR 100%, ROI **+98.0%** |
| 34 | 121 (20.17; 53/60/8) | 18 (3.00; 17/1/0) | 20 (3.33; 17/1/2) | n=87, WR 47.1%, ROI **−1.7%** | score 34: 6 rows, settled n=6, WR 33.3%, ROI **−39.8%** |

Small-sample flags: the score-36 band has only two settled bets and the
score-35 band only one. Their positive ROIs are not evidence of a safe band;
they are individual outcomes. They also add **zero** post-stack officials.
The first two steps down are the volume steps, and both are negative:
scores 38–39 returned −22.5% on 12 settled bets, and score 37 returned
−45.0% on four settled bets.

PR #210 adds exactly two officials in this replay at every cut from 34
through 40: Michael Wilson `rec_yds` (score 43) and Khalil Shakir `rec_yds`
(score 40), both hierarchical, both passing sharp and blend, both unsettled
in the public record at analysis time. That is +0.33 officials/day. It does
not add a settled `pass_tds` official in the Nov 4–9 window.

### Day-by-day officials at cut 40 (recommended) and cut 37 (closest to target)

| Date | Cut 40 officials | Cut 40 with PR #210 | Cut 37 officials | Cut 37 with PR #210 |
|---|---:|---:|---:|---:|
| 2026-11-04 | 6 | 6 | 8 | 8 |
| 2026-11-05 | 0 | 0 | 0 | 0 |
| 2026-11-06 | 1 | 1 | 1 | 1 |
| 2026-11-07 | 1 | 1 | 3 | 3 |
| 2026-11-08 | 1 | 2 | 3 | 4 |
| 2026-11-09 | 3 | 4 | 3 | 4 |
| **Total / average** | **12 / 2.00 per day** | **14 / 2.33 per day** | **18 / 3.00 per day** | **20 / 3.33 per day** |

### Extension recommendation

**Keep 40.** No downward step passes the marginal-cost test. Moving from 40
to 38 buys 0.50 more officials/day, but the newly admitted settled pool is
−22.5% (n=12). Moving on to 37 reaches exactly 3.00 officials/day on the
six-day average, but the full set of plays added by lowering 40 → 37 is
16 settled bets at 5–11 for **−28.1% ROI**; post-stack, the settled additions
are 1–4 for **−56.0% ROI** (five settled additions, plus one unsettled
official). Cuts 36, 35 and 34 add no officials at all over cut 37, while
their cumulative pre-stack records stay around zero or negative.

Cut 37 is therefore the closest functional option if volume is prioritised
over the record: 3.00/day without PR #210 and 3.33/day with it. But it is
an average, not a sustained daily floor — Nov 5 still has zero officials and
Nov 6 still has one, even with PR #210. No cut in 34–40 produces at least
three officials on every day in this window.

The honest gap to Luc's 3–10/day target remains coverage, not the score
cut. At the recommended cut 40 plus PR #210, the estimate is **2.33/day**.
At the closest cut 37 plus PR #210, it is **3.33/day**, bought with the
negative marginal record above. Even deleting the score gate entirely,
the current stack plus PR #210 reaches only **4.33/day** in this window,
and the full no-gate pre-stack pool is −11.1% (n=106). Ten/day is not
available from score cuts 34–40 or from removing the score gate; it would
require new qualifying supply — most plausibly NHL trained volume, which
is explicitly unmeasured and excluded here — or loosening a different
quality gate whose cost has not been calibrated.

## Appendix B: NHL and NFL allowlist measurement

# NHL / NFL Daily Play allowlist measurement — 2026-11-09

## Question

Luc (2026-11-09): "we should be doing NHL and NFL." Since PR #166, Daily Play
("official" tier) eligibility is restricted by `PROPS_SIGNAL_ALLOWLIST` /
`NFL_HIER_SIGNAL` / `NHL_TRAINED_SIGNAL` in `ev/model_picks.py`, and every
post-stack qualifier in the Nov 4–9 calibration window was NBA. Which NHL and
NFL prop stats actually earn eligibility, per stat, per engine?

## Method

- Window: archived boards Oct 27 – Nov 9, 2026 (NHL: 14 board days, NFL: 6
  board days — NFL boards exist only around game days), fetched in full
  (`/api/projections?sport=&date=&limit=2000`).
- Funnel: the exact `ev.model_picks.qualifies()` official path **minus**
  `has_measured_signal`, with the Tier-1 score cut at **40** (the PR #209
  basis, so the measurement matches the funnel as it will exist; PR #209 is
  open, not merged). All other gates live: has_line, side, confluence, not
  edge-capped, best book not offshore/DFS, n_books >= 4,
  0.030 <= market_ev <= 0.100, model_edge >= 0.015, sharp_agrees is not False,
  blend_ev >= 0.025.
- Verified against the repo code itself: replaying Nov 7 NHL through
  `qualifies()` (allowlist neutralised, cut 40) reproduces this funnel's
  survivors exactly (13 rows, same stat split).
- Settled record: candidates joined to the public ledger (`/api/picks`,
  system PROPS) by `row_key`; flat 1u ROI at logged odds, pushes/voids
  excluded. The public API exposes only `kelly_triggered` ledger rows, so
  settled samples are the joinable subset — the same limit the Nov 9
  calibration documented. Candidates with no ledger row have no public
  result; the data cannot grade them either way.
- Caveat (same as the calibration): archived boards are each day's last
  pre-game state, so the live `mins_to_start >= 30` gate cannot be replayed
  and is excluded.
- Repo study evidence is cited alongside the forward record: blend c from
  `docs/analysis/props_signal_gating_and_blend_refit_2026-11-02.md` and the
  Nov 1 engine-vs-market studies; hierarchical-engine evidence from
  `nfl/props/hierarchical_allowlist.json`.

## Results — NHL, board engine (`empirical_ewm_v2`)

| stat | n candidates | n settled | W–L | win rate | flat-1u ROI | avg CLV | study blend c | verdict |
|---|---|---|---|---|---|---|---|---|
| points | 11 | 5 | 4–1 | 80.0% | +22.4% | −0.87% | +0.03 | **exclude** |
| sog | 15 | 11 | 1–10 | 9.1% | −77.4% | +0.51% | not measured on real lines | **exclude** |
| assists | 4 | 2 | 0–2 | 0.0% | −100.0% | −4.73% | +0.06 | **exclude** |
| goals | 0 | 0 | — | — | — | — | +0.03 | **exclude** |
| saves | 1 | 0 | — | — | — | — | +0.48 pooled (regime-dependent) | already eligible; no new evidence |
| blocked_shots | 0 | 0 | — | — | — | — | not measured | exclude |
| pp_points | 0 | 0 | — | — | — | — | not gated-study measured | exclude |

Reading:

- **No board-engine NHL stat earns eligibility.** Points is the only positive
  forward record, and it is five settled bets with negative average CLV
  against a large-sample study c of +0.03 — under the allowlist's own
  c >= 0.08 standard. Five bets cannot overturn the study; the data cannot
  support including it.
- SOG is the decisive exclusion: the largest forward sample here, 1–10 for
  −77.4%. Assists is 0–2 with −4.73% average CLV and a sub-bar study c.
  Goals produced zero funnel candidates in 14 board days.
- NHL skater coverage therefore does not come from loosening the board
  engine. It comes from the trained models (below), whose eligibility is
  already encoded.

## Results — NHL, trained models (`nhl_model == "trained_v1"`)

Zero trained rows appear on any board in the window: `NHL_TRAINED_PROPS` is
off, so there is **no forward record to measure — the data cannot support a
verdict either way from live play**. The eligibility case rests on the Nov 1
walk-forward study (BettingPros 2022-10 → 2026-10, quarterly refits), which
is already encoded in `NHL_TRAINED_SIGNAL` and `BLEND_C_TRAINED`:

| stat | study n | blend c (t) | ROI5 at best price | note |
|---|---|---|---|---|
| saves | 7,350 | +0.75 (7.3) | +7.2% | regime-dependent (+12.2% / −1.5% by season); UNDETERMINED |
| goals | 52,783 | +0.37 (5.8) | −0.2% | information, not money |
| assists | 68,898 | +0.34 (6.9) | −0.3% | information, not money |
| points | 66,054 | +0.175 (3.5) | −1.5% | information, not money |

"Information, not money" is the study's own framing: the blend carries real
signal past the c >= 0.08 bar, and the `blend_ev >= 0.025` gate still has to
clear before any of these can post. That is the same standard NBA's admitted
stats meet (assists c +0.09 is thinner than trained points' +0.175).

## NHL_TRAINED_PROPS assessment

Why it is off (all from `docs/analysis/nhl_trained_serving_2026-11-01.md` and
`deploy/setup_daily_projections_job.sh`): the flag was deliberately left
unset at deploy time because four preconditions were written down and none
could be confirmed on 2026-11-02:

1. >= 6 consecutive scheduled `nhl-trained-score` runs over >= 2 Central
   days, every one exit 0 with count > 0 and the served file < 36 h old at
   each board compute.
2. The first scheduled weekly retrain succeeded and a later score run
   loaded its bundle (canary passed in production).
3. The trained-serving code is in the image the `daily-projections` job
   runs (`mlb-betting-feeds`, built from clean origin/main).
4. A first read of the paper-tracking report shows nothing broken.

Status on 2026-11-09, from what is verifiable outside GCP (the jobs'
run history, the retrain, and the paper report cannot be read from this
environment — they are operator checks in Cloud Console / GCS):

- The jobs were deployed 2026-11-02 and score runs are scheduled 3x daily,
  so condition 1's *schedule* has had ~7 days / ~21 runs to satisfy itself;
  whether every run was clean is unverified.
- The first scheduled Sunday retrain fell on 2026-11-08; its success is
  unverified (condition 2).
- Condition 3 was designed around PR #156, which merged 2026-11-02; it
  holds whenever the feeds image was next built from clean main —
  unverified here.
- The paper tracker has been snapshotting since 2026-11-02 (263 priced
  props on day one); the report has not been read (condition 4).

What flipping it changes: board rows with a trained prediction are priced
from the trained model (stamped `nhl_model = "trained_v1"`), and those rows
immediately use `NHL_TRAINED_SIGNAL` + `BLEND_C_TRAINED` — no code change is
needed or made for this. On the 2026-11-01 live test run, 176 of 454 board
rows (39%) were served from the trained models.

**This is a deploy-flag change, not a code change, and it is NOT flipped
here.** Recommendation: verify conditions 1, 2 and 4 in the console and the
paper report, then
`gcloud run jobs update daily-projections --region=us-central1 --update-env-vars NHL_TRAINED_PROPS=1`,
and pass `NHL_TRAINED_PROPS=1` on every future `setup_daily_projections_job.sh`
run (the script's `--set-env-vars` full replace silently drops a flag set
only via `--update-env-vars`). Revert = remove the variable; no redeploy.

## Results — NFL

| stat | source | n candidates | n settled | record | evidence | verdict |
|---|---|---|---|---|---|---|
| rec_yds | hierarchical | 2 | 0 | no public record | d_logscore +0.1766 (se 0.0129), Brier z 2.31 at real lines, n=3,329; holdout confirm +0.1709 (n=658) | **include (provisional)** |
| pass_tds | hierarchical | 1 | 0 | no public record | d_logscore +0.0237 (se 0.0067, z ≈ 3.5), Brier z 2.73 at real lines, n=1,075; confirm +0.026 (n=208) | **include (provisional)** |
| rush_yds | hierarchical | 0 | 0 | — | blend c +0.25 (t 2.9) | already eligible; zero funnel candidates in window |
| interceptions | legacy `empirical_ewm_v2` | 2 | 0 | no public record | unmeasured | **exclude** |
| receptions | legacy `empirical_ewm_v2` | 1 | 0 | no public record | unmeasured | **exclude** |
| all other stats | either | 0 | 0 | — | — | the data cannot support a verdict either way; remain excluded |

Reading:

- The forward window cannot grade the hierarchical stats (3 candidates, 0
  publicly settled). Their inclusion rests on the repo's own
  hierarchical-engine evidence gate — the same gate that decides which
  stats the engine is allowed to price at all
  (`nfl/props/hierarchical_allowlist.json`: log-score z >= 2.81 and Brier
  z >= 1.65 at real book lines, better in the required seasons,
  holdout-confirmed). rec_yds and pass_tds clear it on thousands of
  real-line rows; rush_yds was admitted to the signal allowlist on exactly
  this engine's evidence. Admitting the other two stats **of the same
  engine, under the same evidence rule** is consistent; admitting
  legacy-engine rows would not be.
- Both inclusions are labelled **provisional**: if the forward record turns
  against them, they come back out. The heartbeat makes that visible
  (below).
- Volume is thin regardless: 3 eligible-stat candidates across 6 NFL board
  days.

## Estimated officials/day once PR #209 + this PR both land

| sport | estimate | basis |
|---|---|---|
| NBA | ~2.0/day | Nov 9 calibration, unchanged |
| NHL | ~0.07/day from the board (saves only); trained volume **cannot be measured** until the flag flips | saves produced 1 funnel candidate in 14 board days; no trained rows exist to replay |
| NFL | ~0.5 per NFL board day (~0.2/calendar day) | 3 eligible candidates / 6 NFL board days |

## What the build changes

`NFL_HIER_SIGNAL`: {rush_yds} → {rush_yds, rec_yds, pass_tds} — hierarchical
engine only (the `"hierarchical" in engine` check is unchanged). NBA
unchanged. NHL code unchanged: board stats stay excluded on the evidence
above, and trained eligibility already exists behind the deploy flag.

# Appendix C: NHL trained verification, Nov 9, 2026

## Verification result

All four preconditions from docs/analysis/nhl_trained_serving_2026-11-01.md passed on Nov 9, 2026.

### 1. Scheduled score runs

24 consecutive scheduled nhl-trained-score executions from Nov 2 to Nov 9, 2026 all succeeded. Prediction counts ranged from 1,594 to 3,403. The served EVSweep/nhl_props/trained_latest.json file was refreshed three times daily; its last write was Nov 9, 2026 at 23:04:35Z. Its age at the hourly board computes was in single-digit hours, within the 36-hour bound.

### 2. Weekly retrain and bundle loading

The first scheduled retrain, execution nhl-trained-train-9wb67, ran Sunday, Nov 8, 2026 at 08:00 CT and succeeded. It published bundle 20261108T140430Z. Models/nhl_props/latest.json changed from the 20261102T053829Z baseline to the Nov 8 bundle. Later score runs logged predictions under the new version. Loading is itself canary proof because load_bundle refuses a bundle whose canary does not reproduce.

### 3. Trained code in the daily-projections image

The daily-projections job uses gcr.io/concrete-crow-445205-m4/mlb-betting-feeds:latest, digest sha256:01eb2ed09d41..., uploaded Nov 6, 2026 at 00:48:49Z by Cloud Build execution eb8f77cc with SUCCESS status. The ev/daily_projections.py file extracted from that image contains TRAINED_KEY, the NHL_TRAINED_PROPS flag check, and load_trained. It is byte-identical to origin/main at 20f9c46 from Nov 5, 2026, which is after PR #156 at 12798aa from Nov 1, 2026.

### 4. Paper-tracking report

The paper-tracking report was computed from the raw GCS settled files for Nov 2 to Nov 8, 2026. The files contained 3,489 lines: 0 corrupt lines, 52 voids, and 3,437 settled non-void rows.

Model versus market log loss overall was 0.5587 for the model and 0.5553 for the market. By stat, model versus market log loss was:

- Goals: 0.4380 versus 0.4366.
- Assists: 0.6146 versus 0.6097.
- Points: 0.6651 versus 0.6581.
- Saves: 0.6770 versus 0.6933, with the model ahead.

378 settled rows were already on the Nov 8 bundle.

## Flag flip and observed effect

The flag was flipped with:

```text
gcloud run jobs update daily-projections --update-env-vars NHL_TRAINED_PROPS=1
```

The daily-projections generation moved from 5 to 6. The environment read-back was clean: GCP_PROJECT, GCP_REGION, NFL_ENGINE=hierarchical, NFL_HIER_LAYERS=none, NFL_HIER_WEATHER=0, and the MLB_GCS_BUCKET secret reference were all unchanged.

The first post-flip execution, daily-projections-7p4tm at 05:55:01Z, wrote an NHL board with 585 trained_v1 rows out of 1,111 NHL rows, or 53%. The trained rows were goals 243, points 199, assists 122, and saves 21.

## Standing trap

deploy/setup_daily_projections_job.sh uses --set-env-vars. A future run of that script will drop NHL_TRAINED_PROPS unless NHL_TRAINED_PROPS=1 is present in the script environment. A follow-up PR is owed to make the setup script preserve the flag.

