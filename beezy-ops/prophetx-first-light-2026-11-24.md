# ProphetX first light — is there a quotable book?

**Verdict: yes — ProphetX has a real, two-sided, quotable book, and it is much fuller than "unmeasured lane" implied. The strength is upcoming NFL, NCAAF, and NBA game lines and NFL player props. The weakness is size at the touch on most markets, and NHL, which was nearly empty at the hour sampled.**

Sampled Tue Nov 24, 2026, ~9:26–9:30 PM CT via the production Trading API (read-only; account balance $0). 36 events, 3,071 markets, 21,168 binary books after expanding the fixed-line ladders. Raw samples and method: [prophetx-probe-2026-11-24/](sandbox://workspace/beezy/prophetx-probe-2026-11-24/README.md).

## What the book actually looks like

ProphetX is a buy-only exchange: every outcome is its own instrument, and the API returns the full aggregated ladder of resting offers per outcome. Spread and total game lines are not one market at a main line — each event carries a ladder of ~33 fixed lines, each line a binary book. Player props (NBA points/rebounds/threes/assists and combos; NFL anytime/first/last TD, yards, receptions, sacks, tackles) are listed inside the league events in depth.

Headline numbers, upcoming (not yet started) games:

| Surface | Two-sided | Median spread (all rungs) | Median spread at the main rung | Median touch size (min side) |
|---|---|---|---|---|
| NFL spread (264 books, 8 games) | 100% | 2.25c | ~0.4–1.6c | ~355 units |
| NFL total (264) | ~100% | 2.41c | ~0.4–1.3c | ~185 units |
| NFL moneyline (8) | 100% | 0.76c | — | ~414 units |
| NCAAF spread/total (528) | ~99% | ~3.5c | ~0.2–2.4c | ~22–56 units |
| NBA total (132) | 100% | 3.45c | ~1.2–1.7c | ~18 units |
| NBA spread (132) | 87% | 3.59c | ~1.0–1.6c | ~25 units |
| NBA moneyline (4) | 100% | 0.99c | — | ~121 units |

Across all 68 sampled spread/total events, the tightest rung's median spread was **1.37c**. Off-main rungs near the main line are where the depth sits: the deepest quotable books in the sample were NFL off-main totals/spreads carrying **8,000–11,700 units within 3c of the touch at 1.6–2.9c spreads** (e.g. Eagles at Cowboys fixed home −9, Packers at Rams total 47.5). NFL anytime-TD prop books were similarly deep (thousands of units within 3c at ~2c spreads). 4,677 of 21,168 books passed a quotable screen (binary, both-sided, 1.5–15c spread).

Live books are a different animal: in-play spreads widen sharply (NBA live spread median 14.1c, NCAAB live 36.2c) and many rungs go one-sided. The quotable surface is pre-game.

## Against the Kalshi benchmark

- **Spreads: ProphetX is as tight or tighter at the main line.** Kalshi's probe found 1c median spreads on game lines; ProphetX main rungs on NFL/NCAAF/NBA sat at ~0.2–1.7c. There is no wide-spread harvest at the main line on either venue — quoting there means quoting inside ~1c or joining the queue.
- **Size: Kalshi is deeper at the touch.** Kalshi game lines showed median ask sizes from ~$28 up to ~$3,512 by family, with 95.3% of contracts showing ≥$25. ProphetX touch sizes are typically tens to a few hundred units (unit ≈ dollars-to-win on fixed strikes; see the probe README caveat), with real depth only when you aggregate several rungs/levels near the main line.
- **Breadth: ProphetX wins on props and ladders.** The full 33-line ladders and the NFL/NBA prop catalog (TD scorers, player totals, combo props) are listed and largely two-sided pre-game — a much wider quoting surface than the Kalshi families probed (NBA pts/reb/3pt plus game lines).
- **NHL: ProphetX was empty at this hour; Kalshi doesn't list NHL SOG at all.** At 9:26 PM CT the NHL tournament returned exactly one event (Vegas at Edmonton, live), its books thin and lopsided (moneyline fine at 0.96c on the one game; spread/total rungs mostly one-sided, median spreads 16–53c). No upcoming NHL games were listed. Whether that is listing timing or coverage, NHL quoting cannot be sized from this sample — it needs a daytime re-probe before any conclusion.

## What this means for the lane

1. The quotable opportunity is **pre-game NFL/NCAAF/NBA ladders and NFL props**: tight main lines (queue-joining, not spread capture) plus a long tail of off-main rungs at 2–6c spreads with genuine two-sided depth, where a maker quoting 1–2c inside is plausibly first in line for retail flow.
2. Expected fill size per quote will be small (tens to low hundreds of dollars at the touch). This fits Luc's compounding frame — many small fills — and argues for breadth (many rungs, many events) over size per market.
3. NHL is unverified, not dead: re-probe on a full-slate day before ruling it out.

## Gaps and limits

- One snapshot at one hour (Tuesday night, ~9:30 PM CT). No intraday pattern, no fill data, no measure of how fast books move or how much of the resting size is stale.
- `quantity` is the venue's reported resting-liquidity unit; its exact dollar meaning is documented only loosely (the companion `value` field fits "stake to take the full touch" exactly on fixed-strike markets, approximately elsewhere). Sizes above are in reported units.
- Fees: nothing in the API responses states a fee schedule. The 2%-of-net-gains figure remains **secondhand** (help center via Covers, per the Nov 15 venue-facts memo) with no documented maker/taker split — unchanged from before.
- The separate NBA/NHL/NFL "Props" tournaments return 404 on the events endpoint; props are reached through the league tournaments. Not a restriction — just the map.

## Launch note — bounded book probe (added Nov 24, 2026, ~9:55 PM CT)

The 4-day compressed version of the RUL-20261124 probe is LIVE.

- **Window:** now through end of day **Saturday Nov 28, 2026 CT**. Code hard stop 2026-11-29T06:00:00Z — after that the sampler refuses to run at all.
- **Cadence and scope:** every 15 minutes, events starting in the T−6h to T−5m pre-game window across NBA (132), NHL (234), NFL (31), and NCAAF / College Football (27653). Each row records the **top-3 book levels per outcome** (price, implied probability, quantity, value), not just the touch — closing the AUT-13 touch-only gap. Rows bank create-only to **gs://concrete-crow-445205-m4-mlb-data/ProphetX/probe/dt=<ET date>/**.
- **Code:** `ev/prophetx_probe/` in the mlb-betting-kalshi-probe worktree (7 targeted tests passing); deploy script `deploy/setup_prophetx_probe.sh`; runner `~/workspace/prophetx-probe/run.sh` with an hourly heartbeat check.
- **Platform change, stated plainly:** the probe was built Cloud-Run-first on the AUT-13 pattern (job `prophetx-book-probe`, image `mlb-betting-feeds:prophetx-probe-20261124`, scheduler `prophetx-book-probe-15m`). The deployed job's login was **403'd by the venue from GCP egress** (the identical login succeeds from this VM — the venue evidently allows this egress and not Google's). The Cloud Scheduler is therefore **PAUSED** (verified by read-back) and the running implementation is the VM sampler on a 15-minute workspace cron with a single-instance flock guard — the same code, the same bank. First banked chunks (arming snapshots, next-up event per league): `ProphetX/probe/dt=2026-11-24/run-20261125T033934Z-c82392ed.jsonl` (1,772 rows) and `run-20261125T034613Z-1f37c029.jsonl` (1,771 rows, via the exact cron entry point).
- **NHL objective, first data point:** the events endpoint answers **404 data_not_found** for a tournament with no listable events — once tonight's single live NHL game ended, NHL discovery returned zero events (handled as an empty slate, not an error). Whether NHL pre-game books appear on full slates is exactly what the daytime samples over Nov 25–28 will settle.
- **Stop mechanics:** one-shot stop job `prophetx-probe-stop-nov29` fires Nov 29, 2026 at 12:10 AM CT: it removes the sampler and health schedules, verifies the cloud scheduler is still PAUSED by read-back, and reports the final tally (chunks, rows, per-league in-window event counts, the NHL verdict).
- **Cost:** the VM sampler rides existing infrastructure ($0 incremental). The cloud attempt cost one image build (~48s) plus a handful of job executions — well under $1 all-in; the paused scheduler and dormant job carry no standing charge.
