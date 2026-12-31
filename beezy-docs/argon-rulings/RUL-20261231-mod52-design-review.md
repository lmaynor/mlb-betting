# Neon ruling: MOD-52 design review (framework backfill)
# Consult run Dec 31, 2026, 7:32-7:36 AM CT, Gemini web UI, NotebookLM "Beezy.FYI" notebook context.
# Selector verified before send: Neon selected as the highest tier offered; Thinking Level High selected; mode read "Neon High".
# Conversation: https://gemini.google.com/app/bd45a5936c2395e8
# Pack: ~/workspace/beezy/retro/neon-queue/2026-12-31-backfill-mod52.md
# FIDELITY NOTE: the Q5 item (ii) table cell ends truncated mid-sentence in the rendered answer, exactly as saved below; its full substance is stated in Q2 of the ruling.
# SAVED VERBATIM BELOW.

Executive Ruling — MOD-52 (nba-assists-thick)

The Dec 12, 2026 MOD-52 v1 grade (BELOW BAR on frozen holdout 2026-02-01..2026-04-13) STANDS AS FINAL for v1, with the defect diagnosis amended and four binding rules governing R1–R4: (1) v1's dev slope 1.000 was an in-sample Beta-calibration artifact masking raw generative overconfidence (s = 0.914, tight dispersion alpha = 0.0415 / posterior-variance loading 0.579) plus zero holdout blend lift (B3 tie at w* = 0.26); (2) the already-packaged, rebuilt R1 (w2-22r) stays the next modeling step untouched—no repackaging—but its frozen dev OOF read (slope in [0.85, 1.15], ECE <= 0.02) governs only as an internal calibration gate, requiring post-run checks on raw pre-Beta OOF slope and causal OOF blend lift, with any binding out-of-sample claim settled exclusively on untouched R4 forward BestBook tape; (3) Comb Borrows 3 & 4 (benchmark staleness tiers + two-sided exchange quote gate) and Borrow 1 Phase A (cheap leaky box-score absence ceiling test on already-loaded player_game_repaired) jump ahead of R2 and ahead of any R3 MIN-07/MIN-08 data build, while Borrow 2 (player-tracking features) is deferred out of scope for this cycle; and (4) the 58,788-row RES-07 outcome-validated join stays the permanent historical panel of record (with a mandatory pre-citation surname-collision attrition disclosure), while forward R4 grading requires a deterministic full-name/canonical player_id crosswalk.

Nothing is served or staked on this family; the 2026-02-01..2026-04-13 holdout stays permanently spent and is never re-scored; no desktop run, unpause, resubmission, or Borrow 2 data pull is authorized or requested by this ruling; and the parent branch/PR remains outside this review.

(Provenance note: unlabeled figures trace directly to the MOD-52 consult pack or cited prior rulings; added operational thresholds are tagged [Neon estimate — basis: ...] per standing labeling discipline.)

Q1 — v1 Below-Bar Verdict and Root-Cause Diagnosis

Ruling: BELOW BAR STANDS AS FINAL for MOD-52 v1 (remove AWAITING NEON REVIEW, not final from v1's grade; retain open status only for the R1 refinement track). AMEND the defect diagnosis: "rate-spread transfer" is incomplete because dev slope 1.000 was not an out-of-sample transfer baseline.

1. Why the BELOW BAR Grade Is Final

On the single-look frozen holdout (2026-02-01..2026-04-13, n = 4,480 / 496 games), v1 fails every claim-bearing test cleanly:

Standalone loss: Model LL 0.69067 vs. market 0.68631; paired gain -0.00436 [-0.00719, -0.00105] (interval entirely below zero).

B1 calibration failure: Holdout slope 0.734 (outside [0.85, 1.15]), ECE 0.0206 (above 0.02), and +1.72pp positive level bias.

B3 blend tie: At frozen dev weight w* = 0.26, blended LL 0.686309 vs. market 0.686313 (+0.000004 nats — zero incremental value).

B2 & shards closed: Overs do not reopen (over-lean -0.00622 and away -0.00708 intervals entirely below zero; under-lean -0.00264 [-0.00617, +0.00176] least bad; zero shard claims or leads).

2. Re-Reading the Defect (Three Coupled Mechanisms)

Naming the defect solely as "rate-spread transfer (dev slope 1.000 to holdout 0.734)" misstates what dev actually proved:

In-sample dev calibration illusion (why dev read 1.000): The Beta calibrator (a = 0.0137 / b = 0.3639) was fit on dev and scored on the same 7,492 dev rows. Fitting and grading a calibration map on identical rows mechanically forces slope to 1.000 and suppresses ECE (0.0105). Worse, the severe compression parameter (b = 0.3639, closely resembling thin MOD-AST-v2's calibration-carried raw slope 0.398) proves the raw generative model was already severely overconfident on dev, before the holdout ever opened.

Generative overconfidence (s = 0.914 and under-loaded predictive variance): Retaining 91.4% of raw ast36 prior spread (s = 0.914, r_pop = 4.094) paired with a tight NB base dispersion (alpha = 0.0415) and modest posterior-variance loading (0.579) produces over-narrow count PMFs and extreme tail probabilities. A static post-hoc Beta compressor cannot substitute for structural shrinkage and variance loading when Feb–Apr trade-deadline role shifts, tanking rotations, and injury absences hit—explaining both the slope collapse (0.734) and the +1.72pp Over bias.

Thin orthogonal information over the market (why B3 tied): All four context coefficients are tiny (pace z +0.0094, game-total z +0.0076, home +0.0330, rest z -0.0118), and no teammate-out assist reallocation enters the rate leg. Even if calibration repairs B1, a pure ast36 × T2 minutes model may carry limited orthogonal signal over a sharp assists consensus (consistent with MOD-AST-v2's calibration-carried pass, the Nov 1 363k-prop NBA study where assists earned c = 0.09, and the comb's seantanger/nba-props-research null).

Amended defect label for the row: "Raw generative overconfidence (s = 0.914, alpha = 0.0415 / variance loading 0.579) masked on dev by in-sample Beta compression (b = 0.3639), failing to transfer to Feb–Apr 2026 (holdout slope 0.734, bias +1.72pp, ECE 0.0206) with zero holdout blend lift (B3 tie at w* = 0.26)."

Q2 — R1 Governance, Success Read, Grading Target, and Local Smoke Evidence

(a) Does Rebuilt R1 (w2-22r) Still Govern?

Ruling: YES — keep w2-22r exactly as packaged as the family's next modeling step (zero repackaging before it runs when the owner unpauses the runner), and AMEND how its output is read via a mandatory post-run OOF check.

R1's science (joint shrinkage on s and posterior-variance loading fit strictly against dev OOF folds, then Beta calibration fit on pooled OOF predictions) directly attacks Mechanisms #1 and #2 from Q1, and the Dec 18 rebuild already passes exact v1 reproduction (r_pop 4.094185561646086, fit NLL 100004.01395421513, n = 50,630), clean OOF smoke, psquote bootstrap fix, and three-way holdout discipline. Rebuilding the zip a third time adds churn with zero scientific gain.

However, the frozen success read (dev OOF slope in [0.85, 1.15] with ECE <= 0.02) is a calibration gate only (Gate 1)—it cannot distinguish a genuine signal improvement from a well-calibrated null. Retain it unchanged as R1 Gate 1, and require three post-run reads computed strictly on R1's saved dev OOF predictions (zero holdout touch):

Raw (pre-Beta) OOF slope check: Verify structural shrinkage—not post-hoc Beta compression—is doing the work (diagnostic floor: raw pre-Beta OOF slope >= 0.75 [Neon estimate — basis: separates genuine structural repair from MOD-AST-v2's 0.398 calibration-carried regime]).

Dev OOF level bias: Verify |bias| <= 1.5pp [Neon estimate — basis: materially below v1's +1.72pp holdout failure] alongside ECE <= 0.02.

Causal OOF blend & paired LL read: Score paired day-clustered dev OOF LL of (i) R1 standalone vs. v1 OOF and vs. market, and (ii) R1-market blend (using fold-frozen w_OOF fit strictly on prior folds, never in-sample) vs. market.

If R1 clears Gate 1 and shows w_OOF >= 0.05 [Neon estimate — basis: minimum economically relevant blend weight] with positive paired OOF blend point estimate, classify as R1 DEV-GATE PASS (READY FOR R2/R3 SCREEN OR R4 FORWARD FREEZE).

If R1 clears Gate 1 while causal OOF blend gain is <= 0 (or w_OOF < 0.05), classify as R1 CALIBRATION REPAIRED — NO DEV BLEND SIGNAL. Do not freeze R1 alone for forward promotion; require signal-adding work (Borrow 1 Phase A / R2) to prove dev OOF blend lift first or park the family.

(b) What May R1 Be Graded Against if It Passes Dev OOF?

Ruling: Dev OOF alone settles only an internal refinement verdict (DEV-GATE PASS/FAIL). It NEVER settles a performance claim or promotion verdict. Because the 2026-02-01..2026-04-13 holdout is permanently spent, any binding out-of-sample grade for R1 (or an R1+R2/R3 successor) REQUIRES an untouched forward window on the R4 BestBook tape.

No playoff-tail workaround: The post-2026-04-13 rows in the RES-07 panel (2026-04-14..2026-06-13) are NBA Playoffs—small sample and structurally different starter-minutes regime—and are permanently ineligible as a substitute regular-season holdout.

Binding R4 forward closure bar (post-freeze untouched 2026-27 BestBook player_assists tape, after Borrows 3 & 4 hygiene clears):

Sample floor: n >= 1,500 settled two-sided priced rows across >= 28 active NBA game days and >= 150 unique games [Neon estimate — basis: ~50–60 assist props/day yields ~1,500+ rows in 4 weeks, sufficient to resolve ~0.0025-nat day-clustered CIs].

Calibration bar (B1): Forward slope in [0.85, 1.15], ECE <= 0.020, |bias| <= 1.5pp [Neon estimate — basis: aligns with locked B1 and flags v1's +1.72pp failure].

Information bar (B3): Dev-frozen w_dev blend beats two-sided, staleness-gated BestBook de-vigged consensus with day/game-clustered LB95 > 0.

(c) Admissibility of the Local Reduced Run (s = 0.74–0.81 vs. Base 0.914)

Ruling: ADMISSIBLE ONLY AS MECHANISTIC SANITY CORROBORATION; SET ASIDE FOR ALL GRADING OR PASS/FAIL CLAIMS.

Because the local reduced run stayed strictly inside dev (zero holdout touch) and reproduced v1's fit exactly, observing per-fold fitted s move consistently down from 0.914 to 0.74–0.81 corroborates Q1's diagnosis that s = 0.914 was structurally over-spread and confirms the optimizer moves in the right direction. It carries zero grading weight because it omits full OOF Beta calibration, full-panel ECE/slope, and causal market-blend log loss, and cannot substitute for w2-22r execution.

Q3 — Refinement Order (R1–R4) and Comb Borrows 1–4

Ruling: AMEND the row's linear R1 → R2 → R3 → R4 order. Keep R1 first in the modeling queue and R4 last as the forward settlement gate, but jump (a) Borrows 3 & 4 (read-only benchmark hygiene) and (b) Borrow 1 Phase A (cheap leaky box-score ceiling screen for R3) ahead of R2 and ahead of any R3 MIN-07/MIN-08 data build. Defer Borrow 2 (tracking features) as OUT OF SCOPE for the R1–R4 cycle.

Governing Execution Sequence

Order | Item | Role & Why Here | Settling Test / Gate
1 (Parallel — Read-Only) | Comb Borrows 3 & 4 (Staleness tiers + two-sided quote gate) + Q4 RES-07 attrition manifest | Pure benchmark/panel hygiene; requires no heavy desktop fit and protects R4 before any forward score is read. Does not reopen v1's BELOW BAR verdict (stale lines make the market worse, so removing them cannot rescue v1's standalone loss or market-independent B1 failure). | Measure BestBook player_assists one-sided share (Borrow 4) and market LL across >= 3 tip-proximity staleness tiers (Borrow 3); check RES-07 snapshot timing to determine whether v1 requires a one-line staleness footnote.
2 (Modeling Step 1) | R1 (w2-22r) | Already built, verified, and queued; fixes in-sample calibration and generative over-spread before any feature additions. | Frozen Gate 1 (dev OOF slope in [0.85, 1.15], ECE <= 0.02) + Q2(a) post-run raw-slope and causal OOF blend checks.
3 (Cheap R3 Kill Screen) | Comb Borrow 1 — Phase A (Leaky Ceiling ONLY) | Jumps ahead of R2 and ahead of any MIN-07/MIN-08 data build because box-score teammate absences are already computable from verified player_game_repaired (119,217 rows). Kills R3 cheaply if even oracle absence adds nothing. | Paired day-clustered dev OOF LL delta vs. R1 baseline (zero holdout touch). Hard kill: if leaky ceiling gain < +0.0015 nats or day-clustered LB95 <= 0 [Neon estimate — basis: a >=25% honest capture on <0.0015 yields <0.0004 nats, unresolvable forward], KILL R3 permanently and skip MIN-07/MIN-08.
4 (Modeling Step 2) | R2 (Early-season prior anchor) | Pure modeling component on already-banked box scores; runs ahead of R3 Phase B's data build (unless R1 dev OOF diagnostics show early-season rows already pass cleanly while mid/late-season rotation shifts dominate error). | Paired day-clustered dev OOF LL delta vs. R1 (LB95 > 0, variants_tried incremented +1); verify early-season shard (games 1–15 [Neon estimate — basis: standard early-season prior-instability window]) calibration recovery.
5 (Conditional Data Build) | R3 + Borrow 1 — Phase B (Honest Pre-Tip MIN-07/MIN-08 Join) | Runs ONLY if Step 3 (Borrow 1 Phase A) clears its leaky ceiling bar. Builds pre-tip causal injury_state feature alongside the Phase A ceiling. | Paired day-clustered dev OOF LL delta vs. current dev champion: must clear LB95 > 0 and capture >= 25% of the Phase A leaky ceiling (per comb Borrow 1); otherwise drop R3.
6 (Binding OOS Gate) | R4 (Forward BestBook Tape Grade) | Final untouched out-of-sample grade for the single frozen post-dev champion, with Borrow 3 staleness tier and Borrow 4 two-sided gate enforced from Day 1. | Clears Q2(b) forward floors (n >= 1,500, >= 28 game days, >= 150 unique games, B1 calibration, and B3 w_dev blend LB95 > 0).

Why Comb Borrow 2 (Player-Tracking Assist-Creation Features) Is Out of Scope Now

Unresolved external evidence: The cited repo's own estimate is a statistical null (+29e-4, CI [-81, +117], forward picks negative).

Unverified bank and mandatory legal gate: No internal tracking bank has been verified, and pulling any external source requires a recorded ToS/permission clearance first (explicitly off-limits here).

Work-test discipline: Do not open a new external data-sourcing and definition-rescaling track before R1 repairs calibration and Borrow 1 Phase A tests whether already-banked teammate-out usage/assist reallocation moves dev OOF.

Narrow future reopen condition (not for R1–R4): Reopen Borrow 2 strictly as a future MOD-52v2 candidate only if (i) a verified license-clean internal tracking bank exists or written ToS clearance is logged first, (ii) R1+R2/R3 leave an unresolved dev OOF signal gap, and (iii) it enters as a single pre-registered dev-OOF component with day-clustered CIs and an explicit variants_tried count (zero holdout touch).

Q4 — Panel Construction and the Surname-Only Limitation

Ruling: The 58,788-row RES-07 outcome-validated join (mod-ast-3pm-v2 joined_priced_rows) STANDS as the permanent historical panel of record for MOD-52 v1 and R1–R3 dev OOF comparisons. Do NOT build a retroactive fuzzy name-bridge on pre-2026-27 surname-only banks. Before citing any R1-era dev OOF grade, attach a one-time read-only attrition/collision manifest—and require a deterministic full-name-to-player_id crosswalk for 2026-27+ forward R4 grading.

Why RES-07 (58,788 rows) is the right historical panel (not the raw 1,704,170-row BP library):

The raw 1,704,170-row BettingPros library is unaggregated multi-book × multi-rung odds snapshots containing no outcome labels. Using row-by-row outcome-validated consensus rows (58,788) prevents silent label corruption on shared-surname players, and keeping the exact same panel preserves strict paired parity between v1 (fit n = 50,630, dev lined-n = 7,492) and R1.

Stated treatment for the pre-2026-27 surname-only limitation (mandatory before citing any R1-era grade):

Permanent historical restriction: Restrict all pre-2026-27 MOD-52 historical grades permanently to outcome-validated joins (frozen by SHA-256). Explicitly ban fuzzy or heuristic surname bridging on pre-2026-27 rows where outcome agreement cannot be deterministically verified.

Mandatory one-time attrition manifest (read-only script, no model refit): Before any R1-era dev OOF grade is cited, quantify and log the exact drop rate between unique active (game_date, player, line) rows in the raw BP assists library and the 7,492 dev rows (and 58,788 full-panel rows) in RES-07, isolating drops caused by surname collisions vs. out-of-window/DNP voids. If active-player surname-collision attrition exceeds > 2.0% [Neon estimate — basis: matches standing 1–2% crosswalk attrition disclosure discipline across MOD-49 and MOD-50], append a permanent selection-bias footnote naming the exact loss share and whether high-assist starters are disproportionately dropped.

Forward R4 (2026-27+ BestBook tape) crosswalk lock:

Because the surname-only limitation applies before 2026-27, forward R4 grading on BestBook player_assists must NOT inherit surname-only matching. Require a deterministic full-name-to-canonical-player_id crosswalk (zero fuzzy guessing, explicit quarantine log, active-player miss rate <= 1.0% [Neon estimate — basis: standing BestBook forward crosswalk floor established on MOD-49 and MOD-50]) verified before R4's clock opens.

(Note: If a repo-wide BNK-12 backfill later attaches BettingPros's stable player_id directly to canonical full-name box scores, a future MOD-52v2 may adopt that unified panel—but it is not a blocker for R1's dev OOF read.)

Q5 — Item-by-Item Dispositions and Ruling File Path

Item | Subject | Disposition | Governing Conditions & Notes
(i) | v1 grade (dev gate passed; holdout below bar on B1 & B3; no shard claims/leads; overs closed) | AMEND | Holdout verdict (BELOW BAR, standalone -0.00436 [-0.00719, -0.00105], B1 fail, B3 tie, no shard claims, overs closed) STANDS AS FINAL for v1. Amend dev-gate framing and defect diagnosis per Q1: dev slope 1.000 was an in-sample Beta-calibration artifact masking raw generative overconfidence (s = 0.914, alpha = 0.0415 / loading 0.579).
(ii) | R1 as named next step under its frozen success read (subject to Q2) | AMEND | Packaged w2-22r STANDS AS FINAL as next modeling step (no repackaging; owner controls desktop unpause). Amend success read so dev OOF slope in [0.85, 1.15] + ECE <= 0.02 is Gate 1 (OOF Calibration Gate) only, supplemented by mandatory post-run raw pre-Beta OOF slope, [the model's rendered Q5 (ii) cell ends here, truncated mid-sentence as shown above; the rest of the answer was reproduced as rendered.]
(iii) | Refinement order R2, R3, R4 (subject to Q3) | AMEND | Keep R1 first in modeling and R4 last for forward settlement. Jump Borrows 3 & 4 (read-only benchmark hygiene) and Borrow 1 Phase A (cheap leaky box-score ceiling on player_game_repaired) ahead of R2 and ahead of any R3 MIN-07/MIN-08 build; kill R3 if Phase A fails materiality (< +0.0015 nats or LB95 <= 0). Keep R2 ahead of R3 Phase B unless R1 OOF diagnostics isolate error exclusively to mid/late-season rotation shifts.
(iv) | Comb result (pass on adoption; borrows 1–4) | AMEND | Pass on adoption STANDS AS FINAL. Reclassify borrows: #1 = adopted as mandatory 2-phase R3 gate (Phase A cheap leaky screen -> Phase B honest >= 25% capture); #2 = deferred out of scope for R1–R4 (conditional MOD-52v2 backlog behind ToS/permission clearance); #3 & #4 = mandatory pre-R4 benchmark audits/gates (plus RES-07 timing footnote check).
(v) | Holdout status as spent (graded once, never re-scored for any refinement) | STANDS AS FINAL | 2026-02-01..2026-04-13 (n = 4,480 / 496 games) is permanently spent and never re-scored for R1, R2, R3, or any variant. The 2026 playoff tail (2026-04-14..2026-06-13) is also ineligible as a substitute holdout.

Ruling File Path and Registry Sync

Save this ruling at ~/workspace/beezy/argon-rulings/RUL-20261231-mod52-design-review.md so the checker credits it under the standing RUL-YYYYMMDD-<slug>.md convention.

When syncing the MOD-52 registry row (bundled with or following the parent's owed branch/PR for ~/workspace/beezy/mod-52-nba-assists/):

Cite ~/workspace/beezy/argon-rulings/RUL-20261231-mod52-design-review.md directly on the MOD-52 row.

Finalize the v1 verdict as v1 BELOW BAR (FINAL — NEON DESIGN REVIEW COMPLETE); R1 (w2-22r) QUEUED (DEV-GATE REFINEMENT PENDING OWNER SCHEDULING), replacing AWAITING NEON REVIEW, not final.

Record directly on the row: (a) Q1's amended defect diagnosis (in-sample dev Beta compression masking raw over-spread/under-dispersion), (b) Q2's post-run OOF checks and R4 forward settlement requirement, (c) Q3's reordered sequence (Borrows 3 & 4 + Borrow 1 Phase A ceiling screen before R2/R3 build; Borrow 2 deferred out of scope), and (d) Q4's permanent historical restriction to outcome-validated joins plus pre-citation attrition manifest requirement.

Settling measurement: The checker verifies ~/workspace/beezy/argon-rulings/RUL-20261231-mod52-design-review.md exists on disk and is cited by MOD-52; no R1-era dev OOF grade is cited without the Q2(a) post-run OOF checks and Q4 RES-07 attrition manifest attached; no MIN-07/MIN-08 injury build executes before Borrow 1 Phase A clears its leaky ceiling bar; and no R4 forward grade opens before Borrow 3 staleness tiers, Borrow 4 two-sided filtering, and the 2026-27 canonical player_id crosswalk (<= 1.0% active-player misses) are locked.
