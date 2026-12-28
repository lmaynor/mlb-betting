"""MOD-37 generator-side rung calibration for the nba-pra-pricing job.

Implements RUL-20261207 Set C (OPS-72): the OPS-50 cloud job applies
MOD-37's kept low/mid-band isotonic maps as it writes the family file.
Every written row carries the generator's raw rung probabilities
(p_raw, identical to strike_probs), the calibrated rung probabilities
(p_calibrated), and the stamp calibration_layer: "MOD-37". The high
band is NOT corrected (p_calibrated == p_raw exactly there).
Consumer-side application is rejected by design: this module is the
only place the maps are applied, and it refuses to run on a row that
already carries a calibration_layer (double-application guard).

The maps are the banked MOD-37 artifacts (mod-pra-refinement-2,
Step 2): per-band isotonic regressions pooled over the band's rungs,
fit causally on trailing 60 days of graded rung rows at monthly
refreshes (2026-02-01 / 2026-03-01 / 2026-04-01), applied correction
clamped to +/-0.12. The map in force for a slate date is the latest
refresh on or before that date; the 2026-04-01 map is terminal (it
remains in force for later slates until a future causal refit is
banked). Materialization + exactness proof against the lane's banked
graded output: beezy/mod37-generator-side/materialize_maps.py
(artifact reproduced the banked applied values on all 131,220
holdout rung rows at max abs diff 0.0).

Pure stdlib: the interpolation is linear over the exported knots,
input clipped to the knot range, which is exactly sklearn
IsotonicRegression.predict semantics with out_of_bounds="clip"
(verified 0.0 against sklearn 1.6.1 at materialization).

Post-write validation (validate_rows) fails the job if any row's
|p_calibrated - p_raw| exceeds 0.12 (+1e-12 tolerance), if any
high-band row differs from raw, or if the MOD-37 stamps are missing
or wrong.
"""
import bisect
import json
import os

BANDS = {"low": (9.5, 24.5), "mid": (29.5, 49.5), "high": (54.5, 94.5)}
KEPT_BANDS = ["low", "mid"]
REVERTED_BANDS = ["high"]
CLAMP = 0.12
VALIDATE_TOL = 1e-12
LAYER = "MOD-37"
MODEL_ID = "MOD-36"


def band_of(rung):
    for name, (lo, hi) in BANDS.items():
        if lo <= rung <= hi:
            return name
    raise ValueError(f"rung {rung} is in no band")


def _iso_predict(kx, ky, x):
    if x <= kx[0]:
        return ky[0]
    if x >= kx[-1]:
        return ky[-1]
    i = bisect.bisect_right(kx, x) - 1
    x0, x1 = kx[i], kx[i + 1]
    y0, y1 = ky[i], ky[i + 1]
    return y0 + (y1 - y0) / (x1 - x0) * (x - x0)


class Mod37Maps:
    def __init__(self, artifact):
        if artifact.get("artifact") != "mod37_rung_maps":
            raise ValueError("not a mod37_rung_maps artifact")
        if artifact.get("kept_bands") != KEPT_BANDS:
            raise ValueError("artifact kept_bands != ['low', 'mid']")
        if float(artifact.get("clamp", -1)) != CLAMP:
            raise ValueError("artifact clamp != 0.12")
        self.refreshes = sorted(artifact["refreshes"],
                                key=lambda e: e["serves_from"])

    @classmethod
    def load(cls, path):
        with open(path) as fh:
            return cls(json.load(fh))

    def for_date(self, date_str):
        chosen = None
        for entry in self.refreshes:
            if entry["serves_from"] <= date_str and (
                    entry["serves_until"] is None
                    or date_str < entry["serves_until"]):
                chosen = entry
        if chosen is None:
            raise ValueError(
                f"no MOD-37 map in force for date {date_str}")
        return chosen


def calibrate_row(row, maps):
    """Return a new row dict with MOD-37 applied to strike_probs.
    Raises if the row already carries a calibration_layer."""
    if row.get("calibration_layer") is not None:
        raise ValueError(
            "row already carries calibration_layer "
            f"{row.get('calibration_layer')!r}; refusing double "
            "application of MOD-37")
    strikes = row.get("strike_probs")
    if not strikes:
        raise ValueError("row has no strike_probs to calibrate")
    entry = maps.for_date(row["date"])
    p_raw = {}
    p_cal = {}
    for key, p in strikes.items():
        p = float(p)
        p_raw[key] = p
        band = band_of(float(key))
        if band in KEPT_BANDS:
            m = entry["maps"][band]
            v = _iso_predict(m["x_thresholds"], m["y_thresholds"], p)
            p_cal[key] = min(max(v, p - CLAMP), p + CLAMP)
        else:
            p_cal[key] = p
    out = dict(row)
    out["p_raw"] = p_raw
    out["p_calibrated"] = p_cal
    out["calibration_layer"] = LAYER
    out["model_id"] = MODEL_ID
    out["applied_bands"] = list(KEPT_BANDS)
    out["reverted_bands"] = list(REVERTED_BANDS)
    return out


def validate_rows(rows):
    """Post-write validator. Raises ValueError on the first violation;
    returns the row count when clean."""
    for row in rows:
        if row.get("calibration_layer") != LAYER:
            raise ValueError("row missing calibration_layer 'MOD-37'")
        if row.get("applied_bands") != KEPT_BANDS:
            raise ValueError("row applied_bands != ['low', 'mid']")
        if row.get("reverted_bands") != REVERTED_BANDS:
            raise ValueError("row reverted_bands != ['high']")
        p_raw, p_cal = row.get("p_raw"), row.get("p_calibrated")
        if p_raw is None or p_cal is None or set(p_raw) != set(p_cal):
            raise ValueError("row p_raw/p_calibrated missing or ragged")
        for key in p_raw:
            d = abs(p_cal[key] - p_raw[key])
            if d > CLAMP + VALIDATE_TOL:
                raise ValueError(
                    f"|p_calibrated - p_raw| = {d} > 0.12 at rung {key}")
            if band_of(float(key)) in REVERTED_BANDS and p_cal[key] != p_raw[key]:
                raise ValueError(
                    f"high-band rung {key} was corrected; must be exact")
    return len(rows)


def calibrate_rows(rows, maps):
    out = [calibrate_row(r, maps) for r in rows]
    validate_rows(out)
    return out


def calibrate_file(in_path, out_path, maps):
    rows = []
    with open(in_path) as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    out = calibrate_rows(rows, maps)
    tmp = f"{out_path}.mod37.tmp"
    with open(tmp, "w") as fh:
        for r in out:
            fh.write(json.dumps(r) + "\n")
    os.replace(tmp, out_path)
    return len(out)


def default_maps_path():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "mod37_rung_maps.json")


if __name__ == "__main__":
    import sys
    if len(sys.argv) not in (3, 4):
        print("usage: mod37_calibration.py <in.jsonl> <out.jsonl> "
              "[maps.json]")
        sys.exit(2)
    maps = Mod37Maps.load(sys.argv[3] if len(sys.argv) == 4
                          else default_maps_path())
    n = calibrate_file(sys.argv[1], sys.argv[2], maps)
    print(f"mod37: calibrated + validated {n} rows -> {sys.argv[2]}")
