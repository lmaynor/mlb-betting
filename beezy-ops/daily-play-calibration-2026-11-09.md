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
