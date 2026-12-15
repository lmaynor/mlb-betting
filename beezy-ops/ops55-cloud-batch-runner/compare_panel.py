"""Acceptance C (panel half): strict comparison of the OPS-55
panel-fold output against Tape Migration #4's golden tape output
(golden4_out_tape.jsonl). Bar (Stage-1 standard): every checkpoint
snapshot present, identical state keys, and max abs diff 0.0 on
every fair probability and state field.

Usage: compare_panel.py <cloud_panel_fold_tape.jsonl> <golden.jsonl>
"""
import json
import sys


def load(path):
    snaps = []
    with open(path) as f:
        for line in f:
            if line.strip():
                snaps.append(json.loads(line))
    return snaps


def walk(a, b, path, worst):
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            raise AssertionError(
                f"key mismatch at {path}: "
                f"{sorted(set(a) ^ set(b))[:5]}")
        for k in a:
            walk(a[k], b[k], f"{path}.{k}", worst)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            raise AssertionError(f"length mismatch at {path}")
        for i, (x, y) in enumerate(zip(a, b)):
            walk(x, y, f"{path}[{i}]", worst)
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)) \
            and not isinstance(a, bool) and not isinstance(b, bool):
        d = abs(float(a) - float(b))
        if d > worst[0]:
            worst[0] = d
            worst[1] = path
    else:
        if a != b:
            raise AssertionError(
                f"value mismatch at {path}: {a!r} != {b!r}")


def main():
    cloud = load(sys.argv[1])
    golden = load(sys.argv[2])
    print(f"snapshots cloud/golden: {len(cloud)} {len(golden)}")
    assert len(cloud) == len(golden), "snapshot count differs"
    worst = [0.0, ""]
    for i, (c, g) in enumerate(zip(cloud, golden)):
        walk(c, g, f"snapshot[{i}]", worst)
    print(f"max abs diff: {worst[0]} (at {worst[1]})")
    assert worst[0] == 0.0, "panel fold not bit-exact vs golden"
    print("PANEL REPLAY: PASS (max abs diff 0.0)")


if __name__ == "__main__":
    main()
