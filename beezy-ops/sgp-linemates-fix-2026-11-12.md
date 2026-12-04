# NHL SGP proxies: 1G+1A diagnosis and the line-mate gap

Date: Nov 12, 2026. Status: **STOPPED AT FEASIBILITY (step 2 of the brief)** — no code changed, no PR. The fix Luc ordered (line-mate point combos) cannot be built honestly from banked data today: nothing we bank records who shared the ice. The exact missing input, its cheapest source, and the banking spec are in §3. The diagnosis (§1–2) is complete and verified.

Luc's direction: "these SGP proxies are unusable. Why is it doing 1 g 1 assist nhl parlays. It should be Line mates getting points."

---

## 1. Diagnosis: where the 1G+1A parlays come from

The SGP proxy engine exists **twice**, and both copies generate the shape Luc is seeing:

**Copy A — Python (backend / harvest pipeline):** `ev/sgp_proxy_builder.py`, `build_sgp_proxy_candidates()`.

**Copy B — TypeScript (the live odds screen Luc actually looks at):** `beezy-vip/lib/odds-screen.ts`, `computeSgpProxies()`. It is a port of the same archetypes with the same constants, rendered by `beezy-vip/app/ev/odds-cards.tsx` (`MobileSgpCard`), `odds-rows.tsx` (`SgpTableRow`), `odds-cells.tsx` (`SgpBadges`).

### 1.1 The goal+assist archetype (the one Luc flagged)

Archetype definition (`ev/sgp_book_pricer.py:210-220`, mirrored at `beezy-vip/lib/odds-screen.ts:1139`):

```
"nhl_goal_ast_vs_pts": SgpArchetype(
    key="nhl_goal_ast_vs_pts",
    name="NHL 1+ Goal + 1+ Assist vs 2+ Points",
    sport="nhl", rho_true=0.25, rho_book_default=0.10, hold_book_default=0.15,
    label="G+A PROXY",
    description="Over 0.5 Goals + Over 0.5 Assists compared against Over 1.5 Points",
)
```

Generation rule, Python (`ev/sgp_proxy_builder.py:538-545`, section header "Archetype 3: NHL 1+ Goal + 1+ Assist"):

```python
r_goal = stat_map.get(("goals", 0.5))
r_ast = stat_map.get(("assists", 0.5))
if r_goal and r_ast and sp == "nhl":
    arch = SGP_ARCHETYPES["nhl_goal_ast_vs_pts"]
```

i.e. for every player (the loop is per-player, `by_player` grouping) who has both a goals 0.5 row and an assists 0.5 row, pair **that same player's** Over 0.5 Goals with **his own** Over 0.5 Assists, at every book quoting both legs, priced with the archetype's fixed copula `rho_true=0.25`. TS twin: `beezy-vip/lib/odds-screen.ts:1349-1358` (`goal05`, `ast05`, legs labelled "1+ Goal" / "1+ Assist").

The brief's interpretation is confirmed: the combo is **same-player** 1+ goal AND 1+ assist.

### 1.2 The existing "LINEMATE PTS" archetype is not line mates

This matters as much as §1.1: a linemate-shaped archetype already exists and is what Luc's replacement would naively "be" — but it contains **no line information at all**. Archetype (`ev/sgp_book_pricer.py:221-231`): `nhl_linemate_pts_stack`, "NHL Linemates 1+ Point Stack", `rho_true=0.32`, description "Top-line / PP1 same-team skaters Over 0.5 Points stack".

Pairing rule, Python (`ev/sgp_proxy_builder.py:634-656`): collect every skater on the team with a points 0.5 row whose 1+ point fair probability is in [0.04, 0.88], **sort by that individual fair probability, take the top 3, emit all pairs**:

```python
skaters.sort(key=lambda s: s["fair_prob"], reverse=True)
top_skaters = skaters[:3]
for i in range(len(top_skaters)):
    for j in range(i + 1, len(top_skaters)):
```

TS twin: `beezy-vip/lib/odds-screen.ts:1381-1408` (identical rule). Inputs are board rows only; board rows carry no line, shift, or on-ice field. "Linemate" here is a label pasted onto a probability ranking. Two stars on different lines pair freely; two actual line mates pair only if both happen to rank top-3 in individual point probability.

### 1.3 Traced examples of the current output

From an actual local run of `build_sgp_proxy_candidates` on a realistic EDM@VGK board fixture (Nov 12, 2026, this session; full candidate objects, DraftKings shown):

| Archetype | Player(s) | Legs | Fair joint | Est. SGP | EV% |
|---|---|---|---|---|---|
| `nhl_goal_ast_vs_pts` | Connor McDavid | goals 0.5 "1+ Goal" + assists 0.5 "1+ Assist" | 0.3943 | +122 | −12.34 |
| `nhl_linemate_pts_stack` | Leon Draisaitl + Zach Hyman (EDM) | points 0.5 + points 0.5 | 0.4569 | −106 | −11.08 |
| `nhl_linemate_pts_stack` | Connor McDavid + Leon Draisaitl (EDM) | points 0.5 + points 0.5 | 0.5502 | −179 | −14.17 |

The middle row is the tell: Draisaitl and Hyman were **not** line mates (Hyman rode McDavid's wing; Draisaitl centered his own line) — the "LINEMATE PTS" ticket pairs them anyway, because the rule is a probability sort. The existing test suite encodes the same fiction: `tests/test_sgp_book_pricer.py::test_build_sgp_proxy_teammate_stacks` asserts a McDavid + Draisaitl candidate under `nhl_linemate_pts_stack` from points rows alone.

### 1.4 What the proxies feed (officials check)

Research/display only — **they do not touch officials**:

- The TS engine renders the odds screen's SGP view (cards/rows above), every row stamped `unvalidated: true` with the label "UNVALIDATED model estimate: assumed correlation, modelled (not quoted) SGP price".
- The Python builder's outputs go to `data/sgp_candidates_latest.json` (`ev/sgp_proxy_builder.py:973-985`, `save_sgp_candidates`) and to `scripts/harvest_sgp_quotes.py`, a manual CLI that opens candidate deep links to harvest real book quotes for parameter fitting. No serving path reads the candidates file (`main.py` has no SGP reference; no `eval_serving` consumer exists).
- NHL officials come from the props pipeline; no SGP candidate is an official, a priced order, or a Novig input.

So the blast radius of the bad shape is the odds screen's SGP tab and the harvest queue — user-facing quality, not money movement. That is presumably why Luc hit it: it is the screen he reads.

---

## 2. What "line mates" would require

Luc's mechanism is right: line mates' points are mechanically coupled (a goal scored on a shift usually credits an assist to a mate on the ice). Pricing a points combo for skaters who never share a shift with a positive-correlation copula (rho 0.32) manufactures correlation that does not exist; pairing actual mates is the only version of this archetype with a real joint to price. Deriving actual mates requires **shared time on ice**, which requires **shift intervals per skater per game** (or per-event on-ice sets). Standard derivation: pairs ranked by shared 5v5 TOI over a trailing window (e.g., last 10 team games); a forward line is the stable trio (anchor pair + the third skater with the most mutual shared TOI).

## 3. Feasibility verdict: banked data does NOT carry it — STOP

Everything we bank was checked directly:

| Source | What it actually carries | On-ice sets / shifts? |
|---|---|---|
| NHL PBP mirror, GCS `NHL/raw/pbp/` — **10,168 game files** (sampled 2026-02-08 game 2026020298 and 2025-26 PIT game) | Per play: `situationCode` (strength counts only), event participants in `details` (scorer/assist ids on goals, hitter/hittee, etc.); `rosterSpots` = team/position per player | **No.** No on-ice skater lists, no shift intervals |
| Shots files, GCS `NHL/shots/shots_20{19..26}.csv` (the SOG corpus) | Per shot: shooter, goalie, assist1/2 on goals, `skaters_for/skaters_against` **counts** | **No.** Counts, not identities |
| Boxscore masters (`skater_boxscores_master.csv` etc.) | One total TOI per player-game | No |
| `nhl/data/toi_splits.py` (repo code) | **Computes exactly the needed object** — per-second on-ice skater sets from shift charts (`timeline()`, `split_players()`, lines 209-260) — but it is a *tool, not a bank*: its GCS prefix `NHL/toi_splits/` is empty, there is no local output/cache in the repo, and shift charts are fetched per game on demand and cached only in a gitignored local dir | The machinery exists; **nothing is banked** |

**Missing input, exactly:** per-game shift charts (every skater's shift start/end), i.e. the `typeCode 517` rows of the NHL stats API's shiftcharts response.

**Cheapest source — already integrated, free, no new vendor:** `https://api.nhle.com/stats/rest/en/shiftcharts?cayenneExp=gameId=<id>`, one request per game. `nhl/data/toi_splits.py` already calls it (its `StatsRestClient.shiftcharts`, 1.0s pacing, 429→Retry-After discipline via `nhl.data.client`). This is a feed we already use for the TOI-splits work; banking it spends nothing and adds no source.

**What banking it takes (the unblock, sized):**
1. **Raw banking job** (nightly, mirroring the PBP mirror's pattern): fetch shift charts for games played since the last run (~8-15 games/night in season) to `NHL/raw/shiftcharts/<game_id>.json.gz`. Initial backfill for a trailing-10-team-games window: the union of the last 10 games of all 32 teams is ~160-320 unique games (each game serves two teams) — ~5 minutes of paced requests, one time. Storage is trivial.
2. **Lines builder** (small extension of existing code): reuse `toi_splits.timeline()`'s per-second skater sets to accumulate shared **5v5** seconds per skater pair over the window; per team emit forward trios (greedy on mutual shared TOI) and defense pairs to a versioned artifact (e.g. `NHL/lines/lines_latest.json`: team, as-of date, window, lines with player ids + names + pair shared-TOI seconds). Player-id space is the NHL API's, same as PBP `rosterSpots`, so identity is exact at the source.
3. **Serve it to both engines at the board layer** (this is the one real integration decision): annotate board rows where `odds_board_latest.json` is produced with each skater's line id / mate list (name-normalized join to board `player_norm`, the same join every other NHL surface already uses). Both consumers then change identically: the `nhl_linemate_pts_stack` generators (Python `ev/sgp_proxy_builder.py:634+`, TS `odds-screen.ts:1381+`) restrict pairs to skaters sharing a line id, instead of the top-3 probability sort. The points legs, the copula pricing (`copula_joint` with the archetype's existing `rho_true=0.32`, book pricer untouched), the EV screen, deeplinks, and the SgpCandidate/SgpProxyRow shapes all stay exactly as they are — the brief's "existing proxy machinery" is preserved; only the eligibility set changes. Defense pairs can ride the same annotation (pairs-only combos) if Luc wants them; forwards alone also satisfy the ruling.
4. **Kill the 1G+1A archetype** in the same change (`nhl_goal_ast_vs_pts` out of both engines and both archetype tables), per Luc's "removed or disabled, not left as a fallback" — gated on the line data existing so the NHL SGP surface doesn't go empty in the same stroke.

Effort shape: items 1-2 are a small build on machinery that already exists (the per-second on-ice computation is written and validated against official TOI in `toi_splits`); item 3 is the careful part (one annotation, two generator edits, tests in both suites: `tests/test_sgp_book_pricer.py` and the beezy-vip jest suite).

## 4. Decisions this stop leaves open (for Luc, via parent)

1. **Interim state of the current shapes.** This task did not touch code, per the brief's gate. Until the shift banking lands, the odds screen keeps showing same-player 1G+1A tickets and probability-sorted pairs labelled "LINEMATE PTS". If Luc wants the 1G+1A archetype (and/or the false linemate label) suppressed *now*, ahead of the data, that is a small separate change in both engines — say the word and it is its own PR.
2. **Window and unit definition** for the lines artifact: trailing 10 team games at 5v5 is the standard derivation used above; PP1 stacks are a different (also real) correlation and the current archetype description conflates them ("Top-line / PP1"). The lines builder can emit both EV lines and PP units from the same shift data (`toi_splits` already guesses PP units); whether the combo surface uses EV lines only, or lines + PP1 as separate archetypes, is a design call worth one line from Luc/Argon when the build is briefed.

## 5. Evidence index

- Pairing rules: `ev/sgp_proxy_builder.py:538-545` (G+A), `:634-656` (pseudo-linemate); `beezy-vip/lib/odds-screen.ts:1349-1358`, `:1381-1408`.
- Archetype constants: `ev/sgp_book_pricer.py:210-231`; TS mirror `beezy-vip/lib/odds-screen.ts:1139-1140`.
- Traced outputs: local run of `build_sgp_proxy_candidates`, EDM@VGK fixture, Nov 12, 2026 (table in §1.3).
- Consumers: `beezy-vip/app/ev/odds-{cards,rows,cells}.tsx`; `scripts/harvest_sgp_quotes.py:119-128`; `ev/sgp_proxy_builder.py:973-985`.
- Data checks: GCS `NHL/raw/pbp/` listing (10,168 objects) + two sampled payloads' key structure; `NHL/shots/shots_2025.csv` header; `gcloud storage ls NHL/toi_splits/` (no objects); `nhl/data/toi_splits.py` header + `timeline()`/`split_players()` (lines 209-260) and its shiftcharts client (line 75).
