# NBA First Basket × Decisions API — feasibility spike (Nov 11, 2026)

**Verdict up top:** Luc's hypothesis is well-formed and cheap to test, but it is **not gradeable today**. The market exists in our paid feed's catalog and returns live payloads, yet no decision-time first-basket price has ever been banked, and true first-basket outcomes are not derivable from the banked data as it stands (no play-by-play mirrored; the shot files carry no clock). The pilot grade is therefore **skipped, per its own gate** (no settled games with prices exist), and the deliverable is the inventory plus a forward design that makes this gradeable in roughly 4–5 weeks of nightly banking for roughly 60 credits a night. Two independent blockers, both short:

1. **Prices: forward-only.** `player_first_basket` and `player_first_team_basket` are in ParlayAPI's live catalog (verified today), but the accumulator has never requested them, ParlayAPI keeps no historical props at all, and no other feed we hold carries the market.
2. **Outcomes: one switch away.** The repo's own hoopR mirror tooling already defines the ESPN play-by-play dataset; it is in the "extra" group and was never mirrored to GCS. The banked shot data cannot substitute (no clock or sequence column, and free throws are absent entirely).

Spend for this spike: ~9 ParlayAPI credits (3 slate + 6 props calls, per `x-requests-last` headers; pool at 79,592 remaining after) and **$0.00 of Decisions API calls** (none were made; the pilot gate stopped them).

---

## Step 1 — Outcome inventory: can first-basket outcomes be derived from banked data?

| Source (GCS bucket `concrete-crow-445205-m4-mlb-data`) | Coverage | What it gives | First-basket usable? |
|---|---|---|---|
| `NBA/hoopr/player_boxscores/` (ESPN via sportsdataverse) | hoopR seasons 2019–2027 = NBA seasons 2018-19 → 2026-27 (in progress). 2024-25 file: 35,250 rows, **1,324 games**, exactly **10 starters per game** | Per-player box scores with a clean `starter` flag, athlete ids in the same id space as the odds layer | Starters and involvement denominators: **yes**. Scoring order: no |
| `NBA/hoopr/schedules/`, `team_boxscores/`, `NBA/games_master.csv` | Same window | Tip times, team results | Context only |
| `NBA/shots/shots_{year}.parquet` (ESPN shot chart) | Start-year convention (file 2025 = 2025-26): seasons 2019-20 → 2025-26; current file 213,680 rows, **1,230 games** | Every field-goal attempt: shooter, team, period, made, three, shot group/zone, assist | **No** — see below |
| ESPN play-by-play | **Not banked.** `nba/data/hoopr.py` defines `Dataset("pbp", "espn_nba_pbp", "play_by_play", 2002, "extra", ...)`; the GCS manifest contains only the three core datasets (27 objects, zero pbp keys) | Would give the first scoring event of every game: scorer, team, method (layup/dunk/3pt/FT/midrange), FT-inclusive and FG-only variants | **Yes, once mirrored** (~20 MB/season, free GitHub releases, same mirror contract as the NFL PBP already banked under `NFL/nflverse/pbp/`) |

Why shots cannot substitute: the shots parquet has **no clock and no sequence column at all** (columns are shooter/team/period/x/y/made/three/group/zone/assist only), so period-1 rows cannot be ordered; and it contains field-goal attempts only, so a game whose first score is a free throw (a small but real share) is invisible. Any "first basket" derived from it would be an unverifiable guess at row order. Not used.

Join gotcha for whoever builds this: the box-score files use hoopR's ending-year convention (player_box_2025 = 2024-25) while the shots files use start-year (shots_2025 = 2025-26). ESPN `game_id` is common across all of them.

**Step 1 verdict:** outcomes are **not derivable from banked data today**; they become fully derivable, back to 2019 (or 2002), the day the already-defined pbp dataset is mirrored. Starters for the classifier input are banked and clean.

## Step 2 — Price inventory: are first-basket prices banked anywhere?

**Historical decision-time prices: none, anywhere in our data.** Source by source:

- **ParlayAPI (the live feed we pay for): the market EXISTS.** Catalog read today (`GET /v1/markets?sport=basketball_nba`; the response carried no credit-metering headers) lists `player_first_basket` and `player_first_team_basket` among 21 NBA prop markets. It has simply never been requested: neither `PARLAY_PROP_MARKETS` (core) nor `PARLAY_PROP_MARKETS_ALT` (full) in `nba/config.py` contains it, so the accumulator has never banked a single quote. ParlayAPI has **no historical props** (repo config note), so nothing can be backfilled.
  - Live payload samples (3 events from tonight's slate, ~9 credits total): WAS @ IND at T-4h returned an **empty bookmakers array**; ORL @ UTA at T-6h returned exactly **one book, Bovada, with a partial 3-player list** (Darryn Peterson +750, Jamal Cain +1100, Jaxson Hayes +700; outcomes are Yes-only, `description` = player, the standard ParlayAPI prop shape); a December event returned nothing. `player_first_team_basket` returned **zero rows in every sample**. Caveats stated plainly: sampling happened at T-4 to T-6 hours, and the big first-basket books (DraftKings, FanDuel) may post complete boards later; what is proven is that the pipe carries the market, not what the near-tip board looks like. A partial 3-of-10 list cannot be de-vigged (the outcome set is incomplete), so banking needs a completeness gate (Step 4).
- **OddsAccum / The Odds API path:** banked NBA markets are the 5 core player props plus game lines only. Verified against a banked snapshot (`OddsAccum/basketball_nba/2026-10-21/props_1832.csv`, 2,698 rows: assists, points, points-rebounds-assists, rebounds, threes). First basket has never been requested on this path either.
- **BettingPros:** the repo's wired catalog is 11 NBA player-prop stats (points, rebounds, assists, threes, combos, steals, blocks, double-double). Novelty specials are deliberately excluded by design; nothing first-basket is banked in the 2021→ partitions.
- **Novig (public catalog, no key):** scanned 2,000 markets across 20 market types today. **Novig does not carry a first-basket market** (types run POINTS/REBOUNDS/ASSISTS/…/TOTAL_1H; no first-basket type or description). So the soft-price ROI screen in the promotion bar cannot be a Novig screen for this market; it is a best-banked-book screen.
- **ProphetX:** present as a source inside ParlayAPI for other markets, but **no first-basket rows from ProphetX (or any book besides Bovada) were observed** in the samples. Treated as not carried in our feeds.

**Step 2 verdict:** prices are **forward-only**, available from exactly one carrier (ParlayAPI), in scorer-list form (Yes-only per player). No settled game anywhere has a banked decision-time first-basket price.

## Step 3 — Pilot grade: SKIPPED, with the reason stated plainly

The gate was: settled games **with** prices. There are none (Step 2), and outcomes are not yet derivable either (Step 1), so no arm of the four-way grade (book de-vig / base rates / Decision 1 / encompassing blend) can be computed honestly. A base-rates-vs-Decision-1 run on outcome-only data was **not** substituted: without the book arm it cannot answer the question Luc asked, and manufacturing first-basket outcomes from unordered shot rows would have contaminated it anyway.

Format check only (no calls made): a first-basket scorer list is 10–20 outcomes, well inside the `choice` type's 2–255 option range, and a per-game input of starters + involvement rates is ~600 tokens, i.e. ~$0.00006 per game at $0.10/1M. A full season of nightly calls costs under a dollar. Cost is not a factor in this decision either way.

## Step 4 — Forward design (what makes this gradeable)

### Banking job (prices)
Extend the existing ParlayAPI accumulator pattern with a micro-market run for `basketball_nba`, markets `player_first_basket` + `player_first_team_basket`, with two deliberate deviations from the props accumulator:

- **Raw-first archiving.** Store the full per-event payload per snapshot (the PR #218 pattern). The flattened best-book CSV used for props destroys exactly what this market is: a per-book outcome *set*. De-vigging and completeness checks need every book's full list.
- **Three snapshots per game: T-120, T-30, T-5 minutes.** Tonight's samples were thin at T-4–6h (one book, partial list); the snapshots double as the instrument that learns when complete boards actually post.
- **Completeness gate:** a game counts as *priced* only if at least one book lists ≥8 outcomes covering starters from both teams. Partial lists (like the 3-player Bovada sample) are banked but excluded from grading.

**Credit cost:** 1 credit per (event × market) per snapshot. At ~11 games/night × 2 markets × 3 snapshots ≈ **66 credits/night, ~2,000/month — about 2% of the 100,000 pool**, and the accumulator charges even when books return nothing, so that is the honest worst case. No new paid source; Novig is free but does not carry the market.

### Outcomes job
Mirror the already-defined hoopR `pbp` dataset (free; the NFL mirror is the working template) for seasons 2019→current, and derive per game: first scoring event (free-throw-inclusive), first field goal, scorer, team, and method from the ESPN play text/type. **Keep both settlement variants**: book definitions of "first basket" differ (some grade the first field goal, others the first point scored), so the outcome table stores both and grading matches each book's own definition where known.

### Classifier protocol (per game, at the T-30 snapshot)
One Decisions call per game. Input (pre-game information only): both teams' probable starters (injury bank + recent starter history; confirmed starters when posted by T-30), and for every player in the book's listed outcome set, season-to-date first-basket involvement computed strictly before tip: scored-first count and share, first-shot-attempt share, his team's tip-win rate and first-possession rate, plus the jump-ball matchup. Questions: one `choice` over the book's listed scorers (that game's actual outcome set), and team-scores-first obtained by summing the choice probabilities per team (a separate `noul` can be asked as a consistency cross-check in the first 50 games).

Grading arms, exactly as pre-specified: (a) book: multiplicative de-vig over the book's complete listed set; (b) base rates: season-to-date involvement shares, no model; (c) Decision 1 raw; (d) encompassing blend of (c) into (a), weight fit on the first 40% of graded games, applied untouched to the remaining 60%.

### Pre-registered promotion bar (proposed)
At **n ≥ 300 priced + settled games** (interim read at n=150, no promotion before 300):

1. **Decision 1 raw must beat base rates**: log-loss gain ≥ 0.02, paired day-cluster 95% CI excluding 0. If it fails this, kill immediately — the API adds nothing over counting, and no blend result can rescue it.
2. **Blend must beat the book**: blend log loss below book-only by ≥ 0.010, CI excluding 0.
3. **Soft-price screen**: staking the classifier's top choice at the best banked decision-time price across the graded sample returns ROI ≥ +3%. (This market is a one-sided Yes list; the monetization is finding underpriced scorers, not beating a two-sided close.)

At ~11 games/night, n=300 lands ~4–5 weeks after banking starts **if** complete boards post nightly; if Bovada-only partial boards persist near tip, priced-n accrues slower and the date slips. That posting-curve question is the first thing the banking data answers.

### Sibling markets — brief verdicts
- **MLB first pitch (result / velocity band):** *Outcomes yes, prices no, out of season.* The MLB pipeline already consumes pitch-level Statcast rows (`description`, `release_speed`), so pitch 1 of every game (ball / called strike / swinging strike / foul / in play, plus velocity band) is a filter over banked data, not a new feed. But no feed we hold carries a first-pitch market: ParlayAPI's MLB catalog (read today) is batter/pitcher props only, no first-pitch key. Forward-only with no carrier identified, and nothing to bank until spring 2027. Natural revisit: the February 2027 MLB closing-line harness window.
- **NFL first scoring play (team × method):** *Outcomes yes, prices no carrier.* nflverse play-by-play is banked (`NFL/nflverse/pbp/`), so the first scoring play of every game is derivable today. But ParlayAPI's NFL catalog (read today) has no team first-scoring-play market; what it does carry is `player_1st_td` (first touchdown scorer) at the standard 1 credit per (event × market). The exact market Luc named is forward-only with no carrier in our feeds; its closest bankable cousin, a first-TD-scorer classifier test, could start banking tonight if wanted.

---

*Method note: all inventories were read live on Nov 11, 2026 (GCS listings + parquet inspection, ParlayAPI catalog + 3 event samples, Novig public catalog scan). Nothing was provisioned, no repo code was changed, and no Decisions API call was made.*
