# Are our Novig-priced picks making money? — Historical venue cut, 2026-11-24

## Verdict

**No. Across the graded record, picks priced at Novig are flat-to-negative overall, and in the NHL they are the worst major book we take prices from — driven by shots on goal, where Novig-priced picks are significantly losing money while the identical family at every other book pooled is profitable.**

- Winter props (NBA/NHL/NFL, Nov 2–25, 2026): Novig **−1.40%** flat-stake ROI on 4,951 settled picks vs **+2.90%** for all other books pooled (n=6,662). The gap is −4.3 points (95% CI [−9.0, +0.5]) — borderline overall, but it is not uniform: it is an NHL story.
- NHL: Novig **−3.63%** (n=2,055) vs rest **+6.61%** (n=3,485). Gap −10.2 points, CI [−18.6, −1.9] — statistically real.
- NHL shots on goal: Novig **−9.90%** (n=678, CI [−17.7, −2.1], significantly negative on its own) vs rest **+3.92%** (n=912). Gap −13.8 points, CI [−24.2, −3.5]. The damage is on both sides: overs −9.6% and unders −11.1% at Novig; both sides positive elsewhere. At identical average odds (+28), Novig SOG picks hit 44.0% vs 50.3% for the rest — the picks themselves perform worse, not just the prices.
- NBA: Novig is fine — **+0.58%** (n=2,648) vs rest −1.73% (n=2,824); the +2.3-point gap is not significant. NFL: Novig −4.00% (n=248) vs rest +3.33%, not significant at this size.
- MLB (2026 season, EV-system-led ledger): Novig was fine-to-good — **+11.05%** (n=564) vs rest +5.16% (n=11,846); gap +5.9 points, not significant (z=0.88). Whatever is wrong with Novig prices is a winter-props, specifically NHL, phenomenon — not a venue-wide one.

**Why Novig "comes up as our main hits" (Luc's observation, tested):** Novig posts the best price in our feed more often than any other book — 38.8% of all best-price slots across the Nov 2–24 board archives, roughly 3× the next book (ProphetX 13.4%). And it is disproportionately the price that *creates* our picks: on pick-eligible (confluence) board rows, Novig holds the best price on the model's side **56.2%** of the time (NHL SOG: 63.9%), vs 34.0% on rows that never become eligible. Novig ends up as 42.6% of all settled ledger picks (NBA 48.4%, NHL 37.1%, NFL 41.3%). So the exposure is mechanical: our edge test is computed off the best price, and the best price is most often Novig's outlier. The claimed edge size on Novig-priced confluence rows is the same as on other books' rows (+2.50% vs +2.39% mean market EV) — but in the NHL it converts far worse: less closing-line validation (SOG CLV +1.41% vs +4.08%) and a lower hit rate at the same odds. That is the winner's-curse signature, book-specific: when Novig's SOG price disagrees with consensus, it has more often been Novig that was wrong.

**Officials:** 61 official-tier rows exist in the record (Novig 22). Settled: Novig 19 picks at +8.37%, rest 38 at +20.23% — confidence intervals are ±50 points. There is no book-level information in the officials population yet; anyone quoting one is quoting noise.

## Tables

Flat-stake ROI recomputed from logged American odds and graded result (win pays the price, loss −1). 95% CIs are normal approximations on per-bet returns. CLV is the ledger's recorded `clv_pct` against its banked closing odds.

### Winter props by book (settled, Nov 2–25, 2026; n ≥ 50 shown)

| Book | n | Hit rate | ROI | 95% CI | Mean CLV (n) |
|---|---:|---:|---:|---:|---:|
| Novig | 4,951 | 44.4% | **−1.40%** | [−4.91, +2.12] | +1.95% (4,285) |
| ProphetX | 1,296 | 47.8% | +2.09% | [−3.88, +8.07] | +2.48% (1,057) |
| Hard Rock | 968 | 45.9% | +1.42% | [−6.18, +9.02] | +3.58% (942) |
| DraftKings | 902 | 42.9% | +6.18% | [−4.21, +16.57] | +2.35% (816) |
| BetMGM | 859 | 49.6% | −2.36% | [−9.16, +4.44] | +2.37% (805) |
| ESPN BET | 679 | 47.4% | −3.41% | [−11.55, +4.73] | +3.06% (666) |
| BetRivers | 572 | 46.2% | −3.98% | [−12.75, +4.79] | +2.78% (480) |
| FanDuel | 518 | 39.2% | +13.72% | [−1.21, +28.64] | +1.08% (482) |
| Fanatics | 287 | 46.3% | +0.85% | [−13.52, +15.22] | +2.16% (236) |
| Bet365 | 286 | 29.4% | +32.91% | [+3.33, +62.48] | −0.12% (277) |
| Caesars | 187 | 50.8% | +3.79% | [−11.25, +18.83] | +2.67% (168) |
| **All books** | **11,613** | **45.0%** | **+1.07%** | **[−1.30, +3.44]** | **+2.28% (10,311)** |
| **Rest pooled (ex-Novig)** | **6,662** | **45.4%** | **+2.90%** | **[−0.30, +6.09]** | **+2.51% (6,026)** |

(FanDuel/Bet365 ROIs ride long average odds, +271/+506 — hit-rate-adjusted, they are not comparable to even-money books at a glance; the ROI figures already account for price.)

### Novig vs rest by sport

| Sport | Novig n | Novig ROI | Rest n | Rest ROI | Gap (pp) | Gap 95% CI |
|---|---:|---:|---:|---:|---:|---:|
| NBA | 2,648 | +0.58% | 2,824 | −1.73% | +2.31 | [−3.23, +7.85] |
| NHL | 2,055 | −3.63% | 3,485 | +6.61% | **−10.24** | **[−18.56, −1.91]** |
| NFL | 248 | −4.00% | 353 | +3.33% | −7.32 | [−24.16, +9.51] |

### Novig vs rest by family (selected)

| Family | Novig n | Novig ROI | Novig CLV | Rest n | Rest ROI | Rest CLV |
|---|---:|---:|---:|---:|---:|---:|
| NHL shots on goal | 678 | **−9.90%** [−17.7, −2.1] | +1.41% | 912 | +3.92% | +4.08% |
| — SOG overs | 533 | −9.57% | — | 315 | +4.71% | — |
| — SOG unders | 145 | −11.10% | — | 597 | +3.51% | — |
| NHL points | 320 | +0.91% | +1.67% | 954 | +3.92% | +2.21% |
| NHL assists | 319 | −2.38% | +0.78% | 782 | +5.61% | +1.89% |
| NHL goals | 678 | −0.25% | +1.44% | 776 | +15.04% | +0.41% |
| NHL saves | 60 | −1.91% (CI ±27) | +2.54% | 61 | −5.83% (CI ±25) | +2.31% |
| NBA points | 627 | −2.25% | +2.36% | 388 | −1.03% | +2.53% |
| NBA rebounds | 499 | −5.00% | +2.22% | 546 | +7.07% | +2.99% |
| NBA assists | 239 | +6.21% | +2.40% | 586 | −2.50% | +2.39% |
| NBA threes | 440 | +2.53% | +2.34% | 489 | −1.82% | +2.84% |
| NBA combos/other | 843 | +3.38% | +2.94% | 815 | −7.35% | +3.77% |
| NFL receptions | 145 | −6.16% | +1.06% | 168 | +0.10% | +2.37% |

NHL saves in this ledger is n=121 total — far too small to say anything. The proven saves edge lives in the RES-05 trained-model population (promotion decision Dec 21 at n=400), which this ledger does not contain; this cut neither confirms nor refutes it.

Era stability: Novig's props ROI improved slightly across the window (−2.39% Nov 2–13 → −0.36% Nov 14–25) while the rest held positive (+2.12% → +3.65%). Stake-weighted actuals agree in sign with the flat-stake figures (Novig −1.66% on 3,141 units staked; rest +3.88% on 4,452).

### Selection check (board archives, Nov 2–24, final pre-game state)

| Population | Novig share of best price on model's side |
|---|---:|
| All lined rows (38,109) | 36.7% |
| Non-confluence rows (33,581) | 34.0% |
| **Confluence (pick-eligible) rows (4,528)** | **56.2%** |
| — NBA confluence | 57.8% |
| — NHL confluence | 54.7% |
| — NHL SOG confluence (693) | **63.9%** |
| — NFL confluence | 60.2% |

Novig-best rows are not thin-market artifacts: average book count on Novig-best confluence rows is 6.2 vs 6.1 for other-best rows. Boards store only the single best book per side (ties for best are not recorded), so "Novig merely matched the best price" is not directly observable — if anything, unrecorded ties mean Novig's true best-or-tied share is higher than 38.8%.

## Reconciliation with standing claims

- **RES-11 NHL SOG soft layer (+5.1% [+0.2, +10.0] @3–12pp, n=1,653; judgment Dec 13):** the ledger's non-Novig SOG record (+3.92%, CI overlapping RES-11's) is consistent with that claim. The Novig slice (−9.90%, significantly negative) **refines** it: the soft-layer edge, as realized in our tracked picks, does not survive when the soft price is Novig's. Different sampling frames (RES-11 grades its own gap-band cohort; this is the confluence-tracked ledger), so this is not a re-grade of RES-11's cohort — but the RES-11 Stage-2 shadow records `book` on every trigger, so the Dec 13 judgment can and should be cut by book before any promotion decision leans on the pooled figure.
- **RES-08 pooled unders off BetMGM (−0.5%, n=156,437) / BetMGM-specific claim:** different universe (BettingPros library replay vs this live tracked ledger). BetMGM in this ledger is −2.36% overall (n=859) and +3.20% in the NHL (n=451) — neither confirms nor contradicts the library result; the two populations share almost nothing. No conflict to resolve.
- **NHL saves, the one proven edge (Dec 21 decision):** untouched by this cut — see the saves note above.

## Method, population, and limits

- **Population:** the production picks ledger as served by the site's public API (`/api/picks`, read Nov 24–25, 2026), which exposes only `kelly_triggered = true` rows: 12,256 winter PROPS rows (NBA 5,873, NHL 5,682, NFL 701; game dates Nov 2–25, plus a few Nov 29–30 NFL rows unsettled at read time) and 13,880 MLB rows. Zero-stake monitoring rows are settled in the database but not API-visible (documented in the Nov 9 calibration memo), so this is the stake-bearing tracked population, not every logged row. 11,613 winter rows were settled win/loss (305 void, 338 pending excluded). 24 row_keys appear at two books (re-logs); immaterial to every figure.
- **Book field:** every ledger row records the book whose price the pick was taken at (`book`), the American odds, the result, and (on 89% of settled winter rows) closing odds and CLV. MLB CLV coverage is sparse (1,456 of 13,062 settled rows), so MLB CLV by book — including Novig's +12.39% on n=34 — is not reliable and is not used in the verdict.
- **Game lines/totals:** the winter ledger contains props only (system = PROPS). No graded game-line pick ledger exists to cut by book; the EVSweep game boards are ungraded snapshots. That cut is impossible today.
- **Board archives:** `EVSweep/{nba,nhl,nfl}_props/archive/2026-11-{02..24}.json` (NBA Nov 3 missing — the known pipeline gap). Final pre-game state per day; the live logger acts on intraday first sightings, so archive shares approximate, not exactly reproduce, the logger's view.

## What would make this sharper

1. **Cut the RES-11 Dec 13 judgment by book** — the shadow already records `book` per trigger; no new instrumentation needed, just the cut.
2. **Store the full quote vector (or at least all books' prices) on board rows**, not only the best book per side — that makes "triggered vs merely matched" and tie cases directly answerable.
3. **Bank closing odds on every ledger row** (MLB coverage is ~11%) so CLV by book is usable in the MLB record too.
4. If game-line picks are ever logged, record the book at logging time as the props logger does.

## Sources

- Ledger pulls (this analysis): `https://beezy.fyi/api/picks?sport={nba,nhl,nfl}&system=PROPS` and `?sport=mlb`, paged at 200 rows/call, read 2026-11-25 ~03:30 UTC; raw JSON retained in the analysis workspace.
- Board archives: `gs://concrete-crow-445205-m4-mlb-data/EVSweep/{nba,nhl,nfl}_props/archive/`.
- Ledger schema: `mlb/runners/public_api.py` (repo worktree `~/workspace/mlb-betting-main`).
- Population caveats: `~/workspace/beezy/daily-play-calibration-2026-11-09.md`; officials counts cross-checked against `~/workspace/beezy/daily-card-funnel-audit-2026-11-15.md`.
- RES-11 shadow (book field verified present): `gs://concrete-crow-445205-m4-mlb-data/RES11/shadow/finalized/`.
