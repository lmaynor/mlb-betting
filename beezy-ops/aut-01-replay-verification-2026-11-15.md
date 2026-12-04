# AUT-01 step a: pre-build replay verification for the Autopilot execution gates — Nov 15, 2026

Gates replayed, per RUL-20261115-autopilot-design §3/§5: net EV floor 1.5% (Novig zero-fee form; Kalshi form 2.30% gross), EV cap 10.0%, odds ceiling +300 (price paid >= 0.25 implied), consensus anchor n_books >= 4 and dispersion <= 0.04, NO confluence requirement, NO morning batching (first qualifying sighting). Eligible systems: NHL_SOG, NHL_SAVES, NBA_THREES, NBA_REB, EV_EXCHANGE. Bar set by the ruling: >= 5 signals/day across the eligible stream, confirmed before any Phase 0 shadow code is written.

## Verdict

**The bar is met on the eligible stream, and Argon's explanation of the NFL zero is refuted by the control.**

- Executor-grade intraday evidence (the real instrument): the NHL executor's single Nov 12 pass produces **18 signals** under the new gates (12 under the Kalshi form), all SOG. That is one day, and it is the only intraday day that exists (see the gap below).
- Final-state board evidence, Nov 12–15: rows whose best price for the designated side sits at Novig pass at **59 (NHL) + 45 (NBA) = 104 over 4 days, ~26/day** unshrunk; ~25/day under the strict book-count variant; ~17/day under a minimum-haircut sensitivity. Every variant clears the 5/day bar by 3x or more.
- The NFL control (Dataset 1) produces **zero** under the new gates. Argon's §3 diagnosis, that NOV-01's zero came from the 2.5–3% floor plus confluence/batching calibrated for retail books, does not survive the replay: the executor never had a confluence gate, and lowering the floor to 1.5% recovers none of the 45 plans. The binding constraints were the shrinkage haircut and the 4-book consensus anchor. NFL is outside the eligible stream, so this does not block the build; it does mean the floor move must not be cited as the mechanism that creates volume. The volume is in NHL SOG (and, on board evidence, NBA threes/rebounds), not in the gate change.
- **NHL saves contribute nothing in any dataset** (0 of 11 executor candidates; 2 board passes on one day). Saves stay in the eligible list on the ruling's say-so, but no volume case exists for them yet; the Nov 12 candidate pool was strip-limited (11 candidates from 15 served saves strips), so this is partly a supply problem, not only an edge problem.
- EV_EXCHANGE is not separately countable: no banked stream logs exchange dislocations as their own population. The executor decisions in Datasets 1–2 are themselves exchange-ask-vs-consensus evaluations, so the dislocation evidence is inside those funnels, not additive to them.

## Dataset 1 (CONTROL): NOV-01's 45 NFL plans

Sources (exact): `gs://concrete-crow-445205-m4-mlb-data/Novig/shadow_ledger/2026-11-11/20261112T040243Z-1_cf5579bb.jsonl.gz` (13 decisions, Nov 11 verification run) and `gs://concrete-crow-445205-m4-mlb-data/Novig/shadow_ledger/2026-11-12/20261112T181530Z-1_e94bc512.jsonl.gz` (32 decisions, Nov 12 scheduler confirmation run). All 45 were REJ_EV_LOW under the shipped gate (ev_min 3% net of fee + shrinkage, cap 10%; `mlb/execution/kalshi/config.py`, `sizing.py`).

Replay metric: the executor's own net EV, `p_hat / ask - 1`, Novig fee = 0. `p_hat` is recorded on 22 of 45 rows; on the rest it is reconstructed exactly as `gates.py` computes it (`p_cons - shrink_h`, both recorded on every row). Dispersion is recorded on all 45 rows.

| Funnel stage | Plans remaining |
|---|---|
| Decisions examined | 45 |
| n_books >= 4 | 21 |
| disp <= 0.04 | 21 |
| ask >= 0.25 (+300 ceiling) | 21 |
| net EV >= 1.5% (Novig form) | **0** |
| net EV <= 10% cap | **0 — PASS ALL** |
| Kalshi form (EV >= 2.30%, then cap) | **0** |

Distribution behind the funnel: median shrunk net EV is **-2.06%**; only 3 of 45 plans have EV >= 0; exactly 1 reaches 1.5% (Devin Singletary rush_yds over, Nov 11, EV +2.06%), and it fails the anchor with a 3-book consensus (24 of the 45 plans were evaluated against only 3 books). Single-change attribution: floor 1.5% with NO anchor yields 1 pass; the shipped 3.0% floor with no anchor yields 0. Sensitivity: on unshrunk consensus EV (`p_cons / ask - 1`) with the anchor applied, 7 plans pass — the shrinkage haircut (h ~ 1–3pp on these rows) removes more volume than the floor and the anchor combined. Conclusion for the control: the plans were not near-misses at the gate; they were thin dislocations against thin consensus, and no gate change in the ruling's set makes them signals.

## Dataset 2 (PRIMARY): NHL executor decisions, Nov 12, 2026

Source (exact): `gs://concrete-crow-445205-m4-mlb-data/Novig/shadow_ledger/2026-11-12/20261112T194535Z-1_cd7c8053.jsonl.gz` — 182 decisions banked by Cloud Run job `novig-paper-executor-nhl` (execution `novig-paper-executor-nhl-m5lzt`, Nov 12 19:43 UTC), a single intraday pass over the 19:26 UTC boards: 171 SOG + 11 saves candidates, each evaluated once against the leave-Novig-out consensus and Novig's live production book. Same replay metric as Dataset 1; dispersion recorded on all 182 rows.

| Funnel stage | All | SOG | Saves |
|---|---|---|---|
| Decisions examined | 182 | 171 | 11 |
| n_books >= 4 | 167 | 157 | 10 |
| disp <= 0.04 | 167 | 157 | 10 |
| ask >= 0.25 (+300 ceiling) | 167 | 157 | 10 |
| net EV >= 1.5% (Novig form) | 19 | 19 | 0 |
| net EV <= 10% cap | **18 — PASS ALL** | **18** | **0** |
| Kalshi form (EV >= 2.30%, then cap) | **12** | 12 | 0 |

The 18 passes are 18 distinct intents (18 signals, one day): 8 were EXECUTED under the stricter shipped gates, 9 were REJ_EV_LOW sitting in the [1.5%, 3%) band the floor move recovers, and 1 was REJ_SIZE_TOO_SMALL (passed the shipped EV gate, failed shipped sizing only; Autopilot has its own sizing). The one decision above the cap (EV +12.17%) is excluded by the 10% cap as the ruling intends. Corroboration from the same evening: the branch live exercise on the 18:56 UTC boards (documented in `nhl-novig-taker-wiring-2026-11-12.md`; run in memory, not banked) graded 179 candidates to 11 EXECUTED under the shipped gates. Two snapshots, one evening, both double-digit at or above the shipped floor.

Note on the Kalshi form in this dataset: it applies the ruling's 2.30% gross threshold to Novig prices. It is a threshold transfer, not a Kalshi-book replay; no Kalshi NHL/NBA player-prop books are banked for this window.

## Dataset 3: NHL board archives, Nov 12–15 (final state)

Sources (exact): `gs://concrete-crow-445205-m4-mlb-data/EVSweep/nhl_props/archive/2026-11-{12,13,14,15}.json`. Method: rows for sog/saves with a line and a designated side; Tier A = the best price for that side is at Novig (executable-evidenced); Tier B = best price at another book (a dislocation existed somewhere; Novig's own price is not in the archive, so Tier B is context, never counted toward the bar). EV is the archive's `market_ev` (consensus fair for the side x best decimal price - 1).

| Day | Lined eligible rows | Tier A rows | n_books>=4 | price>=0.25 | EV>=1.5% | EV<=10% PASS | of which saves |
|---|---|---|---|---|---|---|---|
| Nov 12 | 248 | 98 | 96 | 96 | 23 | **23** | 0 |
| Nov 13 | 43 | 11 | 11 | 11 | 4 | **4** | 0 |
| Nov 14 | 314 | 117 | 115 | 115 | 19 | **19** | 2 |
| Nov 15 | 112 | 49 | 48 | 48 | 13 | **13** | 0 |
| Total | 717 | 275 | 270 | 270 | 59 | **59 (~14.8/day)** | 2 |

Variants on Tier A: strict book count (n_books >= 5, proxy for the executor's leave-Novig-out >= 4): 56 total. Minimum-haircut sensitivity (consensus shrunk by the executor's flat h0 = 0.005 only): 40 total (15/3/14/8 by day). Both-sides evaluation (the archive designates one side; an executor evaluates both): 70 total. Tier B passes for context: 28 total (15/1/12/0 by day). Nov 13 was a thin slate (256 board rows total vs 1,447–1,851 on the other days) and the Nov 15 archive was captured 22:26 UTC with the day incomplete; both days still pass at or near the bar on Tier A alone.

## Dataset 4: NBA board archives, Nov 12–15 (final state)

Sources (exact): `gs://concrete-crow-445205-m4-mlb-data/EVSweep/nba_props/archive/2026-11-{12,13,14,15}.json`. Same method as Dataset 3, stats threes + rebounds. No NBA executor decisions exist for this window (NOV-02 wiring merged Nov 13; no provisioned NBA paper run banked decisions), so board archives are the only NBA evidence.

| Day | Lined eligible rows | Tier A rows | n_books>=4 | price>=0.25 | EV>=1.5% | EV<=10% PASS | threes / rebounds |
|---|---|---|---|---|---|---|---|
| Nov 12 | 111 | 57 | 49 | 49 | 2 | **2** | 2 / 0 |
| Nov 13 | 267 | 125 | 97 | 97 | 15 | **15** | 8 / 7 |
| Nov 14 | 154 | 75 | 64 | 64 | 11 | **11** | 6 / 5 |
| Nov 15 | 222 | 125 | 119 | 119 | 17 | **17** | 9 / 8 |
| Total | 754 | 382 | 329 | 329 | 45 | **45 (~11.3/day)** | 25 / 20 |

Variants on Tier A: strict book count 44 total; minimum-haircut sensitivity 29 total (2/7/7/13); both-sides 60 total. Tier B passes for context: 24 total.

## What the board datasets cannot show (explicit unknowns, not passes)

1. **Dispersion <= 0.04: NOT COMPUTABLE from the archives.** The archive schema carries no per-row dispersion field, so the disp stage was not applied to Datasets 3–4 and no row was failed or passed on it. In the executor datasets, where disp is recorded, the 0.04 tightening removed zero rows beyond the n_books stage (the shipped pre-filter already held disp <= 0.06 and the passing rows sit at disp <= 0.019), so the missing stage is unlikely to change the board verdict, but that is an inference from a different population, stated as one.
2. **Book count basis differs.** Archive `n_books` counts every book in the consensus including Novig; the executor's anchor is leave-Novig-out. The strict >= 5 variant is the correction and is reported alongside.
3. **EV basis differs.** Board EV is unshrunk consensus EV; the executor's EV carries the shrinkage haircut the ruling says to carry over. Board pass counts are therefore an optimistic bound; the h0-only sensitivity (the smallest haircut the executor ever applies) still clears the bar, and the one executor-grade day (Dataset 2) sits between the two board variants for Nov 12 (18, vs board 23 unshrunk / 15 h0-only on a different candidate population).
4. **Final state, not first sighting.** Archives are captured after most games have tipped (updated ~02:57 UTC the next day; Nov 15 at 22:26 UTC). Intraday first-sighting volume, which is what an executor actually harvests, is not measurable from them. PRD-04 established that final-state and first-sighting counts differ materially; the direction of the difference for dislocation volume is not established.

## The gap, and the capture that closes it

The NHL paper executor (`novig-paper-executor-nhl`) ran **once**, on Nov 12, with no scheduler. There are no banked NHL executor decisions for Nov 13, 14, or 15, and no intraday board snapshots exist in the bucket for any sport (the dated EVSweep folders hold only outlier and grading CSVs). So the multi-day NHL rate rests on final-state archives, and saves have an 11-candidate sample. Before Phase 0 shadow code leans on a signals/day assumption, bank the missing evidence: put `novig-paper-executor-nhl` on a game-day scheduler for about a week (the job already exists and banks to the shared shadow ledger in the same format replayed here), which yields multi-day intraday funnels for SOG and a real saves candidate pool as starting goalies confirm. That is a scheduling action on an existing paper job, not new code, and it is the same evidence Phase 0's own volume bar (>= 150 eligible signals in 14 days) will be judged on.

## Bottom line for the build decision

Proceed on volume: the eligible stream clears >= 5 signals/day in every dataset and every variant, with executor-grade proof for NHL SOG on the one day it was measured. Do not proceed on Argon's stated mechanism: the NFL control shows the 1.5% floor recovers nothing where consensus is thin and shrinkage binds, so Phase 0's volume will come from NHL SOG and NBA threes/rebounds dislocations, and the Phase 0 shadow should be instrumented to report the funnel by gate stage from day one, so a future zero is attributable instead of argued about.

*Method note: all counts in this record were computed in this session from the cited banked objects (downloaded and parsed locally; decision rows deduped on the shadow bank's natural keys). No production code or data was modified. Gate definitions: RUL-20261115-autopilot-design §3/§5 (`profitability/argon-autopilot-design-VERBATIM-2026-11-15.md`); shipped-gate reference: `mlb/execution/kalshi/{config,gates,sizing}.py` and `ev/novig/exec.py` in `~/workspace/mlb-betting-main`.*
