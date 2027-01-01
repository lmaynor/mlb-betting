# PM Arb Scan — Frozen BestBook Tape (Dec 29, 2026 Peak Hour) — 2026-12-31

Question (Luc, Dec 31, 2026): "Do PM arbs exist on our tape? Widely speaking"

## Bottom line

Yes, on the tape as recorded, apparent cross-venue arbs are everywhere, and a large
population survives simultaneity screening and tape-recorded fees at a median net
edge of about 2.4 cents. In one peak hour, 13,514 of 62,732 two-sided markets
(21.5%) showed a raw arb at some point, and 10,081 markets (16.1%) showed one that
survives the 10-second simultaneity screen net of fees. About 14.3% of all
market-moments evaluated sat in a raw arb state.

The honest limit is the same one the Dec 17 banked-tape audit found: the surviving
population is mostly a sportsbook leg against an exchange leg on alternate lines,
and the tape cannot prove the sportsbook's standing quote was still an offer that
book would honor. The firm core, pairs carrying a Kalshi or Polymarket leg at
2 cents or more net with both prices in the sane band, is about 24,500 episodes in
the hour, and a hand-verified sample (below) shows at least some of those are real
standing-quote overlaps lasting minutes with real size on the exchange leg.

Inside a single venue, there is effectively nothing on the venues whose quotes are
firm: Kalshi produced 8 simultaneity-screened crossed episodes all hour,
Polymarket 4 net. The thousands of single-book crosses in the raw tier come from
retail books' own alt-line feeds (FanDuel 878, Fanatics 474, Onyx 464) and read as
feed-assembly artifacts, not offers; a book does not cross itself.

ProphetX is not the story on this corpus. It accounts for 1.55% of raw episodes,
its median peak edge (2.2c) matches the rest of the market (2.3c), and it shrinks
under screening like everyone else. The Dec 5 phantom-fair defect does not
replicate under state reconstruction; that defect lived in card assembly, which
paired quotes that never coexisted. Here only quotes simultaneously current in the
reconstructed book state are ever paired.

## Corpus and method

- Corpus: the frozen Dec 29, 2026 peak-hour sample, BestBook stream segments
  9189-9243 (55 files, 1.64 GB gz) at
  ~/workspace/beezy/hillclimb-follower/harness/stream/, window
  2026-12-30T01:38:09Z to 02:37:20Z (0.99 h, Dec 29 evening US slate: NBA, NHL,
  CBB live), 7,135 stream messages, 27 books.
- Reconstruction: full book state rebuilt message by message (price deltas, line
  definitions, price removals, line removals applied in stream order). After every
  message, every touched market was re-evaluated: best (lowest implied probability)
  YES and NO across all books, and each book's own pair. 24,561,783 market
  evaluations. 62,732 distinct markets were ever two-sided in state (55,668 carry
  line metadata; the rest are referenced only by price deltas).
- Episode: a continuous run where a given market's best pair (named by its two
  books) sums below 1.00. Episode counts fragment when the best book flips
  (median raw episode 1.1s), so the distinct-market shares and the evaluation
  share are the sturdier "how widespread" measures; episode counts are the
  opportunity-churn measure.
- Tier 1, raw: both legs simultaneously current in reconstructed state, no
  timestamp test. This is already stronger than the Dec 5 card pairing, which
  combined quotes from different snapshots.
- Tier 2, simultaneity-screened: within the episode, the two legs' book-side
  "since" stamps (when each price was set at its book) fall within 10s (and, as a
  stricter variant, 2s) of each other at the moment of peak edge.
- Tier 3, net of cost: tier 2 with each leg's tape-recorded per-quote fee added to
  its price (Kalshi, Polymarket, and Novig quotes carry a fee field; Kalshi's
  matches its documented schedule, e.g. 0.0074 at 12c). Sportsbook quotes carry
  fee = null and are charged 0: their vig is already inside the price. No
  slippage, limits, or account-standing effects are modeled.
- Tier 4, single-book: one book's own YES + NO below 1.00, same screens.
- Sane band: both legs priced between 3c and 97c, excluding settled-market
  tombstones and placeholder pairs (the both-legs-near-zero pairs that produce
  the 99.6c max "edges" in the unscreened stats).

## Tier table (cross-book best pair)

| Tier | Episodes | Distinct markets | Share of 62,732 two-sided markets | Median peak edge | p90 peak edge |
|---|---|---|---|---|---|
| 1. Raw | 541,857 | 13,514 | 21.5% | 2.30c | 8.12c |
| 2. Screened, stamps within 10s | 279,301 | 10,484 | 16.7% | 2.27c | 7.45c |
| 2b. Screened, stamps within 2s | 115,895 | n/c | n/c | 2.27c | 7.47c |
| 3. Net of tape fees (10s screen) | 224,213 | 10,081 | 16.1% | 2.39c | 7.94c |
| 3b. Net of tape fees (2s screen) | 92,627 | n/c | n/c | 2.38c | 7.94c |

Net tier depth (10s screen, closed episodes): 174,057 episodes at 1c or more net,
127,909 at 2c or more, 51,396 at 5c or more, 12,838 at 10c or more. Nearly all of
them are sane-band: 222,749 of 224,213 net episodes had both legs in the 3-97c
band at peak. 55,583 net episodes carry a Kalshi or Polymarket leg; restricting to
sane-band, exchange-leg, 2c-or-more leaves about 24,500 episodes in the hour.
Median net-episode duration 1.1s (fragmentation), p90 12.8s; the long tail runs to
tens of minutes (verified sample below).

By market type (net tier episodes): game lines (full-game moneyline/spread/total)
89,074; player props 35,337; other (alternate lines, team totals, period markets)
99,802. By distinct market, "other" dominates (5,570 of 10,081), then props
(2,288), then game lines (2,206). The arb mass lives on alternate and derivative
lines, not main lines.

Top book pairs (raw episodes, YES book then NO book): FanDuel-Kalshi 20,671;
Fanatics-Kalshi 13,620; Hard Rock-Kalshi 9,676; DraftKings-Kalshi 9,392;
Onyx-Kalshi 9,153; then book-book pairs (Fanatics-Hard Rock 8,781). Kalshi is the
counterparty in most of the top pairs: the pattern is a retail book's standing
quote sitting through a Kalshi standing quote.

## Tier 4: single-book crosses

| Tier | Episodes | Notes |
|---|---|---|
| Raw | 3,841 on 1,930 markets | Median edge 2.68c; p90 27.7c (placeholder pairs) |
| Screened 10s | 2,195 | FanDuel 878, Onyx 464, Fanatics 474, DraftKings 218 |
| Net (10s) | 2,186 | Sane-band 1,791; Kalshi 8 screened, Polymarket 4 net |

Read: these are inside one book's own assembled alt-line feed, where the two
sides were not simultaneous offers on that book's board. On the two venues in the
tape whose quotes are firm standing orders, single-venue crosses are effectively
zero, replicating the Dec 17 audit's single-venue finding on direct venue data.

## ProphetX check (the Dec 5 trap)

ProphetX (book code px) appears in 8,430 of 541,857 raw episodes (1.55%). Its
median raw peak edge is 2.2c vs 2.3c for all other pairs combined; there is no
implied-sum blowout of the Dec 5 kind (median pair sum about 1.59) anywhere in
its surviving population. Under the 10s screen 1,663 px episodes remain, and
1,077 net of fees, a lower survival rate than the market average (px quotes are
set-and-held longer), but the ones that survive look like everyone else's. The
Dec 5 defect is refuted as a property of this corpus under state reconstruction;
it was an artifact of pairing across snapshots in the card builder, which the
Dec 30 run_card fix (reject two-sided pairs summing above 1.25) already guards.

## Hand verification of one surviving episode

NHL DAL-OTT total 5.5, MGM YES (over) vs Kalshi NO (under), recorded net peak
4.39c, episode 01:59:35Z-02:05:23Z in stream time (recv 1798595975-1798596323).
Raw records: Kalshi NO stood at 0.12 (fee 0.0074) with size between $369 and
$8,757 across the window, its price set at 01:41:32Z and never repriced; MGM's
over moved 0.8667 down through 0.8621, 0.8571, 0.8462, 0.8400, 0.8333 across the
same minutes. Pair sums as recorded: 0.987 down to 0.961 gross, roughly 0.6c to
3.9c net of the Kalshi fee. Both quotes were simultaneously current in state for
minutes. This is a real overlap of two standing quotes, not a pairing artifact.
It also exposes the screen's limit: the Kalshi quote had already stood for about
18 minutes when the pair first crossed, and MGM's later reprices carry stamps
about 20 minutes after the Kalshi quote's stamp, so at its best moments the
pair's stamp gap was far over 10s despite both quotes being live, standing, and
simultaneously current the whole time. Strict stamp-proximity variants undercount
exactly the standing-exchange-quote cases that are most executable, while the
sportsbook leg's honor-ability remains unprovable from tape either way.

## Caveats (what this measurement cannot prove)

1. A sportsbook's standing quote on an alternate line may no longer be an offer
   on that book's board; books move main lines and pull alt strikes without the
   tape necessarily carrying a removal. The Dec 17 audit found the cheapest leg
   in a panel is systematically its stalest quote. Treat the sportsbook leg of
   every surviving pair as "priced as recorded," not "fillable as recorded."
   Exchange legs are different: a standing Kalshi/Polymarket quote with recorded
   size is a firm order while it stands.
2. The "since" screen measures when prices were set, not whether they are live.
   It is a vintage-proximity test. Long-standing exchange quotes fail it while
   being genuinely executable (see the verified sample).
3. Net of cost uses only the tape's own fee fields. It excludes slippage,
   sportsbook limits and account restrictions, and any cost of moving money
   between venues. Sportsbook legs are charged zero explicit fee by
   construction (vig in price).
4. One peak hour on a rich live slate is the friendliest possible window for
   finding arbs. Rates here are an upper-bound read on "widely," not a
   round-the-clock rate.
5. Episode counts overstate human-scale opportunities because the best-pair
   identity flips constantly; lean on the market shares (21.5% raw, 16.1% net)
   and the 14.3% evaluation share for prevalence, and on episode counts only
   for relative comparisons across tiers, books, and market types.

## Relation to prior work

Consistent with ARB-AUDIT-BANKED-TAPE-2026-12-17.md (single-venue arb: none on
firm venues; cross-venue apparent arb common, provable arb scarce) and extends it
to the full 27-book BestBook panel with book-side timestamps, which the Dec 17
panel lacked. Where Dec 17 had to assume staleness, this scan measures stamp
proximity directly and still cannot cross the sportsbook honor-ability line.
No registry row was updated: the registry grep surfaced no existing RES/OPS row
for tape arb audits (the Dec 17 audit also stands as a report only), so this
report stands alone and was not pushed to git.

Scanner and outputs retained at ~/workspace/beezy/arb-scan-scratch/
(scan2.py, episodes2.jsonl, arb_out2.json).
