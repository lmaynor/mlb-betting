# Soccer Decision-Time Validation on Intraday Odds Paths — 2026-11-11

Measurement only. No repo code changes, no PRs. Source data: Kaggle
`archangel0x01/football-odds-movements-2018-2026`, GCS copy of record at
`gs://concrete-crow-445205-m4-mlb-data/Kaggle/archangel0x01_football-odds-movements-2018-2026/football-odds-movements-2018-2026.zip`
(downloaded with `gcloud storage cp`; local scratch copies deleted after the run).

## Headline verdict

**The early-horizon effect exists in soccer, but only in conditional form.** No book
lags Pinnacle in average log loss at any horizon by more than 0.0012 — unconditionally,
the four books are informationally identical at T-24h, T-6h, and T-1h. The lag lives
entirely in the disagreement tail: when Bet365's price deviates from Pinnacle's
de-vigged fair by more than 2% at T-24h, taking the Bet365 price earns **+2.36% CLV
against the Pinnacle close (95% CI +1.70 to +3.06, n = 2,774 bets)**; at T-6h it is
+3.35% (n = 2,155), at T-1h +4.78% (n = 2,568). The effect is asymmetric (taking the
Pinnacle side of the same disagreement at T-6h loses −4.10% CLV), survives freshness
and era splits, and is absent at the open, where deviations are vig-shape noise.
Information arrival is smooth, not cliff-like: 61% of Pinnacle's open-to-close log-loss
improvement is already realized by T-24h, 79% by T-6h, 87% by T-1h.

## Data-shape caveats (read first)

- **Universe.** 63,597 matches, 36 competitions, kickoffs 2018-07-05 to 2026-06-11,
  all with full-time scores. Top competitions by matches: English Championship 4,456;
  Argentine Primera 3,558; MLS 3,507; J2 League 3,486; Serie A 3,041; Premier League
  3,040; La Liga 3,040. This is a broad world set, not a majors set — levels of log
  loss here are not comparable to the 0.9670 Pinnacle-close figure of record
  (n = 1,269, beezy's own EPL/UCL pipeline). On this archive's full EPL+UCL set
  (n = 4,840) the Pinnacle close scores 0.9317, because bigger favorites make the
  average match easier to price. Only gaps within a match set are meaningful.
- **Paths.** 11,607,394 valid prematch 1X2 prints (odds > 1.0, timestamp ≤ kickoff).
  Prints per book: Pinnacle 5,112,719; SBOBET 3,099,924; Singbet 2,226,516;
  Bet365 1,168,235. Median prints per match-book: 35. Bet365's path is roughly 4×
  sparser than Pinnacle's, which drives the staleness caveat below. The 1X2 file
  contains only `open` and `prematch` phases — no in-play prints.
- **Timestamp semantics.** Second-resolution UTC print timestamps. "Close" in this
  report = last print at or before kickoff (Pinnacle median 2 min before kickoff;
  Bet365 median 23 min before). A horizon snapshot = each book's **last print at or
  before** that horizon, i.e. the board a scanner would actually read at decision
  time. Snapshot staleness is therefore part of the measurement and is reported:
  at T-24h the median Bet365 snapshot print is 15.6 h old (it is typically the
  T-40h print), vs 2.6 h for Pinnacle, 6.0 h SBOBET, 7.3 h Singbet. At T-1h the
  median Bet365 print is 1.1 h old, Pinnacle's 0.08 h.
- **Coverage by book.** Path coverage is near-complete: Bet365 62,954 matches,
  Singbet 62,776, Pinnacle 62,600, SBOBET 62,291 of 63,597. Median market-open lead
  is ~145 h (~6 days) before kickoff; 96% of match-books have a print ≥24 h out, so
  the T-24h grid is well populated (59.4k–61.2k matches per book).
- **Outcomes.** 1X2 outcome from the recorded full-time score. 958 matches (1.5%)
  carry extra-time data (knockout ties); if the recorded FT score includes extra
  time for some of those, a small share of cup-match labels may not match the
  90-minute 1X2 market. Bounded at ≤1.5% of matches; it cannot move the headline
  paired gaps at the precision reported, but it is a reason to treat cup-heavy
  subsets cautiously. The `season` field contains a few malformed values
  (e.g. `2019-2021`); era splits below use the first year.
- **De-vig.** Three-way **power method** throughout (find k with
  Σ(1/oddsᵢ)ᵏ = 1; fair prob = (1/oddsᵢ)ᵏ). This is an explicit delta from beezy's
  production two-way devig; a two-way normalization or Shin would shift fair probs
  slightly and CLV magnitudes with them. The direction of every headline result is
  a paired comparison on the same matches, so it does not hinge on the devig
  choice, but the exact CLV percentages would move a little under Shin.
- **Statistics.** Log loss is natural-log, per match. All headline gaps are paired
  (same matches both sides) with match-level bootstrap CIs (2,000 reps; 1,000 for
  CLV screens). Realized ROI on screen bets is reported with its standard error
  and is high-variance by construction; CLV is the decision statistic.

## (1) Reference line: Pinnacle close on this dataset

| Source | n | Pinnacle close 1X2 log loss |
|---|---|---|
| Path file, last prematch print | 62,600 | **0.9729** (SE 0.0019) |
| `match_closing` file, closing columns | 62,593 | 0.9730 |
| EPL + UCL subset only (path) | 4,840 | 0.9317 |
| Big 5 + UCL subset only (path) | 16,081 | 0.9607 |

The two close sources agree to a mean absolute probability difference of 0.0000 on
62,593 shared matches — the closing file is the same last prints, so this is a
consistency check, not independent confirmation. Reference level on this data:
**0.9729**. It anchors everything below; it does not replace or contradict the
0.9670 figure of record, which is a different match set through a different pipeline.

Other books at the close (paired vs Pinnacle close, common matches): Bet365
+0.00048 [+0.00015, +0.00084] (n = 62,518), Singbet +0.00050 [+0.00014, +0.00084],
SBOBET +0.00111 [+0.00075, +0.00150]. Even at the close, Pinnacle's edge over the
field is real but tiny — about one-thousandth of a log point.

## (2) Decision-time grid

### How much of the close's information is present at each horizon

Paired log-loss degradation vs the Pinnacle close (positive = worse than close):

| Horizon | Pinnacle | Bet365 | SBOBET | Singbet |
|---|---|---|---|
| Open | +0.01046 [+0.00941, +0.01157] (n 62,600) | +0.01037 (n 62,518) | +0.00965 | +0.00950 |
| T-24h | +0.00407 [+0.00331, +0.00482] (n 60,018) | +0.00487 [+0.00406, +0.00573] (n 60,949) | +0.00521 | +0.00465 |
| T-6h | +0.00217 [+0.00162, +0.00275] (n 62,217) | +0.00271 [+0.00208, +0.00336] (n 62,372) | +0.00330 | +0.00248 |
| T-1h | +0.00138 [+0.00094, +0.00182] (n 62,522) | +0.00196 [+0.00145, +0.00249] (n 62,508) | +0.00227 | +0.00193 |
| Close | 0 | +0.00048 | +0.00111 | +0.00050 |

Read as information arrival for Pinnacle itself: of the total open→close log-loss
gap (0.01046), 61% is closed by T-24h, 79% by T-6h, 87% by T-1h. There is no
T-6h cliff of the kind the LoL study implies for a model — the market's information
arrives early and smoothly, and the last 24 h contribute the final ~0.004.

### Does any book lag Pinnacle at the same horizon?

Paired log-loss gap, book minus Pinnacle at the **same** horizon (positive = book worse):

| Horizon | Bet365 | SBOBET | Singbet |
|---|---|---|---|
| Open | −0.00006 [−0.00082, +0.00064] (n 62,518) | −0.00068 | −0.00093 [−0.00168, −0.00024] |
| T-24h | **+0.00066 [+0.00033, +0.00097]** (n 59,632) | +0.00123 [+0.00082, +0.00160] | +0.00057 [+0.00024, +0.00091] |
| T-6h | **+0.00050 [+0.00019, +0.00080]** (n 62,100) | +0.00109 [+0.00074, +0.00148] | +0.00025 [−0.00004, +0.00055] |
| T-1h | **+0.00059 [+0.00027, +0.00090]** (n 62,439) | +0.00093 [+0.00058, +0.00127] | +0.00054 [+0.00024, +0.00086] |
| Close | +0.00048 [+0.00013, +0.00082] | +0.00111 | +0.00050 |

Unconditionally: no harvestable lag. Bet365's T-24h/T-6h deficit vs Pinnacle is
statistically real (CIs exclude 0) but is ~0.0005–0.0007 log points — roughly 5% of
the open-to-close information gap — and SBOBET is the worst book at every horizon,
not Bet365. On EPL+UCL the Bet365 deficit is a bit larger at T-24h (+0.00121
[+0.00024, +0.00212], n = 4,798) and T-6h (+0.00116), and zero at the close. Anyone
hoping the soft book is simply behind, on average, will find nothing to trade:
average log loss is the wrong lens, because the books agree on most matches.

### The Pinnacle-anchored deviation screen (the scanner statistic)

Rule: at horizon T, for each outcome compute edge = (Pinnacle de-vigged fair) ×
(book's odds) − 1. If the best outcome's edge exceeds X, hypothetically take that
book's price on that outcome. Realized CLV per bet = (Pinnacle **close** fair for
the taken outcome) × (odds taken) − 1. Bet365:

| Horizon | X | Bets (share of matches) | Mean edge at take | Mean CLV [95% CI] | Realized ROI (SE) |
|---|---|---|---|---|---|
| Open | 0% | 25,564 (40.9%) | 6.5% | −0.94% [−1.14, −0.74] | −0.4% (0.9) |
| Open | 2% | 17,502 (28.0%) | 9.1% | −0.01% [−0.30, +0.28] | +0.9% (1.2) |
| Open | 5% | 10,323 (16.5%) | 13.1% | +1.57% [+1.17, +1.98] | +1.9% (1.7) |
| T-24h | 0% | 7,680 (12.9%) | 2.3% | +0.54% [+0.25, +0.88] | +3.8% (2.0) |
| T-24h | 2% | 2,774 (4.7%) | 5.1% | **+2.36% [+1.70, +3.06]** | +5.9% (3.9) |
| T-24h | 5% | 828 (1.4%) | 9.6% | **+5.95% [+4.11, +8.04]** | +20.1% (8.6) |
| T-6h | 0% | 6,438 (10.4%) | 2.4% | +0.93% [+0.64, +1.26] | +1.4% (2.2) |
| T-6h | 2% | 2,155 (3.5%) | 5.5% | **+3.35% [+2.70, +4.21]** | +4.8% (4.6) |
| T-6h | 5% | 654 (1.1%) | 11.1% | **+7.28% [+5.41, +9.84]** | +17.4% (10.3) |
| T-1h | 0% | 7,211 (11.5%) | 2.7% | +1.83% [+1.54, +2.17] | +3.3% (2.0) |
| T-1h | 2% | 2,568 (4.1%) | 6.0% | **+4.78% [+4.01, +5.74]** | +6.0% (4.0) |
| T-1h | 5% | 806 (1.3%) | 12.3% | **+10.30% [+8.08, +13.19]** | +5.9% (8.4) |

Match base: ~59.6k–62.5k matches per horizon (matches where both books have a
snapshot and a Pinnacle close). Three facts stand out:

1. **The open is noise.** At the open the screen fires on 41% of matches at X = 0
   and earns ~0 to negative CLV — opening "deviations" are mostly the books
   allocating their (very different) opening margins differently (mean overround
   at open: Pinnacle 1.052, Bet365 1.073, Singbet 1.077, SBOBET 1.100), not
   information. Only the extreme tail (X = 5%) shows anything, +1.57%.
2. **From T-24h on, deviations are signal, and the signal strengthens toward
   kickoff** — per-bet CLV roughly doubles from T-24h to T-1h at fixed X, while
   trigger share stays in a narrow band (3.5–4.7% of matches at X = 2%). SBOBET
   shows the same pattern at slightly lower magnitude (T-24h X = 2%: +2.00%
   [+1.23, +2.78], n = 909; T-6h X = 2%: +2.71%, n = 890). Singbet does not
   (T-24h X = 0: −1.45%; X = 2%: −0.73% [−1.48, +0.10]) — Singbet's deviations vs
   Pinnacle do not resolve in its favor early; it only turns positive at
   T-6h/T-1h high thresholds.
3. **The resolution is one-sided.** Reverse screen at T-6h (take Pinnacle's price
   where it deviates from Bet365's fair by > X, CLV vs the same Pinnacle close):
   X = 0: −3.04% [−3.15, −2.93] (n = 22,357); X = 2%: **−4.10% [−4.36, −3.86]**
   (n = 6,693); X = 5%: −6.72% (n = 1,544). When the two books disagree at T-6h,
   the Pinnacle close systematically moves toward Bet365's position and away from
   Pinnacle's own earlier position. This is not symmetric mean reversion of two
   noisy prices; Pinnacle does the moving.

Robustness of the Bet365 screen (mean CLV, X = 2% unless noted):

| Split | T-24h | T-6h | T-1h |
|---|---|---|---|
| All | +2.36% (n 2,774) | +3.35% (n 2,155) | +4.78% (n 2,568) |
| Big 5 + UCL only | +0.96% [−0.44, +2.44] (n 340) | +1.64% [+0.26, +2.84] (n 227) | +2.70% [+1.83, +3.53] (n 321) |
| All other leagues | +2.56% [+1.84, +3.37] (n 2,434) | +3.55% [+2.82, +4.46] (n 1,928) | +5.08% [+4.19, +6.24] (n 2,247) |
| Seasons ≤ 2021 | +2.48% (n 1,485) | +3.70% (n 1,361) | +5.34% (n 1,545) |
| Seasons ≥ 2022 | +2.22% (n 1,289) | +2.76% (n 794) | +3.93% (n 1,023) |
| Bet365 print fresh (age ≤ 6 h) | +1.64% [+0.61, +2.82] (n 851) | +2.91% (n 1,435) | +4.50% (n 2,094) |
| Bet365 print stale (age > 6 h) | +2.68% (n 1,923) | +4.24% (n 720) | +6.03% (n 474) |

The effect is present in both eras and — critically — **when Bet365's print is
fresh**, so it is not purely an artifact of Bet365 not having updated. Stale
prints show somewhat larger CLV, consistent with part of the deviation being
Pinnacle having moved first and later moving back. The effect is materially
**weaker in the Big 5 + UCL** (roughly one-third to one-half the all-league
magnitude, with the T-24h X = 2% CI crossing zero on n = 340): the majors are
priced tighter, as expected. Realized ROI on the screen bets is positive at most
cells but noisy (SEs 2–10 points; the X = 5% cells are longshot-heavy) — CLV,
not ROI, is the reliable read at these sample sizes.

## (3) Open-to-close CLV structure per book

From the `match_closing` file (de-vigged probabilities, L1 distance summed over
the three outcomes, vs the Pinnacle close on common matches):

| Book | n | L1 open → own close | L1 open → Pin close | L1 own close → Pin close | Share of gap to Pin close closed by own close | Corr. of prob moves with Pinnacle's |
|---|---|---|---|---|---|---|
| Pinnacle | 62,592 | 0.1007 | 0.1007 | 0 | 100% | 1.00 |
| Bet365 | 62,510 | 0.0985 | 0.1007 | 0.0275 | 72.7% | 0.787 |
| Singbet | 62,454 | 0.0955 | 0.0990 | 0.0260 | 73.8% | 0.802 |
| SBOBET | 62,131 | 0.0932 | 0.0978 | 0.0312 | 68.1% | 0.789 |

Every book moves about as much as Pinnacle does from open to close (~0.09–0.10 L1,
i.e. ~3 points of probability per outcome on average), and the moves are highly
correlated with Pinnacle's (0.79–0.80) — there is one market move, shared. But no
soft book fully converges: each closes only ~68–74% of its opening distance to the
Pinnacle close, leaving a residual 0.026–0.031 L1 at the close. That residual is
mostly persistent margin-shape difference (overrounds at close: Pinnacle 1.036,
Bet365 1.062, Singbet 1.068, SBOBET 1.072), not stale information — consistent
with the tiny paired log-loss gaps at the close in §2. Books move **toward**
Pinnacle, in Pinnacle's direction, but keep their own price shape; they do not
move independently in any way that shows up at this scale.

## What changes for beezy

### (i) Does the early-horizon effect exist in soccer?

Yes — in the conditional, disagreement-tail form, and no in the unconditional
form. There is no LoL-style window where a book (or, by extension, a model) is
simply ahead of Pinnacle on average at T-24h/T-12h: at every horizon the books
are within 0.0012 log points of each other, and 61% of all open-to-close
information is already in prices by T-24h because opens post ~6 days out. What
does exist at T-24h and T-6h is a **harvestable soft-book disagreement**: in the
~1–5% of matches where a soft book (Bet365, also SBOBET) stands >2–5% away from
Pinnacle's fair, the Pinnacle close resolves toward the soft book often enough
to pay +2.4% CLV at T-24h, +3.4% at T-6h, +4.8% at T-1h per bet (X = 2%), with
the reverse direction reliably negative. Two qualifiers before anyone sizes
this: it is roughly half as strong in the Big 5 + UCL as in the long tail of
leagues, and the archive's Bet365 is a low-update book — part of the measured
deviation is staleness that a live Bet365 board may not offer for as long.
The freshness split says the effect is not *only* staleness, but a live probe
still has to prove the prices are gettable at decision time.

### (ii) Implications for Direction 2 and the CLV banker

- **Gate 1 probe timing (near-kickoff windows, Nov 21–25) is supported for its
  stated purpose** — measuring whether a dislocation exists. Per-bet CLV of the
  disagreement signal is largest at T-1h (+4.78% at X = 2%) and trigger density
  is as good there as at any horizon (~4% of matches). A near-kickoff probe is
  the highest-signal place to detect the effect.
- **But the path evidence argues the probe should not become the design.**
  The same signal is already present at T-24h at ~50% of the T-1h magnitude and
  at T-6h at ~70%, on thousands of historical bets, in both eras. If Gate 1
  confirms live gettable prices near kickoff, the first scaling lever is
  earlier decision times, not more near-kickoff volume: earlier windows offer
  more matches per day at the same trigger rate, more time to get filled, and
  less exposure to the closing-line race. A scanner that only looks in the
  last hour is leaving the T-24h/T-6h tranches unharvested.
- **CLV banker snapshot design:** snapshot at **T-24h, T-6h, T-1h, and the
  close** — the first three are not redundant; each carries its own
  disagreement-resolution signal (the screen pays at all three, on largely
  different triggered match sets). **Drop the open as a decision snapshot**:
  opening deviations vs Pinnacle fair are margin-shape noise (screen CLV ≈ 0
  or negative at every sane threshold, and SBOBET/Singbet opens are deeply
  negative) — keep the open only as the reference point for measuring how far
  a price has moved. The benchmark stays the Pinnacle close.
- **Threshold guidance from the screen:** X = 2% vs de-vigged consensus fair is
  the workable trigger (3.5–4.7% of matches, CLV CI well above zero at every
  horizon from T-24h on); X = 5% roughly doubles per-bet CLV but cuts volume
  ~3× and loads the book with longshots whose ROI the archive cannot resolve.
  X = 0 is too loose at the open and merely fine later.
- **Scope note:** this is book-vs-book evidence (Bet365/SBOBET vs Pinnacle).
  Direction 2 trades Kalshi vs de-vigged consensus — a different counterparty
  with US retail flow, so the transfer is by analogy: the mechanism measured
  here (disagreements vs the sharp anchor resolve toward the deviating price,
  measurably, from T-24h onward) is the mechanism the scanner is built on, and
  it is real in the closest available historical analogue. It is not a direct
  measurement of Kalshi.

## Reproducibility

Full-universe run, no sampling: all 63,597 matches, all four books, all prematch
1X2 prints. Analysis scripts (pandas/pyarrow, power devig, match bootstrap) were
run from a scratch venv against the GCS zip above and deleted with the local
data copy after this report was written, per instructions; every number in the
tables above is final output of that run.
