"""Proof for the trunk forward extension: the race row-builder on the
real Dec 1, 2026 slate. The race prep dry run on this same slate
resolved 0 of 161 tickers (every request NO_GAME) because the trunk
ended 2026-06-13. After the extension the builder must resolve the
slate's games and emit rows.

Run from ~/workspace/beezy/rebounds-shadow-arms with the minutes venv:
  ~/workspace/.minutes-venv/bin/python \
      ~/workspace/beezy/trunk-forward-extension/proof_dec1_2026.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, "/home/hatch/workspace/beezy/rebounds-shadow-arms")
import reb_row_builder as rb

DESK = Path("/home/hatch/workspace/beezy/live-sniper-signals/nba/"
            "props_taker_desk/shadow_decisions.jsonl")
DATE = "2026-12-01"

rows = [json.loads(ln) for ln in DESK.read_text().splitlines() if ln.strip()]
day = [r for r in rows if str(r.get("date")) == DATE]
print(f"desk decision rows for {DATE}: {len(day)}")
requests = rb.requests_from_decisions(day, DATE)
print(f"unique ticker requests: {len(requests)}")

builder = rb.RowBuilder()
reb_rows, diag, summary = builder.build_slate(DATE, requests)
print(json.dumps(summary, indent=1, default=str))
emitted = [r for r in reb_rows]
print(f"emitted rows: {len(emitted)}")
for r in emitted[:8]:
    print("  EMITTED", r.get("ticker"), "p_over_cal=",
          r.get("p_over_cal"), "line=", r.get("line"))
diag_by = {}
for d in diag:
    diag_by[d.get("reason") or d.get("status")] = \
        diag_by.get(d.get("reason") or d.get("status"), 0) + 1
print("diagnostics:", diag_by)
