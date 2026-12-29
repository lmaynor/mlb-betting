# Kalshi Fee Schedule — archival snapshot

- Source: https://kalshi.com/docs/kalshi-fee-schedule.pdf ("Fee Schedule for July 2026 - 7.7.26 Update")
- Effective: July 7, 2026 ("Last updated and effective: July 7, 2026" on every page)
- Captured: 2026-12-29 (browser-rendered PDF text; direct file download returns the site's HTML shell, so the per-series operative table was captured separately from the public series API — see kalshi-series-fee-extract-2026-12-29.csv and the venue fee ledger)
- Web companion: https://kalshi.com/fee-schedule (standard table: "Most markets — multiplier 1 — taker $0.07-$1.75 per 100"; "Combos (excluding uncorrelated NFL) — maker fees 50% of taker — taker $0.07-$1.75, maker $0.04-$0.88 per 100")

## Trading fee formulas (verbatim mechanics)

- Taker: fees = round up(M x 0.07 x C x P x (1-P)). M = multiplier for each contract (default 1). "round up = rounds up such that the fee + positionCost is rounded to a centicent" ($0.0001).
- Maker: fees = round up(M x 0.0175 x C x P x (1-P)). M default is 0 for makers unless otherwise indicated. Maker fees are charged only when a resting order ultimately executes; no fee to cancel.
- Trading fees are charged only for orders immediately matched, unless the series is in the Maker Fees section.
- General table check values (per 100 contracts): 50c -> taker $1.75; 25c -> $1.32; 10c -> $0.63; 99c -> $0.07.
- Settlement fee: none. Membership fee: none. ACH deposit/withdrawal: none.

## Non-standard fees table (Maker multiplier | Taker multiplier), extracted rows

All rows below are 1 | 1 unless noted. Series NOT listed here and not in the API's
maker-fee fee_types carry maker multiplier 0 (no maker fee).

KXAAAGASM, KXATPMATCH, KXBALLONDOR, KXBTCMAX150, KXCPI, KXCPIYOY, KXEGGS,
KXEMMYCACTO, KXEMMYCACTR, KXEMMYCSERIES, KXEMMYDACTO, KXEMMYDACTR, KXEMMYDSERIES,
KXFED, KXFEDDECISION, KXGDP, KXHEISMAN, KXINXY, KXIPO, KXLALIGA, KXLLM1,
KXMARMAD, KXMENWORLDCUP, KXMLB, KXMLBAL, KXMLBASGAME, KXMLBGAME, KXMLBNL,
KXNASDAQ100Y, KXNBA, KXNBAEAST, KXNBAMVP, KXNBAROY, KXNBAWEST, KXNCAAF,
KXNCAAFACC, KXNCAAFB10, KXNCAAFB12, KXNCAAFGAME, KXNCAAFPLAYOFF, KXNCAAFSEC,
KXNFLAFCCHAMP, KXNFLAFCEAST, KXNFLAFCNORTH, KXNFLAFCSOUTH, KXNFLAFCWEST,
KXNFLCOTY, KXNFLCPOTY, KXNFLDPOTY, KXNFLDROTY, KXNFLGAME, KXNFLMVP,
KXNFLNFCCHAMP, KXNFLNFCEAST, KXNFLNFCNORTH, KXNFLNFCSOUTH, KXNFLNFCWEST,
KXNFLOPOTY, KXNFLOROTY, KXNHL, KXNHLEAST, KXNHLWEST, KXPAYROLLS, KXPGARYDER,
KXPGASOLHEIM, KXPGATOUR, KXRATECUTCOUNT, KXSB, KXSUPERBOWLHEADL, KXU3, KXUCL,
KXUCLGAME, KXWCGAME, KXWNBA, KXWNBAGAME, KXWTAMATCH

Zero-fee rows (0 | 0): KXBTCY, KXCITRINI, KXDOED, KXELECTIRAN, KXETHY,
KXGAMBLINGREPEAL, KXGREENLAND, KXIRANDEMOCRACY, KXLAYOFFSYINFO, KXPAHLAVIHEAD

Combos row: "Combos (excluding uncorrelated NFL combos)" — KXMVE: Maker multiplier 2, Taker multiplier 1.
Maker multiplier 2 x 0.0175 = 0.035 coefficient = 50% of the taker coefficient.

## Operative per-series source (API, captured 2026-12-29)

GET https://api.elections.kalshi.com/trade-api/v2/series returned 18,509 series:
fee_type counts: quadratic 18,346 (maker fee $0), quadratic_with_maker_fees 160
(maker coefficient 0.0175 x fee_multiplier), quadratic_with_combo_maker_fees 3
(KXMVECROSSCATEGORY, KXMVECROSSCATEGORY-SHARD1, KXMVESPORTSMULTIGAMEEXTENDED;
maker coefficient 0.035 x fee_multiplier). Sports game/spread/total series for
NBA/NFL/NHL/NCAAF (e.g. KXNBAGAME, KXNBASPREAD, KXNBATOTAL, KXNFLGAME,
KXNHLGAME) are quadratic_with_maker_fees. Full non-default extract:
kalshi-series-fee-extract-2026-12-29.csv. Raw series JSON SHA-256 (capture):
169f1661d619e44ffa44018df32962cfde9e3724c786a22caeb3facbce09ea93
(recomputed and verified at capture time).

NOTE on a ruling spot-check detail: the ruling references "August 20, 2026 combo
fee terms". The July 7, 2026 PDF already carries the KXMVE maker-multiplier-2
row; no separate Aug 20 document was located during this capture. The operative
combo-maker fact (0.035 coefficient on the 3 combo-maker-fee series, quoter pays
as maker) is confirmed by both the PDF row and the live API fee_type.
