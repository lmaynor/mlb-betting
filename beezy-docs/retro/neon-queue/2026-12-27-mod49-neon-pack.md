# Neon consult pack: MOD-49 nba-steals-thick, design review owed on the preregistered bottom-up Steals model before the heavy phase runs

Date: Dec 27, 2026. Registry: MOD-49 nba-steals-thick (thick-model queue slot #8; the framework checker lists it OWED-BOTH as of the Dec 18 second run in FRAMEWORK-BACKFILL-2026-12-18.md; a comb now exists on branch beezy-ops/sonnet-comb-mod49, so the Neon half is what remains). Related, as the registry names them: MOD-28 (mod-stl-v2, the incumbent), MOD-14 (mod-stl-v1, its parent), OPS-39 (fleet-backtest-program, which graded the steals family), OPS-46 (stl-blk-desk-wiring, shadow wiring of MOD-28), MOD-50 (nba-blocks-thick) and MOD-52 (nba-assists-thick) (the row text of MOD-52 shares the missing injury-join flag), RUL-20261201-B-per-market-refit-program (Market 6, Steals, and Amendment 1).

Decision this unblocks: the Neon design review pass that the row's own PENDING list names ("Neon review pass saved verbatim under argon-rulings/"), which is the Neon half of the framework gate for MOD-49. Nothing is fit, served, weighted, or armed on the strength of this pack, and nothing places money. The heavy phase is a separate gate (memory) that a ruling does not move.

READ FIRST, before submitting (what is and is not on git, and what contradicts or needs a precision note):

1. **Nothing of MOD-49 has run; there is no landed grade, so the landed-grade table at the end is blank on purpose.** The row says "no fit run, no grade claimed". The registry refresh of Dec 27 still lists MOD-49 under "heavy phase HELD on the memory gate (or other gates)". The row's report file MOD-49-NBA-STEALS-THICK-2026-12-11.md is NOT on git (I searched the repo for the name and for any mod-49 path; the only MOD-49 text on git is the registry row and two bookkeeping mentions). The preregistration, the report's section 6 panel schema, the queue section 3, and all the loaded data tables are therefore known to this pack only through the row text. Every number about the data ("119,217 rows", "81,442 rungs", and so on) is the row's statement; the one on-git cross-check is in Fact 3.
2. **Possible contradiction on the holdout window, flagged for Question 1.** The row says the frozen holdout (2026-02-01 to 2026-04-13) is "deliberately not the incumbent's window". On git, the incumbent MOD-28 was graded on an open-ended holdout rule, "games >= 2024-10-01, exp. minutes >= 20", extended through 2026-27 to Dec 1, 2026 (38,022 player-games), with per-season bias reported for 2024-25, 2025-26 and 2026-27. The Feb 1 to Apr 13, 2026 window lies inside that rule, and MOD-28 and OPS-39 results on it have been read. If "the incumbent's window" means the one window MOD-28 was graded once on, the statement may be true in a narrower sense; the row does not say. The pack does not decide which.
3. **The incumbent's design choices were made after seeing results on a window that overlaps this build's dev and holdout windows.** MOD-14's two failed bars (bias, dispersion) were the reasons for MOD-28's two repairs; MOD-28's opponent-turnover context (gamma) was adopted "under v1's pre-set rule: holdout paired win beyond 1.96 SE"; and the new row says it uses "opponent turnover propensity" as a leg. The row does not say whether any parameter or feature choice in MOD-49 is carried from those holdout-informed decisions. Question 1 asks.
4. **The OPS-39 steals grade is of MOD-14 (v1), not MOD-28 (v2).** The registry row for OPS-39 says "NBA steals" with priced-frame slope 0.737 and bias -2.90pp; its report labels the family "nba_steals (MOD-14)". Do not read those as MOD-28 numbers. The MOD-28 priced-slice numbers are in Fact 2.
5. **The comb found nothing to adopt** (verdict: pass on adoption, five small diagnostics to borrow). It states no contradiction with the row. It did not read the MOD-49 report file either.
6. **The checker half.** The framework gate needs: comb or skip note, Neon ruling file, build/grade report, registry row (FRAMEWORK-BACKFILL-2026-12-18.md). The comb exists on a branch and the registry row still owes a comb note (the comb report says so). The build/grade report half cannot exist until the heavy phase runs. A Neon ruling on the design therefore does not by itself turn the row to OK, and I do not claim that it does.

## Fact 1: the row's status and bar, quoted verbatim (ASCII-fied: the row's long dashes are written "--"; numbers and dates are unchanged; the row text is split here only at its own headings)

Status, as the row opens:

> **LIGHT PHASE DONE Dec 11, 2026 (thick-model queue slot #8) -- dedicated bottom-up Steals model preregistered; heavy phase HELD on the memory gate (Dec 11: dispatcher measured 279 MB available, lane re-check 466 MB available, vs the standing 1.5 GB floor; no fit run, no grade claimed, no fleet process touched); AWAITING HEAVY PHASE + NEON REVIEW, not final.**

Incumbent state (the thin form this replaces):

> Incumbent state (the thin form this replaces): MOD-28 / mod-stl-v2, a shared-engine NB component promoted as a blend component at c* = 0.28 (P = 1.000, n = 17,969 K>=3 priced lines) with all five population bars PASS (ECE 0.0040, slope 0.973, bias -0.06pp via its causal walk-forward layer), but on the K>=3 priced slice it reads slope 0.731, bias -1.08pp, LL 0.6769 vs consensus 0.6716 -- it does not beat consensus standalone.

Design:

> Design (first-basket template, fundamentals only, market odds witness/grading only): full NB count distribution from three causal legs convolved -- T2 minutes distribution (not a point estimate), a steal-rate leg with own features (opponent turnover propensity split by opponent ball-handler concentration, ball-handler exposure proxy from starter/closing overlap, pace/possession environment from T1 pace_g and team-game possessions, home/rest, teammate availability via priors/T2 state), and a per-evidence-tier dispersion leg; one Beta calibration fit on the dev window only and frozen (the incumbent's in-holdout walk-forward level layer is deliberately NOT carried, so the holdout measures the model).

Data verified by loading (the row's claim; not on git):

> DATA VERIFIED BY LOADING (light phase): player_game_repaired.parquet 119,217 rows, 2022-23 to 2026-27, stl on every row (zero nulls, mean 0.731); priors_v2_snapshots 119,217 rows to 2026-12-01 with stl36 mu/var/EWM complete; t2_minutes_mixture 119,217 rows; team_game 11,130 + t1_game_priors 11,130 (pace_g complete); BettingPros steals panel 81,442 rungs (48,915 K>=3, 18 independent books in the 399,879-row per-book file, 64,272 player-games joined to outcomes per the extraction record; 13,724 panel rows carry no realized outcome -- heavy phase must drop/resolve explicitly); BestBook tape carriage verified by loading (6,750 player_steals rows in the first rolled segment alone, Nov 30, 2026; 689 rolled segments + live segment current Dec 11, 2026; name-string join required forward).

Flag, as the row states it:

> FLAG: no local injury_state parquet exists in engine-build/tables -- availability reaches this family causally through priors/T2 today; materializing the direct MIN-07/MIN-08 injury join is heavy-phase assembly step 1, verified-by-loading before any feature uses it.

**The bar. The row carries ONE preregistered bar with five parts (B1 to B5), locked Dec 11, 2026 before any MOD-49 fit or forward result. Quoted verbatim:**

> PREREGISTERED BAR (locked Dec 11, 2026, before any MOD-49 fit or forward result): fit 2022-23 to 2024-25, dev calibration 2025-10-21 to 2026-01-31 frozen, frozen holdout 2026-02-01 to 2026-04-13 graded once (deliberately not the incumbent's window), incumbent form reproduced in-run on identical rows as paired control; B1 calibration floor ECE < 0.022, slope [0.85, 1.15], |bias| <= 1.25pp on population AND lined rows; B2 priced-slice repair: K>=3 slope >= 0.85 and |bias| <= 1.25pp (the headline bar; B1 without B2 is a FAIL for this build's purpose); B3 paired LL vs reproduced MOD-28 v2 shipped form, game-clustered LB95 > 0; B4 blend witness c* >= 0.15, P >= 0.90, n >= 600, reported against the incumbent's 0.28; B5 dispersion IQR at line 0.5 >= 0.14; consensus LL is witness only, never a bar.

Grading, as the row states it:

> GRADING: BettingPros historical panel immediately at heavy phase + BestBook tape forward; the Dec 15 liquidity gate (queue sec.3) is this family's live-rep step and is not moved by this build.

Sharding, as the row states it:

> SHARDING (Dec 10 directive, in the report sec.6 panel schema): every grade sharded by confidence band, edge band, price band, line/rung, home/away, role + minutes tier, steal-rate (usage) tier, opponent-TOV tier, pace tier, rest, game-total environment, opponent-strength tier -- every dimension a stored panel column; a shard is a claim only at ~100+ settled rows with its interval entirely above zero.

What the row says is still pending (its definition of done):

> PENDING (definition of done): heavy fit + grade (one staged pipeline when MemAvailable sustains >= 1.5 GB), code branch/PR in lmaynor/mlb-betting under beezy-ops/ (code only), Neon review pass saved verbatim under argon-rulings/, parent verification.

For comparison, the standing bars the registry elsewhere attaches to a steals model (copied from their sources; I am not choosing among them):

- RUL-20261201-B-per-market-refit-program, Market 6 (beezy-ops/argon-rulings/), the bars for MOD-STL-v1: "b_cal in [0.85, 1.15]" plus "IQR(p_STL | L = 0.5) >= 0.14"; "ECE < 0.028 and positive log-loss blend weight c* >= 0.15 vs BestBook panel on n >= 600 historical/pregrade lines"; liquidity gate: "Remains in Tier 1 shadow until the Dec 15 Prop Liquidity Recorder read verifies that Kalshi bid-ask + fee drag on NBA Steals is < 65% of model median edge." Amendment 1 of the same file adds the Minimum Predictive Dispersion Bar: "IQR(p_model) >= 0.14 at the primary market line in addition to b_cal in [0.85, 1.15] and c* >= 0.15."
- RUL-20261201-models-wiring-calibration, Tier 2 (the 3-tier ladder, as MOD-03's row quotes it): n >= 2,000 graded lines, slope in [0.80, 1.15], level bias <= 1.5pp, a blend weight in [0.15, 0.40] with bootstrap lower bound > 0, and 7 verified shadow slates with mean CLV >= +1.5c.
- MOD-28's five bars (the incumbent's grade, Fact 2): ECE < 0.028, slope [0.85, 1.15], |bias| under 1.25pp, dispersion IQR at L = 0.5 at least 0.14, blend witness c* at least 0.15 with P at least 0.90 and n at least 600.

Note on the comparison: MOD-49's B1 ECE ceiling (< 0.022) is tighter than the 0.028 the incumbent was graded against, B1 adds the lined rows to the population, and B2 is a priced-slice bar that the standing steals bars above do not contain. B3 (paired LL against the reproduced incumbent) has no counterpart in the standing bars.

## Fact 2: landed evidence on the incumbent (from git; the incumbent is the control, not MOD-49)

All numbers below are labeled as the source labels them. Everything here is a holdout-window out-of-time grade on the BettingPros closing panel; none is a live, forward, or realized-money record (CLV is forward-only for this family and none is on git).

MOD-28 / mod-stl-v2 (beezy-ops/mod-stl-v2/BUILD-REPORT.md, outputs/metrics.json, outputs/kill_ledger_row.json; built Dec 3, 2026). Holdout: games on or after 2024-10-01, expected minutes at least 20, n = 38,022 player-games (v1 was n = 34,035; the difference is the 2026-27 season's first 3,987 qualifying player-games from the OPS-40 trunk extension).

| Item | v1 reproduced in-run | v2 static form | v2 shipped (walk-forward) | Bar | Result |
|---|---|---|---|---|---|
| ECE (population) | 0.0165 (published) | 0.0139 | 0.0040 | < 0.028 | PASS |
| Slope (population) | 0.980 (published) | 0.977 | 0.973 | [0.85, 1.15] | PASS |
| Bias (population) | -1.64pp | -1.39pp | -0.06pp | under 1.25pp | PASS (the pass belongs to the causal layer; the static form fails) |
| IQR(p) at L = 0.5 | 0.1342 | 0.1447 | 0.1428 | at least 0.14 | PASS (margin 0.003 as shipped, per the report) |
| Blend witness (K>=3 priced) | c* 0.26, P 1.000 (published) | c* 0.28, P 1.000 | c* 0.28, P 1.000, n 17,969 | c* >= 0.15, P >= 0.90, n >= 600 | PASS |

Price grade as the MOD-28 report states it (priced holdout rows, outcome-validated join 67,259 of 67,718 eligible, 99.3 percent):

| Set | Model shipped | Model static | Consensus | Flat prior |
|---|---|---|---|---|
| All lines, n = 37,410 | LL 0.6753, slope 0.745, bias -0.67pp | LL 0.6772 | LL 0.6714 | LL 0.6964 |
| K>=3 only, n = 17,969 | LL 0.6769, slope 0.731, bias -1.08pp | LL 0.6783 | LL 0.6716, slope 0.942 | LL 0.7041 |

Arithmetic from those stated log losses, not a number in the report: the shipped model's log loss is higher (worse) than consensus by 0.0039 on all lines and by 0.0053 on K>=3. The report says "The model does not beat consensus standalone on priced rows; it earns its keep in the blend." Blend witness: c* 0.28, bootstrap mean 0.278, P(c* > 0) = 1.000 (B = 1,000 game-cluster resamples), blend LL 0.67079 vs consensus 0.67164 (difference 0.00085, my arithmetic). Kill-ledger row: baseline (flat prior) LL 0.70414, treatment 0.67689, paired SE 0.00184, slope before 0.439, slope after 0.731, verdict PASS. Walk-forward layer: one intercept per (calendar month, line), fit on strictly earlier holdout games only, shrunk by n / (n + 2000), clipped to [-0.6, 0.6]; the report calls it "a deployment-form component". Fitted: s_max 0.65, k 10, alpha 0.025, gamma 0.78 (fit window: games before 2024-10-01, 55,665 rows).

Process note in the MOD-28 report: its first run keyed the shrinkage weight to the wrong unit (shipped bias -0.83pp), was caught on review of the delta diagnostics, fixed to the declared unit and rerun end to end.

Declared limits in that report: the bad-pass / lost-ball channel decomposition was not built ("a data build, not a refit"); 13,724 of 81,442 priced rungs (16.9 percent) carry no player bridge and no realized outcome; shipped standalone priced slope 0.73 and bias -1.08pp "say the books' selected slice grades harder than the population".

MOD-14 / mod-stl-v1 (beezy-ops/mod-stl-v1/BUILD-REPORT.md, built Dec 2, 2026): PARTIAL, 3 of 5 bars (bias -1.65pp vs a 1.25pp cap; IQR 0.134 vs 0.14 floor; ECE 0.0165, slope 0.980, c* 0.26 passed). Holdout n = 34,035 player-games.

OPS-39 fleet backtest (beezy-ops/backtest-program/BACKTEST-REPORT.md and lanes/nba_results.json; graded MOD-14, v1, on the priced frame, seasons 2024 and 2025, pushes excluded, n = 37,386): log loss 0.67743 (model) vs 0.67142 (consensus), paired gain -0.00601 +/- 0.00098 (95 percent CI -0.00790 to -0.00400; the gain is negative with the model's log loss above consensus, so the model loses head-on); ECE 0.0315, slope 0.737, bias -2.90pp; blend test best w = 0.30, gain +0.00175, CI +0.00117 to +0.00233; ROI at the uniform fire rule (edge >= +2.5pp settled), 21,063 fires, best price +2.67 percent (CI +1.28 to +4.13), median book -0.74 percent (CI -2.08 to +0.67). Verdict BLEND-ONLY. Realized-price ROI here is on closing quotes from banked books, a backtest label, not a live record. The report notes priced populations "grade harder than full populations in every priced family".

Shadow wiring (OPS-46 row, Dec 3): MOD-28 at blend 0.28 is wired in SHADOW mode into the props taker desk through a family shadow evaluator, with no order path; the family pregame generator is live and "tonight it emitted steals 32 prob rows" with shadow FIRE decisions flowing. No settled CLV or P&L for it is on git. The Dec 15 liquidity read is named as the live-flip gate; I did not find its result on git.

## Fact 3: the data the row relies on, as far as git shows it

On git: beezy-ops/backtest-frame/extraction_coverage_nba_steals.json (the extraction record for the BettingPros steals panel). Its counts: close rows 799,644; player-games priced 77,192; rungs priced 81,442; K>=3 rungs 48,915; joined player-games 64,272; ambiguous 2,533; unmatched 10,429; join rate 0.8326; outcome available true.
These match the row's "81,442 rungs (48,915 K>=3 ... 64,272 player-games joined to outcomes)". Two items do not reconcile on git: the row's "399,879-row per-book file" and "18 independent books" are not in that JSON (the JSON's close-row count is 799,644, a different object as far as I can tell); and ambiguous plus unmatched (2,533 + 10,429 = 12,962) differs by 42 from priced minus joined (77,192 - 64,272 = 12,920). The row's "13,724 panel rows carry no realized outcome" matches the MOD-28 report's "13,724 of 81,442 rungs", and 81,442 - 13,724 = 67,718, the same "eligible" count in the MOD-28 price grade.
Not on git: player_game_repaired.parquet, priors_v2_snapshots, t2_minutes_mixture, team_game, t1_game_priors, the BestBook tape segments, any MOD-49 code or output. The window-level counts (how many K>=3 priced lines fall in 2026-02-01 to 2026-04-13) are not on git and the row does not state them.

## Fact 4: the comb verdict and borrow list (beezy-docs/research_notes/mod49-comb/REPORT.md on branch beezy-ops/sonnet-comb-mod49; combed Dec 27, 2026, README and four files read, nothing run, no one contacted)

Verdict, quoted: "Pass on adoption. Borrow five small diagnostics and grading habits (below). No public repo beats, or even matches, the MOD-49 design." Of about 35 NBA player-prop repos surfaced, four mention steals and two do anything with them. The only outside steals result found is a null graded on ROI (a repo's own README claim: top-10 percent edge slice n = 2,635, steals Negative Binomial ROI +2.83 vs +2.83 for a blind under); the comb calls it weak evidence either way. Nothing public splits steal rate by opponent ball-handler concentration, uses a starter/closing-overlap exposure proxy, or convolves a minutes distribution with a rate leg for steals. All outside numbers are repository authors' claims, unverified. Contradictions with the row: none found.

Each borrow, with the settling test the comb gives it. Any added arm counts toward the variants-tried tally (comb text). None changes a preregistered threshold.

1. Player-clustered bootstrap next to the game-clustered one (from sportsdataverse-py, MIT). Serves B3. Settling test: report B3 on the frozen holdout under both clusterings; if the player-clustered LB95 is not above zero while the game-clustered one is, B3 is recorded as PASS-game / FAIL-player and the verdict says so. An added report line, stated before the run.
2. Pseudo-minutes tier shrinkage as an ablation arm for the steal-rate leg (same source). rate = (stat_sum + k x tier_rate) / (min_sum + k), minutes-and-role tiers, k chosen by CRPS on the dev window only. Settling test: one extra arm, paired LL against the leg as preregistered on identical rows; keep only if both the game-clustered and player-clustered LB95 are above zero, otherwise record as null. Also a ready shard: stratify paired LL by games-played bucket (a source claims the gain is in a player's first 10 games and is about zero after 30).
3. Blind-side baseline on identical rows as a stored panel shard (from new-wagerproof, no license, idea only). Serves the sharding directive and B2. Settling test: report realized over-rate minus de-vigged consensus over-probability per rung on the holdout; if that gap alone has the sign and a comparable size to the incumbent's priced-slice bias, then B2's |bias| bar is partly measuring the market and the report must say so before B2 is read as a model failure. Diagnostic only.
4. Empirical-bucket cross-check against the parametric Negative Binomial (same source). Bucket dev rows by predicted mean (train-only quantile edges), read the empirical survival at each rung, score on the holdout against the Beta-calibrated NB on the K>=3 priced slice, paired. Settling test: if the empirical bucket beats the calibrated NB with a paired game-clustered LB95 above zero, the parametric shape or the dispersion leg is the bottleneck for B2. The source's own steals table has the bucket worse than NB.
5. CRPS as a secondary dev-window score for choosing dispersion and shrinkage (sportsdataverse-py). Settling test: pick the per-tier dispersion by dev-window CRPS as a labeled variant and compare its paired LL at the rungs; dev window only, frozen before the holdout is touched.

## Questions for Neon

Each question carries the evidence it needs; the numbers are in Facts 1 to 4. The smallest set I could find whose answers would settle the next step (whether the preregistered design may go to its heavy phase as written, or what must change first).

**Question 1. Is the Feb 1 to Apr 13, 2026 window a sealed holdout for this build?** Evidence: the row says the holdout is "deliberately not the incumbent's window"; on git, the incumbent was graded on all games on or after 2024-10-01, which includes the whole of that window (READ FIRST 2); the incumbent's dev-era failures (bias, dispersion) were diagnosed on that same holdout, its repairs were aimed at them, and its opponent-turnover context was adopted on a paired win measured there (READ FIRST 3); MOD-49's dev window (2025-10-21 to 2026-01-31) also lies inside the incumbent's holdout rule; and OPS-39 graded MOD-14 on 2024 and 2025 seasons of the same panel. The row names a frozen holdout "graded once" and the standing doctrine is to fix thresholds on a dev split and score held-out data once. Questions inside this one: (a) does the holdout count as untouched for MOD-49's purposes, given that the incumbent, whose structure MOD-49 inherits in part, was tuned in-sample on an overlapping period? (b) if not, what would stand as the held-out set (the forward BestBook tape from Dec 11, 2026 is named in the row as the live-rep grading path; its size is not on git)? (c) must any carried-over component (opponent-turnover propensity, shrink form, dispersion floor) be declared as informed by that window?

**Question 2. Which bar governs, and below what n is a bar "undetermined" rather than pass or fail?** Evidence: the row's bar is B1 to B5 (quoted in Fact 1), with B2 as "the headline bar; B1 without B2 is a FAIL for this build's purpose", and B4 and B5 as witnesses to be "reported against the incumbent's 0.28". The standing steals bars and Tier 2 ladder (Fact 1, last list) differ: ECE < 0.028 against B1's < 0.022, bias under 1.25pp against the ladder's 1.5pp, slope [0.85, 1.15] against the ladder's [0.80, 1.15], and the ladder adds n >= 2,000 and seven shadow slates with mean CLV >= +1.5c, which B1 to B5 do not mention. The incumbent reads K>=3 slope 0.731 with consensus on the same rows at 0.942 (Fact 2); OPS-39's method note says the priced slice grades harder than the population in every priced family. B2 asks the model to reach 0.85 on that slice. The holdout is about 72 days; the K>=3 priced n inside it is not on git, and the incumbent's K>=3 n was 17,969 over its holdout (games on or after 2024-10-01). State which set of bars is the governing one for MOD-49 (the row's B1 to B5 alone, B1 to B5 plus the ladder, or other), and whether a minimum priced n (and for B2 a minimum n for the slope interval) is needed so that a thin window reads UNDETERMINED instead of PASS or FAIL. (I have not computed the standard error of a K>=3 slope at any n; that number is not on git and is unproven here.)

**Question 3. Which incumbent form is the paired control for B3, and which fit window does it use?** Evidence: B3 is "paired LL vs reproduced MOD-28 v2 shipped form, game-clustered LB95 > 0". The shipped form includes a walk-forward monthly intercept layer fit on earlier holdout games; the new model deliberately does not carry one ("one Beta calibration fit on the dev window only and frozen"). The static v2 form (no layer) fails its own bias bar at -1.39pp (Fact 2). So B3 as written compares a frozen model against an incumbent that re-centers inside the holdout window. The row does not say whether the control is refit on the new fit window (2022-23 to 2024-25) or kept at the incumbent's own fit window (before 2024-10-01), nor whether a second control (the static form) is reported. Also: the incumbent loses to consensus standalone on priced rows (Fact 2, my arithmetic 0.0039 and 0.0053), and the row makes consensus "witness only, never a bar". Does B3 against the shipped incumbent, the static incumbent, or both, answer the question the row exists to ask?

**Question 4. Multiplicity: what counts as a variant, and does it apply to the shard claims?** Evidence: the row states one preregistered design, one bar of five parts, and no variants tried yet (no fit has run); the row lists 12 shard dimensions, each a stored panel column (confidence band, edge band, price band, line/rung, home/away, role plus minutes tier, steal-rate tier, opponent-TOV tier, pace tier, rest, game-total environment, opponent-strength tier), and says "a shard is a claim only at ~100+ settled rows with its interval entirely above zero". The comb's five borrows are each a possible added arm (borrow 1 is an added report line only). The incumbent's grade record has its own variant history (MOD-14 to MOD-28, one iterate step; the nested constant-shrink arm lost by 12.7 fit-LL points). Decide: (a) is a shard claim made at one interval each with no correction, or is a multiple-testing penalty applied across the 12 dimensions and their levels (the number of levels is not stated in the row)? (b) may any borrow enter before the fit as a labeled secondary arm counted in the tally, or does the lock of Dec 11 bar adding arms; and if one enters, which counts toward the tally? (c) is B1 to B5 itself a family to be penalized (five parts, all required)?

**Question 5. The 13,724 outcome-less panel rows: drop or resolve, and how is selection checked?** Evidence: the row says the heavy phase "must drop/resolve explicitly". The extraction record on git: 81,442 rungs; 64,272 player-games joined; 2,533 ambiguous; 10,429 unmatched; join rate 0.8326; the MOD-28 report puts it as 13,724 rungs (16.9 percent) with no player bridge and no realized outcome, and calls closing that gap "a data build, not a refit" for its own channel work; the MOD-49 row adds that the BestBook tape needs a name-string join forward. The unmatched rows are those the name join cannot place; whether they are random with respect to steals rate (for example, name-format problems on particular teams or players) is not on git and not measured. B2 and B3 are scored on joined rows only. State the rule (drop all; resolve ambiguous by a named rule; resolve by a data build before the heavy phase), and whether the report must show the bars on the joined subset with a sensitivity check against the dropped rows' observable features (line, book count, team) so that a non-random drop cannot pass silently.

**Question 6. What is being reviewed, and when?** Evidence: the row's order is: heavy fit and grade, then code branch/PR, then "Neon review pass saved verbatim under argon-rulings/", then parent verification. This pack asks for a review of the preregistered design before any fit, which is the one time a bar can be amended without it counting as a result-informed change. Also the row states: "no local injury_state parquet exists in engine-build/tables -- availability reaches this family causally through priors/T2 today; materializing the direct MIN-07/MIN-08 injury join is heavy-phase assembly step 1, verified-by-loading before any feature uses it." Is the Neon pass wanted (a) on the preregistration as written now, with the bar amendable until the heavy phase starts, (b) after the grade as the row orders, or (c) both? And, for the availability leg, does the review treat "availability through priors/T2 only" and "direct injury join added" as the same model or as two variants (relevant to Question 4)?

What a ruling on these would unblock (stated as consequences only): whether the heavy phase may run on the preregistration as written when the memory gate (the standing 1.5 GB floor; the row records 279 MB and 466 MB available on Dec 11) allows; whether the heavy phase's grade can be cited as a held-out grade; and the Neon half of the framework gate for this row. The Dec 15 liquidity gate for Kalshi steals, and any live or shadow weight, are not moved by this pack.

## Landed grade for MOD-49 (blank: no fit has run, and the row's outputs are on the VM, not on git)

Fill from the heavy-phase output only after it runs. Do not fill from the incumbent's numbers, and do not estimate.

| Bar | Threshold (row) | MOD-49 population | MOD-49 lined rows | Paired control value | Result |
|---|---|---|---|---|---|
| B1 ECE | < 0.022 | | | | |
| B1 slope | [0.85, 1.15] | | | | |
| B1 bias | <= 1.25pp abs | | | | |
| B2 K>=3 slope | >= 0.85 | n/a | | | |
| B2 K>=3 bias | <= 1.25pp abs | n/a | | | |
| B3 paired LL vs MOD-28 v2 shipped (game-clustered LB95) | > 0 | n/a | | | |
| B4 blend witness c* (incumbent 0.28) | >= 0.15, P >= 0.90, n >= 600 | n/a | | | |
| B5 IQR at line 0.5 | >= 0.14 | | | | |

Also to record when filled: the window's K>=3 priced n, the number of dropped panel rows (Question 5), the games-played-bucket and blind-side shards from borrows 2 and 3 if admitted, and the shard counts at 100+ settled rows.

## What is NOT being asked

- No fit, serving, weight, flag, scheduler, or deploy change; no order or spend. MOD-28 stays the incumbent and its shadow wiring (OPS-46) is untouched.
- No change to the incumbent's grade or to MOD-14 / MOD-28 records, which are closed and on git.
- No ruling on the Dec 15 Kalshi liquidity gate, and no live-execution question.
- No question about the heavy phase's memory gate (an operations hold, not a design question).
- No adoption of any outside repository or code; the comb recommends none and no owner was contacted.

## What I did not check

- Anything on the VM or desktop: the MOD-49 preregistration and report file, loaded tables, the BestBook tape segments, any MOD-49 code or output; and whether any heavy-phase run has started after the Dec 27 registry refresh.
- The Dec 15 liquidity gate result and any settled CLV, shadow fire P&L, or realized record for MOD-28's shadow decisions: not found on git.
- The incumbent's artifacts not on git (graded_rows.parquet, joined_priced_rows.parquet, build.log); I read only its BUILD-REPORT.md and the three small JSONs.
- The sample size of the Feb 1 to Apr 13, 2026 window, the sampling error of a K>=3 slope at that size, and the expected number of shard cells at 100+ rows: unproven.
- Whether MOD-49's opponent-turnover leg and shrink form share parameters with MOD-28 beyond what the row says: the row does not say.
- The comb's outside-repo claims (hit rates, ROI, CRPS z values): unverified, repository authors' statements.
- I changed nothing in WORKSTREAMS.md and wrote no code; this file is the only change.
