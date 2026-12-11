# Novig Singles Study — Completion Note (Nov 28, 2026)

Replacement lane note: the original agy dispatch died at launch on a Gemini quota
error (429, logged in `novig-singles-study/agy-launch.log`). This build was done
directly, to the brief at `~/workspace/beezy/novig-singles-study-brief-2026-11-28.md`,
with Neon amendments N1–N6 applied. Read-only throughout: no orders placed, no
paper-sandbox orders either (the paper books are simulated from banked snapshots,
exactly as in the Kalshi study), no credentials touched, the modeling worktree was
only read (imports), never modified.

## What was built (all in ~/workspace/beezy/novig-singles-study/)

- `scripts/common.py` — repo Novig client (PUBLIC_ENV, credential-free) with the
  declared agent User-Agent; system map for all 21 in-scope systems (10 NBA prop
  families, NHL saves + SOG, 9 NFL prop families); top-of-book parsing from the
  catalog's embedded bids; sharp consensus from BettingPros with fair value
  EXCLUDING Novig's own quote (ProphetX-preferred); NBA injury exclusions from
  the GCS official report; strike repricing carrying the Kalshi audit's calibrated
  conversion parameters (rebounds r=16.0 etc.), repo-default r=8.0 flagged
  uncalibrated where the Kalshi audit never calibrated.
- `scripts/run_census.py` → `outputs/census_2026-11-28.json` +
  `outputs/census_markets_2026-11-28.jsonl`. All 21 systems censused (7,649
  markets) plus protected twins (7,025 markets, census-only), with spreads,
  two-sided share, >=5c capacity share, depth at touch and within 3c, fee and
  voids fields per market, and the N1 synchronized executable-edge snapshot
  (807 sharp players matched).
- `scripts/audit_settlement.py` → `outputs/settlement_audit.json`. Voids field =
  FMV on 100% of markets; fee tuples verified live; DNP/FMV/protected/GOLIVE
  rules recorded from Novig's own docs (fetched Nov 28); strike-match audit per
  family.
- `scripts/forward_capture.py` + `scripts/run_forward_daemon.sh` — the forward
  capture (below).
- `scripts/paper_quoter.py` → `outputs/paper_quoting_summary.json` +
  `outputs/paper_quotes_ledger.parquet`. N1 take grades over the capture plus
  the two N2 paper books (edge-only / two-sided), dual fill rules, markouts at
  +5/+15/+60/close, poll interval stamped. Verified end-to-end on tonight's
  sample (Book A 147 quotes / 0 fills; Book B 294 quotes, 1 trade-through fill,
  31 pessimistic fills).

## The capture — RUNNING when this note was written

- Process: `forward_capture.py` under `flock`, launched detached via
  `setsid nohup bash scripts/run_forward_daemon.sh` (PID 17365 at last check),
  so it survives this lane's exit. A matching watchdog is worth adding next to
  the Kalshi one: the Kalshi capture died once tonight (~6:30 PM) and needed
  its watchdog; this daemon currently has no restart guard.
- Cadence: one cycle every 120.0s (verified: cycles at 02:17:41Z, 02:19:41Z,
  02:21:41Z, 02:23:41Z), hard stop 2026-12-03T08:00:00Z.
- Each cycle banks, per in-scope market starting in [T+5m, T+4.5h]: touch +
  touch size, volume, open interest, fee object, voids, sharp fair at the
  market's strike, injury-exclusion flag — plus trade prints for markets whose
  volume rose, and the sharp consensus snapshot every ~4 min.
- Output lands in `data/forward_capture/`: `books_YYYY-MM-DD.jsonl`,
  `trades_YYYY-MM-DD.jsonl`, `sharp_YYYY-MM-DD.jsonl`, `poll_summaries.jsonl`,
  `capture.log`. First evening: 330 book snapshots, 859 trade prints (one late
  NHL game; the NBA slate had tipped before launch and NFL enters the window
  Sunday morning).

## Verdicts

`~/workspace/beezy/novig-singles-study-verdicts.md` — preliminary per N4.
Headline: Novig is Kalshi's mirror image (wide, stale books; no pregame taker
fee; capacity ample). Sole provisional candidate: NBA rebounds Book A
edge-only. Taking dead on NBA; NFL venue read positive in spots but all NFL
models failed upstream and the served board is unavailable. Book B bleeding
on its first (one-game) sample.

## What could NOT be completed, and why (no silent narrowing)

1. **Empirical DNP/settlement verification** — the public catalog serves only
   OPEN markets (verified: SETTLED/CLOSED queries return the open catalog);
   settled grades need the signed catalog's history endpoints. The audit rests
   on the API `voids` field + Novig's docs, as the brief's N3 fallback allows.
   For the same reason the quoter's realized-P&L column is empty tonight
   (0 settled markets found via public GET) and markouts vs sharp fair carry
   the grading.
2. **Teammate-of-Q/D-team injury exclusion** — Novig markets carry no team
   code, so only player-level Q/D/O exclusion is applied (145 players tonight).
3. **STACK+E fire-level join** — the capture banks Novig books + sharp fair in
   exactly the shape the rebounds shadow consumes, but joining the shadow's
   actual fires to Novig books is Dec 2 checkpoint work; tonight's rebounds
   read is the census + edge snapshot because the NBA slate had already
   tipped when the capture launched (~8:17 PM CT).
4. **MOD-02 blend** — graded by bound, not by a separate live join: the census
   take read uses the sharper ex-Novig consensus and is already negative on
   every NBA family, so the open-hugging blend cannot clear Novig's asks.
   Stated as an argument in the verdicts, not dressed up as a measurement.
5. **Streaming capture** — Novig's stream is signed-websocket; credential-free
   polling at 120.0s is used instead and stamped on every grade (N6), the
   same stated limitation as the Kalshi study.
6. **Trades endpoint** — the repo client exposes no trades method, so trade
   prints are fetched with a plain GET on the same public catalog base
   (`/v3/public/catalog/markets/{id}/trades`), read-only, declared UA.
7. **Tonight's forward sample is thin by the clock, not by design** — one late
   NHL game. NBA coverage starts Nov 29, NFL Sunday Nov 29; the Dec 2
   checkpoint is where the kill gates get a real sample. NHL saves in
   particular has only 3 sharp-matched markets tonight and its +1.89c census
   read should be treated as noise until the capture accumulates.
