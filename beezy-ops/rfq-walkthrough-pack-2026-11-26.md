# Walk-through pack for Neon — RFQ fill test, live cases (Nov 26, 2026, ~12:40 PM CT window)

## System in one paragraph
We run a maker quoter on Kalshi's RFQ (request-for-quote) parlay flow. Retail users build multi-leg combos; we can quote the NO side. A ratified filter decides which combos are quotable. The same pricer code runs in a read-only recorder (the "tape") and in the live quoter (live today on a $21 capped test). Cases below are tape records from a 12-minute window today (18:38–18:50 UTC), priced by that shared code, plus the live quoter's own aggregate behavior since it started at 12:13 PM CT. Note: the quoter's evaluated RFQ ids and the tape's recorded RFQ ids share no overlap in the window (separate stream connections); the cases are therefore tape-side instances of the same pricer, not the quoter's exact evaluations.

## Ratified rules the verdicts should follow
- Preview exclusion: an RFQ whose target cost is exactly $10.00 and flagged preview_10 is an app parlay-building preview, excluded before pricing.
- Denominator: sports combos excluding two named series (NCAAF game, NBA 1Q). Non-sports and cross-category combos are in the Window-1 denominator but cannot price.
- Tier A: 0 unpriced legs. Tier B: 1 to 3 unpriced legs, priced at the strict conservative bound (each unpriced leg contributes p-bar-u = 1.0, i.e. assumed certain to win for the YES side, worst case for us). 4 or more unpriced legs = over the bounded cap, excluded from the primary set.
- Unmappable legs (market not in our map at all): if ALL legs are unmappable, short-circuit, no pricing. Partial unmappable legs count toward the unpriced total.
- Taper: sizing weight by worst leg book age: 0–15 min = 1.00, 15–30 = 0.50, 30–45 = 0.25, 45+ = 0.00. Base size is 0.25x full Kelly on the bounded probability; live quotes are all-or-nothing, so the taper acts as a risk ceiling: if the tapered size rounds to zero contracts or below the minimum, no quote.
- Live-game blocker (quoter only): any leg whose game has started hard-blocks the combo. Fail closed on unknown game state.
- The priced universe is NFL player props from a polled book snapshot (book ages run minutes). No other sport is priced.

## Case 1 — ADMITTED_FIRE, Tier B (fire_tier=B, bounded, strict_bound=true)
n_legs=3, unmapped=partial (1 unpriced leg), taper=1.0, worst leg age 388s, p_yes_true=0.2564, ev_per_contract=+8.36c, target_cost=$25.
Quoted legs (both from the 3:30 PM CT game, Eagles at Cowboys):
- KXNFLPASSTDS-26NOV26PHIDAL-DALDPRESCOTT4-3 (Prescott pass TDs) bid 0.38 / ask 0.39
- KXNFLRSHYDS-26NOV26PHIDAL-PHISBARKLEY26-50 (Barkley rush yards) bid 0.65 / ask 0.66
Third leg unpriced, carried at the strict bound.

## Case 2 — ADMITTED_FIRE, Tier A (fire_tier=A, bounded=false, strict_bound=true)
n_legs=3, unmapped=none, taper=1.0, worst leg age 478s, p_yes_true=0.2704, ev_per_contract=+7.96c, target_cost=$5.
- KXNFLPASSYDSPROT-26NOV26KCBUF-KCPMAHOMES15-225 bid 0.51 / ask 0.55
- KXNFLRECPROT-26NOV26KCBUF-KCTKELCE87-3 bid 0.74 / ask 0.79
- KXNFLRECPROT-26NOV26PHIDAL-DALCLAMB88-6 bid 0.69 / ask 0.75

## Case 3 — FIRE_BOUNDED_OVER_CAP (excluded from primary)
n_legs=12, unmapped=partial, bounded=true, taper=1.0, worst leg age 412s, p_yes_true=0.1035, ev_per_contract=+12.65c, target_cost=$15. Seven legs carry quotes (Prescott pass yards 0.90/0.91, Milton pass yards 0.76/0.77, Shakir rec yards 0.80/0.81, Kelce rec yards 0.79/0.81, J. Williams rush yards 0.86/0.87, Barkley rush yards 0.77/0.79, Barkley TD 0.43/0.44); five legs unpriced, over the cap of 3.

## Case 4 — DENOM_NOT_FIRED, reason REJ_COMBO_LEG_UNVALIDATED
n_legs=8, unmapped=all. A cross-category combo (European soccer both-teams-to-score legs, event tickers KXUELBTTS). No pricing attempted.

## Case 5 — DENOM_NOT_FIRED, reason REJ_COMBO_LEG_UNVALIDATED
n_legs=25, unmapped=none (every leg is in our map), yet rejected as unvalidated. No pricing attempted.

## Case 6 — EX_PREVIEW_10
n_legs=9, unmapped=all, target_cost exactly $10.00, preview_10=true. Excluded before pricing.

## Window tallies (788 RFQ records, 12 min)
Dispositions: DENOM_NOT_FIRED 486, EX_PREVIEW_10 221, ADMITTED_FIRE 33, FIRE_BOUNDED_OVER_CAP 26, EX_EXCLUDED_SERIES 22.
Leg series across all fires: KXNFLTD 85, KXNFLRECYDS 34, KXNFLRECYDSPROT 24, KXNFLRSHYDS 23, KXNFLRSHYDSPROT 18, KXNFLTDPROT 18, KXNFLPASSYDS 15, KXNFLPASSYDSPROT 12, KXNFLPASSTDS 7, KXNFLREC 5, KXNFLRECPROT 4, KXNFLPASSTDSPROT 2, KXNFLPASSINT 2. The 3:30 game (PHIDAL) and the night game (KCBUF) supply these legs.

## Live quoter aggregates (12:13 PM CT start, first ~40 min)
1,043 evaluations, 0 quotes, 0 fills. Skip reasons: REJ_COMBO_LEG_UNVALIDATED 928, REJ_SINGLE_LEG_OFF 26, NOT_DENOMINATOR 23, REJ_COMBO_NOT_LONGSHOT 20, KELLY_CEILING 17, SIZE_UNKNOWN 16, REJ_SGP_SAME_PLAYER 13. No stale-snapshot failures; the ESPN tip-off gate snapshot is fresh.

## Questions
1. Case by case: does each verdict follow the ratified rules above? Where numbers are given, check the arithmetic and the bound logic (especially Case 1: is the Tier B strict-bound treatment of the unpriced leg correct, and is +8.36c EV coherent with p_yes_true=0.2564 under that bound? Case 3: is exclusion right despite the highest EV in the set?)
2. Case 5 is the important one. Every leg is mapped, yet the combo is rejected as UNVALIDATED, and the live quoter's dominant skip (928 of 1,043) is the same reason. Distinguish "unpriced" (Tier B admits up to 3 at the strict bound) from "unvalidated": what must validation mean for this behavior to be coherent (for example, the leg's market exists in the map but has no live two-sided book in the current snapshot to validate against)? Is hard-rejecting the whole combo the right fail-closed behavior, or should unvalidated legs be treated as unpriced legs under the Tier B bound? What breaks either way?
3. Depth: do the window tallies and the PHIDAL legs in Cases 1–3 support the claim that the priced universe covers the 3:30 PM CT game's core prop markets (TDs, pass/rush/receiving yards, receptions)? What would you check to falsify it?
4. Anything in these cases that looks wrong, leaky, or inconsistent with the ratified package? Name it plainly.
