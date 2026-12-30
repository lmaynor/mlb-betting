# Pipeline Taker Test — Dec 29, 2026: NOT EXECUTED (shard gate)

**Classification:** PIPELINE TEST, segregated from the S2 arm's accounting, caps, and Jan 20 read. This is not an S2 trade and carries no S2 registry row.

**Luc's approval:** Dec 29, 2026, 9:29 PM CT, verbatim: "Yes, run the $5 taker test on tonight's Lakers game."

**Outcome: NO ORDER WAS PLACED.** The brief's funding gate failed: every market on tonight's Lakers game sits on Kalshi exchange shard 3, and shard 3 holds $0.00, below the brief's $10 minimum for the chosen market's shard. Funding shard 3 is a funds movement outside this brief, and the parallel S2 lane owns shard movements; this lane did not touch any balance.

## The game

Houston Rockets at Los Angeles Lakers, Dec 29, 2026 (event KXNBAGAME-26DEC29HOULAL; tip about 9:30 PM CT). Decision reads taken 2026-12-30T03:33Z, just after tip, markets live in-play.

## In-band candidates found (band +170 to +240, about 29c to 37c)

All prices are the best displayed YES ask at decision time, with displayed size at that level:

| Market | Title | YES ask | Implied American | Size at ask (contracts) | Shard |
|---|---|---|---|---|---|
| KXNBATOTAL-26DEC29HOULAL-234 | Full Game: Over 233.5 points scored | 33c | +203 | 2,037.96 | 3 |
| KXNBATOTAL-26DEC29HOULAL-232 | Full Game: Over 231.5 points scored | 37c | +170 | 2,092.40 | 3 |
| KXNBATOTAL-26DEC29HOULAL-236 | Full Game: Over 235.5 points scored | 29c | +245 (just above the band) | 1,604.44 | 3 |

The chosen market would have been KXNBATOTAL-26DEC29HOULAL-234 at 33c (+203): 15 contracts for $4.95 before fees, deep displayed liquidity, settles at tonight's game end. Nearest out-of-band reference: Lakers moneyline KXNBAGAME-26DEC29HOULAL-LAL at 47c (+113).

Series swept for this game, every one on shard 3: KXNBAGAME, KXNBASPREAD, KXNBATOTAL, KXNBATEAMTOTAL, KXNBA1H (game/spread/total), KXNBAPTS, KXNBAREB, KXNBAAST, KXNBASTL, KXNBABLK, KXNBAPRA. There is no market on this game on any funded shard.

## Balances by shard (production credentials, signed read, decision time)

| Shard | Cash |
|---|---|
| 0 | $105.4699 |
| 1 | $300.0000 |
| 2 | $0.0000 |
| 3 | $0.0000 |

Total cash $405.4699; portfolio value $99.2706. Note for the record: the parallel lane's $300 shard 0 to shard 1 transfer has landed (shard 0 fell from $405.47 to $105.47, shard 1 rose from $0 to $300.00). This lane made no transfer and placed no order.

## What did not run

Order placement, fill, position, fee, and settlement stages were never reached, so the post-send chain remains unexercised by this test. No order id exists. Settlement: NOT APPLICABLE (no position).

## What unblocks it

A balance of at least $10 on shard 3 (a $300-class transfer is unnecessary; $25 would cover the $5 test plus fees with headroom), after which this exact test can run as briefed on any night's game, since shard 3 appears to be where Kalshi lists its standard sports game markets (tonight's other NBA games' markets should be confirmed, but every HOULAL market checked sits there). That funding decision belongs to Luc / the S2 lane, not to this brief.
