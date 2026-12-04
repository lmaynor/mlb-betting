# Workstream G — SGP Correlation Proxy Sweep + Per-Book Fingerprint Design

Date: Nov 11, 2026. Read-only: GitHub connector searches (code / PRs / issues / commits), web search and vendor docs, repo code reads. No code changed, no PRs, no author contact. Credit spend on probes: **0** (the only live fetch was ParlayAPI's public OpenAPI spec, unauthenticated).

Luc's objective, as amended twice: *"We need correlations or to reverse engineer the SGP by book"* — under the hard constraint *"We can't generate the prices ourselves and we can't access the betting sites directly."* This memo is therefore centered on **per-book SGP fingerprints estimated only from prices inside our data plane**.

---

## Headline findings

1. **The public technique literature adds no measured cell we lack.** Across ~9,600 raw GitHub code hits and 1,400+ commit hits, every concrete SGP-correlation artifact is one of: an unmeasured constant table, a box-score estimator on a population we already know is the wrong one, a book-price oracle, or a scaffold. Nobody outside this stack measures rho on settled exchange combo flow. The sweep's yield is validation of our estimator discipline (tetrachoric + shrinkage + provenance, twice independently), one robustness check we had already filed (environment stratification), and one genuinely new *commercial* artifact: ParlayAPI itself now sells a literature-cited rho table as an endpoint (see §1.3, F7).
2. **Per-book retail SGP fingerprints are unmeasurable through every channel available to us — verified, not assumed (§2).** ParlayAPI's own documentation states it in plain text: *"No public API sells the books' internal SGP prices… that adjusted price exists only inside the book's own bet slip."* Its `/v1/parlay/price` is raw leg multiplication and says so. BestBook's payload carries combo *leg* rows, which our parser already discards, but no ticket prices. BettingPros banks legs only. **The fingerprint program is therefore an exchange program**: Kalshi today, Novig/ProphetX only if their combo prices ever enter a feed we hold.
3. **The machinery for fingerprinting already exists in our repo, starved of quotes.** `ev/sgp_book_pricer.py` fits per-(book, archetype) `(rho_book, hold_book)` from observed SGP quotes with acceptance rules (≥8 quotes per group, holdout check, no bound-pinned fits). Its calibration file was deleted after a 20-row hand-typed seed fit pinned at its bounds and predicted nonsense out of sample. The estimator is built; the banking is not. On Kalshi, the estimator's input already exists: our settled combo tape is a quote stream, and `scripts/kalshi_sgp_rho.py` already solves implied rho from it.
4. **The shipped pricer has a taxonomy hole the design must close:** `SGP_CORR_TABLE` is keyed by stat pair only — there is **no relation dimension in the key**, and `sgp_default_rho = 0.15` still serves every unmeasured stat pair even though our own Nov 2 measurement put the pooled same-game different-player value at 0.108 raw / 0.081 margin-adjusted. Same-player pairs never reach the table at all (hard rejection, Argon Candidate 2 flag default False).

---

# Part 1 — Technique search

## 1.1 Yield table

| Surface | Query families | Raw hits | Dug | Yield |
|---|---|---|---|---|
| GitHub code | "same game parlay copula", "sgp copula", "sgp rho", "tetrachoric", "gaussian copula parlay props", "same-game-parlay correlation", "bivariate poisson player props", "multivariate probit parlay", filename `sgp_copula.py` | ≈9,600 (5,360 for "sgp copula" alone; tetrachoric and implied-correlation families returned counts with no parseable items) | 4 files read in full or part | 0 measured cells; 1 Iman-Conover implementation pattern |
| GitHub issues | "same game parlay correlation pricing", "copula same game parlay" | 0 + 0 | — | Nothing. The topic has no issue-tracker literature. |
| GitHub PRs | "sgp correlation", "same game parlay pricing" | connector returned unparseable payloads for both | — | Surface effectively unavailable via connector this run; commits covered the same ground |
| GitHub commits | "sgp rho", "copula parlay correlation" | 1,423 + 115 | 8 messages triaged | Our own repo's research commits dominate the relevant head (empirical copula rho for MLB pairs, basketball SGP study, pjoint calibration) — the public head is mostly us |
| Web (methodology) | books' SGP engines; implied-correlation extraction; Simplebet/Sportradar methodology | 3 searches, ~11 sources read | 4 substantive | Vendor landscape confirmed (engines licensed from Simplebet/Sportradar/Genius/Stats Perform; no published methodology); one exact-arithmetic explainer (10,000 Trials) that explicitly did **not** measure a single real SGP price |
| Vendor docs | ParlayAPI SGP/parlay endpoints (docs + live OpenAPI spec) | 4 endpoints found | full spec text read | See F7 and §2(a) — the pivotal triage evidence |

## 1.2 Finds

**F1 — akilatrades/nfl-sgp-correlation (batch 2, re-confirmed as the only external measurement).** Population: NFL box scores, nflverse 2012–2025, proxy lines (season-to-date averages), NOT traded flow. Estimator: lift multipliers per cross-player archetype pair (TD pair 1.50×, QB yds + WR1 yds 1.33×, side/total ≈1.00), game-cluster bootstrap CIs. Validation: the sweep's best — fitted 2012–2020, applied unchanged to 2021–2025, within ~1pp of realized joints. Taxonomy: archetype (QB↔WR1, RB1↔win) × stat pair, **stratified by game environment (implied total × win prob)** — stratification trimmed the TD pair 1.57→1.50, i.e. a small part of naive "correlation" is environment, most is in-game. **Verdict: READ** (already filed; it is the prior source for design layer L3, and its taxonomy cannot be mapped onto our same-player cells).

**F2 — Haber, `engine/correlation.py` (read in full in his review).** Population: projection misses on ~22,500 NBA player-games (box scores vs his own projections). Estimator: Spearman-on-residuals → normal correlation for yardage/count pairs; **true tetrachoric for TD pairs**; shrinkage toward 0 with min-n 40 and the shrink constant chosen by held-out Brier; joints by Mendell-Elston; temporal holdout (latest 35% of weeks) stored per run. Taxonomy: relation (same-player / teammates / opponents) × market:position. His NBA same-player pts×threes +0.65 to +0.71 independently corroborates our settled-flow 0.70 (different estimand — miss correlation vs realized dependence — landing on the same magnitude). His different-player |rho| ≤ 0.09 vs our flow-implied 0.14–0.28 is the known population gap: his residuals strip shared environment, our flow includes it plus requester selection. **Verdict: READ — STEAL the estimator discipline** (tetrachoric for binary pairs, shrink-by-n with a holdout-chosen constant, per-cell provenance), already the pattern our game-line fitting would use.

**F3 — pranay123-stack simulator (batch 1).** Tetrachoric vs phi on an NFL ML×spread pair: phi 0.629 vs tetrachoric 0.874 — the cleanest public demonstration that phi attenuates and must not feed a copula. n=47 games, game lines only, invented acceptance model. **Verdict: READ** (estimator warning only; no values importable).

**F4 — shryesth/nba-betting-engine, `src/models/sgp_copula.py` (read in full, this run).** Gaussian copula via **Iman-Conover rank reordering**: correlated normal ranks reorder independent per-leg Monte Carlo samples, preserving marginals exactly. The correlation matrix is an *input* — no estimation, no population, no validation anywhere in the file. **Verdict: READ** — the composition trick is a legitimate alternative for 3+ leg joints when legs come from simulators with rich marginals (it preserves the empirical marginal instead of forcing a normal threshold), but it solves composition, not estimation. It does not touch woe (1) or (3).

**F5 — WFord26/BetTrack, `correlation.service.ts` (read in part, this run).** Rule-based correlation *flags* for a bet tracker: game-line legs only (moneyline/spread/total), heuristic scores by pair type, player props explicitly blocked on an unbuilt feature. No estimation, no outcomes. **Verdict: SKIP.**

**F6 — The assumed-constant genre (ParlayPal `sgp.py`, Callisto's seeded table, and the long tail of code hits).** Hand-set constants by market-key substring (0.48 / 0.35 / −0.15…), archetype priors attributed to "public research," pairwise-average adjustments that are not joint distributions. Callisto's one good idea remains its serving pattern (per-pair provenance, min-obs/CI gates before a measured value replaces a prior, per-source hit counters — fail-open in his build, fail-closed in ours). **Verdict: SKIP the values; the serving pattern is already filed from batch 2 and is adopted in §3.4 below.**

**F7 — ParlayAPI `/v1/sgp/price` (new this run; vendor artifact, not a repo).** Our own odds vendor sells a correlation-adjusted SGP estimate: per-leg marginals, independence baseline, and a joint from **published literature coefficients, with `correlation_audit[]` naming the literature source for every pair**. Cost max(15, 10 + 5/leg) credits; fail-closed on unpriced legs (estimate collapses to null). Gated behind `SGP_PRICER_ENABLED=1`, default OFF. This is a *literature rho table with citations, as a service* — the Callisto pattern at vendor scale, with better provenance hygiene than anyone on GitHub. It is **not** a book's price and not measured on flow (by the vendor's own framing, the coefficients are literature). **Verdict: READ** — a legitimate *prior cross-check* for unmeasured cells (a second opinion with named sources, purchasable in credits we already hold), never a fingerprint source and never a substitute for a settled-flow grade. A cheap calibration use exists: sample it against our measured cells; where the literature table and our flow agree, confidence in both rises; where they diverge, flow wins by doctrine.

**F8 — Books' engine methodology (web).** OddsShopper/Pikkit/BetSmart explainers and the Buchbauer margin paper agree on structure and disclose nothing estimable: books price SGPs with proprietary joint models or licensed engines (Simplebet — acquired by DraftKings; Sportradar; Genius Sports; Stats Perform), hold on parlays/SGPs runs ~17–25% vs ~4.5% straights, and the same ticket can price +650 at one book and +850 at another purely from different correlation assumptions. No book, vendor, patent abstract, or talk located in this sweep publishes a correlation table, a charge schedule, or a fitting method. **Verdict: SKIP** — the absence is itself the finding: book charges are a trade secret everywhere except where a price is observable, which is why §2 decides everything.

**F9 — Internal asset: the NFL drive simulator (PR #184, `nfl/sim/`).** Not searched for — assessed for Part 2. Walk-forward evidence (held-out 2024, 2025, 2026 wks 1–8): it **reproduces realized dependence structure** (simulated QB pass yds × WR1 rec yds correlation +0.46 vs empirical +0.46; score-state pass-rate response reproduced) while being no better than the serving engine as a prop *projection* engine and under-producing key margins (7.5% vs 11.7% realized at |margin|=3). For joint pricing, dependence fidelity is the property that matters and marginal accuracy is separately supplied by the consensus — but its validation is accuracy-only: no price ever entered it, and the repo's own verdict is "leave it off" for serving. **Verdict: READ** — layer L5 candidate for NFL game-script pairs, gated on a settled-flow joint grade before it prices anything.

## 1.3 What Part 1 does not contain

No multivariate-probit or bivariate-Poisson prop-pair implementation with validation surfaced (the code families returned noise: thesis repos, word lists, unrelated front-ends). No Dixon-Coles variant applied to prop pairs. No patent or conference source with a usable charge schedule. No second settled-flow measurement of any pair, anywhere, in any sport.

---

# Part 2 — Source triage: can a book's SGP price reach our data plane?

Per-channel verdicts, each verified against code, docs, or payload structure — not assumed.

| Channel | Carries SGP ticket prices? | Books / scope | Evidence |
|---|---|---|---|
| (a) ParlayAPI `/v1/parlay/price` | **No — by design.** Returns per-bookmaker *combined odds = raw multiplication of leg prices*; its own spec text: "raw multiplication is the LOWER bound for SGP (real books apply a correlation discount we don't replicate)." | Any book in the feed, any legs | Live OpenAPI spec fetched this run (0 credits) |
| (a′) ParlayAPI `/v1/sgp/price` | **No.** Returns ParlayAPI's *own* literature-coefficient estimate + audit citations. Not any book's price; not flow-measured. | Vendor-global, not per-book | Spec + docs (see F7) |
| (a″) Vendor's own summary | **Definitive:** "No public API sells the books' internal SGP prices… that adjusted price exists only inside the book's own bet slip." Enterprise feeds (OpticOdds class) advertise custom bet types at sales-call pricing — a licensing route we do not hold. | — | parlay-api.com SGP explainer, read this run |
| (b) BestBook crawl | **No ticket prices.** The payload carries combo *leg* rows (sections/families our parser explicitly rejects: "pair", "comb", period rows — `stat_from_row` returns None for period/combo/non-prop markets), i.e. player-pair and combined-stat **leg markets**, not priced tickets. Nothing in the crawl yields a joint price for a chosen leg set. | Books in the BestBook feed | Parser read this run (`ev/bestbook_events.py` lines 116–148) |
| (c) BettingPros (as banked) | **No.** What we bank is per-leg prop quotes shaped into ParlayAPI events (`ev/bettingpros_events.py`, `bettingpros_live.py`); no parlay/SGP product appears anywhere in the banking code. | — | Code grep, this run |
| (d) Kalshi (exchange) | **YES — the one full channel.** Combo (MVE) ticker prices are observable and banked (demo tape Oct 26–27; the settled corpus behind every measured rho). Implied rho is solvable per pair from the joint price + leg marginals — `scripts/kalshi_sgp_rho.py` already implements it (implied and realized modes, margin-adjusted against the cross-game baseline). | Kalshi, all combo flow we record | Prior measurement program; script read this run |
| (d′) Novig / ProphetX via ParlayAPI | **Legs yes, combos not observed.** ParlayAPI lists Novig as a book with full leg ladders (our Novig work consumes exactly that); no Novig or ProphetX *combo/SGP ticket* market appears in our feeds or banking code. Novig sells an SGP product on its own app, but its ticket prices do not reach us through any channel we hold. Status: **unobservable today**, revisit only if a feed adds their combo markets. | Novig, ProphetX (legs only) | `ev/novig/` code read this run |
| (e) Manual spot samples (Luc's app checks / screenshots) | **Admissible as calibration spot-checks only** — the Oct 19 DraftKings handoff outlined the implied-rho solve from quoted tickets and died for lack of quotes (≈70 manual builds planned, zero collected). A handful of hand-collected tickets can sanity-check a fingerprint's sign and rough size for one book; they cannot be a pipeline, a sample, or a grade. | Whichever book Luc opens | Prior handoff record |

**Triage conclusion.** The retail fingerprint Luc asked for is, book by book, **unmeasurable** for every retail book (FanDuel, DraftKings, BetMGM, Caesars, bet365, …) through all channels we hold. Saying so per book is the honest output; designing banking around site access we do not have would paper over it. What IS measurable, today, at scale: **the Kalshi exchange fingerprint**, and — as priors, not fingerprints — ParlayAPI's literature table (F7) and any future observable book.

**Locktopus-view reproducibility** (what a comparison display can and cannot show from our plane):

| Element | In-plane? | Source |
|---|---|---|
| Leg-level price comparison across books | Yes | ParlayAPI leg prices |
| Fair joint (our copula over consensus marginals) | Yes | Computed entirely in-plane |
| Fair vs best-leg-product (independence) gap | Yes | Leg prices + our joint |
| Exchange combo price vs our fair (Kalshi/Novig legs) | Yes for Kalshi; legs-only for Novig | Combo tape / leg ladders |
| ParlayAPI literature-rho estimate as a second opinion column | Yes (credits) | `/v1/sgp/price` |
| **The retail book's actual SGP ticket price column** | **No** | Exists only inside the book's bet slip |

---

# Part 3 — Design: per-book fingerprints + the proxy hierarchy

## 3.1 The fingerprint object

For each pricing source `s` where joint prices are observable (today: `s = Kalshi` only), estimate

```
charge_s(relation, stat_pair, leg_count, price_band)
```

as the implied-rho surface of that source, with the realized surface as the reference:

1. **Extract.** For every 2-leg same-game combo with both legs priced: de-vig leg marginals `q1, q2` from the leave-source-out consensus (for Kalshi, our audited fair book); take the source's joint price `y`; solve the Gaussian-copula rho reproducing `y` (bisection on the bivariate normal CDF — implemented in `kalshi_sgp_rho.py::implied_rho`); divide out the source's baseline markup using its cross-game 2-leg multiple (Kalshi anchor: median 1.016×) to get the margin-adjusted implied rho.
2. **Aggregate** per cell (relation × stat pair × leg-count band × leg-price band) with game-cluster bootstrap CIs and n printed on every cell. Anchor points already measured: Kalshi same-player implied lift 1.53× vs realized lift ~1.40× (NFL receiving pair family) — i.e. Kalshi *overcharges* same-player correlation by roughly 9% of lift; cross-game implied ≈ baseline (no charge beyond markup).
3. **Express the charge two ways:** implied rho itself, and the **charge ratio** `lift_implied / lift_realized` per cell. The ratio is the portable object: it is what a prior needs when this source's fingerprint informs another surface.
4. **3+ legs:** no per-ticket implied rho exists (one price, many pairs). Fingerprint extraction stays at 2 legs; 3+ leg charges are *predicted* by composing the 2-leg fingerprint through the same copula the pricer uses, and the composition is itself graded (§3.3, step 4) rather than assumed.

## 3.2 The proxy hierarchy for an unmeasured realized cell

Ordered by evidence strength. A cell is priced by the **highest layer that returns a value with a grade**; every layer below L1 is a *prior* whose settled-flow grade (§3.3) is pending or partial, and the pricer must know which layer served it.

| Layer | Source of the value | Expected error (rho units) | Data required | Notes |
|---|---|---|---|---|
| **L1 — Measured cell** | Our settled-flow realized rho for (sport × relation × stat pair), game-cluster CI | The CI itself (anchor cells: ±0.10) | Settled combo corpus (held) | The only layer that is evidence. Coverage today: NBA different-player stat pairs (0.14–0.28 realized), NBA same-player pts×threes 0.70, NFL same-player rec_yds×receptions 0.78, NFL receiving-corps different-player ≈0, pooled same-game different-player 0.108/0.081 |
| **L2 — Shrunk neighbor cells** | Same stat pair in an adjacent relation, or same relation in an adjacent stat pair, shrunk toward the sport's pooled mean by `w = n/(n+k)`, k chosen on held-out joints (Haber/pranay discipline) | ~±0.15 where a neighbor exists at n≥100; worse across relations (same-player ↔ different-player is a regime change, not a neighbor — **never shrink across the same-player boundary**) | L1 table + pooled means (held) | Fixes today's silent cliff: unmeasured cell → flat 0.15 |
| **L3 — Environment-stratified archetype prior** | akilatrades-class multipliers (cross-player archetypes), converted lift→rho at the cell's typical marginals, stratified by implied total × win prob | ±0.15–0.25; population mismatch is the dominant term (box scores, proxy lines, all team-games vs our requester-selected flow) | nflverse + closing lines (held/free) | NFL cross-player cells only. Stratification is mandatory, not optional: unstratified, environment masquerades as correlation |
| **L4 — Exchange-implied prior (d1)** | Kalshi's implied rho for the same cell, deflated by the cell's measured charge ratio where the realized cell exists nearby; where no realized neighbor exists, deflated by the source-wide median charge ratio | Bounded by the charge ratio's stability (~9% of lift on the one measured family); unknown for unmeasured sports — treat as ±0.20 until graded | Combo tape (banked) + §3.1 pipeline | This is the re-scoped layer (d): the exchange's charge is a *prior about realized rho*, never the estimate itself. Kalshi overcharging same-player correlation is precisely why implied ≠ realized |
| **L5 — Simulation-derived joint** | Play/drive simulators that generate the joint directly (NFL drive sim, PR #184: dependence fidelity demonstrated, +0.46 vs +0.46 on QB×WR1 yards) | Unpriced until graded; dependence error visible in sim-vs-realized correlation deltas per pair | nflverse pbp (held); NBA/NHL have no equivalent engine | Only where a simulator exists. Prices the *joint*, bypassing pairwise composition — the one layer that addresses woe (2) structurally rather than by validation |
| **L6 — Vendor literature table** | ParlayAPI `/v1/sgp/price` `correlation_audit[]` values (F7) | Unknown; literature populations, unmeasured on any flow | Credits (15–25/call) — sample, never poll | Cross-check and cold-start prior for sports where we hold no flow at all (e.g. MLB pairs beyond the Oct study). Disagreement with L1–L3 is logged, never averaged away |
| **L7 — Fail closed** | No price for the cell | — | — | Terminal layer, per Argon and the prpr lesson. The boundary: any cell whose highest available layer is L6-only **and** whose sport has a settled-flow corpus we simply haven't measured yet goes here, not to L6 — we do not let a literature constant price flow we could have measured |

**Taxonomy fix (precondition for L2):** extend the pricer key from `frozenset(stat_a, stat_b)` to `(relation, stat_a, stat_b)` with relation ∈ {same_player, same_team_diff_player, cross_team}, and replace the flat `sgp_default_rho = 0.15` fallback with the sport's pooled measured value per relation (different-player pooled 0.081 margin-adjusted is the honest default for its class; same-player unmeasured pairs do not get a default at all — they stay in Candidate 2's grade-first path).

## 3.3 Validation protocol — every proxy routes through settled flow before it prices

Argon's grade-first discipline, applied per layer, on the ground truth only we hold:

1. **Freeze the proxy.** The layer's value for a cell is computed from data strictly before the grade window (literature and archetype priors are frozen by construction; neighbor shrinkage constants fit on pre-window joints only).
2. **Grade on settled combos.** For every settled combo in the window containing that cell: predicted joint (copula over consensus marginals + proxy rho) vs realized joint frequency, scored by log loss on the joint outcome and by joint calibration (predicted vs realized hit rate in the cell). Game-cluster bootstrap CIs, day-clustered where the tape demands it.
3. **Beat-the-baseline bar.** A proxy layer earns pricing rights for a cell only if its joint log loss beats *both* baselines on the grade window: independence, and the current shipped value for that cell. Matching independence is failing — that is the prpr failure mode priced in advance.
4. **Composition check (woe 2).** Separately grade 3+ leg combos whose every pair is L1/L2: if pairwise composition misprices the joint systematically (predicted vs realized by leg count), the fix is a leg-count calibration factor or L5 simulation for the affected sport — measured, not debated.
5. **Environment check (woe 3).** Re-grade L1 cells within (implied total × win prob) strata. If rho moves materially across strata, the cell splits; if not, the pooled cell stands and akilatrades' concern is answered for our population. This is the filed robustness check, promoted into the protocol.
6. **Promotion and demotion are symmetric.** A graded proxy that degrades on a later window (fresh settled flow) demotes back to its prior layer automatically; provenance (layer, grade window, grade score) is stored per cell, Callisto-pattern, fail-closed.

## 3.4 Banking requirements

| Requirement | Status | Detail |
|---|---|---|
| Kalshi combo tape (legs, prices, settlements) | **Banked already** — the corpus behind every L1 cell | Continue the recorder pattern (policy-lock discipline from the RFQ review: leg prices at arrival, policy frozen per grade window) |
| Implied-rho extraction runs | **Build, don't bank** — a scheduled job over the settled tape producing the §3.1 fingerprint table with n and CIs per cell | Same settled corpus; no new data. This is the Oct 19 DK-handoff estimator, finally built — against Kalshi instead of DK |
| Retail SGP ticket snapshots | **Do not bank. Do not design for.** | No channel exists (§2). If a licensed feed (OpticOdds-class) or a ParlayAPI per-book ticket product ever appears, `ev/sgp_book_pricer.py`'s fitting machinery is the ready-made consumer (≥8 quotes per book×archetype, holdout, no bound-pinned fits — the acceptance rules that would have caught the deleted seed fit) |
| ParlayAPI `/v1/sgp/price` samples | **Spot-sample only** | A fixed panel of representative pairs per sport, called on a slow cadence (credits: 15–25 per call), stored as L6 provenance. Never in the pricing path |
| Novig/ProphetX combo prices | **Watch item** | Re-check feed catalogs when ParlayAPI's market list changes; the day their combo markets appear in-plane, they enter §3.1 as sources `s2, s3` with their own baselines |
| Simulator joints (L5) | **Banked as code, not data** | `nfl/sim/` exists on its branch; the banking need is a standing sim-vs-realized correlation report per pair, regenerated as seasons accrue |

## 3.5 What this unlocks — and what it does not fix

**Unlocks, concretely:**

- **Every different-player cell in NBA/NFL** moves from a flat 0.15 guess to L2/L3 values with known provenance — the largest single coverage gain available, and the class that dominates combo flow by volume.
- **NFL cross-player archetype cells** (QB×WR1 and kin) get their first principled prior (L3) instead of stat-pair values that never described them.
- **Cold-start sports** (MLB pairs beyond the October study; NHL if combo flow accrues) get an L4/L6 prior path with a defined grade, instead of a default.
- **The Kalshi fingerprint itself is a product surface**: a per-source charge table (where the exchange overcharges correlation — same-player, by ~9% of lift on the measured family) is exactly the input a *resting-seat* pricer needs to know where its posted markup is fat or thin, and it sharpens the fair book every SGP-shaped surface uses, including any future beezy SGP screen (whose reproducible columns are enumerated in §2).
- **Woe (2) gets a measurement and a structural candidate** (composition grade + L5), woe (3) gets a decisive test (stratified re-grade), woe (1) shrinks to the cells that remain genuinely unmeasurable, which fail closed by name instead of by silence.

**What it does not fix, stated plainly:** the RFQ responder seat's −40.6c was a **fill-mechanism** result — fills crossed our bid within seconds of combo creation at −40.6c while later crossings graded flat; bounded pricing and the 0.35–0.80 marginal band carried the loss, not correlation error (the audit explicitly exonerated construction, and Argon's same-player calibration failure traced to marginals running low, with rho 0.70/0.78 holding up). Better SGP pricing therefore does **not** reopen the responder gate and must not be sold as doing so. What it amplifies is everything priced off the fair book that does *not* depend on being crossed first: the resting seat (lay-at-resting reproduced +9.0c [+0.1, +16.4] on fully priced flow), the exchange fingerprint edge, and any future SGP product for subscribers. Correlation is the fair book's accuracy problem; the responder seat's problem was the seat.
