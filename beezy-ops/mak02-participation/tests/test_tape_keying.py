"""Tests for the tickerless-row keying join and rotation state carry-over
(Dec 26, 2026, OPS-226 tape-keying build; inventory:
RFQ-MAPPING-GAPS-2026-12-26.md rows 1, 3, 4).

The join attaches a Kalshi ticker to tickerless BestBook tape rows only on an
exact, unique identity match (event, market, period, subject, line). These
tests pin: exact-match keying, ambiguous match stays unmapped, strike mismatch
stays unmapped, rotation state carry-over, the PROT-variant residue rule, the
second-claim poison, and the catalog floor override.
"""

from __future__ import annotations

import json
import os

import pytest

from consensus_tape import TapeConsensus

EV_POR_WAS = "nba:2026-12-26-POR-WAS"
EV_DET_CHI = "nba:2026-12-26-DET-CHI"
EV_IND_UTA = "nba:2026-12-26-IND-UTA"
EV_HOU_DET = "nba:2026-12-26-HOU-DET"


def _krow(book, side, prob, t, *, bb_event, market, period="full", tk=None,
          player=None, team=None, line=None):
    return {
        "t": t,
        "book": book,
        "market": market,
        "period": period,
        "side": side,
        "prob": prob,
        "line": line,
        "team": team,
        "player": player,
        "tk": tk,
        "bb_event": bb_event,
        "removed": False,
        "is_placeholder_cap": False,
    }


def _write(path, rows, mode="w"):
    with open(path, mode, encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")


def _prop_rows(player, line, bb_event, t0=1000.0):
    """Two books, both sides, for one player prop line."""
    return [
        _krow("dk", "yes", 0.55, t0, bb_event=bb_event, market="player_points",
              player=player, line=line),
        _krow("dk", "no", 0.50, t0, bb_event=bb_event, market="player_points",
              player=player, line=line),
        _krow("fd", "yes", 0.52, t0 + 1.0, bb_event=bb_event, market="player_points",
              player=player, line=line),
        _krow("fd", "no", 0.52, t0 + 1.0, bb_event=bb_event, market="player_points",
              player=player, line=line),
    ]


def test_exact_match_keying(tmp_path):
    tape = tmp_path / "tape.jsonl"
    rows = _prop_rows("donovan clingan", 9.5, EV_POR_WAS)
    # An excluded book's rows on the same identity must not count.
    rows += [
        _krow("kalshi", "yes", 0.90, 1002.0, bb_event=EV_POR_WAS,
              market="player_points", player="donovan clingan", line=9.5),
        _krow("kalshi", "no", 0.90, 1002.0, bb_event=EV_POR_WAS,
              market="player_points", player="donovan clingan", line=9.5),
    ]
    _write(tape, rows)
    tc = TapeConsensus(str(tape), catalog_path="")
    ticker = "KXNBAPTS-26DEC26PORWAS-PORDCLINGAN23-10"
    detail = tc.leg_detail(ticker)
    assert detail is not None
    p_yes, source_ts, bb_event, n_books = detail
    # dk fair 0.55/1.05, fd fair 0.52/1.04 -> median of the two fairs.
    assert p_yes == pytest.approx((0.55 / 1.05 + 0.52 / 1.04) / 2, abs=1e-9)
    assert source_ts == pytest.approx(1001.0)
    assert bb_event == EV_POR_WAS
    assert n_books == 2  # the kalshi book is excluded, as on tickered rows
    assert tc.player_for(ticker) == "donovan clingan"
    cons = tc.leg_constituents(ticker)
    assert cons is not None and cons["path"] == "direct" and len(cons["books"]) == 2
    report = tc.keying_report()
    assert report["matched_by_class"].get("player_points:full") == 1
    assert report["unmatched"] == 0 and report["ambiguous"] == 0


def test_exact_match_keying_spread_period_and_team_total(tmp_path):
    tape = tmp_path / "tape.jsonl"
    rows = []
    # Full-game spread: Kalshi DET5 is "DET wins by 5+"; the book line for the
    # ticker's own team is -4.5.
    for book, py, pn, t in (("dk", 0.52, 0.52, 2000.0), ("fd", 0.50, 0.54, 2001.0)):
        rows.append(_krow(book, "yes", py, t, bb_event=EV_DET_CHI, market="spread",
                          team="DET", line=-4.5))
        rows.append(_krow(book, "no", pn, t, bb_event=EV_DET_CHI, market="spread",
                          team="DET", line=-4.5))
    # First-half total: Kalshi strike 113 keys the books' 112.5 line.
    for book, py, pn, t in (("dk", 0.52, 0.52, 2000.0), ("fd", 0.55, 0.49, 2001.0)):
        rows.append(_krow(book, "yes", py, t, bb_event=EV_IND_UTA, market="total",
                          period="1h", line=112.5))
        rows.append(_krow(book, "no", pn, t, bb_event=EV_IND_UTA, market="total",
                          period="1h", line=112.5))
    # Team total: Kalshi IND116 keys the books' IND 115.5 line.
    for book, py, pn, t in (("dk", 0.53, 0.51, 2000.0), ("fd", 0.50, 0.52, 2001.0)):
        rows.append(_krow(book, "yes", py, t, bb_event=EV_IND_UTA, market="team_total",
                          team="IND", line=115.5))
        rows.append(_krow(book, "no", pn, t, bb_event=EV_IND_UTA, market="team_total",
                          team="IND", line=115.5))
    _write(tape, rows)
    tc = TapeConsensus(str(tape), catalog_path="")

    spread = tc.leg("KXNBASPREAD-26DEC26DETCHI-DET5")
    assert spread is not None
    assert spread[0] == pytest.approx((0.52 / 1.04 + 0.50 / 1.04) / 2, abs=1e-9)
    assert spread[2] == EV_DET_CHI

    htotal = tc.leg("KXNBA1HTOTAL-26DEC26INDUTA-113")
    assert htotal is not None
    assert htotal[0] == pytest.approx((0.52 / 1.04 + 0.55 / 1.04) / 2, abs=1e-9)

    ttotal = tc.leg("KXNBATEAMTOTAL-26DEC26INDUTA-IND116")
    assert ttotal is not None
    assert ttotal[0] == pytest.approx((0.53 / 1.04 + 0.50 / 1.02) / 2, abs=1e-9)

    report = tc.keying_report()
    assert report["matched_by_class"].get("spread:full") == 1
    assert report["matched_by_class"].get("total:1h") == 1
    assert report["matched_by_class"].get("team_total:full") == 1


def test_ambiguous_match_stays_unmapped(tmp_path):
    tape = tmp_path / "tape.jsonl"
    # Amen Thompson (HOU) and Ausar Thompson (DET) share the name-code
    # ATHOMPSON in the same event: neither player's ticker may be keyed.
    rows = _prop_rows("amen thompson", 14.5, EV_HOU_DET, t0=3000.0)
    rows += _prop_rows("ausar thompson", 14.5, EV_HOU_DET, t0=3002.0)
    _write(tape, rows)
    tc = TapeConsensus(str(tape), catalog_path="")
    assert tc.leg("KXNBAPTS-26DEC26HOUDET-DETATHOMPSON9-15") is None
    assert tc.leg("KXNBAPTS-26DEC26HOUDET-HOUATHOMPSON9-15") is None
    report = tc.keying_report()
    assert report["ambiguous"] >= 1
    assert report["matched_by_class"] == {}


def test_twin_arrival_order_cannot_defeat_revocation(tmp_path):
    """Gate-integrity audit decision item 1 (Dec 26, 2026): the Thompson-twin
    revocation was defeated by arrival order. Replay of the audit's traced
    counterexample: Amen's ticker claims the 14.5 line; Ausar's first-ever
    rows land on a DIFFERENT line (16.5), registering his name without
    poisoning the claimed key; Ausar's later rows on the claimed line then
    overwrote Amen's book slots and Amen's ticker priced off Ausar's quotes
    (fair 0.5 in the reproduction). After the fix, the moment the second
    twin's name registers anywhere under the shared name-code, every key
    under the slot is poisoned: both tickers stay unmapped."""
    tape = tmp_path / "tape.jsonl"
    _write(tape, _prop_rows("amen thompson", 14.5, EV_HOU_DET, t0=3000.0))
    tc = TapeConsensus(str(tape), catalog_path="")
    amen = "KXNBAPTS-26DEC26HOUDET-HOUATHOMPSON9-15"
    ausar = "KXNBAPTS-26DEC26HOUDET-DETATHOMPSON9-15"
    leg = tc.leg(amen)
    assert leg is not None
    assert leg[0] == pytest.approx((0.55 / 1.05 + 0.52 / 1.04) / 2, abs=1e-9)

    # Ausar's first rows land on a different line first.
    _write(tape, _prop_rows("ausar thompson", 16.5, EV_HOU_DET, t0=3002.0), mode="a")
    assert tc.poll() == 4
    # Then Ausar's rows reach the claimed line, later timestamps, fair 0.5.
    rows = []
    for book in ("dk", "fd"):
        rows.append(_krow(book, "yes", 0.50, 3004.0, bb_event=EV_HOU_DET,
                          market="player_points", player="ausar thompson", line=14.5))
        rows.append(_krow(book, "no", 0.50, 3004.0, bb_event=EV_HOU_DET,
                          market="player_points", player="ausar thompson", line=14.5))
    _write(tape, rows, mode="a")
    assert tc.poll() == 4

    assert tc.leg(amen) is None
    assert tc.leg(ausar) is None
    report = tc.keying_report()
    assert report["poisoned"] >= 1
    assert report["poisoned_keys"] >= 1


def test_negative_resolution_does_not_stick(tmp_path):
    """Gate-integrity audit decision item 2 (Dec 26, 2026): a ticker first
    looked up before its tape rows arrived was cached as unresolvable for
    the life of the process. Replay of the audit's counterexample shape:
    look the ticker up (None), poll its rows in, look it up again -- the
    same reader must now resolve it, exactly as a fresh reader does."""
    tape = tmp_path / "tape.jsonl"
    _write(tape, _prop_rows("someone else", 9.5, EV_POR_WAS, t0=2000.0))
    tc = TapeConsensus(str(tape), catalog_path="")
    ticker = "KXNBAPTS-26DEC26PORWAS-PORDCLINGAN23-15"
    assert tc.leg(ticker) is None  # rows not on the tape yet

    _write(tape, _prop_rows("donovan clingan", 14.5, EV_POR_WAS, t0=2002.0), mode="a")
    assert tc.poll() == 4
    leg = tc.leg(ticker)
    assert leg is not None
    assert leg[0] == pytest.approx((0.55 / 1.05 + 0.52 / 1.04) / 2, abs=1e-9)
    assert tc.player_for(ticker) == "donovan clingan"


def test_strike_mismatch_stays_unmapped(tmp_path):
    tape = tmp_path / "tape.jsonl"
    rows = _prop_rows("donovan clingan", 22.5, EV_POR_WAS, t0=4000.0)
    for book, py, pn, t in (("dk", 0.52, 0.52, 4000.0), ("fd", 0.50, 0.54, 4001.0)):
        rows.append(_krow(book, "yes", py, t, bb_event=EV_DET_CHI, market="spread",
                          team="DET", line=-4.5))
        rows.append(_krow(book, "no", pn, t, bb_event=EV_DET_CHI, market="spread",
                          team="DET", line=-4.5))
    _write(tape, rows)
    tc = TapeConsensus(str(tape), catalog_path="")
    # Strike 20 keys line 19.5; the tape carries only the 22.5 line.
    assert tc.leg("KXNBAPTS-26DEC26PORWAS-PORDCLINGAN23-20") is None
    # Spread DET9 keys the book line -8.5; the tape carries only -4.5.
    assert tc.leg("KXNBASPREAD-26DEC26DETCHI-DET9") is None
    report = tc.keying_report()
    assert report["unmatched"] == 2
    assert report["matched_by_class"] == {}


def test_rotation_state_carry_over(tmp_path):
    tape = tmp_path / "tape.jsonl"
    rows = _prop_rows("donovan clingan", 9.5, EV_POR_WAS, t0=5000.0)
    # A tickered moneyline pair as well: rotation must carry both state kinds.
    for book, py, pn, t in (("dk", 0.50, 0.50, 5000.0), ("fd", 0.60, 0.40, 5000.0)):
        rows.append(_krow(book, "yes", py, t, bb_event=EV_POR_WAS, market="moneyline",
                          tk="KXNBAGAME-26DEC26PORWAS-WAS", line=None))
        rows.append(_krow(book, "no", pn, t, bb_event=EV_POR_WAS, market="moneyline",
                          tk="KXNBAGAME-26DEC26PORWAS-WAS", line=None))
    _write(tape, rows)
    tc = TapeConsensus(str(tape), catalog_path="")
    prop_ticker = "KXNBAPTS-26DEC26PORWAS-PORDCLINGAN23-10"
    assert tc.leg(prop_ticker) is not None
    assert tc.leg("KXNBAGAME-26DEC26PORWAS-WAS") is not None

    # Rotate: a new file atomically replaces the old (inode change),
    # holding only a new ticker's rows. Pre-join, poll() reset all state
    # here and both legs above went unmapped until the new segment
    # happened to reprint them. (An in-place rewrite of the same file is
    # a content replacement and resets instead -- audit decision item 3;
    # see test_poll_in_place_rewrite_resets_state in
    # test_consensus_tape.py.)
    rotated = tmp_path / "tape.rotated"
    _write(rotated, [
        _krow("dk", "yes", 0.40, 6000.0, bb_event=EV_DET_CHI, market="moneyline",
              tk="KXNBAGAME-26DEC26DETCHI-DET", line=None),
        _krow("dk", "no", 0.60, 6000.0, bb_event=EV_DET_CHI, market="moneyline",
              tk="KXNBAGAME-26DEC26DETCHI-DET", line=None),
    ], mode="w")
    os.replace(rotated, tape)
    assert tc.poll() == 2
    assert tc.leg(prop_ticker) is not None
    assert tc.leg("KXNBAGAME-26DEC26PORWAS-WAS") is not None
    assert tc.player_for(prop_ticker) == "donovan clingan"


def test_prot_variant_stays_unmapped_and_plain_twin_unaffected(tmp_path):
    tape = tmp_path / "tape.jsonl"
    _write(tape, _prop_rows("donovan clingan", 9.5, EV_POR_WAS, t0=7000.0))
    tc = TapeConsensus(str(tape), catalog_path="")
    plain = "KXNBAPTS-26DEC26PORWAS-PORDCLINGAN23-10"
    prot = "KXNBAPTSPROT-26DEC26PORWAS-PORDCLINGAN23-10"
    assert tc.leg(plain) is not None
    # The PROT series shares the plain twin's full identity, but the estate
    # defines nothing about the variant, so it is never keyed -- and the
    # lookup must not poison or otherwise disturb the plain claim.
    assert tc.leg(prot) is None
    assert tc.leg(plain) is not None
    report = tc.keying_report()
    assert report["prot_variant_unkeyed"] == 1
    assert report["poisoned"] == 0
    assert report["matched_by_class"].get("player_points:full") == 1


def test_second_distinct_claim_poisons_key(tmp_path):
    tape = tmp_path / "tape.jsonl"
    _write(tape, _prop_rows("donovan clingan", 9.5, EV_POR_WAS, t0=8000.0))
    tc = TapeConsensus(str(tape), catalog_path="")
    tagged = "KXNBAPTS-26DEC26PORWAS-PORDCLINGAN23-10"
    untagged = "KXNBAPTS-26DEC26PORWAS-PORDCLINGAN-10"
    assert tc.leg(tagged) is not None
    # A second, distinct ticker parsing to the same identity: neither may use
    # the key, and the first claim is revoked.
    assert tc.leg(untagged) is None
    assert tc.leg(tagged) is None
    report = tc.keying_report()
    assert report["poisoned"] == 1
    assert report["ambiguous"] >= 1


def test_catalog_floor_overrides_parsed_convention(tmp_path):
    tape = tmp_path / "tape.jsonl"
    rows = []
    for book, py, pn, t in (("dk", 0.52, 0.52, 9000.0), ("fd", 0.50, 0.54, 9001.0)):
        rows.append(_krow(book, "yes", py, t, bb_event=EV_DET_CHI, market="spread",
                          team="DET", line=-4.5))
        rows.append(_krow(book, "no", pn, t, bb_event=EV_DET_CHI, market="spread",
                          team="DET", line=-4.5))
    _write(tape, rows)
    catalog = tmp_path / "catalog.json"
    catalog.write_text(json.dumps([{"tk": "KXNBASPREAD-26DEC26DETCHI-DET6",
                                    "ev": "KXNBASPREAD-26DEC26DETCHI",
                                    "floor_strike": 4.5}]), encoding="utf-8")
    # Without the catalog, suffix 6 parses to floor 5.5 (book line -5.5): no match.
    tc_plain = TapeConsensus(str(tape), catalog_path="")
    assert tc_plain.leg("KXNBASPREAD-26DEC26DETCHI-DET6") is None
    # With the venue catalog floor (4.5), the ticker keys the -4.5 rows.
    tc_cat = TapeConsensus(str(tape), catalog_path=str(catalog))
    leg = tc_cat.leg("KXNBASPREAD-26DEC26DETCHI-DET6")
    assert leg is not None
    assert leg[0] == pytest.approx((0.52 / 1.04 + 0.50 / 1.04) / 2, abs=1e-9)


def test_no_tape_class_families_stay_unmapped(tmp_path):
    tape = tmp_path / "tape.jsonl"
    _write(tape, _prop_rows("donovan clingan", 9.5, EV_POR_WAS, t0=9500.0))
    tc = TapeConsensus(str(tape), catalog_path="")
    # Period winners, race, and precise totals have no tape rows at all.
    assert tc.leg("KXNBA1H-26DEC26PORWAS-POR") is None
    assert tc.leg("KXNBARACE-26DEC26PORWAS-10-POR") is None
    assert tc.leg("KXNBATOTALPRECISE-26DEC26PORWAS-224") is None
    report = tc.keying_report()
    assert report["unmatched"] == 3
