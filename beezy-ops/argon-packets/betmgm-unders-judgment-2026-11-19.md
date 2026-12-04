# Packet — Judging the BetMGM unders: shadow design and pass/kill bars

Consult date: Nov 19, 2026. Reviewer: Argon/Neon (web lane). Please hold until you have the complete packet; it is a single message.

## Labeling discipline (standing, agreed Nov 18)

Label every number in your answer one of three ways: traced to this packet by section, "[Argon estimate — basis: ...]", or "[Unverified — not in packet]". An unlabeled number is treated as unverified on our side. If your answer changes any value, threshold, or default from a prior ruling of yours, tag it inline [REVISION OF ...] with old value, new value, and basis, and add a Supersedes/Revisions block at the top of the ruling.

## 1. The decision this consult informs

RES-10's distribution pop screen found the strongest surviving candidate family in our entire 47-market universe: player-prop **unders at BetMGM**. RES-15 (Nov 18, 2026) dispositioned it CANDIDATE. Our live officials (PRD-04) play **overs only**; no under family has ever had a shadow, an accrual protocol, or pass/kill bars. Luc is deciding whether this family becomes the top forward-confirmation priority for the Nov 24 / December reads. We need: a shadow design, accrual targets, pass/kill bars, and early-kill criteria — specified tightly enough to pre-register before the priced confirmation read.

## 2. Evidence (all figures traced)

Source: RES-10 pop screen (567 cells, 508 tested, 423 at n ≥ 100; 6.89M quotes against 509,597 frozen distribution rows; a cell pops at n ≥ 100 settled with the date-clustered CI excluding zero), as re-read and dispositioned in RES-15 (market-breadth-examination-2026-11-18.md).

**The BetMGM NBA under family — 12 cells pop, 9 of the 12 Bonferroni survivors in the whole screen:**

- **NBA assists unders (the family's lead cell):** +28.9% ROI [+20.8, +38.0] at the 3pp gate, n=481, Bonferroni survivor at 3pp, 5pp, and 8pp, positive in both seasons. Hit rate at or above fair on the fired slice (no winner's curse detected). Assists overs are independently dead (PRD-04 weight 0.00; LAD-04 and LAD-05 both NO), so the under is this stat's only live claim.
- **NBA points unders:** pops at all three gates (3/5/8pp), all Bonferroni survivors.
- **NBA rebounds unders:** pops at 3pp and 5pp, Bonferroni survivors.
- **NBA threes unders:** Bonferroni survivor at 3pp; pops at 5pp and 8pp.
- Family integrity checks pass: BetMGM two-sided sums are normal and its lines match consensus placement norms — this is not a stale-line or data artifact on the screen panel.

**NHL under pops at BetMGM:**

- **NHL assists unders:** +17.3% at 3pp (Bonferroni survivor), +18.0% at 5pp.
- **NHL points unders:** +16.3% at 3pp, +19.2% at 5pp — pops, but NOT Bonferroni-grade. RES-15 calls this the weakest of the three NHL candidates.
- (Context, different shape: NHL saves unders popped at 11 cells across five books but are season-unstable, +11.1% in 2024-25 vs −2.0% in 2025-26, so RES-15 rides that slice inside the ACTIVE saves market's reads rather than as a candidate claim.)

**Why the edge is book-specific, not frame-wide (RES-10 carry-in result):** the pre-registered RES-08 unders-at-close family does NOT replicate pooled (3pp: −0.5% [−1.5, +0.5], n=156,437; the 8pp pooled +2.0% carries a 14.3pp winner's-curse gap). Unders as a generic direction are not an edge; unders **at BetMGM's own line placement** are the claim.

**Forward accrual state (RES-15 fresh check, Nov 15–17, 2026 Action Network daily-banking partitions):**

- Every survivor family banked forward rows on all three days.
- **BetMGM appeared only on Nov 15**: 291 NBA rows across the four stats, 144 two-sided pairs; zero rows Nov 16–17; near-zero NHL rows. Confirmation is accruing at roughly **one day in three** at current banking quality (a banking-quality fact, not a cadence complaint).
- BetMGM's posture is unchanged on the fresh slice: median two-sided implied sum **1.070–1.071** across the four NBA stats (screen panel: 1.070; Caesars 1.071, DraftKings/FanDuel 1.060–1.068, bet365 1.058) — a normal ~7% hold, not an inflated one. Its line equals consensus only 24–58% of the time vs 80–94% for DraftKings/FanDuel, median line difference 0.0 — i.e., normal hold, own line placement, which is the candidate's premise.
- BetMGM is only **2.6% of NBA main rows** on the screen panel (thin, self-selected), and the screen panel is a closing snapshot.
- The frozen distribution frames behind RES-10 end **Nov 14, 2026**; a fully priced forward re-run is not computable until those frames are extended. The priced confirmation read is dated with the **Nov 24, 2026 cohort**.

## 3. Constraints and fences

- The screen numbers are **confirmation candidates, not promotions** (standing RES-10 rule). Nothing in your answer may treat them as a validated edge.
- PRD-04 officials play overs only and are inside gated judgment windows (day-8 read Nov 24, day-30 Dec 16; RES-11 Stage 2 judgment Dec 13). This consult designs a **separate under-family shadow**; it does not modify PRD-04, RES-11, or any live bar.
- No new standing jobs or schedulers without a cost case; the shadow must ride the existing BNK-11 daily banking and the existing screen machinery.
- Benchmark doctrine: we do not need to beat closing lines, only soft lines; dual benchmarks are reported separately, never blended. Bet sizing doctrine, if you address it: fractional Kelly on the blended fair.
- ECE ≤ 0.015 is standing calibration doctrine for served probabilities.

## 4. Questions

Q1. **Shadow design.** Specify the forward shadow for an under-only, single-book family: what exactly is logged per trigger (book price, line vs consensus, our fair, gate delta), at what snapshot(s), and graded against what outcome record? Should the shadow fire on the same 3/5/8pp gate grid as the screen, or a single gate — and if a single gate, which?

Q2. **Primary grading metric.** Given BetMGM's ~7% two-sided hold and one-day-in-three presence, should the judgment grade primarily on **settled ROI** at the logged prices, on **CLV** against a defined close, or on both with one governing? If CLV: CLV against which reference (BetMGM's own close, leave-BetMGM-out consensus close, or sharp close), given that the claim is specifically about this book's line placement?

Q3. **Accrual targets.** What n (settled shadow triggers) and G (distinct game days) floors before a verdict, per family and pooled? Size them against the screen effect sizes above and the observed accrual rate (~144 two-sided NBA pairs on a present day, ~1 day in 3). Give a hard calendar backstop date analogous to your Day-21 rule in the RFQ protocol.

Q4. **Pass / kill bars.** State measurable PASS and KILL criteria (point estimate and clustered-CI conditions on the Q2 metric, plus any calibration condition). What result pattern means "the screen pop was a closing-snapshot artifact" specifically, and how does the design detect it?

Q5. **One judgment or three?** Should NBA assists, the Tier-1 trio's under slices (points/rebounds/threes — stats whose overs are live in PRD-04), and the NHL pair (assists, points) be judged as one pooled family, as separate families with separate verdicts, or pooled-with-per-family-floors? Address the multiplicity cost of splitting vs the masking risk of pooling, given NHL points is not Bonferroni-grade and NHL assists/points have near-zero forward BetMGM presence so far.

Q6. **Early kill.** What interim result (at what n/G) kills the family before the full accrual — e.g., a negative point estimate with CI excluding the screen's lower bound, a winner's-curse gap appearing on the forward slice, or BetMGM's line-placement behavior changing (line-equals-consensus rate converging to DraftKings/FanDuel levels)?

Q7. **Cadence sensitivity.** If BetMGM's banking presence improves to daily, or degrades below one day in three, what changes in the protocol — floors, backstop, or nothing? And if BetMGM's median implied sum drifts materially from 1.070, does that alone invalidate comparability with the screen panel?
