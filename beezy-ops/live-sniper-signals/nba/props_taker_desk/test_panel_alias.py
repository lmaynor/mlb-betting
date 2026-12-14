#!/usr/bin/env python3
"""OPS-201 acceptance tests for the panel first-name-form fallback
(witness.panel_entry_compat):

  1. The Dec 12, 2026 cases resolve: the tape's full first-name
     forms (zachary edey, cameron spencer, joshua hart) answer the
     desk's short forms (zach edey, cam spencer, josh hart).
  2. The shared-prefix case resolves: nathan ament answers
     nate ament (neither is a prefix of the other; mlb_core's alias
     table has no nate entry).
  3. Fail-closed behavior: ambiguity (two panel keys in the same
     game resolving to the same canonical player), a different
     surname, a different game, a name whose first token is not
     the player's first name, and a single-token name all return
     None. (OPS-213: resolution is by canonical identity, not
     string surgery — "kentavious pope" IS Kentavious
     Caldwell-Pope in the master registry, so it now resolves;
     the old middle-token string rule is gone.)
  4. Loader level: a synthetic tape carrying "Zachary Edey" pairs
     loads into the panel under the tape spelling, the desk's
     exact lookup for "zach edey" misses, and the compat fallback
     returns the entry.

Run: ~/.build1-venv/bin/python test_panel_alias.py
Fixtures are synthetic; the live tape and the live desk are never
touched.
"""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import witness as W  # noqa: E402
from mlb_core.data.player_names import norm_name  # noqa: E402

GAME = "MILMEM"
OTHER = "NYMIA"
MARKET = "player_rebounds"
NOW = time.time()


def entry(tag):
    return {"lines": {9.5: {"fd": (0.55, 0.50)}}, "tag": tag}


def test_dec12_cases_resolve():
    panel = {
        (GAME, "zachary edey"): entry("edey"),
        (GAME, "cameron spencer"): entry("spencer"),
        (GAME, "joshua hart"): entry("hart"),
        (GAME, "nathan ament"): entry("ament"),
    }
    assert W.panel_entry_compat(panel, GAME, "zach edey")["tag"] == "edey"
    assert W.panel_entry_compat(panel, GAME, "cam spencer")["tag"] == "spencer"
    assert W.panel_entry_compat(panel, GAME, "josh hart")["tag"] == "hart"
    assert W.panel_entry_compat(panel, GAME, "nate ament")["tag"] == "ament"


def test_fail_closed():
    panel = {
        (GAME, "zachary edey"): entry("a"),
        (GAME, "zack edey"): entry("b"),
        (OTHER, "cameron spencer"): entry("c"),
        (GAME, "kentavious caldwell pope"): entry("d"),
    }
    # ambiguous: two compatible first-name forms for the same surname
    assert W.panel_entry_compat(panel, GAME, "zach edey") is None
    # different game: the only spencer entry is in another game
    assert W.panel_entry_compat(panel, GAME, "cam spencer") is None
    # different surname entirely
    assert W.panel_entry_compat(panel, GAME, "zach lavine") is None
    # OPS-213: identity, not string form — "kentavious pope" is the
    # same canonical player as the panel key, so it resolves...
    assert W.panel_entry_compat(panel, GAME, "kentavious pope")["tag"] == "d"
    # ...but a name whose first token is not his first name does not
    assert W.panel_entry_compat(panel, GAME, "caldwell pope") is None
    # single-token and empty names never resolve
    assert W.panel_entry_compat(panel, GAME, "edey") is None
    assert W.panel_entry_compat(panel, GAME, "") is None
    assert W.panel_entry_compat({}, GAME, "zach edey") is None


def row(player, book, line, side, prob, t, game=GAME):
    return {"source": "bestbook", "market": MARKET, "period": "full",
            "game": game, "bb_event": "nba:2026-12-12-MIL-MEM",
            "player": player, "book": book, "line": line,
            "side": side, "prob": prob, "t": t}


def test_loader_level():
    rows = [
        row("Zachary Edey", "fd", 9.5, "yes", 0.55, NOW - 120),
        row("Zachary Edey", "fd", 9.5, "no", 0.50, NOW - 90),
    ]
    with tempfile.TemporaryDirectory() as td:
        tape = Path(td) / "tape.jsonl"
        with open(tape, "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
        old_tape = W.BESTBOOK_TAPE
        W.BESTBOOK_TAPE = tape
        try:
            os.environ["BEEZY_PANEL_CURSOR"] = "0"  # byte path
            panel, _meta = W.load_bestbook_panel(
                {GAME}, market=MARKET, now=NOW)
        finally:
            W.BESTBOOK_TAPE = old_tape
            os.environ.pop("BEEZY_PANEL_CURSOR", None)
    # the panel is keyed by the tape spelling; the desk's exact
    # lookup under its own spelling misses (the Dec 12 defect)...
    assert (GAME, norm_name("Zachary Edey")) in panel
    assert panel.get((GAME, norm_name("Zach Edey"))) is None
    # ...and the compat fallback returns that very entry.
    hit = W.panel_entry_compat(panel, GAME, norm_name("Zach Edey"))
    assert hit is panel[(GAME, norm_name("Zachary Edey"))]


if __name__ == "__main__":
    test_dec12_cases_resolve()
    print("ok: dec12 cases resolve")
    test_fail_closed()
    print("ok: fail-closed cases")
    test_loader_level()
    print("ok: loader level")
    print("ALL PASS")
