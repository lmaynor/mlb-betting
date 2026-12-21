# MOD-58 replacement: state-and-quote capture / replay (staging)

Built per Astra ruling `MOD-58-OPTIMIZATION-ASTRA-ULTRA-2026-12-20.md` section 1
and section 4: Fox + CBS agreement is the confirmation policy for the +15s/+20s
serving deadlines; ESPN is asynchronous reconciliation only. Nothing here touches
the frozen MOD-58 evaluation. Stdlib only; no live capture is started by this code
until an operator runs it.

## Files

- `capture.py` — poller. Fox event data, CBS plays, and CBS scoreboard at 4s
  cadence into an append-only JSONL ledger (`capture_ledger.jsonl`); ESPN summary
  at 30s into a **separate** `espn_reconciliation.jsonl`, every row marked
  `async_only: true`. Each observation row carries: source, game_id,
  source_event_id, received_at (epoch + ISO), source_event_time when the payload
  carries one, SHA-256 payload hash, payload_changed flag, normalized state
  (period, clock_seconds, home_score, away_score, possession / ft_pending /
  review when extractable), and a global ingest_seq. CBS play rows also embed
  each play's raw component JSON and its `real_clock`, so replay can re-derive
  scores. HTTP and parse failures are written as `kind: "feed_status"` rows;
  the poller never crashes on a bad feed.
- `replay.py` — receipt-time replay (see below).
- `tests/` — pytest suite over synthetic fixtures.
- `slate.example.json` — example slate config.

Fox extraction follows the verified Dec 1 convention: deep-scan for dicts with
`leftTeamScore`/`rightTeamScore` (left = away, right = home), with header team
scores as fallback. CBS scores are extracted from component sub-objects inside
each play.

## Slate config format

```json
{"games": [{"game_id": "nba-2026-12-21-AWY-HOM",
             "fox_event_id": 106835, "cbs_game_id": 50035854,
             "espn_event_id": "401910068",
             "home_abbr": "HOM", "away_abbr": "AWY",
             "tip_utc": "2026-12-21T00:30:00Z"}],
 "until_epoch": null}
```

Any id may be null; that source is then skipped for the game.

## Discovering a slate's ids

- **Fox:** GET `https://api.foxsports.com/bifrost/v1/nba/scoreboard/segment/{YYYYMMDD}`
  (with the public site key). `sectionList[].events[]` gives each event's `id`
  (the numeric part of e.g. `nba106835`) plus `upperTeam` (away) and
  `lowerTeam` (home), which also fixes the home/away abbreviations.
- **ESPN:** the ESPN scoreboard for the date lists event ids alongside the same
  team pairings; match by teams to the Fox event.
- **CBS:** no discovery route is known. There is no verified CBS slate/segment
  endpoint in the Dec 1 research, so **CBS game ids must be supplied in the
  config** (sourced by hand from CBS game pages / GameTracker URLs). Do not
  guess them; a wrong CBS id silently polls the wrong game.

## Run a slate capture

```bash
cd ~/workspace/beezy/mod58-replacement-staging/capture
python3 capture.py --config slate.json --outdir ./run-2026-12-21 \
    --until "$(date -d '2026-12-21 06:00 UTC' +%s)"
```

Options: `--interval 4` (Fox/CBS cadence), `--espn-interval 30`,
`--fox-key` (defaults to the public Fox site key from the Dec 1 poller, or
`$FOX_BIFROST_KEY`). User agents: Fox/CBS send the declared
`Beezy Research (beezy.fyi; research@beezy.fyi)`; ESPN sends the plain
`bayesratings-models/0.1 Beezy Research` (never an email UA).

## Run a replay

Inputs: the capture ledger, an ESPN reconciliation PBP file (post-game rows:
`game_id`, `wallclock` occurrence time, resulting `awayScore`/`homeScore`,
`period`, `clock`, `scoringPlay`; an optional `occurrence_bracket: [lo, hi]`
when occurrence is only bracketed), and a quotes JSONL in BestBook panel row
shape (`t`, `ts`, `bb_event` = `nba:YYYY-MM-DD-AWAY-HOME`, `book`, `market`,
`period`, `side`, `prob`, `size`, `book_ts`).

```bash
python3 replay.py --ledger run-2026-12-21/capture_ledger.jsonl \
    --espn espn_pbp_2026-12-21.jsonl --quotes bestbook_quotes_2026-12-21.jsonl \
    --config slate.json --model-latency 0.025 --out summary-2026-12-21.json
```

Semantics: confirmation requires **both** Fox and CBS to show the event's
resulting state; confirmation time is the later of the two first receipts.
Prediction completion is modeled as confirmation + model latency (default
0.025s). An event is ready at lag L iff completion is by event_time + L.
A source whose state in (event, event+20] contradicts the ESPN resulting
state and never matches by +20 counts as a state error. Quote availability
at event+L uses the as-of rule (latest visible row per book/side at the
cutoff, both sides, size > 0; when `book_ts` is present on both sides, a
20s max age and 2s side-skew limit apply, per the ruling's `book_asof`
fragment in spirit). Quotes received after the deadline never count.

Output JSON: `n_events`, `R_15`, `R_20`, `state_error_rate`,
`target_ask_availability_15/20`, per-game breakdown, missing Fox/CBS counts,
per-event detail, and `R_bounds` when any event's occurrence time is
bracketed.

## Tests

```bash
python3 -m pytest tests/ -q
```
