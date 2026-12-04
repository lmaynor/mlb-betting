# Registry backfill — 2026-11-13

Backfilled ~/workspace/beezy/WORKSTREAMS.md with all past beezy work that has a future pickup. Today's sections, the rulings registry, and the scheme text were preserved byte-stable; the only edit to an existing row is the IA renumber the task called for (picks-alignment pass registered as IA-02 per PR #254; the per-page design backlog row moved to IA-03).

## Programs added (9)

BNK (data banking and loggers), VND (vendors and partnerships), PRD (product apps), RES (methodology and cross-cutting research, with the standing market-anchored residual doctrine and ECE <= 0.015 noted in its header), NBA, NFL, NHL, MLB, SOC (sport model work).

## Items added (60 rows)

- MIN: 4 (MIN-05 arm-s spread features, killed Nov 11 on its own experiment; MIN-06 alias disambiguation; MIN-07 injury-pdf ingestion; MIN-08 official T-60 ingestion, a DEC-07 precondition)
- DEC: 1 (DEC-08 first-basket / first-TD micro-market banking, from the file sweep — not in the seed)
- NOV: 3 (NOV-04 resting-seat/RFQ killed with Prong 2 evidence; NOV-05 measurement-design packet; NOV-06 ProphetX audit)
- IA: 1 net (IA-02 picks-alignment pass; IA-03 is the renumbered design backlog row)
- OPS: 4 (OPS-03 React Aria pilot; OPS-04 ENFORCE_TIERS launch gate; OPS-05 Vercel usage watch; OPS-06 arXiv scan)
- BNK: 9 (BNK-01 to BNK-09: CLV banker, NCAAF banker, NHL loggers, DEC capture jobs, NHL early-market logger, RotoWire puller, NBC puller, shift-chart banking cross-ref, NBA PBP mirror)
- VND: 7 (VND-01 to VND-07: ParlayAPI, PropLine, OddsPapi, The Odds API, Gambly, Kalshi Data Terms, ParlayAPI derivative routes)
- PRD: 1 (PRD-01 Play Call)
- RES: 5 (RES-01 to RES-05: discovery screen, residual-training test, calibration/shrinkage test, H1 audit, confluence)
- NBA: 4, NFL: 9, NHL: 5, MLB: 4, SOC: 3

Also added from the sweep, beyond the seed: the game-state build outcomes as registry rows (MIN-05 B1 auto-kill; NFL-09 N3/N4/N5 kills with their bars; NBA-03 B5 insufficient-data deferral; H3's kill recorded in the alias table against NHL-05's machinery), and 30 new alias rows resolving the lettered workstreams A to G and the Pack 3 / Pack 4 direction numbers.

## Marked "verify" (2)

- DEC-08: status reads "merged Nov 13, 2026 (verify)". The three PRs (#235, #236, #238) fall inside the Nov 13 morning merge run's range (#232–#242) per the orchestrator's carried state, but the merge ledger file (merge-all-2026-11-13.md) does not itemize them individually, so the merge claim is flagged rather than asserted. The provisioning status (not done, Luc's call) is from the build report itself and is not flagged.
- VND-04: The Odds API subscription status marked verify. The seed calls it a benched $30/mo fallback; the Nov 10 Pack 3 ruling says keep The Odds API at $0 and do not pay $30. The row records it as a benched anchor with the conflict noted in the artifacts cell.

## Seed / file disagreements and ambiguities (3)

1. **D5 is two different directions.** The seed assigns "D5" to the Nov 24 discovery screen (RES-01). The Pack 3 data-methods directions (memory, Nov 10) assign D5 to the NFL vs-market audit with a kill at c<0.12 (registered under NFL-06). Both are real; the D-numbers are pack-scoped, so the alias table now carries both, each qualified by pack, with a note to always qualify. Same treatment for D6 (Pack 3 = NFL Kalman split, NFL-01; Pack 4 = MLB pitcher outs, MLB-01) and D3 (Pack 3 = NBA decay blend; Pack 4 = NFL mothball).
2. **First-basket banking was missing from the seed entirely.** The files show a complete, Luc-authorized build (spike + three PRs, Nov 11) with pre-registered grading bars at n=300 and provisioning still awaiting Luc's word. Registered as DEC-08 (it is the Decisions-classifier micro-market program from Luc's Nov 11 reframe) with BNK-09 holding the PBP mirror it depends on.
3. **No other disagreements.** Every other seed claim checked against a file or memory note matched (kill numbers for NOV-04, SOC-01's local-only commit 64f6535, NHL-01's LL figures, BNK provisioning holds, the Dec 21 saves bars, the Jan 15, 2027 logger checkpoint).

## Not registered (by design)

One-off research and closed admin with no future pickup: the OSS review batch, Kaggle and GitHub metric sweeps, the UFC dispersion measurement, the tech-debt audit, clean-copy passes, the tools-tab removal, and the Nov 10–11 Argon direction packets themselves (their live outputs are the rows above; the packets resolve through the rulings registry and the Pack aliases).
