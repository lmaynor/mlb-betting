"""NBC smoke (Luc's redirect, 2026-11-11): Melton end-to-end (FULL archive, no
window cutoff -- verifies clamp termination and total item count against the
verified read of 62 pages / 612 items) and Embiid (deepest archive; window cutoff
from his real cases, 2021-10-18). Banked via the module with a shared corpus
ledger; the ledger is checkpointed to ledger_checkpoint.json so the full-pull
driver resumes the streaming dedupe state. Embiid's behavioral gate is evaluated
from the BANKED records (subject items in his Apr 2024 window).
"""
import json
import os
import sys
from datetime import date

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-nbc")

import requests

from nba.data import nbcsports_archive as nb

EV = "/home/hatch/workspace/beezy/nbcsports-evidence"
assert os.environ.get("NBCSPORTS_PULL_ENABLED") == "1", "env gate not set"
assert os.environ.get("GCS_BUCKET") == "concrete-crow-445205-m4-mlb-data", "bucket env wrong"

session = requests.Session()
ledger = nb.CorpusLedger()
results = {}

MELTON = nb.PlayerRef("De'Anthony Melton", 10744, "deanthony-melton")
pull = nb.fetch_player_archive(session, MELTON, oldest_date=None, delay=2.6, jitter=0.5,
                               ledger=ledger)
banked = nb.bank_player_pull(MELTON, pull, store=nb.storage)
# total items across banked raw pages, parsed fresh (the 612-comparable count)
total_items = 0
for page in pull["raw_pages"]:
    total_items += len(nb.parse_items_html(page["body"], MELTON, pull["fetched_at"]))
results["melton"] = {**banked, "total_items_on_pages": total_items,
                     "raw_pages_banked": len(pull["raw_pages"])}
print(f"SMOKE Melton: {json.dumps(results['melton'], default=str)}", flush=True)

EMBIID = nb.PlayerRef("Joel Embiid", 10488, "joel-embiid")
pull = nb.fetch_player_archive(session, EMBIID, oldest_date=date(2021, 10, 18),
                               delay=2.6, jitter=0.5, ledger=ledger)
banked = nb.bank_player_pull(EMBIID, pull, store=nb.storage)
results["embiid"] = banked
print(f"SMOKE Embiid: {json.dumps(banked, default=str)}", flush=True)

# Embiid behavioral gate, from the BANKED corpus
corpus = nb.load_parsed_corpus(10488, store=nb.storage)
win = [r for r in corpus if "2024-03-23" <= r["published_date"] <= "2024-04-02" and r["is_subject"]]
results["embiid_gate"] = {"window": ["2024-03-23", "2024-04-02"],
                          "subject_items": len(win),
                          "headlines": [{"date": r["published_date"], "headline": r["headline"]}
                                        for r in win],
                          "gate_pass": len(win) >= 1}
print(f"EMBIID GATE: subject_items={len(win)} pass={len(win) >= 1}", flush=True)

with open(f"{EV}/ledger_checkpoint.json", "w") as fh:
    json.dump(ledger.to_jsonable(), fh)
with open(f"{EV}/smoke_nbc_results.json", "w") as fh:
    json.dump(results, fh, indent=1, default=str)
print("SMOKE COMPLETE", flush=True)
