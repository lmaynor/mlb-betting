# B2: MOD-17 leak-provenance check (mod-ddtd-v1)

Worker: Item B2, Dec 28, 2026. Branch beezy-ops/sonnet-fleet-b2-mod17-leak, based on
origin/beezy-ops/reference-docs-2026-12-27 at 30553be0. All file and line citations below are at
that commit unless a branch is named. Evidence only: nothing was run, nothing re-graded, no registry
edit, no code changed.

## Answer (plain language)

**MOD-17 was graded on the box-score "appeared" pool, the same pool definition MOD-36 invalidated.**
Every row MOD-17 grades exists only because the player appeared in the game (his row comes from the
post-game play-by-play and on-floor data). That is proven from the lane's own code, quoted below. It
was not graded on a pregame pool, and no pregame-pool version of MOD-17 exists anywhere in git.

What is NOT proven: how much that pool changes MOD-17's numbers. MOD-36's +0.00294 LL per row was
measured on PRA priced lines for one dev window (Oct 21, 2025 to Jan 31, 2026). It cannot be carried
over to double-double or triple-double. MOD-17's own sizes are UNPROVEN until the VM runs the check in
section 6.

Practical meaning: MOD-17's headline accuracy numbers (DD ECE 0.0041, TD ECE 0.0008, and the rest of
section 5) must not be quoted as leak-free. The Dec 28 ruling already said this in softer words
("unaudited"); this report upgrades it to "pool is the appeared pool, proven by code; size unmeasured".
Nothing about MOD-17's status changes operationally: it is closed, unserved, unwired, at w = 0.

## 0. Premise check (flag first)

The item text says "MOD-17 was built on MOD-03e draws". That is not literally true.
- BUILD-REPORT says "MOD-03e banked only CDF grids (sim_*.parquet), no joint draws, so the draws were
  regenerated from the component stack" (beezy-ops/mod-ddtd-v1/BUILD-REPORT.md, "The model" section).
- build.py never reads any MOD-03e file. Its inputs are priors_v2_snapshots, t2_minutes_mixture,
  t1_game_priors, DUCK-02 player_game_repaired, quarantine_manifest (build.py lines 28-38).
- The Dec 28 MOD-17 ruling says the same (Q6(iv)): regenerating "avoids MOD-03e's banked CDF grids ...
  reducing direct inheritance risk".

So the direct draw inheritance does not exist. The exposure runs through a shared upstream pipeline
instead (section 3), plus one place where MOD-17 does read a MOD-03e file (grade.py line 88, T-BAR-1).
The check below is therefore on the pool, not on the draws. This is a refinement of the premise, not a
reason to stop: the question the item asks (which pool fed the grades) is answerable.

## 1. What "the leaked pool" means (from the MOD-36 ruling)

- MOD-36 ruling Q2 line 34: replacing "the leaked box-score appeared pool with a true pregame pool"
  flipped MOD-03e dev from +0.00151 +/- 0.00065 to -0.00097 +/- 0.00104; availability leak alone
  +0.00294 LL/row on common support.
- Same ruling line 35: "Flag MOD-17 (mod-ddtd-v1, if built on MOD-03e box-score draws) for a
  leak-provenance check on its own row."
- Mechanism evidence: beezy-docs/research_notes/mod36-comb/REPORT.md line 33: scoring on players who
  appeared "carries information about blowouts (row count correlates +0.63 with final margin)"
  (author of a public repo's claim, cited by the comb, not verified here).
- Precedent: the Dec 27 MOD-03 ruling (beezy-docs/argon-rulings/2026-12-27-mod03-phase3-design-review-
  NEON-RULING.md line 115) marked MOD-03e's points numbers "TAINTED / UNVERIFIED" because MOD-03e was
  "built on the same box-score pool pipeline". MOD-17 shares that pipeline (section 3).

So the test is: does a row in MOD-17's graded universe exist only because the player appeared?

## 2. MOD-17's pool definition, quoted

beezy-ops/mod-ddtd-v1/code/build.py, lines 41-45 (same at commit 75918b52, the Dec 2 fold-in):

    41  df = pri.merge(t2, on=["game_id","person_id"], how="inner")
    42  df = df.merge(t1, on=["game_id","team_id"], how="left")
    43  df = df.merge(duck, on=["game_id","person_id","team_id"], how="inner")
    44  df = df[~df.game_id.isin(qset)]
    45  df = df[df.exp_minutes >= MIN_EXP]

with `duck` = refit-program/duck02/player_game_repaired.parquet (build.py lines 36-37). Inner join to
DUCK-02 player-games means: no DUCK-02 row, no graded row. build_cop_fast.py lines 34-40 repeat the
identical merge, so the copula arm has the same pool. grade.py reads only the files build.py wrote
(grade.py lines 57-58), so grading adds no second pool definition.

The Dec 28 ruling states the same: "the DUCK-02 inner join to player-games restricts the graded
universe to players who appeared in the box score (played-only construction)" (MOD-17 ruling Q6(iv),
line 68).

## 3. Why DUCK-02 rows are an appeared pool, and why it reaches even the "pre-game" columns

a) DUCK-02 rows are players who appeared. DUCK-01 builds player_game from a `universe` of
(roster UNION expo): roster = players with play-by-play events, expo = players on the floor in
possessions (beezy-ops/refit-program/duck01/build_duck01.py lines 34-47 and 121-141 (universe AS at line 133), "universe AS
(SELECT ... FROM roster UNION SELECT ... FROM expo)"). Nobody who never touched an event or the floor
is in it. DUCK-02 repairs that table (112,345 rows over 5,255 games, duck02/BUILD-REPORT.md lines 38-48)
and keeps the universe. The DUCK-02 report itself shows the box lists DNP players who are absent from
the table (Mason Jones, game 22400285, duck02/BUILD-REPORT.md line 80).

b) The "pre-game" tables MOD-17 joins are indexed on that same appeared set, row for row.
priors_v2_snapshots is built "FROM '{PG}' p" with PG = player_game_repaired
(engine-build/code/stage1_priors.py lines 26, 36); the snapshot values are pre-game state but the ROW
EXISTS only for players who appeared. t2_minutes_mixture likewise starts from the DUCK-02 rows
(engine-build/code/stage3_t2.py lines 33, 40). Row counts agree: priors_v2_snapshots 112,345
(engine-build/BUILD-REPORT.md line 101) = T2 112,345 (line 202) = DUCK-02 112,345.

c) A second channel inside T2, found by reading the code: T2 normalizes expected minutes over the
players who appeared. stage3_t2.py lines 141-144 divide each team's player means so they sum to exactly
240 (or the OT total) "groupby game_id, team_id ... transform('sum')" over the appeared rows only. If a
30-minute player sat, the minutes he would have taken are redistributed to the players who did appear,
so each remaining player's `mu_comp / mu_blow / mu_ot / mu_foul` and `exp_minutes` carry information
about who sat. `closing_five` (line 73) is also ranked within the appeared rows. MOD-17 consumes exactly
these columns: build.py lines 31-33 (mu_comp ... exp_minutes) and lines 113-118 (minutes draws), and
the exp_minutes >= 20 filter (line 45). So the exposure is not only "dropped DNP rows" but also
"minutes allocation conditioned on the realized roster". This is a code-reading inference; its size
is not measured anywhere in git.

d) MOD-03e has the same root. beezy-ops/mod03e/code/step2_core_model.py lines 55-78 start from
`pg = DUCK-02 player_game_repaired` and left-join priors_v2, T2 and T1 onto it;
step1_panel_lines.py line 4 says the DUCK-02 player_game is "the only outcome source". MOD-17 and
MOD-03e therefore share the pool root even though MOD-17 does not read MOD-03e draws.

## 4. What I could not find (and where I looked)

- No pregame-pool version of MOD-17, and no file in git that grades MOD-17 against a pregame pool.
- MOD-36's pool builder and its pregame-pool table: off-git (the mod-pra-refinement lane files are on
  the VM per the registry; Item A1 is rescuing those). Not on this Mac.
- MOD-17's data outputs (graded_rows.parquet, holdout_raw_*.parquet, cal_*.parquet): off-git, named as
  blank in the ruling's "Off-git blanks" paragraph (line 89). Only fitted_params.json, metrics.json and
  kill_ledger_row.json are in git (beezy-ops/mod-ddtd-v1/outputs/).
- Searched on this Mac for graded_rows.parquet, holdout_raw_*.parquet, priors_v2_snapshots.parquet,
  t2_minutes_mixture.parquet, player_game_repaired.parquet (maxdepth 8, ~/Desktop, ~/Downloads,
  ~/Documents, /Users/lmaynor/mlb-betting incl. all worktrees): none found. ~/workspace does not exist.
  GCS was listed read-only at bucket level (buckets: concrete-crow-445205-m4-mlb-data, beezy-cache and
  build buckets); the MLB data bucket top level shows MLB-system folders and no NBA lane folders, so I
  did not recurse further (a recursive listing was slow and was not needed for this answer).
- Branches searched: origin/beezy-ops/sonnet-comb-mod17 (comb report, README-level only) and
  origin/beezy-ops/sonnet-neon-pack-mod17 (the consult pack; it states the same universe definition
  and says the exposure "is not shown on git", pack line 101).

## 5. Which MOD-17 numbers are affected (the pool is the appeared pool)

Affected, in the sense "measured on the appeared pool only, not shown leak-free". Size UNPROVEN for all.

| Number | Where recorded | n | Exposure |
|---|---|---|---|
| DD: ECE 0.0041, slope 0.966, bias +0.17pp, LL 0.2709, base rate 12.14% | BUILD-REPORT headline table; ruling Q1 | 33,921 | Direct. Base rate itself is conditional on appearing. |
| TD: ECE 0.0008, slope 0.906, bias -0.07pp, LL 0.0328, base rate 0.87% | same | 33,921 | Direct. |
| Beta calibration maps (fit on 2023-24 sim rows) | grade.py lines 15-21, 60-63 | 16,601 fit rows | Fit on the same appeared pool, so the appeared-conditioning shift is absorbed into the level. This helps explain tiny ECE; it does not make the map valid on a pregame pool (inference, UNPROVEN). |
| Copula vs independence paired: DD -0.00153 +/- 0.00024, TD -0.00010 +/- 0.00034 | BUILD-REPORT; ruling Q3 | 33,921 | Both arms share one pool and one minutes draw, so the contrast is plausibly less exposed than the levels. Not proven. |
| T-BAR-1 (B: DD ECE 0.0073, slope 0.973; K: MOD-03e PRA ECE 0.0157, slope 1.064) | grade.py lines 88-97 | 13,933 | K is MOD-03e's own graded_pra_holdout.parquet, the pool MOD-36 invalidated. Direct. |
| T-BAR-2 (7.69pp top quartile, Guard 6.29pp), T-BAR-3 (+0.0022) | grade.py lines 98-119 | 33,921 | Measured on the appeared pool; fails stand as recorded. A clean pool could move them in either direction (unknown). |
| T-BAR-4 (0 Frechet violations) | grade.py lines 121-124 | 33,921 | Internal probability identities; not pool dependent by construction. Not affected. |
| OPS-39 DD blend witness: gain -0.01271, w = 0.30 gain +0.00264, 9,624 fires | beezy-ops/backtest-program/BACKTEST-REPORT.md line 139+ | 23,234 | The frame is a priced subset of the same 33,921 appeared rows ("23,234 of 33,921 retained"). Inherits the exposure on top of its own panel doubts. |
| Row text citing the 0.0041 ECE as "leak-safe" ("<s asserted") | WORKSTREAMS.md MOD-17 row | n/a | The <s assertion (last_update_date < game_date) tests snapshot dates only; it says nothing about pool membership. |

Not affected: the process facts (524 snapshots dropped, N = 4,000 draws, seeds) and the translation
lock itself (see below).

## 6. What happens to the recorded verdicts under each answer

Answer A, appeared pool (what the code shows):
- Closure stands. PARTIAL / CLOSED-HISTORICAL-V1, probability-only, shadow, w = 0, nothing served or
  wired (ruling Q2). The ruling already closed the row with the caveat "played-only DUCK-02 inner-join
  universe; intraday timestamp and MOD-36-style pool exposure unaudited" and barred citing 0.0041 as "a
  verified leak-free baseline" (ruling line 69). This report confirms the first half of that caveat.
- Bar A "passes all three accuracy bars" should be read as "passes on the appeared-pool frame only".
- Translation lock at w = 0 is FINAL and reopens only in a new lane on a fresh window (ruling Q4,
  Q5). No change from this finding, because the lock does not depend on the pool being clean.
- The DD dependence win (copula beats independence) is a within-pool contrast; treat as a lead for any
  successor, not as certified (MOD-48 already ran t vs Gaussian on its own frame and kept Gaussian,
  ruling Q3).
- Any successor lane that reuses MOD-17's join code must first pass the Q6/Q7 gate (B2 intraday timestamp
  plus DNP and join-attrition accounting). This finding makes that gate concrete: the join code is the
  appeared-pool join.

Answer B, clean pool (not supported by any artifact): the 0.0041 / 0.0008 ECE could be cited as
leak-free and the Q6(iv) caveat discharged. This would need a pool definition showing rows exist for
players who did not appear; none exists in git.

Tension to note for the parent (not a contradiction): Dec 27 MOD-03 ruling line 115 tainted MOD-03e's
numbers on pipeline identity alone ("built on the same box-score pool pipeline"). The Dec 28 MOD-17
ruling stops at "not certified". By the Dec 27 standard, MOD-17 is on the same pipeline. The ruling text
is not changed by this report; Luc and the parent decide whether to harmonize the wording.

## 7. VM run sheet (to size the exposure; needs Luc authorization because the Dec 28 ruling's
non-authorization notice lists "re-run, re-grade")

Inputs needed from the VM (paths per build.py): engine-build/tables/{priors_v2_snapshots,
t2_minutes_mixture, t1_game_priors, quarantine_manifest}.parquet; refit-program/duck02/
player_game_repaired.parquet; mod-ddtd-v1/outputs/{graded_rows, holdout_raw_ind, holdout_raw_cop,
cal_ind, cal_cop}.parquet; the MOD-36 pregame-pool table(s) and pool builder from mod-pra-refinement
(off-git; owed by Item A1); a pregame availability source with available_at.

Step 1 (reproduce the universe, zero modelling): run build.py lines 41-45 plus the last_update_date
filter; confirm 33,921 holdout rows and 16,601 calibration rows. A mismatch means the pool is not what
the code says.
Step 2 (four-column pool table, as MOD-36 comb borrow 4): for the same games, given / played / sat /
played-but-missed under the MOD-36 pregame pool, restricted to exp_minutes >= 20. The "sat" share is the
rows MOD-17 never saw. Record the per-slate counts.
Step 3 (channel c, T2 renormalization): for each team-game, compare sum over appeared players of
priors min_mu to 240, and the scale factor applied in stage3_t2.py lines 141-144; correlate the factor
with the pregame-pool count of expected-out/sat players. A factor that moves with sitters confirms
the channel.
Step 4 (the size): rebuild exp_minutes with the T2 normalization over the pregame pool, regenerate draws
under the same seeds (build.py RNG_SEED + 1 / + 2), re-score DD and TD on the pregame pool with the
DNP rows treated per the MOD-36 convention (the owner must name that convention; it is a design choice
this report does not make), and report DD and TD ECE, slope, bias, LL, and the paired delta with a game-
cluster bootstrap. Dev window only for any selection; the >= 2024-10-01 holdout is spent for
certification (ruling Q5), so this is a diagnostic, not a new grade of record.
Settling rule suggested: if the paired LL change is within about 2 SE and slope/ECE stay inside Bar A,
the exposure is small on DD/TD; otherwise record MOD-17's levels as appeared-pool-only.

## 8. What I checked, and how

- Read in full: BUILD-REPORT.md, build.py, grade.py, build_cop_fast.py (first 40 lines), metrics.json
  and fitted_params.json heads, the Dec 28 MOD-17 ruling, the MOD-36 ruling Q2 and Phase text, the
  comb REPORT (read, not trusted: README-level claims), engine-build stage0/1/3 code and BUILD-REPORT
  excerpts, DUCK-01 roster/universe SQL, DUCK-02 report excerpts, MOD-03e step1/step2 head, OPS-39
  section in BACKTEST-REPORT.md.
- Registry row MOD-17 read with fold/cut; its text matches the ruling.
- Not run: any code, any data. No number in this report was computed by me; all are quoted from the
  cited files. The pool conclusion rests on quoted code, not on results.

## Decision needed from Luc / parent

1. Authorize or decline the section 7 VM diagnostic (it is a re-run in the ruling's terms).
2. Whether to harmonize the MOD-17 row wording with the Dec 27 MOD-03e "tainted on pipeline identity"
   standard (this item makes no registry edit).
