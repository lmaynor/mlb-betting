"""Gate 29: Kalshi strike decoding in consensus_tape.py.

Claim under test: for a Kalshi NBA ticker with integer suffix N, the reader prices the
book line N-0.5 (props, team totals, period totals) and, for spreads, the ticker team's
line -(N-0.5). The gate is only right if the VENUE's own strike for that ticker equals
N-0.5. The code never consults the venue for props; it only computes the guess and
looks for a tape row at that line.

What this file does:
  * runs the live decoder `_ticker_key_candidates_inner` over REAL venue records
    (market titles from the Kalshi probe, and the OwnBettor propmap table whose `line`
    is the venue floor_strike, built fail-closed by ev/ownbettor/propmap.py);
  * shows the check has power (a wrong convention is flagged);
  * reports, per family, whether ANY venue record exists. Families with none SKIP,
    which is the honest state: UNPROVEN, not assumed fine.
"""
import glob
import json
import os
import re

import pytest

import consensus_tape as ct
from conftest import DATA_DIR

# ---- inline sample of REAL venue titles (Kalshi probe, Nov 22-23 2026) so the file means
# something even without the GCS copy. ticker -> market_title as the venue published it.
REAL_SAMPLE = {
    "KXNBAPTS-26NOV22DALUTA-DALDGAFFORD21-10": "Daniel Gafford: 10+ points",
    "KXNBAPTS-26NOV23MILTOR-TORIQUICKLEY5-25": "Immanuel Quickley: 25+ points",
    "KXNBAREB-26NOV22DALUTA-DALCFLAGG32-10": "Cooper Flagg: 10+ rebounds",
    "KXNBAREB-26NOV22ORLWAS-WASASARR20-4": "Alex Sarr: 4+ rebounds",
    "KXNBA3PT-26NOV23SASSAC-SASSCASTLE5-4": "Stephon Castle: 4+ threes",
    "KXNBASPREAD-26NOV23OKCIND-OKC12": "Oklahoma City wins by over 11.5 points",
    "KXNBASPREAD-26NOV22BOSGSW-BOS10": "Boston wins by over 9.5 points",
    "KXNBASPREAD-26NOV22DALUTA-DAL24": "Dallas wins by over 23.5 points",
    "KXNBATOTAL-26NOV22OKCMIA-203": "Full Game: Over 202.5 points scored",
    "KXNBATOTAL-26NOV23PHXNOP-224": "Full Game: Over 223.5 points scored",
}
PROP_MARKET = {"KXNBAPTS": "player_points", "KXNBAREB": "player_rebounds", "KXNBA3PT": "player_threes"}


def _title_floor(series, title):
    """The strike the venue printed in the market title (None if not parseable)."""
    if series in PROP_MARKET:
        m = re.search(r":\s*(\d+)\+", title)
        return int(m.group(1)) - 0.5 if m else None
    if series == "KXNBATOTAL":
        m = re.search(r"Over ([\d.]+) points", title)
        return float(m.group(1)) if m else None
    if series == "KXNBASPREAD":
        m = re.search(r"by over ([\d.]+) points", title)
        return float(m.group(1)) if m else None
    return None


def _decode(ticker):
    return ct._ticker_key_candidates_inner(ticker, {})


def _check_one(ticker, title):
    """-> (ok, detail). Runs the LIVE decoder and compares to the venue's strike."""
    series = ticker.split("-")[0]
    floor = _title_floor(series, title)
    if floor is None:
        return False, "unparseable title"
    cands = _decode(ticker)
    if series in PROP_MARKET:
        if not cands:
            return False, "no candidates"
        for key in cands:
            if key[1] != PROP_MARKET[series] or key[2] != "full" or key[4] != floor:
                return False, f"decoded {key}, venue floor {floor}"
        return True, ""
    if series == "KXNBASPREAD":
        if not cands or len(cands) != 1:
            return False, f"candidates {cands}"
        key = cands[0]
        if key[1] != "spread" or key[2] != "full" or key[4] != -floor:
            return False, f"decoded {key}, venue floor {floor}"
        return True, ""
    if series == "KXNBATOTAL":
        # Full-game TOTAL is NOT decoded by this reader at all (the witness keys it).
        return (cands is None), f"reader unexpectedly decodes full TOTAL: {cands}"
    raise AssertionError(series)


@pytest.mark.parametrize("ticker,title", sorted(REAL_SAMPLE.items()))
def test_real_sample_decodes_to_venue_strike(ticker, title):
    ok, why = _check_one(ticker, title)
    assert ok, why


def _probe_records():
    if not DATA_DIR:
        pytest.skip("B6_DATA_DIR not set")
    files = glob.glob(os.path.join(DATA_DIR, "probe", "**", "*.jsonl"), recursive=True)
    if not files:
        pytest.skip("no probe files under B6_DATA_DIR/probe")
    recs = {}
    for f in files:
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                if r.get("ticker") and r.get("market_title"):
                    recs[r["ticker"]] = r["market_title"]
    return recs


def test_full_probe_every_venue_record_decodes_to_its_strike(capsys):
    recs = _probe_records()
    per = {}
    bad = []
    for tk, title in recs.items():
        s = tk.split("-")[0]
        if s not in PROP_MARKET and s not in ("KXNBASPREAD", "KXNBATOTAL"):
            continue
        ok, why = _check_one(tk, title)
        c = per.setdefault(s, [0, 0])
        c[0] += 1
        if not ok:
            c[1] += 1
            bad.append((tk, title, why))
    with capsys.disabled():
        print("\nPROBE CENSUS (series: tickers checked, violations):")
        for s in sorted(per):
            print(f"  {s}: n={per[s][0]} violations={per[s][1]}")
        print(f"  total unique tickers read: {len(recs)}")
    assert not bad, bad[:5]
    assert per, "probe contained none of the checkable families"


def test_propmap_table_decodes_to_venue_floor_strike(capsys):
    """OwnBettor propmap table: `line` is float(floor_strike) from the venue, built fail-closed
    (propmap.py rejects any market whose floor_strike != N-0.5). Decode each ticker with the LIVE
    reader and require decoded line == venue floor_strike."""
    if not DATA_DIR or not os.path.exists(os.path.join(DATA_DIR, "kalshi_props.json")):
        pytest.skip("B6_DATA_DIR/kalshi_props.json absent")
    d = json.load(open(os.path.join(DATA_DIR, "kalshi_props.json"), encoding="utf-8"))
    per, bad = {}, []
    for e in d["entries"].values():
        tk = e["ticker"]
        s = tk.split("-")[0]
        if s not in PROP_MARKET:
            continue  # NHL saves is out of this gate's scope
        cands = _decode(tk)
        c = per.setdefault(s, [0, 0])
        c[0] += 1
        if not cands or any(k[4] != e["line"] or k[1] != PROP_MARKET[s] for k in cands):
            c[1] += 1
            bad.append((tk, e["line"], cands))
    with capsys.disabled():
        print("\nPROPMAP TABLE (built_at %s): series: n, violations" % d.get("built_at"))
        for s in sorted(per):
            print(f"  {s}: n={per[s][0]} violations={per[s][1]}")
    assert not bad, bad[:5]
    assert sum(v[0] for v in per.values()) > 0


def test_check_has_power_wrong_convention_is_flagged():
    """Negative control: if the reader used N+0.5 instead of N-0.5 the same venue check must
    fail on every sample. Proves the comparison above can detect a one-rung error."""
    for tk, title in REAL_SAMPLE.items():
        s = tk.split("-")[0]
        if s not in PROP_MARKET:
            continue
        n = int(tk.rsplit("-", 1)[1])
        wrong = n + 0.5
        assert wrong != _title_floor(s, title)
        assert (n - 0.5) == _title_floor(s, title)


# ---- per-family evidence census: SKIP == UNPROVEN ------------------------------------------
FAMILIES = {
    "PTS": "KXNBAPTS", "REB": "KXNBAREB", "3PT": "KXNBA3PT",
    "AST": "KXNBAAST", "PRA": "KXNBAPRA", "PR": "KXNBAPR", "PA": "KXNBAPA", "RA": "KXNBARA",
    "STL": "KXNBASTL", "BLK": "KXNBABLK", "STOCK": "KXNBASTOCK",
    "2D/3D": "KXNBA2D", "SPREAD": "KXNBASPREAD", "TOTAL(full)": "KXNBATOTAL",
    "1HSPREAD": "KXNBA1HSPREAD", "1QSPREAD": "KXNBA1QSPREAD",
    "1HTOTAL": "KXNBA1HTOTAL", "1QTOTAL": "KXNBA1QTOTAL", "TEAMTOTAL": "KXNBATEAMTOTAL",
}


@pytest.mark.parametrize("label,series", sorted(FAMILIES.items()))
def test_family_has_venue_evidence(label, series):
    inline = [t for t in REAL_SAMPLE if t.startswith(series + "-")]
    recs = {}
    if DATA_DIR and glob.glob(os.path.join(DATA_DIR, "probe", "**", "*.jsonl"), recursive=True):
        recs = {t: x for t, x in _probe_records().items() if t.startswith(series + "-")}
    if not inline and not recs:
        pytest.skip(f"UNPROVEN: no venue record for {series} anywhere reachable (git, Mac, GCS)")
    ok, why = True, ""
    for t, title in {**{k: REAL_SAMPLE[k] for k in inline}, **recs}.items():
        ok, why = _check_one(t, title)
        assert ok, f"{t}: {why}"


def test_full_game_total_is_not_decoded_by_this_reader():
    """Finding: the audit's 'proven for TOTAL' is about the witness's mapping, not this reader.
    consensus_tape.py returns None for KXNBATOTAL (and GAME): it is never decoded here."""
    assert _decode("KXNBATOTAL-26NOV22OKCMIA-203") is None
    assert _decode("KXNBAGAME-26NOV22OKCMIA-OKC") is None


def test_catalog_floor_silently_absent_falls_back_to_suffix_guess(tmp_path, monkeypatch):
    """consensus_tape.py:472-483 (per the gate map): a missing/unreadable catalog yields an empty
    floor table without any log. Verified by constructing the reader with a missing catalog path."""
    src = open(ct.__file__, encoding="utf-8").read()
    assert "except (OSError, ValueError, AttributeError):" in src
    assert "self._catalog_floors = {}" in src
    tape = tmp_path / "t.jsonl"
    tape.write_text("")
    monkeypatch.setattr(ct, "KEYING_CATALOG_PATH", str(tmp_path / "does_not_exist.json"))
    tc = ct.TapeConsensus(str(tape))
    assert tc._catalog_floors == {}


def test_full_game_total_convention_lives_in_witness_exact_floor_match():
    """Where the full-game TOTAL strike is actually grounded: the REAL reference witness resolves a
    total line to a ticker only when the venue floor_strike equals the line EXACTLY (no +/-0.5
    convention at all). Venue record used: KXNBATOTAL-26DEC26DETCHI-223, floor_strike 222.5
    (RFQ-LEG-BUILD-FALLBACK-ANALYSIS-2026-12-27, quoted venue read)."""
    import _witness_harness as wh
    w = wh.make_witness()
    on = {"id": "L", "event": wh.BB_EVENT, "type": "total", "line": 222.5}
    off_by_one = {"id": "L2", "event": wh.BB_EVENT, "type": "total", "line": 223.5}
    at_suffix = {"id": "L3", "event": wh.BB_EVENT, "type": "total", "line": 223.0}
    assert w.resolve_tk(on, "yes") == wh.TOTAL_TK
    assert w.resolve_tk(off_by_one, "yes") is None
    assert w.resolve_tk(at_suffix, "yes") is None
