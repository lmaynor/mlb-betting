# UFC Cross-Book Dispersion Measurement — 2026-11-11

**Verdict up top: the niche thesis is mostly closed on evidence.** On 2,832 UFC
fights with multi-book prices (2021–2026), the derivative menus are **not**
wider than the moneyline in de-vigged probability points: method-of-victory
median cross-book range is 2.11pp vs the moneyline's 2.66–2.86pp, round totals
are narrower still (1.98pp), and only goes-the-distance (GTD) is modestly
wider (2.94pp). Decision-time outliers beyond the ~3pp gate exist in every
market (2.9–5.9% of book-observations) but are **not** diffuse softness: they
concentrate persistently in one book (BetWay, the outlier in every market,
7–11% of its observations) and, on GTD, in one directional bias (FanDuel
prices GTD −0.72pp vs consensus on average). Method prices disagree more in
*relative* terms (median range = 15.3% of the outcome's probability level vs
5.5% for the moneyline) — but a fair built to harvest that must clear a
**20.1% mean overround** on the method menu, against a median best-vs-median
gap of only 1.46pp. A base-rate conditional fair has one narrow, real surface
to screen — GTD, plus BetWay's method and round-total outliers — not a
generally soft derivative complex. The eddieglush favourite anomaly
**replicates** on this dataset (see §5).

Dataset: Kaggle `archangel0x01/ufc-fight-results-and-betting-props` (MIT),
from `gs://concrete-crow-445205-m4-mlb-data/Kaggle/archangel0x01_ufc-fight-results-and-betting-props/`
— 4,477 fights (Jan 2018–Oct 2026), 449,964 odds rows. Local copy deleted
after analysis; GCS is the copy of record. This is the measurement prescribed
in `oss-review-ufc-pr1-2026-11-11.md`.

---

## 1. Data-shape caveats (read before any number below)

1. **(b) is not computable from this data — stated plainly.** The odds table
   has exactly ten columns (fight, book, market, line, two selections, two
   decimal prices, two American prices). There are **no timestamps, no
   open/close labels, and no snapshot sequence**: one undated snapshot per
   book per market per fight. Opener-to-close movement relative to the vig
   cannot be measured, and nothing below invents a time dimension. What the
   data supports instead — cross-sectional dispersion, vig levels, and
   price-cloning across books — is computed in full. Every price below is
   "the available snapshot," never a verified close.
2. **All odds are 2021+.** The fights table runs 2018–2026, but the 1,645
   fights with no odds are the 2018–2020 cards (plus sparse later misses).
   Every market covers ~2,800 fights from 2021 onward only.
3. **Book coverage is uneven and partly illusory.** Moneyline: 9 books, but
   BetRivers and Unibet are the same Kambi feed (see §4) — 8 independent
   prices at most. Kalshi (297 fights, 2026 only) and Polymarket (155) are
   exchanges whose snapshots are not comparable (Kalshi deviates ~22pp from
   every sportsbook on average; excluded from moneyline headlines, §3).
   BetMGM posts no round totals; Caesars posts essentially no method menu.
   Method/GTD/totals are 5–6-book markets.
4. **Format heterogeneity in the method menu.** The core 6 outcomes
   (fighter × KO/TKO / submission / decision) are extracted per book;
   BetWay/DraftKings sometimes split "decision" into unanimous +
   split/majority (recombined in implied-probability space; where a plain
   decision row also exists it is used and the split rows ignored), FanDuel
   adds "Either fighter" rows (excluded), and BetWay prices some outcomes as
   two-way yes/no markets. Residual BetWay dispersion (§4) is therefore
   partly a format artifact, flagged where it matters.
5. **BetRivers duplicate-selection anomaly.** In the single-selection
   `ending_round` and "final round or goes to decision" rows, BetRivers
   lists identical selections at different prices (unresolvable sub-menus
   collapsed by the source). Those rows are excluded; GTD here is only the
   clean two-way "goes to decision / doesn't" market (12,533 rows, 6 books).
6. **De-vig method:** proportional. Two-way markets: implied probabilities
   normalized to sum 1. Method: the 6 core outcomes' raw implied
   probabilities normalized to sum 1 per book per fight. Only fight×market
   cells with **≥3 books** enter the headline tables (≥2-book sensitivity
   changes no ordering). Full populations throughout; no card selection.
   CIs are fight-cluster bootstraps (1,000 reps) unless noted.

## 2. (a) Cross-book dispersion by market type

De-vigged implied probability, per fight × market unit (method = per
fight × outcome; totals = per fight × line). pp = probability points.

| Market | Cells (fights) | Books | Median range | Median IQR | Median best-vs-median | Median range ÷ price level |
|---|---|---|---|---|---|---|
| Moneyline (sportsbooks) | 2,769 (2,769) | 7 | **2.66pp** | ~1.1pp | **1.80pp** | 5.5% |
| Round totals (per line) | 4,211 (2,461) | 5 | **1.98pp** [1.91, 2.03] | 0.86pp | **1.52pp** [1.48, 1.56] | 3.6% |
| Method of victory (per outcome) | 15,243 (2,539) | 6 | **2.11pp** [2.08, 2.14] | 0.82pp | **1.46pp** [1.44, 1.48] | **15.3%** |
| Goes the distance | 2,536 (2,536) | 6 | **2.94pp** [2.85, 3.04] | 1.09pp | **2.08pp** [2.03, 2.12] | 6.7% |

Moneyline including the Kalshi exchange rows: median range 2.86pp
[2.77, 2.92], best-vs-median 1.93pp — Kalshi alone inflates ML dispersion,
which is why it is excluded from the headline (its snapshot timing is
unverifiable and inconsistent with all 7 sportsbooks; §4).

**The vig the dispersion sits inside** (mean overround per book-fight):

| Market | Mean overround | Median |
|---|---|---|
| Moneyline | 4.7% | 4.7% |
| Round totals | 7.0% | 7.0% |
| Goes the distance | 6.8% | 6.9% |
| Method of victory | **20.1%** | 20.9% |

Read: in absolute pp — the units a bettor's edge is paid in — derivative
menus are as tight as or tighter than the moneyline across books. Method
outcomes are small probabilities (median cell level 13.7%), so the same pp
spread is ~3× the *relative* disagreement; but the menu charges ~20% for the
privilege, roughly 14× its own median best-vs-median de-vigged gap.

Era split (median range, ≥3 books): no market is widening or narrowing
materially — ML 2.55 → 2.80 → 3.41pp (2021-22 / 2023-24 / 2025-26, the last
era is the Kalshi-contaminated one), totals 2.11 / 1.75 / 2.09pp, method
2.18 / 2.15 / 2.01pp, GTD 3.43 / 3.11 / 2.37pp (GTD is *tightening*).

## 3. (c) Decision-time soft outliers (>3pp from multi-book median)

Share of book-observations deviating >3pp from the cell median, ≥3-book
cells, fight-cluster bootstrap CIs:

| Market | Observations | Outlier rate | Mean |abs dev| |
|---|---|---|---|
| Moneyline (incl. Kalshi) | 17,066 | 4.65% [4.31, 5.00] | 1.20pp |
| Moneyline (sportsbooks only) | 16,612 | **3.20%** | — |
| Round totals | 15,097 | 4.35% [3.99, 4.69] | 0.73pp |
| Method of victory | 76,983 | **2.87%** [2.74, 3.02] | 0.71pp |
| Goes the distance | 12,224 | **5.89%** [5.47, 6.35] | 0.93pp |

(At a >2pp gate the rates roughly double; at >5pp they fall to ~1–2%.
The ordering across markets is the same at every gate.)

### Persistence — outliers are book-specific, not noise

Per book × market (n ≥ 100 obs; signed bias = mean de-vigged deviation from
consensus, bootstrap CI):

| Book × market | n | Outlier rate | Signed bias |
|---|---|---|---|
| **BetWay × round totals** | 4,173 | **11.3%** | **−0.49pp on Over** [−0.56, −0.42] |
| **BetWay × GTD** | 2,482 | **10.3%** | **+0.33pp** [+0.26, +0.40] |
| **BetWay × method** | 14,856 | **7.1%** | ~0.00pp (wide both ways) |
| **BetWay × moneyline** | 2,768 | 6.8% | −0.12pp [−0.20, −0.05] |
| **FanDuel × GTD** | 2,441 | 9.2% | **−0.72pp** [−0.78, −0.67] |
| BetMGM × method | 10,992 | 3.1% | +0.02pp |
| FanDuel × method | 14,790 | 2.2% | +0.02pp |
| DraftKings × method | 9,921 | 2.4% | +0.02pp |
| BetRivers × method | 14,865 | 1.2% | +0.02pp |
| Unibet × method | 11,559 | 0.6% | +0.02pp |
| BetRivers × totals | 4,174 | 0.6% | +0.07pp |
| Unibet × totals | 3,627 | 0.2% | +0.08pp |

Three persistence facts:

1. **BetWay is the systematic outlier in all four markets** — 48% of all
   method outliers come from BetWay on 19% of method observations. Its
   totals bias is directional and significant (it prices the Over ~0.5pp
   lower than consensus, persistently); its method dispersion is
   two-sided (KO 8.1% outlier rate, decision 9.6%, submission 3.6%, no
   net direction) — consistent with an independently-templated menu, with
   the caveat from §1.4 that its two-way decision format inflates the
   measured spread by an unknown amount.
2. **FanDuel's GTD price is persistently low** (−0.72pp, CI nowhere near
   zero, 9.2% outlier rate) while BetWay's is persistently high (+0.33pp).
   GTD is the one derivative with both the widest dispersion (§2) and
   opposed, stable, book-level biases — a genuine two-sided screen exists
   there in this data.
3. **Two of the "books" are one price.** BetRivers and Unibet moneylines
   agree within 0.1pp on **92.7%** of shared fights (mean |diff| 0.16pp,
   vs ~1.3pp for typical book pairs) — a single Kambi feed counted twice.
   Their near-zero outlier rates are mechanical (the clone pair anchors
   the median). Dropping Unibet leaves method dispersion unchanged
   (2.10pp median range, 2.99% outlier rate), so the clone does not drive
   the headline — but any forward screen should count Kambi once.

Kalshi, for the record: 83.8% of its 297 moneyline observations are >3pp
outliers, mean |diff| ~22pp vs every sportsbook. Either its snapshot is
taken at a different time (plausibly near/live) or its prices encode
something else; it is not evidence of sportsbook softness and is excluded.

## 4. (b) Opener-to-close movement

**Not computable — the data carries a single undated snapshot per book per
market, with no open/close labels and no timestamps (§1.1).** The
movement-relative-to-vig question remains untested by this dataset. What
was computed instead: vig levels by market (§2), cross-sectional
dispersion (§2), and cross-book price cloning (above), which is the
snapshot-level fingerprint of the template-pricing hypothesis — and it is
confirmed for exactly one pair (Kambi), not across the market.

## 5. The eddieglush M3 favourite anomaly — verified, twice

Definition here: consensus = median de-vigged moneyline probability across
books (this dataset's snapshot — **not** a verified close, §1.1); favourite
= side with consensus probability ≥ 50%; draws/no-contests excluded.

| Source | n | Favourite win rate | Mean no-vig implied | Diff | SE |
|---|---|---|---|---|---|
| eddieglush UFC file (its own labeled closes, 2023–2026) | 1,496 | **70.05%** | **67.05%** | **+3.00pp** | 1.15pp |
| This dataset (snapshot consensus, 2021–2026, ≥3 books) | 2,725 | **68.37%** | **66.09%** | **+2.28pp** | 0.87pp |

The cited 70.1% vs 67.0% reproduces **exactly** on eddieglush's own file,
and the same favourite underpricing (+2.3pp, 95% CI ≈ [+0.6, +4.0]) appears
independently in the archangel0x01 snapshot consensus. This is a real
moneyline favourite–longshot-bias signal in UFC, present at (or near)
closing prices in two unrelated datasets. Note it points the opposite way
from the derivative thesis: the measurable inefficiency sits in the main
market's tails, not in the prop menus' dispersion.

## 6. VERDICT on the niche thesis

**Are method/round/GTD menus measurably softer (wider AND persistent
dispersion) than the moneyline? No for method and round totals; narrowly
yes for GTD only.**

- **Width:** fails for method (2.11pp median range < ML 2.66pp) and totals
  (1.98pp); GTD passes modestly (2.94pp, highest outlier rate 5.89%).
- **Persistence:** passes, but concentrated — BetWay in every market,
  FanDuel-vs-BetWay opposed biases on GTD. That is a *book* screen, not a
  *menu* screen: one independently-priced book disagreeing with a
  consensus that itself contains a cloned pair.
- **Harvestability:** the method menu's 20.1% overround vs a 1.46pp
  median best-vs-median gap means a conditional fair needs outcome-level
  accuracy far beyond base rates on most of the menu. Where the fair has
  a plausible target: GTD (a single binary with a 6.8% overround, the
  widest dispersion, and two books with stable opposed biases), and
  BetWay's totals/method outliers specifically. A winner→method|winner→
  timing base-rate fair is buildable from free UFCStats data and would
  have something real to screen **on those two surfaces** — as a
  BetWay/GTD screen, not as a UFC derivatives vertical. As a general
  claim, the niche is closed on this evidence.
- **The live lead in this data is elsewhere:** favourites beat their
  no-vig price by +2.3 to +3.0pp in two datasets (§5). If anything from
  this measurement earns forward work, it is that, priced properly
  against the longshot side's vig.

**Banking program implication (one line):** forward snapshot banking is
still required — this dataset's single undated snapshot leaves the
opener-to-close half of the thesis (§4) and all decision-time availability
untested, and the Kalshi divergence shows snapshot timing alone can
manufacture 22pp of fake "dispersion," so timestamped open/close banking
remains the only way to measure the part of the niche this archive cannot.

---

*Methods note: proportional de-vig throughout; method menu restricted to
the 6 mutually-exclusive fighter×method outcomes with complete menus
(13,141 book-fights, 2,796 fights with any complete menu; 2,539 fights in
≥3-book cells). Analysis computed 2026-11-11 on the full population;
scratch data deleted after the run, GCS zip is the copy of record.*
