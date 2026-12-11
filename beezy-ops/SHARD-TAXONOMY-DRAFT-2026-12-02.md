# SHARD TAXONOMY — parent draft for Neon refinement (Dec 2, 2026)

Luc's direction (Dec 2, 10:40 CT): define blanket context conditions ("shards") once,
apply them uniformly across families, and grade models shard by shard instead of only
pooled. Goal: find where a model is trustworthy and where it is not, with conditions
knowable BEFORE the event. This draft is the parent's taxonomy; Neon refines cut
points and the statistical protocol; the locked version becomes a standing spec.

## What a shard is
A shard is a slice of the graded population cut on ONE blanket-context axis. Every
axis value must be knowable at decision time (pre-tip for pregame, pre-fire live).
Axes may never be cut on outcomes, realized results, or the model's own error on
that row. Shards are for DIAGNOSIS and ELIGIBILITY (where may this model be
trusted, at what weight), not for refitting per shard (that fragments the data).

## Draft axes (v0)

Personnel and availability:
- A1 Goalie status (NHL): confirmed starter as assumed / backup starting /
  unconfirmed at price time. (Known gap: goalie confirmation timestamps are
  live-capture only going forward.)
- A2 Star availability: no starter out / rotation player out / high-usage player
  out (bands by the absent player's minutes or usage share).
- A3 Rest state: rest-days differential bands; B2B flag; 3-in-4 flag.

Market shape:
- B1 Expected-margin band (market spread): near pick'em / moderate / blowout
  range. Cut points per sport TBD.
- B2 Total band: low / mid / high vs the league's own distribution that season.
- B3 Price band of the graded side: heavy favorite / mid / longshot (probability
  bands, e.g. <0.35 / 0.35-0.65 / >0.65). Our slope failures live at the extremes.

Model context:
- C1 Model-vs-market disagreement band: inside the dead zone (MOD-03e: inside
  ~0.35 SD carries no signal) / moderate / large.
- C2 Strike-vs-mean distance (props): line below / near / above the player's
  projected mean (the saves line-1.5 bucket defect was found on this axis).
- C3 Panel dispersion band at price time: tight / normal / wide (we gate on
  dispersion already; grade on it too).

Game and team context:
- D1 Pace band (NBA props): game total pace tertiles.
- D2 Home / away; divisional game flag.
- D3 Season phase: first 20 team games / mid / late + postseason flag (the
  assists anchor-shrinkage effect was an early-season phenomenon).

Data quality:
- E1 Tape freshness at price time: fresh / aging / stale per the tape layer's
  per-(source, phase) TTLs.
- E2 Coverage: full panel (K>=4) / thin panel.

## Protocol (the anti-fishing rules — the part that keeps this honest)
1. The taxonomy is versioned and frozen before any grading run that consumes it.
   Adding or re-cutting an axis creates a new version; verdicts under an old
   version do not carry.
2. Uniform application: the same axes, same cuts, every family. No per-model
   bespoke shards invented after a pooled failure.
3. Minimum n per shard (draft: >= 200 graded rows); below that the shard reports
   THIN and carries no verdict.
4. Every shard reports the full grading triple (paired LL vs the family's stated
   baseline, ECE, slope, bias) plus its n. No cherry-picked metric.
5. Multiple-comparison discipline: with ~15 axes x several cuts, some shards pass
   by chance. A shard pass on historical banks is a HYPOTHESIS. It changes a
   model's treatment (weight, eligibility, arming) only after it confirms on
   forward shadow slates the taxonomy was not tuned on, at a pre-stated number
   of slates.
6. Historical re-slicing of already-graded banks (saves, rebounds, points,
   CBB-GL, NHL-GL) is diagnosis only and is labeled as such in every report.

## First applications once locked
- Diagnosis re-slice of the banked grades: NHL-GL kill (was it uniform, or is
  there a surviving shard, e.g. confirmed-starter close games on the goals-engine
  rates baseline), CBB-GL ECE fail (does the fail concentrate in a shard),
  saves (line-1.5 bucket already implicated), rebounds band, MOD-03e dead zone
  (already an axis-C1 result).
- Pre-registered forward grading: Dec 5-9 NBA game-line paper shadow, Dec 7-12
  rebounds shadow race, NHL goals Track A slates.
