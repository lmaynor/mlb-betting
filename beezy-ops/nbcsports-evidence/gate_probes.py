"""Behavioral seed gate for the NBC pull (Luc's redirect, 2026-11-11): from each
seed's ACTUAL pages, confirm his key case window is present (subject items inside
the window). Kawhi (Jan 4, 2025 return) and Banchero (Jan 10, 2025 return) are
paged here as unbanked probes; Embiid's gate is evaluated from his banked smoke
(his smoke pages a superset of the Apr 2024 window). Uses the module's own
fetcher at the standard pacing with anonymized headers. Results -> gate_results.json.
"""
import json
import sys
from datetime import date

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-nbc")

import requests

from nba.data import nbcsports_archive as nb

EV = "/home/hatch/workspace/beezy/nbcsports-evidence"
PROBES = [
    # (ref, gate cutoff, key window [start, end])
    (nb.PlayerRef("Kawhi Leonard", 9568, "kawhi-leonard"), date(2024, 12, 20),
     (date(2024, 12, 25), date(2025, 1, 4))),
    (nb.PlayerRef("Paolo Banchero", 11269, "paolo-banchero"), date(2024, 12, 26),
     (date(2024, 12, 31), date(2025, 1, 10))),
]

session = requests.Session()
results = {}
for ref, cutoff, (w0, w1) in PROBES:
    pull = nb.fetch_player_archive(session, ref, oldest_date=cutoff, delay=2.6, jitter=0.5)
    in_window = [r for r in pull["records"]
                 if w0 <= date.fromisoformat(r.published_date) <= w1]
    subject = [r for r in in_window if r.is_subject]
    results[ref.player] = {
        "nbc_id": ref.nbc_id, "slug": ref.slug, "requests": pull["requests"],
        "stopped": pull["stopped"], "records_fetched": len(pull["records"]),
        "window": [w0.isoformat(), w1.isoformat()],
        "window_items": len(in_window), "window_subject_items": len(subject),
        "subject_headlines": [{"date": r.published_date, "headline": r.headline}
                              for r in sorted(subject, key=lambda r: r.published_ts)],
        "gate_pass": len(subject) >= 1,
    }
    print(f"{ref.player}: requests={pull['requests']} stopped={pull['stopped']} "
          f"window_subject={len(subject)} pass={len(subject) >= 1}", flush=True)

with open(f"{EV}/gate_results.json", "w") as fh:
    json.dump(results, fh, indent=1)
print("GATE PROBES DONE", flush=True)
