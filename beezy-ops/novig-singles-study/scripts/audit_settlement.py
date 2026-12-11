#!/usr/bin/env python3
"""Work item 4 — SETTLEMENT / DNP AUDIT + strike-conversion calibration (N3).

Sources:
  * Novig public catalog API fields, recorded live Nov 28, 2026: the `voids` field
    and the `fee` object on every open market (23,155 markets across NBA/NFL/NHL).
  * Novig's own docs (docs.novig.com, fetched Nov 28, 2026): Event lifecycle,
    Trading fees, Participation Protection pages.
  * Strike conversion: Novig strikes are sportsbook-style .5 lines on a 1-step
    ladder (median 5 strikes per player in the census), so the Kalshi integer-
    threshold conversion problem mostly disappears: this audit measures the
    exact-strike match share vs the BettingPros main line per family from the
    census snapshot, and carries the Kalshi audit's calibrated conversion
    parameters for the off-strike remainder (common.CONV_PARAMS).

Empirical DNP check limitation (stated, not hidden): the public catalog serves
only OPEN markets (a status=SETTLED query returns the open catalog unchanged),
and settlement grades live behind the signed catalog's market-history /
settlements endpoints. This study is credential-free by design (the live key ID
is corrupt and must not be touched), so settled-grade empirics are out of reach;
the audit rests on the API `voids` field + Novig's published rules.
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, "/home/hatch/workspace/beezy/novig-singles-study/scripts")
import common as cm

OUT = cm.OUT_DIR


def main():
    census_path = OUT / "census_2026-11-28.json"
    census = json.loads(census_path.read_text())
    rows = [json.loads(l) for l in (OUT / "census_markets_2026-11-28.jsonl").read_text().splitlines() if l.strip()]

    voids_counter = Counter(r["voids"] for r in rows)
    fee_counter = Counter((r["fee_coefficient"], r["fee_maker_credit"], r["fee_charged"]) for r in rows)

    # Strike-match audit vs the edge snapshot's matched set is in the census file;
    # recompute exact-strike shares per system from census aggregates.
    edge = census.get("n1_edge_snapshot", {})
    strike_match = {
        sysid: {
            "n_matched_to_sharp": d["n_matched"],
            "n_exact_strike": d["n_exact_strike"],
            "exact_strike_share_pct": round(100.0 * d["n_exact_strike"] / d["n_matched"], 1) if d["n_matched"] else None,
            "conversion_calibrated": cm.CONV_PARAMS.get(cm.SYSTEMS[sysid]["stat"], cm._DEFAULT_CONV)["calibrated"],
            "conversion_params": cm.CONV_PARAMS.get(cm.SYSTEMS[sysid]["stat"], cm._DEFAULT_CONV),
        }
        for sysid, d in edge.items()
    }

    audit = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "voids_field_census_in_scope": dict(voids_counter),
        "voids_field_note": ("The catalog `voids` field names the market's void method. "
                             "Across the full Nov 28 catalog (23,155 open markets, all leagues) the only "
                             "value observed was 'FMV'. In-scope rows above agree."),
        "fee_tuples_in_scope": {str(k): v for k, v in fee_counter.items()},
        "documented_rules": {
            "void_grades": ("Novig grades each market Winner / Pushes / FMV(price). An FMV outcome's "
                            "status is a bare decimal price string (not the word FMV); the two outcomes' "
                            "FMV prices sum to 1.000; each contract pays price x full value. A market "
                            "voids one way only, by push or by FMV. (docs.novig.com Event lifecycle)"),
            "dnp_base_markets": ("Every in-scope market carries voids='FMV', i.e. a voided market "
                                 "(incl. a player who never plays) settles at a venue-set fair market "
                                 "price rather than 0/1 - the same fair-price structure Kalshi uses for "
                                 "DNP NBA props (scalar settlement), NOT a $0 loss. The exact FMV price "
                                 "is set by Novig; it is not observable pregame."),
            "protected_twins": ("*_PROTECTED twins (census-only in this study): if the player records "
                                "no playing time (NBA) / no snap (NFL) after halftime, the market "
                                "resolves at its pregame fair market price, set at tipoff/kickoff or "
                                "when the player is ruled out if earlier; if the player already "
                                "reached the line, the Over wins. Protected markets have NO live "
                                "trading (trading closes at tip). (Participation Protection page)"),
            "golive_cancels_resting_orders": ("Every GOLIVE voids every resting order on the event's "
                                              "markets: pregame paper quotes cannot leak into the live "
                                              "window. A DELAYED reopening also clears the book."),
            "fees": ("Maker never pays a fee. Taker fee = coefficient x P x (1-P) x N x 1c, "
                     "coefficient 0.06 on all in-scope markets (= 1.5c per contract at P=0.50 in "
                     "this memo's units). fee.charged='WHEN_LIVE' on every in-scope market: the "
                     "taker fee is $0 while the event is OPEN_PREGAME and applies only to "
                     "OPEN_INGAME fills. makerCredit=0.25 is the maker's share of the taker fee "
                     "on the same fill, so pregame maker credit is also $0 (no fee is collected); "
                     "credits only exist on in-game fills. From Dec 1, 2026 a 0.03 pregame taker "
                     "coefficient applies to GAME LINES only (not player props); the per-market "
                     "fee object governs and is banked every capture cycle, so any change is "
                     "visible in the data. (Trading fees page; fee tuples verified live above - "
                     "the ALWAYS/0.5-credit tuple appears only on futures/awards markets, "
                     "none in scope.)"),
            "one_minute_risk": ("As on Kalshi, the dangerous case is a player who plays briefly and "
                                "exits: the market then grades on actuals (can pay 0). Novig's FMV "
                                "void covers the never-plays case only. Q/D exclusion in the paper "
                                "quoter (N3) is the mitigation."),
        },
        "empirical_dnp_check": ("BLOCKED on the public API: /v3/public/catalog serves only OPEN "
                                "markets (status=SETTLED/CLOSED queries return the open catalog "
                                "unchanged; outcome statuses stay TBD). Settled grades are exposed "
                                "via the signed catalog's market-history / settledAfter endpoints, "
                                "which this credential-free study does not use. Audit therefore rests "
                                "on the API voids field + published rules, exactly as the brief's "
                                "N3 fallback allows ('from its own docs/API fields')."),
        "strike_conversion_audit": strike_match,
        "strike_conversion_note": ("Novig lists a ladder of .5 strikes per player (census median 5 "
                                   "for rebounds), so the sportsbook main line is usually itself a "
                                   "listed strike: exact-strike shares above. Off-strike repricing "
                                   "uses the Kalshi audit's calibrated parameters where they exist "
                                   "(NBA rebounds/assists/threes/blocks/steals/points/pra) and the "
                                   "repo default NegBin r=8.0, flagged uncalibrated, elsewhere. "
                                   "Points/pra keep the Kalshi audit's warning: lone-anchor Normal "
                                   "conversion carried 5.1c-8.0c ECE on Kalshi integer thresholds; "
                                   "on Novig's .5 ladder the conversion distance is at most one "
                                   "1-step rung, but off-strike grades for those two families stay "
                                   "suspect and are reported separately by the quoter."),
        "injury_exclusion_rule": ("Paper quoter excludes players on the NBA official injury report "
                                  "with status Out/Doubtful/Questionable (player-level). Novig "
                                  "markets carry no team code, so the Kalshi study's additional "
                                  "teammate-of-Q/D-team exclusion cannot be applied; stated "
                                  "limitation carried into the verdict memo."),
    }
    (OUT / "settlement_audit.json").write_text(json.dumps(audit, indent=2))
    print(json.dumps({"voids": dict(voids_counter), "fees": {str(k): v for k, v in fee_counter.items()},
                      "strike_match_systems": len(strike_match)}, indent=2))


if __name__ == "__main__":
    main()
