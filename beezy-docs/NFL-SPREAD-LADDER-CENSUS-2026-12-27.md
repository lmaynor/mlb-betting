# NFL pregame spread ladder measurement: what could be measured, what could not (shopping list item 5)

Dec 27, 2026. Measurement report plus a data-pull spec. Not a ruling and not a launch input. Analysis script:
`beezy-docs/nfl-ladder-measurement/measure_landing_mass.py`. No data files are in git.

## 1. Plain language first

**What was asked.** The Dec 27 Neon ruling (Question 3) will not let the football key-number rule activate (key numbers 3, 4, 7, 10, bracket-gap trigger
0.045, landing-mass split) until "one clean pregame NFL spread ladder measurement on held data" exists. This item asked for that census.

**What I could and could not do.**

- **The ladder census itself, no.** A clean pregame ladder needs the books' and Kalshi's pregame spread quotes at several half-point lines for the same
  game at the same moment. That data is the BestBook tape and the Dec 26-27 NFL capture, which are on the Beezy VM, not on git and not in GCS. The
  bettingpros spread snapshots that are in GCS look like ladders but are not (section 5). The capture also covers only about two games (section 6).
  I wrote the exact data pull and decision rule instead (section 6).
- **The landing-mass table `w_k`, yes.** The ruling's split rule needs the historical frequency at which the favorite's margin lands on each number. I
  measured it from 7,475 NFL games (1999-2026, nflverse results with closing spreads), by era, with intervals.
- **A check of whether the data supports the pre-registered trigger, partly.** Using the landing masses, the average bracket gap at the key numbers is
  well above 0.045 for 3, 4 and 7, and within noise of it for 6, 10 and 14. The trigger also fires at about one non-key bracket in the all-years data.
  What I cannot test is the **per-game** gap observed from a market ladder, which is noisier than these averages.

**What it means.** The landing-mass half of the football key-number spec can be filled in today from public history, with the numbers below. The
market-ladder half (does the per-game gap trigger separate key numbers from noise) still needs fresh data, and the Dec 26 capture is too small to settle
it. More NFL slates must be captured first: 42 regular-season games are still ahead (9 on Dec 27, 1 on Dec 28, 1 on Dec 31, 15 on Jan 2 to 4, 16 in week 18).

**Decision needed from Luc.** Whether to extend the NFL ladder capture over the remaining regular-season slates (section 6) so the market half can be
measured before football spreads are in scope. Football is not traded today.

## 2. Deliverable status

| Asked for | Status |
|---|---|
| Bracket gaps at key numbers on pregame spreads (market ladder) | **NOT DONE: data not reachable; spec in section 6** |
| Landing-mass table `w_k` | **DONE (section 4)** |
| Does the data support the pre-registered trigger | **PARTLY: average gaps support it for 3, 4, 7; marginal for 6, 10, 14; per-game market gaps untested (section 4.4)** |

## 3. Data and method

Source: `NFL/nflverse/schedules/schedules.parquet` from the held bucket (7,548 rows, 1999-2026 seasons). I used the 7,475 games with a final result and
a nonzero closing spread (`spread_line`, nflverse's closing consensus line; positive means the home team is favored). The measured sample covers regular
season and playoffs; the 2026 season is partial (26 games with a spread have no result yet and are excluded).

Definitions, fixed before I looked at any result:

- **Favorite margin** `fm = sign(spread_line) x (home_score - away_score)`. A positive value is the favorite winning by that many.
- **Landing mass** `w_k` is the share of games with `fm = k`. The conditional version `w_k(N)` uses games whose closing absolute spread lies within 1.5 of N.
- **Bracket gap** (the ruling's definition) `G_N = P(over N-1.5) - P(over N+0.5)`, which equals `P(fm in {N-1, N})`, the landing mass at N-1 plus the mass at N.
- **Split fraction** `r_N = w_N / (w_{N-1} + w_N)`, the share of the gap the ruling's rule assigns to the strike at N.
- **Push rate at an integer spread L** is `P(fm = L)` among games with closing absolute spread L.
- Intervals are percentile intervals over games (1,000 resamples, fixed seed). Eras: 1999-2026, 2015-2026 (the extra-point change era), 2021-2026
  (17-game seasons).

## 4. Results

### 4.1 Unconditional margin mass, and a check of the ruling's cited figures

| Quantity | 1999-2026 | 2015-2026 | 2021-2026 |
|---|---:|---:|---:|
| Games | 7,475 | 3,254 | 1,654 |
| Absolute margin exactly 3 (either team wins by 3) | 15.14% | 14.87% | 15.42% |
| Absolute margin exactly 2 | 4.08% | 4.61% | 5.08% |
| Favorite wins by exactly 3 (`fm = 3`) | 8.63% | 8.42% | 8.10% |
| Favorite wins by exactly 2 (`fm = 2`) | 2.31% | 2.55% | 2.54% |
| Underdog wins by exactly 3 (`fm = -3`) | 6.52% | 6.45% | 7.32% |
| Favorite wins by exactly 7 | 5.58% | 5.53% | 5.44% |

The ruling says "NFL margin 3 carries ~15.5% mass vs ~3% at margin 2". The 15.5% matches the **two-sided absolute margin** (15.1% to 15.4% here). The
"~3% at margin 2" is low: the two-sided figure is 4.1% to 5.1%. For a ladder on a specific game the relevant mass is the **signed** favorite margin
(8.6% at 3 and 2.3% at 2), because a favorite's cover line and an underdog's are different brackets. The ratio the split rule uses, `w_3 / (w_2 + w_3)`,
is about 0.79 on either basis, so the rule's output is not materially affected by the mix-up, but the quoted component figures should not be reused.

### 4.2 Push rates at integer closing spreads (the model-free signal of point mass near the line)

| Closing spread | n (1999-2026) | Push rate 1999-2026 | 2015-2026 (n) | 2021-2026 (n) |
|---:|---:|---:|---:|---:|
| 1 | 546 | 1.5% | 0.0% (206) | 0.0% (75) |
| 2 | 169 | 2.4% | 2.5% (80) | 3.0% (33) |
| 3 | 1,192 | **9.1%** | **10.2%** (472) | **10.0%** (241) |
| 4 | 342 | 2.3% | 1.5% (133) | 1.9% (54) |
| 5 | 165 | 0.6% | 0.0% (63) | not enough games |
| 6 | 362 | 3.6% | 4.0% (150) | 2.8% (71) |
| 7 | 503 | **7.0%** | **7.6%** (184) | **6.2%** (81) |
| 10 | 218 | 6.4% | 7.1% (85) | 7.9% (38) |
| 14 | 90 | 4.4% | 4.8% (42) | not enough games |

Games with a closing spread of exactly 3 push about one time in ten, and 7 about one time in fourteen. Spreads of 4, 5, 8 and 9 almost never push.

### 4.3 Landing masses and split fractions near each key number

Conditional on closing absolute spread within 1.5 of N. `G_N` is the average bracket gap; `r_N` is the share of it at N.

| N | n games (all years) | `w_{N-1}` | `w_N` | `G_N` all years (95% interval) | `G_N` 2015-2026 | `G_N` 2021-2026 | `r_N` all years (95% interval) | `r_N` 2021-2026 |
|---:|---:|---:|---:|---|---:|---:|---|---:|
| 3 | 3,488 | 2.47% | 9.23% | **0.117** (0.107-0.128) | 0.123 | 0.124 | 0.789 (0.749-0.831) | 0.769 |
| 4 | 3,555 | 9.31% | 2.95% | **0.123** (0.112-0.134) | 0.125 | 0.124 | 0.241 (0.201-0.281) | 0.250 |
| 6 | 2,273 | 2.11% | 3.65% | 0.058 (0.048-0.067) | 0.070 | 0.063 | 0.634 (0.548-0.720) | 0.645 |
| 7 | 2,030 | 3.55% | 6.01% | **0.096** (0.084-0.108) | 0.112 | 0.097 | 0.629 (0.560-0.693) | 0.545 |
| 10 | 917 | 0.87% | 4.58% | 0.055 (0.039-0.069) | 0.043 | 0.046 | 0.840 (0.731-0.939) | 0.875 |
| 14 | 338 | 2.66% | 4.44% | 0.071 (0.044-0.101) | 0.086 | 0.092 | 0.625 (0.400-0.833) | 0.375 |

How to read `r_N` for the ruling's rule `P-hat(X >= N) = P(over N+0.5) + G x w_N / (w_{N-1} + w_N)`: at N = 3 about 79% of the bracket's mass sits at 3 itself and
about 21% at 2; at N = 4 only about 24% sits at 4 (the spike at 3 is in the other half of that bracket). The intervals at 10 and 14 are wide (few games with
spreads that high). The split at 7 is lower in the modern eras (0.545 in 2021-2026 versus 0.629 over all years) and its interval overlaps the all-years
value, so it is a drift signal, not a proven change.

### 4.4 Does the 0.045 bracket-gap trigger separate key numbers from noise (on these averages)?

Average gap `G_N` over games near N, all years, with 95% intervals:

| N | Bracket contains a key margin (3, 4, 6, 7, 10, 14)? | `G_N` (95% interval) | Above 0.045? |
|---:|---|---|---|
| 1 | no | 0.023 (0.016-0.031) | no |
| 2 | no | 0.049 (0.042-0.056) | yes, borderline |
| 3 | yes (3) | 0.117 (0.107-0.128) | yes |
| 4 | yes (3, 4) | 0.123 (0.112-0.134) | yes |
| 5 | yes (4) | 0.057 (0.048-0.066) | yes |
| 6 | yes (6) | 0.058 (0.048-0.067) | yes |
| 7 | yes (6, 7) | 0.096 (0.084-0.108) | yes |
| 8 | yes (7) | 0.089 (0.076-0.103) | yes |
| 9 | no | 0.036 (0.025-0.046) | no |
| 10 | yes (10) | 0.055 (0.039-0.069) | yes |
| 11 | yes (10) | 0.061 (0.045-0.080) | yes |
| 12 | no | 0.027 (0.014-0.041) | no |
| 13 | no | 0.042 (0.023-0.062) | no |
| 14 | yes (14) | 0.071 (0.044-0.101) | yes |
| 15 | yes (14) | 0.053 (0.024-0.081) | yes |

Reading:

- On averages, the 0.045 threshold separates the brackets that contain a key margin (all ten above) from most of those that do not (one of five above,
  N = 2, at 0.049 with an interval that straddles 0.045).
- It separates cleanly only for 3, 4 and 7, where the gap is two to three times the threshold. For 6, 10, 11, 14 and 15 the interval reaches below 0.045
  or the gap is within noise of it, and in the modern eras the gap at N = 10 is 0.043 to 0.046 (below or on the line).
- Non-key brackets are not far below the line either: 0.036 to 0.042 at N = 9 and 13. A per-game market gap that carries even modest noise will cross 0.045 at
  non-key numbers some of the time. The ruling's own NBA tape noise (median 0.023, 90th percentile 0.050) shows noise of that size exists.
- **Not tested:** the per-game gap read from a market ladder. These are historical averages of outcomes, not market prices. The market-implied gap for one game
  can be higher or lower than the average for its spread; the false-trigger rate at non-key brackets depends on that noise and is unmeasured.

## 5. Why the bettingpros spread snapshots do not give a ladder

The held bank `Odds/bettingpros_nfl_games/spread/` (1,023 daily files, 2021-09 to 2026-12, 41,178 rows) looks like several books' spreads for the same game at
the same time. It is not usable for bracket gaps:

- In the 1,654 games with at least three books at the daily snapshot, **86.6% show more than one distinct "main" line and 36.2% have lines 1.5 points or more
  apart.** NFL books do not disagree like that at one moment.
- Example (checked): Cardinals at Texans, Dec 14, 2025. The snapshot shows DraftKings, Caesars and theScore Bet at -2.5, FanDuel, bet365 and BetRivers at
  -6.5, BetMGM and PartyCasino at -7.5, and Hard Rock, Novig and ProphetX at -9.5, all stamped `updated` 2025-12-14 18:02:17 and all flagged main. The
  DraftKings -2.5 is identical to its recorded **opening** line from May 15, 2025. The closing line per the nflverse schedule was 10.5. The snapshot mixes
  stale carried-forward quotes with live ones under one timestamp.
- So these rows cannot be read as a simultaneous ladder. Any "gap" computed across them would be a measure of staleness.

## 6. The ladder census: spec and data pull (what to hand the VM side)

**Held data that would work (VM only):** the BestBook normalized tape (`live-odds-measurement/bestbook_books.jsonl` and its rotated segments, plus
`live-sniper-signals/` copies), which carries NFL games keyed `nfl:YYYY-MM-DD-AWAY-HOME` with Kalshi tickers and book quotes (the NFL RFQ census confirms
`nfl:2026-12-26-CIN-IND` and `nfl:2026-12-26-WAS-MIN` were on it), plus the Kalshi catalog cache (`bestbook-eval/kalshi_catalog_cache.json`) for the
`KXNFLSPREAD` strike ladders. The Dec 25-27 NFL RFQ capture (`nfl-rfq-capture/`) is RFQ flow, not a quote ladder, so it is not the source.

**What to extract, per game, from the last snapshot at least 10 minutes before kickoff (and a second snapshot at about 3 hours before):**

1. Each real book's (exclude DFS, consensus and open rows) spread line and both sides' American odds, with the quote's own freshness stamp. Keep a quote only
   if it is no more than 120 seconds older than the snapshot.
2. Kalshi `KXNFLSPREAD` markets for the game: every strike (suffix N is floor strike N - 0.5) with its bid and ask, and the book's sampled time.
3. A per-game ladder: for each source with at least two simultaneous half-point lines, the de-vigged cover probability at each line, and the bracket gaps
   `G` between lines two points apart at each key number {3, 4, 7, 10} and the secondary {6, 14}, plus the same at the non-key numbers 5, 8, 9, 12.
4. The reference values from this report for comparison: `G_N` and `r_N` in section 4.3.

**Pre-registered decision rule (proposed, for Luc or Neon to adopt or amend before data is read):**

- Support for the trigger needs at least 30 key-number brackets and 30 non-key brackets with valid ladders; below that, the answer is "insufficient data",
  not a pass.
- The trigger "G > 0.045" is supported if the share of key-number brackets above 0.045 is at least 80% and the share of non-key brackets above it is at most
  20%, each with a 95% interval that excludes the other side of the rule.
- Compare the market-implied `G` with the historical `G_N` (section 4.3) and report the difference per key number. A market-implied gap that is far from
  the landing-mass average is itself a finding (a mispriced key number, or stale quotes).

**Sample size reality.** The only NFL games on the tape during the capture were the Dec 26 pair (two games), which is too few to clear the minimum above,
and the TEN at LV in-game ladder the ruling mentions is explicitly not usable. From the schedule file, the games still to come in the 2026 season are:
9 on Dec 27, 1 on Dec 28, 1 on Dec 31, 15 on Jan 2 to 4, and 16 in week 18 (Jan 10). A capture that runs across the Dec 27 and Jan 3 Sunday slates and
week 18 would reach the minimum. Cost and process (capture hard stop was Dec 27, 02:30Z, and was set by the earlier lane) are Luc's to extend.

## 7. What this report does not claim

- No claim about any game's fair price, and none that football spreads are priceable. Nothing here is trading input.
- Historical landing masses are outcomes of past games near a given closing spread; they are the mass the ruling's rule calls `w_k`, but the rule says
  the mass is "pre-game point-mass landing frequency", and I read that as the conditional-on-spread frequency used here. Neon should confirm.
- Closing spread is nflverse's single consensus line; earlier-in-the-week ladders differ from the close.
- The 1999-2026 window spans rule and scoring changes (the 2015 extra-point move, the 2021 17-game season). Era columns are shown for that reason, with
  smaller samples in the later eras.
- Taken as reported and not checked: the ruling's TEN at LV in-game gap of 0.106, the NBA tape figures (median 0.023, 90th percentile 0.050, maximum 0.073),
  and the Dec 26 capture's game list.

## 8. Reproduce

```bash
gcloud storage cp gs://concrete-crow-445205-m4-mlb-data/NFL/nflverse/schedules/schedules.parquet <scratch>/
python beezy-docs/nfl-ladder-measurement/measure_landing_mass.py <scratch>/schedules.parquet   # about a minute; writes landing_mass.json in the cwd
```

pandas 2.3, numpy, pyarrow suffice. The bettingpros check in section 5 used `gcloud storage cp
"gs://.../Odds/bettingpros_nfl_games/spread/*.parquet"` and a groupby of distinct `line` values per `(date, event_id)` among `book_kind == "book"`,
`side == "home"`, `is_open == False`; it is a diagnostic, not part of the committed script.
