# Witness diagnosis — armed canary, Dec 3, 2026

Ordered by the owner Dec 3, 10:27 CT. Question: why does every fire-class
spot on today's slate refuse as FIRE_NO_WITNESS? Latest logged desk cycles
(16:27Z, 16:29Z): 105 tickers, 7 pregame games, decisions include
witness_panel_bestbook: 1 (panel-source marker only), witness_none: 50,
FIRE_NO_WITNESS: 22. No order was placed; nothing in this note changes any
probability, blend weight, wall, or cap. No code was repaired: both causes
sit outside the plumbing boundary (one is a missing input by construction,
the other is a dead upstream data source for the game-code mapping). The
findings and the recommended fixes are below.

## Headline

The BestBook price feed is alive and healthy. The tape
(`live-sniper-signals/nba/bestbook_books.jsonl`) is appended every few
seconds by the running recorder/writer pair, and it holds 4,065 fresh
player_rebounds rows for today's WAS-MIA game alone, covering exactly the
13 players the model priced, most books' latest rows ~43 minutes old
(well inside the panel's 4-hour row cap). The witness starves anyway,
because of game coding, not prices:

1. Every normalized tape row for today's games carries `"game": null`,
   so the desk's panel loader — which keys rows by game code — reads
   zero rows for every game, while still reporting the panel source as
   "bestbook" (the tape is fresh). The panel is silently empty.
2. With the primary empty, every player-strike falls back to the
   BettingPros open witness, which reads `p_open` off the probability
   row. The live generator hardcodes `p_open: null` on every row it
   emits, on every day, so the fallback can never engage for live-model
   rows. Both doors are shut; the second one is shut by construction.

## Gap 2 (primary witness): the game-code mapping lost its upstream

Chain, each link verified:

- The desk (`props_taker_desk/desk.py`, `evaluate()`) builds the panel via
  `witness.load_bestbook_panel(games_in_probs)`, games taken from the
  probability rows' away+home codes. Run standalone exactly as the desk
  runs it, the loader returns `rows_used: 0` and an empty panel for every
  game code tried today, with `tape_age_s` ~3s (fresh, not dark).
- The loader keeps only tape rows with `r["game"]` in the requested set.
  In the current tape, `game` is null on every row (4,228 of 4,228 in the
  sampled tail); the game identity sits in `bb_event`
  (e.g. `nba:2026-12-03-WAS-MIA`).
- The writer (`bestbook-eval/bestbook_witness.py`, `emit_price`) stamps
  `game` from the mapping: `e.get("our_code")` for the row's `bb_event`,
  the mapping being `bestbook-eval/bestbook_mapping.json`
  (`bestbook_query.load_mapping()` / `by_bb_event`).
- Today's mapping (built Dec 3, 15:51Z) matches **0 of 65** BestBook
  events: `by_our_code` is empty and every Dec 3 entry (WAS-MIA, CLE-CHI,
  UTA-POR included) has `our_code: null`. The Dec 1 build matched 8 NBA
  games, the Dec 2 build 11 — the collapse is today only.
- Why: `build_mapping` (`bestbook_query.py`) derives the "ours" side from
  `our_codes_from_kalshi_meta()`, which harvests game codes **only** from
  the poller-banked Kalshi market-meta files
  (`live-odds-measurement/kalshi_market_meta.jsonl`,
  `live-sniper-signals/nba/nba_kalshi_market_meta.jsonl`; the third listed
  file does not exist). Those files end at Dec 2 (newest events
  26DEC02; NBA meta mtime Dec 2, 15:28Z) — the poller fleet that banked
  them is expired, the same dead source OPS-29 found behind the pregrade
  catalog failure. Matching is by team pairing against whatever pairings
  the bank happens to hold (Nov 29–Dec 2 slates only). Today's three NBA
  pairings appear nowhere in that bank, so no Dec 3 event can be coded,
  the writer stamps null, and the panel reads zero rows. While the
  pollers lived, each day's slate was banked the same day and the chain
  worked: Nov 30 cycles show witness_bestbook: 241 with real FIREs, and
  the Dec 2 slate (graded Dec 3, 03:40Z) still drew witness_bestbook: 44
  and FIRE: 10.
- The verification layer has the identical filter
  (`verification.py`, `build_panel_snapshots`: `r.get("game") not in
  games`), so its panel recheck is starved by the same break.
- FEED-SOURCES.md does not cover the BestBook tape (it documents PBP,
  score, and archive feeds); nothing in it contradicts the above, and the
  feed itself is verifiably up. Do not report BestBook as down.

### Secondary break on the same seam (alias dialect)

Even with a live mapping, one class of games still cannot match. The
mapping's `our_code` is the Kalshi-canonical code
(`bestbook_query._norm`: WAS is canonical, WSH a variant; likewise GSW,
NYK, NOP, SAS, UTA). The desk and the live generator speak ESPN
abbreviations: today's rows carry away "WSH", so the desk asks the panel
for game "WSHMIA" while any tape row would be stamped "WASMIA".
Washington, Golden State, New York, New Orleans, San Antonio, and Utah
games are exposed to this dialect split; today's only priced game is one
of them. The bridge-era rows used Kalshi codes throughout (e.g. NOPSAC,
UTAGSW), which is why this seam never showed before the live-model era.

### Consequence to know before choosing a fix

The tape is change-only. Rows already emitted with `game: null` are not
re-stamped when the mapping recovers; a line whose price never moves
stays invisible to the panel until it next changes or a resync forces
re-emission. A mapping fix restores the witness gradually, line by line,
not all at once.

## Gap 1 (fallback witness): `p_open` is a hardcoded placeholder

- The fallback is `witness.bp_open_witness(prob_row, strike, phi_table)`:
  it reprices the BettingPros panel's fair open probability, stored on
  the probability row itself as `p_open` (with `open_line`). If `p_open`
  is None it returns nothing, by design.
- `pregame_generator.py` emits every live row with `"p_open": None`,
  `"open_book_name": ""`, `"open_upd_utc": ""` — literal placeholders in
  the emit dict. Its `open_line` is not a book line either: it is the
  model's own reference strike (the listed strike whose model
  probability is nearest 0.5). The generator has no BettingPros panel
  input at all; it synthesizes model inputs from the trunk archive only.
- This is every day, not just today: p_open is null on 79/79 Dec 1 rows,
  157/157 Dec 2 rows, 13/13 Dec 3 rows.
- The rows the fallback was built for do carry it: validated rows
  (`probabilities.py`, from the banked BP panel parquet) and bridge rows
  carry `p_open` on 100% of rows, and the fallback demonstrably engaged
  on Nov 30 (witness_bp_fallback: 8 in the logged cycles; 2,432 fallback
  witness summaries in shadow_decisions.jsonl). Luc's Dec 2 decision
  replaced the bridge with the live model as the same-day source, which
  silently retired the fallback.
- There is no pregame BP open panel to wire in: the BettingPros daily
  file for a slate lands ~13:02Z the day **after** the slate (the desk's
  documented design constraint, and the original reason the desk was
  blind on Dec 2). So this gap cannot be closed by plumbing; the data
  the field names does not exist at decision time.

## What was NOT done, and why

No code changed. Gap 1 has no input to plumb. Gap 2's proximate cause is
a data source (the expired poller meta bank) feeding the mapping build,
not a wrong key or dropped field in the witness path; the witness code
does exactly what the cutover designed it to do with the mapping it is
given. Changing the mapping's data source, or teaching the panel loader
to bypass the mapping and derive game codes from `bb_event`, are design
decisions for the owner/integration lane, and any witness.py change
would in any case need a desk restart to take effect (not done here).

## Recommendations (decision items, in order)

1. **Restore the mapping's "ours" side from a living source.** Point
   `our_codes_from_kalshi_meta`'s harvest (or a successor) at the Kalshi
   API catalog — the same repair OPS-29 already proved for the pregrade
   catalog (`load_catalog()` fetches from the API with a union-merge
   cache) — or revive a meta poller. Until then, every new slate whose
   pairings are absent from the Nov 29–Dec 2 bank is witness-blind.
2. **Fix the alias dialect at the join.** Normalize the desk's game
   codes to the Kalshi-canonical form (or stamp the tape in the desk's
   dialect) for the six alias teams, so WAS/GSW/NYK/NOP/SAS/UTA games
   can match even when the mapping is healthy.
3. **Decide the fallback's fate for the live-model era.** Options:
   leave it dead (it only ever serves bridge/validated rows), or give
   the generator a real pregame market anchor — noting the BP open
   panel does not exist pregame, so any substitute is a new source and
   a doctrine call, not a repair.
4. **Close the silent-empty hole.** The panel reports source "bestbook"
   with rows_used: 0 and the desk logs only the source marker; a
   rows_used: 0 cycle on a slate with priced games should be loud.
   (The witness module's own comments record this exact failure mode —
   "the live panel was silently always empty" — from the previous
   cutover bug.)

## Verification performed

- Ran `witness.load_bestbook_panel` standalone (build1 venv) for
  WSHMIA / WASMIA / UTAPOR: rows_used 0, empty panel, tape fresh.
- Counted tape rows: 4,065 player_rebounds rows for
  `nba:2026-12-03-WAS-MIA` in the panel's own 48MB read window, 14
  players (the 13 priced players plus one more), both the data and the
  freshness the panel needs — all unreachable behind `game: null`.
- Compared mapping builds: Dec 1 (8 NBA coded), Dec 2 (11), Dec 3 (0 of
  65 events); harvested the meta bank directly: 46 codes, dates
  26NOV29–26DEC02 only, none of today's pairings present.
- Confirmed p_open null on all live-model rows Dec 1–3, populated on
  all validated and bridge rows checked.
