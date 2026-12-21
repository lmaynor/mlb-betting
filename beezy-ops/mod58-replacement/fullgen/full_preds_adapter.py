#!/usr/bin/env python3
"""Format-only adapter: full_preds.csv (game_id,sequence,p_full) ->
full_preds.jsonl ({game_id, event_index, p_full}) for fit_dev.py --full-preds.

Permitted by Astra ruling 2026-12-21 section 5 / Amendment 1 section 3: the
existing fit_dev loader keys predictions by (game_id, event_index) in JSONL,
while the canonical generator output keys by (game_id, sequence) in CSV. This
adapter translates ONLY the key representation (via the generator's
manifest_keys.csv) and the serialization format. It does not alter
probabilities (binary64 values round-trip exactly through repr), outcomes,
selection, calibration, or scoring. It validates the one-to-one key mapping
and fails on any discrepancy.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path


def main(argv: list[str]) -> int:
    full_csv, keys_csv, out_path = Path(argv[0]), Path(argv[1]), Path(argv[2])

    key_map: dict[tuple[str, int], int] = {}
    seq_seen: dict[tuple[str, int], int] = {}
    with open(keys_csv, newline="") as f:
        for row in csv.DictReader(f):
            gid, ei, seq = row["game_id"], int(row["event_index"]), int(row["sequence"])
            if (gid, seq) in seq_seen:
                print(f"FAIL: duplicate (game_id, sequence) in manifest keys: {gid} {seq}")
                return 2
            seq_seen[(gid, seq)] = ei
            key_map[(gid, seq)] = ei

    rows = []
    with open(full_csv, newline="") as f:
        rdr = csv.reader(f)
        header = next(rdr)
        if header != ["game_id", "sequence", "p_full"]:
            print(f"FAIL: unexpected full_preds header {header}")
            return 2
        for line in rdr:
            if not line:
                continue
            gid, seq_s, p_s = line
            seq = int(seq_s)
            if (gid, seq) not in key_map:
                print(f"FAIL: prediction key not in manifest: {gid} {seq}")
                return 2
            p = float(p_s)
            if not (0.0 <= p <= 1.0) or p != p:
                print(f"FAIL: invalid p_full {p_s} for {gid} {seq}")
                return 2
            rows.append({"game_id": gid, "event_index": key_map[(gid, seq)], "p_full": p})

    if len(rows) != len(key_map):
        print(f"FAIL: {len(rows)} predictions vs {len(key_map)} manifest keys")
        return 2
    with open(out_path, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print(f"ADAPTER OK rows={len(rows)} -> {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
