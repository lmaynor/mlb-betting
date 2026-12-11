## Gemini prompt (paste this to Argon with the packet)

```text
You are Argon, the approving reviewer for the lmaynor/mlb-betting repo (beezy.fyi). Attached is a review packet with two open pull requests, each given as its full PR body followed by its diff with 1 line of context. Review both and return a verdict for each. Nothing merges without your approval.

For EACH PR, return exactly this structure:

PR #<number>: <title>
VERDICT: APPROVE or REQUEST CHANGES
Required fixes: numbered list, each naming the file and the exact change you want (omit this section if the verdict is APPROVE)
Optional notes: anything non-blocking, each line clearly marked "optional"
Merge precondition: one line stating any step that must happen before this PR merges, or "none"

Then finish with one line: RECOMMENDED MERGE ORDER: <your sequence, with a one-clause reason for each position>.

Per-PR instructions:

1. PR #209, fix(daily-card): recalibrate confluence score gate 68 -> 40. Judge the IMPLEMENTATION, not the cut value. The 40 is Luc's locked decision (Nov 9, 2026), backed by the calibration in the PR body, including the 34-38 extension whose marginal bands measured negative; do not relitigate 40 versus any other number. Review instead: the cut is applied exactly where intended (the confluence path in ev/daily_card.py), the MLB validated path keeps its literal 68, the new constant and docstrings are accurate, and the boundary tests genuinely pin the behavior (40 passes, 39 fails, MLB 67 fails / 68 passes).

2. PR #210, feat(model_picks): admit hierarchical rec_yds + pass_tds to the signal allowlist (provisional). Scrutinize two things. First, the evidence standard for provisional inclusion: both stats rest on the hierarchical engine's own evidence gate (log-score and Brier z thresholds at real book lines, holdout-confirmed) with zero forward settled record so far; is that standard sufficient for a provisional, labelled admission, and is the provisional labelling in code and tests honest? Second, the restriction: admission must remain hierarchical-engine-only, the engine check must be unchanged, NBA and NHL code paths untouched, and every stat the measurement excluded must still fail the allowlist in the test matrix.

Known pre-existing failure, do not flag as a regression from these PRs: 6 failures in tests/test_edge_cockpit.py fail identically on unmodified main.
```

---

# Argon review packet, 2026-11-09

Open set verified live against GitHub on Nov 9, 2026: exactly two open PRs, #209 and #210. Review in this order: #209, then #210.

**PR #206 is not in this packet because it no longer needs review: it merged on 2026-11-09 at 17:07 UTC, and its merge commit ec341e6 is the current main head.** The CDN-Cache-Control completion for #205 is therefore already in main; what remains for #206 is only the post-deploy GET header verification on /picks/nba, which is an ops check, not a review item.

## The PRs

1. **PR #209: fix(daily-card): recalibrate confluence score gate 68 -> 40.** Branch fix/daily-play-score-gate @ e08ee975e49c, base main @ ec341e66d44f. Daily Plays have produced exactly 1 official pick ever under the 68 gate (0 officials Nov 4-9 against 450-696 tracked picks per day), because 68 sits above the observed maximum score for prop rows. The calibration in the PR body (Nov 4-9 boards, 145 otherwise-qualified rows, scores median 42 / max 63) supports 40 as the cut that keeps the largest positive settled sample (n=62, ROI +7.0%). Luc reviewed the 34-38 extension on Nov 9 and LOCKED the cut at 40, rejecting lower cuts whose marginal bands measured negative (the 40 -> 37 band went 5-11, ROI -28.1% pre-stack). The cut value is settled; review the implementation.

2. **PR #210: feat(model_picks): admit hierarchical rec_yds + pass_tds to the signal allowlist (provisional).** Branch feat/nhl-nfl-signal-allowlist @ 25589c8d6dd0, base main @ ec341e66d44f. Independent of #209: it changes only the NFL hierarchical allowlist set in ev/model_picks.py plus tests. Inclusion is provisional and evidence-gated (the hierarchical engine's own log-score / Brier thresholds, holdout-confirmed; no forward settled record yet). The same measurement excluded every new board-engine NHL stat on negative numbers; NHL coverage is scoped in the PR body as the trained-models deploy flag, not this code. Estimated effect once #209 and #210 both land: about 2.33 officials/day (NBA ~2.0, NFL ~0.33 in the calibration window).

## Stakes

- #209 and #210 are the Daily Play unblock. Together they restore a working Daily Card at roughly 2-3 plays per day without diluting the pool into measured-negative territory.
- The Vercel 3x CPU boost runs to Dec 8, 2026; the CPU fix itself (#205 plus the now-merged #206) is complete in code, so neither of these PRs carries CPU risk.

## Known pre-existing failures (not regressions)

- 6 failures in tests/test_edge_cockpit.py fail identically on unmodified main (NBA form parsing, unrelated to both PRs).

---

# PR #209: fix(daily-card): recalibrate confluence score gate 68 -&gt; 40

Branch: fix/daily-play-score-gate @ e08ee975e49cea3ef56f8ae31724cbcf4a173d3b
Base: main @ ec341e66d44f8ce78374c42180bfe5fc63088289 (merge base ec341e66d44f8ce78374c42180bfe5fc63088289)

## PR body (verbatim)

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


---

## Diff (git diff -U1, merge base ec341e66d44f...fix/daily-play-score-gate)

```diff
diff --git a/ev/daily_card.py b/ev/daily_card.py
index 3301393..cd9bd30 100644
--- a/ev/daily_card.py
+++ b/ev/daily_card.py
@@ -9,3 +9,5 @@ Official Card Gate (Tier 1):
       model_edge >= 0.015 (at least +1.5% model probability edge)
-      beezy_score >= 68
+      beezy_score >= 40 (CONFLUENCE_MIN_SCORE, calibrated 2026-11-09; the old 68 sat above the
+        observed maximum score of any otherwise-qualifying prop row -- see
+        docs/analysis write-up daily-play-calibration-2026-11-09)
   - MLB Validated Systems:
@@ -51,2 +53,9 @@ _CT = ZoneInfo("America/Chicago")
 
+# Score cut for the confluence (props) path of the Tier 1 gate. Calibrated 2026-11-09 on the
+# Nov 4-9 archived boards: otherwise-qualifying prop rows scored 18-63 (median 42), so the old
+# 68 admitted none of them; at 40 the would-have-qualified rows ran +7.0% flat ROI (n=62
+# settled) and the full official stack yields ~2 plays/day. The MLB validated-systems path
+# keeps its own 68 cut in is_mlb_validated_play -- its rows are a different population.
+CONFLUENCE_MIN_SCORE = 40
+
 OFFSHORE_BOOKS = {
@@ -134,3 +143,3 @@ def is_confluence_play(r: dict[str, Any]) -> bool:
     score = parse_beezy_score(r)
-    if score < 68:
+    if score < CONFLUENCE_MIN_SCORE:
         return False
@@ -197,3 +206,3 @@ def is_official_card_play(r: dict[str, Any], allow_dislocation: bool = False) ->
     Tier 1 gate: checks whether a row qualifies as an Official Card Play.
-    - NFL / NBA / NHL Projections: confluence=True, n_books>=4, 3%-10% EV, model_edge>=1.5%, score>=68.
+    - NFL / NBA / NHL Projections: confluence=True, n_books>=4, 3%-10% EV, model_edge>=1.5%, score>=40 (CONFLUENCE_MIN_SCORE).
     - MLB Bets: validated=True, 3%-10% edge, score>=68.
diff --git a/tests/test_daily_card.py b/tests/test_daily_card.py
index e41916b..f8bae6f 100644
--- a/tests/test_daily_card.py
+++ b/tests/test_daily_card.py
@@ -87,4 +87,4 @@ def test_official_card_gate_requires_confluence():
 
-    # beezy_score < 68 rejected
-    row_low_score = _proj_row(beezy_score=65)
+    # beezy_score below the calibrated confluence cut (40) rejected
+    row_low_score = _proj_row(beezy_score=39)
     assert not is_official_card_play(row_low_score)
@@ -92,2 +92,15 @@ def test_official_card_gate_requires_confluence():
 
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
diff --git a/tests/test_model_picks.py b/tests/test_model_picks.py
index b4c4a40..ba9ce4b 100644
--- a/tests/test_model_picks.py
+++ b/tests/test_model_picks.py
@@ -39,3 +39,3 @@ def test_official_tier_needs_the_cards_own_gate():
     assert MP.qualifies(row()) == "official"                       # ev 8.65%, model edge 5%, 6 books, score 72
-    assert MP.qualifies(row(beezy_score=50)) == "tracked"          # below the card's score floor
+    assert MP.qualifies(row(beezy_score=39)) == "tracked"          # below the card's score floor (40 since the 2026-11-09 calibration)
     assert MP.qualifies(row(n_books=3)) == "tracked"               # below the card's 4-book floor
@@ -50,3 +50,3 @@ def test_official_tier_also_needs_the_market_anchored_blend_to_clear_the_bar():
     assert MP.qualifies(r) == "tracked"
-    assert MP.qualifies(row(blend_ev=0.5, beezy_score=50)) == "tracked"      # the card's own gate still applies first
+    assert MP.qualifies(row(blend_ev=0.5, beezy_score=39)) == "tracked"      # the card's own gate still applies first
 
```


---

# PR #210: feat(model_picks): admit hierarchical rec_yds + pass_tds to the signal allowlist (provisional)

Branch: feat/nhl-nfl-signal-allowlist @ 25589c8d6dd0d50157e4d67901ea9240e17a4fd4
Base: main @ ec341e66d44f8ce78374c42180bfe5fc63088289 (merge base ec341e66d44f8ce78374c42180bfe5fc63088289)

## PR body (verbatim)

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


---

## Diff (git diff -U1, merge base ec341e66d44f...feat/nhl-nfl-signal-allowlist)

```diff
diff --git a/ev/model_picks.py b/ev/model_picks.py
index 6a57416..9c86d51 100644
--- a/ev/model_picks.py
+++ b/ev/model_picks.py
@@ -72,5 +72,11 @@ OFFICIAL_MIN_BLEND_EV = 0.025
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
@@ -79,3 +85,3 @@ PROPS_SIGNAL_ALLOWLIST = {
 }
-NFL_HIER_SIGNAL = frozenset({"rush_yds"})
+NFL_HIER_SIGNAL = frozenset({"rush_yds", "rec_yds", "pass_tds"})
 # NHL rows served from the TRAINED models (NHL_TRAINED_PROPS on): measured c goals +0.37, assists +0.34, points +0.175, saves +0.75
diff --git a/tests/test_model_picks.py b/tests/test_model_picks.py
index b4c4a40..551e3fb 100644
--- a/tests/test_model_picks.py
+++ b/tests/test_model_picks.py
@@ -53,2 +53,34 @@ def test_official_tier_also_needs_the_market_anchored_blend_to_clear_the_bar():
 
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
diff --git a/tests/test_props_signal_gates.py b/tests/test_props_signal_gates.py
index 367f9ec..b6f8151 100644
--- a/tests/test_props_signal_gates.py
+++ b/tests/test_props_signal_gates.py
@@ -118,6 +118,9 @@ def test_nhl_rows_served_from_the_trained_models_carry_the_measured_trained_sign
 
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
