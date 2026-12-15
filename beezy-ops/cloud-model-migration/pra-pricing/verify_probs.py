"""Compare a cloud-produced PRA family_probs file against the local
banked generation for the same date: identical row set on
(game_id, person_id), exact equality on every non-probability field
except computed_utc, and max abs diff on strike_probs, pra_cdf,
mean_pra, mean_pts, exp_minutes. Usage:
  verify_probs.py <date> <cloud.jsonl>
The local target is the desk's family_probs bank. Pure stdlib so the
check itself is memory-trivial.
"""
import json
import sys

LOCAL = ("/home/hatch/workspace/beezy/live-sniper-signals/nba/"
         "props_taker_desk/family_probs")
NUM_FIELDS = ("mean_pra", "mean_pts", "exp_minutes")
SKIP = {"computed_utc"}


def load(path):
    rows = {}
    with open(path) as fh:
        for line in fh:
            r = json.loads(line)
            rows[(r["game_id"], r["person_id"])] = r
    return rows


def main():
    date = sys.argv[1]
    local = load(f"{LOCAL}/probabilities_KXNBAPRA_{date}.jsonl")
    cloud = load(sys.argv[2])
    print(f"rows local/cloud: {len(local)} {len(cloud)}")
    assert len(local) == len(cloud), "row count differs"
    assert set(local) == set(cloud), "row keys differ"
    worst = {}
    exact_bad = []
    for k, lr in local.items():
        cr = cloud[k]
        for f, lv in lr.items():
            if f in SKIP:
                continue
            cv = cr.get(f)
            if f == "strike_probs":
                for s, p in lv.items():
                    d = abs(p - cv[s])
                    worst[f] = max(worst.get(f, 0.0), d)
            elif f == "pra_cdf":
                for a, b in zip(lv, cv):
                    worst[f] = max(worst.get(f, 0.0), abs(a - b))
            elif f in NUM_FIELDS:
                worst[f] = max(worst.get(f, 0.0), abs(lv - cv))
            elif lv != cv:
                exact_bad.append((k, f, lv, cv))
    print("max abs diff by field:", worst)
    print("exact-field mismatches:", exact_bad[:5],
          f"({len(exact_bad)} total)")
    # The verification standard (DESIGN.md section 4) is value-exact
    # PROBABILITIES: strike_probs and pra_cdf must be bit-identical,
    # and every non-numeric field must match exactly. Other numeric
    # diagnostics (exp_minutes, means) are reported above; a nonzero
    # there at float-noise scale is disclosed, not hidden.
    prob_bad = {k: worst[k] for k in ("strike_probs", "pra_cdf")
                if worst.get(k) not in (0.0, None)}
    ok = not prob_bad and not exact_bad
    print("VERDICT:", "VALUE-EXACT (probabilities)"
          if ok else f"DIFFERS: {prob_bad} {exact_bad[:3]}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
