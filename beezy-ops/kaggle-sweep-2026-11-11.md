# Kaggle Sweep — Wave 4 (dedicated Kaggle-native pass)

Date: Nov 11, 2026. Read-only. No Kaggle account created, nobody contacted.
This pass closes the channel waves 2–3 flagged as least-exhausted: wave 2
touched Kaggle for datasets only at the web level ("no Kaggle-native notebook
search was run"), wave 3 searched notebooks via web for the UFC / tennis /
March Mania families and found 0 candidates. Neither was a Kaggle-native deep
pass. This is that pass.

---

## Coverage statement (read first — what was reached, what stayed walled)

| Surface | Route | Status |
|---|---|---|
| Datasets — listing/search | Kaggle public API `GET /api/v1/datasets/list?search=…`, unauthenticated, declared User-Agent `Beezy Research (beezy.fyi; research@beezy.fyi)` | **REACHED.** 13 query families × page 1 (20 per page) = 234 listings returned, **156 unique datasets**. A second page was not needed: page 1 of every odds family is dominated by the same high-rank set, and the long tail is stats-only datasets with no odds content. |
| Datasets — detail view | `GET /api/v1/datasets/view/{ref}`, unauthenticated, same UA | **REACHED.** 22 datasets deep-dived (description, licence, size, update cadence). |
| Datasets — file download | Not attempted | **WALLED in practice.** Kaggle generally requires a free account / API token to download files. Every dataset grade below is therefore metadata-verified, not file-verified, and every "free" dataset is data class 2 (free, account-gated download) unless noted. This is an access step for Luc, not a paywall: no dataset recommended below costs money. |
| Kernels (notebooks) — listing API | `GET /api/v1/kernels/list` | **WALLED.** Returns `401 Unauthenticated` (verified repeatedly, Nov 11). There is no unauthenticated notebook enumeration API. |
| Competitions — listing API | `GET /api/v1/competitions/list` | **WALLED.** `401 Unauthenticated`, same as kernels. |
| Kaggle web search (`kaggle.com/code?search=…`, `kaggle.com/search?q=…`) | Direct fetch | **WALLED as a data source.** Pages return a JS shell with no result payload; the search UI is a signed-in / client-rendered surface. |
| Notebooks — discovery | Web search index (`site:kaggle.com/code …` families) | **REACHED (index level).** 11 browser query families across NFL, NBA props, NHL SOG/saves, MLB, soccer, UFC/MMA, tennis, horse racing (HKJC/JRA), Kalshi, CLV/ROI/Brier vocabularies. ~10 notebooks surfaced and triaged. |
| Notebooks — full body/code | `browser.open` on notebook pages | **PARTIALLY WALLED.** Notebook metadata, table of contents, input datasets and licence render for some notebooks (e.g. xreina8, below). Full bodies intermittently fail with Kaggle's own unauthenticated-drop error (`Non-JSON response from kernels.LegacyKernelsService/GetKernelViewModel (429): kErrorDropped` — hit on the Edouard Thomas tennis notebook). Code-level verification of most notebooks was therefore not possible in this pass; grades that depend on a notebook's internals say so. |
| Competitions — write-ups | Web index + mirrors (GitHub solution repos, PyPI, Kaggle discussion pages via search index) | **REACHED** for the March Mania family (2025 and 2026 podium write-ups verified, see below). |

**Net coverage honesty:** datasets are the only Kaggle surface that is fully
searchable without an account, and they are — not coincidentally — where
Kaggle's real yield for this program is. Notebook coverage is index-plus-
metadata level; competition coverage is write-up level. Both limitations are
stated per-item below rather than smoothed over.

Queries run (datasets API): `betting odds`, `closing odds`, `nfl betting`,
`nba odds`, `nba player props`, `nhl odds`, `mlb odds`, `soccer odds`,
`ufc odds`, `tennis odds`, `horse racing odds`, `kalshi`, `sports betting`.
Plus first-pass families (`closing line`, `bookmaker odds`, `pinnacle odds`,
`march madness odds`, `nhl shots on goal`, `nhl saves`, `prediction market`,
`odds history`, and per-sport variants) run during setup — the API's search
ranking collapses these onto substantially the same result sets, which is
itself a finding: Kaggle's odds-dataset universe is small enough that 13–28
query phrasings saturate it at 156 unique items.

---

## Part 1 — Model candidates

**Headline: zero new standalone beats. Zero is a measured result here** — the
notebook families were searched with the same vocabularies that produced
candidates on GitHub, and Kaggle's notebook corpus on betting is thin,
old, and overwhelmingly either EDA or odds-as-features. The candidates that
clear any part of the bar:

### M1. March Machine Learning Mania 2026, 3rd place (kevin1000) — READ ONLY, verified, the wave's strongest competition evidence
- Brier (MSE) **0.1160374 on 126 games**, 3rd of 3,485 teams (GitHub mirror of
  the official write-up, read in full).
- The solution is a logistic-regression model **blended with a triple-market
  consensus**: Vegas no-vig moneylines + ESPN BPI + Kalshi championship
  futures (Bradley–Terry converted). Market weight: **90% men's Round 1,
  75% women's Round 1**, tapering by round; market consensus itself is
  60% Vegas / 40% BPI.
- Wave 3's report of this solution ("75–90% market blend") is **verified
  exactly**.
- Why it matters: March Mania Stage 2 is one of the few venues anywhere with
  thousands of models scored on a true future holdout. A podium finish was
  achieved by a solution that is, by weight, mostly the market — with the
  model's contribution concentrated exactly where residual doctrine says it
  should be (later rounds, where game-specific market prices don't exist and
  the futures-derived blend is thinnest).

### M2. March Mania — the wider podium pattern, 2025–2026 — READ ONLY
- **2026 1st place (Harrison Horan):** XGBoost regression on point
  differential + isotonic-regression calibration; an independent competitor
  post-mortem puts its calibrated CV Brier at 0.1590 vs their own 0.159473 —
  i.e. the winning margin over a strong non-market field was ~0.0005 Brier,
  obtained via calibration aggression and manual current-state (injury)
  information, on a 126-game final leaderboard everyone involved concedes is
  noise-dominated. Not a market blend, but the same lesson in the other
  dialect: the edge was calibration + fresh information, not a better
  standalone outcome model.
- **2025 podium:** 1st place XGBoost margin regression (Mohammad Odeh);
  2nd/3rd/5th/6th/7th/8th places all built on or around **kaito510's
  bookmaker-odds baseline** — the 6th-place write-up (Kaggle discussion
  572482, read via index) states the design plainly: take the bookmaker-odds
  baseline as-is, then add a concentrated, decorrelated deviation on two
  games to optimise rank rather than score. The `goto_conversion`
  favourite–longshot correction that recurs across Kaggle basketball golds
  ($47k+ of prizes claimed by its author) is likewise an adjustment *of
  market odds*, not a model that replaces them.
- **Generalisation:** across two years and ~5,000 teams/year, no podium
  solution in Kaggle's flagship probability competition is a standalone
  model claiming to out-predict the market. Winners either blend the market
  at high weight, calibrate harder than the field, or start from bookmaker
  odds and deviate minimally. Kaggle's scored competitions reveal the same
  thing GitHub did, from the opposite direction: the target is outcomes, not
  the market — and even so, the market keeps ending up inside the winning
  submissions, because on a true holdout it is the strongest single feature
  that exists.

### M3. eddieglush closing-odds studies (companion to dataset D6 below) — READ ONLY lead, self-verifiable
- The dataset's stated headline findings include two genuine market-
  calibration anomalies: **UFC favourites winning 70.1% against a 67.0%
  no-vig closing price**, and **MLS draws at 31.9% against a 23.6% price**
  (plus an NBA back-to-back split: 42.5% wins in 1,472 games).
- Per-league n for the UFC/MLS figures is not stated in the dataset
  description, and the studies are the vendor's own (betbetter.world, base R
  script public). Under the bar this is a *lead*, not a candidate — but it
  is the rare lead that ships with its own CC BY 4.0 data, so the anomaly
  is checkable in an afternoon rather than arguable. Filed for verification
  against the dataset itself; if the UFC favourite gap survives with an n,
  it feeds the UFC measurement spike (Part 2, D2) as a prior.

### M4. xreina8, "1/odds is a price, not a probability" (Aug 2026) — READ ONLY
- A de-vigging methodology notebook over the ATP and UFC datasets below:
  proportional de-vig, favourite–longshot structure under the correction,
  margin behaviour across sports, and an appendix auditing how published
  Kaggle notebooks mishandle raw implied probabilities. No ROI or beat
  claim. Filed as method corroboration for the fair-book plumbing; notable
  mainly because a Kaggle notebook in 2026 is still having to make the
  raw-1/odds point — the corpus's average level, in one artefact.

### M5. Edouard Thomas, "Beat the bookmakers with machine learning (Tennis)" (2018) — SKIP (unverifiable as stated)
- The most-viewed betting notebook on the platform (~106,800 views). Its
  own conclusion, per its text: the proposed strategy "managed to make a
  profit, albeit with large fluctuations over time," and ROI is negative
  betting all matches. Bookmaker odds are among the model's input variables
  (points/rankings/age/home + odds-derived information) — structurally
  another market-blend, from 2018.
- No clean n, staking rule, or market-relative score could be extracted in
  this pass: the notebook body is behind the 429 wall documented above and
  secondary mirrors do not reproduce a verifiable final ROI. Under the bar
  (benchmark + n or it doesn't count) it is **noise as a candidate** and is
  counted as such — while noting it is the historical proof that Kaggle's
  betting-notebook genre peaked early and tutorialised.

### M6. The rest of the notebook field — NOISE, counted
- Premier League Odds Analysis and Win Prediction (Oct 2026): prediction
  notebook on a closing-odds dataset, no market-relative score surfaced.
- "Who Moves First? Pinnacle vs Bet365" (oliviersportsdata): a lead–lag
  notebook on dataset D1 — soft books following Pinnacle is a CLV-banker
  filing, not a candidate; READ ONLY as a filing, counted here for
  completeness.
- HKJC notebooks on the gdaley dataset (Albert Cheng lineage, 2017–2020):
  EDA and winner-prediction, no market-relative ROI surfaced. The serious
  Benter replication using this dataset lives off-Kaggle (Quarto) and is,
  again, a fundamental-model **plus public-odds blend**.
- Japanese Horse Racing Prediction Competition tutorial notebooks:
  outcome-scored community competition, no market benchmark surfaced.
- NFL Big Data Bowl notebooks/write-ups (incl. the 86th-place solution):
  player-tracking prediction, no market anywhere in the task. Out of scope
  for this program, counted in the competition inventory below.
- POWERHOUSE Sports Betting Probability Performance; Sports Betting
  Predictive Analysis Dataset 2025 (dataset-side self-reports): bare
  performance claims, no benchmark, no n that survives the bar. Noise.

### Competition inventory (what Kaggle actually scores)
March Machine Learning Mania (annual; log loss 2021–22, Brier/MSE 2025–26;
the only recurring probability-scored sports competition with a true future
holdout) · NFL Big Data Bowl (tracking/analytics, no market) · DFL
Bundesliga Data Shootout (video event detection) · Japanese Horse Racing
Prediction Competition (community, outcome-scored) · assorted one-off
classroom/community sports competitions with no market content. There is no
Kaggle competition, current or historical, scored against closing lines,
CLV, or ROI. That absence is structural: Kaggle scores against outcomes
because outcomes are what it can settle for free.

---

## Part 2 — Datasets (Kaggle's distinctive yield)

Grades use the program's data classes: class 1 = free and directly
downloadable/backfillable; class 2 = free but account-gated or sample-gated;
class 3 = paid/forward-only. All Kaggle downloads are at best class 2 in
practice (account gate, see coverage statement).

### STEAL

**D1. archangel0x01 — Football Odds Movements 2018–2026, 4 Bookmakers (MIT)**
63,597 football matches, Jul 2018–Jun 2026; **~37.0M timestamped price
updates** (11.6M 1X2, 15.6M Asian handicap, 9.8M totals) from Pinnacle,
Singbet/Crown, SBOBET and Bet365, plus opening/closing per book per market
and settled line labels; 2.98 GB, CSV + Parquet, cross-checked against
football-data.co.uk. This is the intraday odds-path data class that waves
1–2 classified as "forward-only, adaptable with a clock" for soccer — on
Kaggle it is **backfillable to 2018**. It directly feeds the soccer CLV
banker and any open-to-close movement work (the NHL early-market logger's
soccer analogue) without waiting seasons for snapshots to accrue. First
step: pull it (account step) and reproduce the wave-1 soccer validation
(Pinnacle close LL 0.9670 benchmark) with decision-time prices from the
path, not just closes.

**D2. archangel0x01 — UFC Fight Results and Betting Props 2018–2026 (MIT)**
4,477 fights (Jan 2018–Oct 2026); **449,964 odds rows from up to 9 books for
2,832 fights (2021+) covering method of victory, round totals, goes-to-
decision and other props**, selection labels verbatim. The UFC PR review
earlier tonight prescribed a 4–6 card forward snapshot-banking spike to
measure cross-book dispersion by market type before modelling anything.
This dataset converts that spike from forward-only (class 3) to
**backfillable (class 2)**: dispersion, opener-to-close movement, and the
frequency of decision-time soft outliers beyond the ~3pp gate are all
computable historically, now, for exactly the derivative menus where the
niche thesis lives. First step: dispersion-by-market-type table (moneyline
vs round totals vs method props) — the review's measurement (a)/(b)/(c),
run on 2021–2026 instead of the next six cards.

### READ ONLY (high value, filed)

**D3. archangel0x01 — MLB Sportsbook Odds and Results 2018–2026 (MIT).**
20,708 games; per-provider opening/closing/last in moneyline, run line and
totals + timestamped consensus movement for most games. Directly relevant
to Argon's mandatory MLB closing-line harness (judge Feb 15, 2027). Filed
as the harness's candidate price source alongside our own banking; not a
STEAL only because beezy's MLB price banking already exists and the
increment is history depth (2018–2020) and per-provider closes.

**D4. archangel0x01 — NFL Sportsbook Odds and Results 2018–2026 (MIT).**
2,331 games; 77,179 bookmaker-odds rows (open/close/last per provider,
ML/spread/total) + consensus movement. Near-duplicate of our banked
BettingPros per-book partitions (2021–2026); increment is 2018–2020 and a
clean consensus-movement table. No props — and see the props-gap finding
below.

**D5. archangel0x01 — NBA, NHL and College Basketball Results and Odds
(MIT).** 178,245 games, 1998–2026; 221,010 closing-odds rows; NHL closing
is three-way (regulation draw included), NBA from 2009. Closes only, so it
cannot serve the early-market logger (which needs paths), but it is a
free long-history calibration reference for both leagues.

**D6. eddieglush — Closing Odds vs Results: 14 Sports Leagues (CC BY 4.0)**
+ companion Market Calibration Dataset (36,476 de-vigged probability
observations, Nov 2024–Jul 2026) + Line Movement aggregates (11.7M
snapshots, 52 books, Jun–Aug 2026). No-vig closing chance beside the result
for NFL, NBA, NHL, MLB, NCAAF, NCAAB, WNBA, ATP, WTA, UFC, NRL, AFL, soccer,
cricket. Small files, permissive licence, reproducible (public R script).
Filed as a cross-check corpus for the residual program's calibration work
and as the verification source for M3's anomalies.

**D7. tobycrabtree/spreadspoke — NFL Scores and Betting Data
(CC BY-NC-SA 4.0).** The canonical Kaggle NFL betting dataset (39,357
downloads): results since 1966, odds since 1979 (spread, total, moneyline,
weather). Licence is non-commercial — research use only, cannot feed a
commercial product — and beezy already holds richer NFL data. Filed;
also notable as infrastructure: a large share of the public NFL-betting
notebook literature (including the GitHub totals models surfaced tonight)
trains on this one file, which is why so much of it shares the same
ceiling.

**D8. cviaxmiwnptr — NBA Betting Data, Oct 2007–Jun 2026 (CC0).**
Scores, spreads, totals, moneylines for ~19 seasons; source shifts
(SBR → ESPN → SBR median) with documented gaps (2H and moneyline absent
from the ESPN era, Jan 2023–Jun 2025). Clean public-domain game-line
history; beezy banks richer (per-book, props), so filed as a cross-check.

**D9. dissfya — ATP / WTA Tennis 2000–2026, daily update (CC0).**
60k+ ATP matches with Bet365/Pinnacle closing odds (Sackmann +
tennis-data lineage), updated daily (52,781 downloads). Tennis is not a
beezy surface; filed as the class-1/2 reference if it ever becomes one,
and as the input corpus behind M4/M5.

**D10. jerzyszocik — UFC Betting Odds, Daily Updated (CC0).** Moneyline
plus win-by-KO/Sub/Dec odds where available, bookmaker + region stamped,
daily-accruing via a scheduled notebook. The forward-accruing complement
to D2: D2 backfills dispersion history, D10 keeps it current.

**D11. gdaley — Horse Racing in HK (CC0).** ~6,300 races / ~79,000 runs,
1997–2005, win/place odds at the off. The Benter-replication base dataset.
No beezy racing surface; filed as synthesis evidence (the canonical
"beat the market" dataset's canonical result is a market blend).

**D12. zachht — Basketball Odds History (CC0).** NBA/NCAA/WNBA odds
scraped at ~7-minute cadence (27,457 downloads). The WNBA file is the
closest Kaggle comes to the wave-1 WNBA in-play candidate's data needs;
the cadence is genuine intraday, the history depth is the question.
Filed.

**D13. minmaxer single-season closing-odds series (CC BY 4.0).**
NFL/NBA/NHL/MLB/Premier League/ATP-WTA 2025–26 (and 2026-27 in-season):
consensus opening + closing, every bet graded, bookmaker counts stated
(median 21 books for NFL 2026). Clean and honest — and explicitly a free
sample for a paid per-book actor/API. Filed as consensus-grade references;
the per-book history is the paid layer.

### SKIP
- **oliviersportsdata — US Sports Master and siblings:** the Kaggle files
  are 20-row samples (180 rows total across 9 leagues) for a paid Gumroad/
  Whop product (227k games claimed). As free data: nothing. As a claim:
  unverifiable beyond the sample rows. (Their "Who Moves First" notebook
  is filed at M6.)
- **sashchernuh — World Soccer DB (ODbL):** 186k matches with odds, frozen
  Jun 2021; superseded by football-data.co.uk and by D1 on every axis.
- **Kalshi/prediction-market snapshots** (abhishekt0607 Kalshi NBA Markets
  2026, CC0, small; coyevans MLB Polymarket×Kalshi matched-book *sample*,
  CC BY-NC-SA; preciousbathmat Polymarket & Kalshi 2026, a single-day
  1,000-outcome snapshot, Nov 10, 2026): snapshots and samples, not
  archives. None substitutes for our own combo tape; none carries sports
  combo pricing depth. Skip as data, note as evidence the Kalshi dataset
  niche is as thin on Kaggle as everywhere else.
- The remaining ~130 unique datasets from the sweep: team/player stats
  with no odds, odds files for sports with no beezy surface and no
  distinctive depth, stale one-season scrapes, and sales-funnel samples.
  Counted in the 156, triaged out on licence/depth/duplication.

### The props gap (a coverage finding in its own right)
The datasets API search for **`nba player props` returns exactly one
dataset**, and no query family surfaced any free historical player-prop
odds archive for any US sport — the same conclusion an independent NFL
state-of-the-art review surfaced in tonight's web results states in plain
text: *"No free historical player-prop dataset exists."* Kaggle, the most
dataset-dense public venue, confirms the structure the whole program has
run into: **game lines are free and archived everywhere; props — the layer
where beezy's measured edges actually live (saves, SOG) — are the
paywalled/forward-only layer on every channel.** The one exception found
anywhere tonight is D2, and it is UFC props, from one uploader, in Oct
2026. That asymmetry is not a search failure; it is the market for data
pricing the same thing we do.

---

## Four-channel synthesis — does the conclusion survive Kaggle?

The program's conclusion after three waves: *the only objects that ever
beat a market benchmark are blends with the market and screens against
soft prices; no standalone model, in any vocabulary, at any sample size,
beats the market it was compared against.*

**Kaggle does not overturn it. Kaggle strengthens it, and changes its
shape in one place:**

1. **Models: survives, with the strongest competition evidence yet.**
   Kaggle is the one channel where models are scored against each other on
   true holdouts at scale — and its flagship probability competition's
   podiums (M1/M2) are market blends at 75–90% weight, bookmaker-baseline-
   plus-deviation constructions, and calibration plays. If a standalone
   model could beat the market, March Mania is where ~3,500 teams a year
   would have found it. They found the blend instead.
2. **Notebooks: survives trivially.** Kaggle's independent notebook corpus
   produced zero candidates under the bar — fewer than GitHub's, because
   the corpus is smaller, older, and tutorial-weighted. The channel's
   model yield is the weakest of the four.
3. **Datasets: this is where Kaggle adds something no other channel
   had.** Two STEALs (D1, D2) convert measurements the program had
   classified as forward-only into backfillable ones: soccer odds *paths*
   (not just closes) to 2018, and UFC *prop* dispersion to 2021. Neither
   is an edge; both are the raw material edges are measured from, in
   exactly the two places tonight's other reviews (soccer Direction 2,
   the UFC niche spike) said "bank snapshots and wait." Kaggle's answer:
   someone already banked them. The dataset channel also produced the
   props-gap finding — negative knowledge with direct planning value.
4. **Calibration anomalies (M3/D6)** are the channel's only soft-layer
   leads, and they arrive with their own data attached, which makes them
   the cheapest verifications in the whole program.

## Is the public search program now COMPLETE?

**Yes — for public, searchable, no-account surfaces, the program is
complete.** Four channels (GitHub calibration vocabulary; GitHub soft/CLV
vocabulary + arXiv + blogs; GitHub discrimination vocabulary; Kaggle
native), three vocabularies, and a dataset pass now converge on one
conclusion, and Kaggle — the last flagged gap — added data, not doubt.

The surfaces that remain genuinely unsearched, named so the boundary is
honest:

1. **Authenticated GitHub code search** with pagination and sort controls
   (wave 2's mechanical gap; wave 1's connector pass sampled ~17,600 loose
   hits). The only remaining *mechanical* gap in an otherwise searched
   channel.
2. **Kaggle notebook full bodies** behind the login/429 wall documented
   above — this pass graded notebooks at index/metadata level. A free
   Kaggle account closes this and the dataset-download gate (D1/D2) in
   one step; it is an access decision for Luc, not a search gap.
3. **Paywalled and private research**: Buchdahl's paid corpus, syndicate
   and sharp-community channels (private Discords/Telegrams, X's
   non-indexed layer), bookmaker-internal research. Unsearchable by
   construction, and — per every wave's selection-effect finding — the
   only place genuinely advanced, genuinely private work was ever going
   to live.
4. **Non-English research** beyond the JRA/HKJC angles sampled here
   (Japanese racing literature in particular was touched, not exhausted).

None of these is a reason to keep the program open. They are the standing
boundary of what "public" means — and within that boundary, the search is
done, and the answer is the one the evidence kept giving: blend with the
market, screen against soft prices, bank the data nobody else banks.
