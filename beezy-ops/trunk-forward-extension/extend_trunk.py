"""Trunk forward extension: append the 2026-27 rows built by
build_extension_data.py to the DUCK-02 player_game table and the
ENGINE-01 team_game table, then re-derive the ENGINE-01 trunk tables
(priors v2 snapshots + final, T1 game priors, T2 minutes mixture) by
running patched copies of the ORIGINAL stage scripts against a staged
tables directory.

Discipline:
  * Originals are backed up once into backup/ and never overwritten.
  * The stage copies differ from the originals only in: common.TABLES
    points at the staged directory, grading tails are cut (stage 1 and
    3), the stage-2 metrics dump is redirected, and a params dump is
    appended to stage 2. All fitting logic is byte-identical.
  * Every stage's output must reproduce the current tables' rows for
    all non-extension games (float tolerance 1e-6); only then are the
    staged tables installed over the live ones, all four at once.
  * receipts.json: only the player_game_repaired.parquet hash changes
    (the file legitimately grew); the other three DUCK-02 receipts are
    asserted unchanged. The frozen validator's check 0 and check 7c
    both pass on the result (7c inner-joins snapshots to this file).
  * Idempotent: extension games are stripped from the live tables and
    rebuilt from work/pg_ext.parquet + work/tg_ext.parquet on each run,
    so a top-up rerun (after build_extension_data.py) is safe.

Run with the build venv:  ~/.build1-venv/bin/python extend_trunk.py
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, "work")
STAGED = os.path.join(WORK, "staged_tables")
STAGE_DIR = os.path.join(WORK, "stages")
BACKUP = os.path.join(HERE, "backup")
B = os.path.expanduser("~/workspace/beezy")
DUCK02_PG = f"{B}/refit-program/duck02/player_game_repaired.parquet"
TABLES = f"{B}/engine-build/tables"
ENG_CODE = f"{B}/engine-build/code"
RECEIPTS = f"{B}/engine-build/receipts.json"
PY = os.path.expanduser("~/.build1-venv/bin/python")

ORIGINALS = {
    DUCK02_PG: "player_game_repaired.parquet",
    f"{TABLES}/team_game.parquet": "team_game.parquet",
    f"{TABLES}/t1_game_priors.parquet": "t1_game_priors.parquet",
    f"{TABLES}/t2_minutes_mixture.parquet": "t2_minutes_mixture.parquet",
    f"{TABLES}/priors_v2_snapshots.parquet": "priors_v2_snapshots.parquet",
    f"{TABLES}/priors_v2_final.parquet": "priors_v2_final.parquet",
    RECEIPTS: "receipts.json",
}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def align_dtypes(base, new):
    out = new.reindex(columns=base.columns)
    for c in base.columns:
        dt = base[c].dtype
        if dt == object:
            out[c] = out[c].astype(object)
        elif str(dt).startswith("datetime"):
            out[c] = pd.to_datetime(out[c])
        else:
            out[c] = out[c].astype(dt)
    return out


def compare(old, new, keys, label):
    """Assert rows for old games reproduce; return max float diff."""
    m = old.merge(new, on=keys, how="inner", suffixes=("_o", "_n"),
                  validate="one_to_one")
    assert len(m) == len(old), f"{label}: key match {len(m)} != {len(old)}"
    worst = 0.0
    for c in old.columns:
        if c in keys:
            continue
        co, cn = f"{c}_o", f"{c}_n"
        if co not in m.columns:
            continue
        a, b = m[co], m[cn]
        if pd.api.types.is_numeric_dtype(a) and \
                pd.api.types.is_numeric_dtype(b):
            d = (a.astype(float) - b.astype(float)).abs()
            d = d[~(a.isna() & b.isna())]
            if len(d):
                worst = max(worst, float(d.max()))
                bad = int((d > 1e-6).sum())
                assert bad == 0, f"{label}.{c}: {bad} rows differ > 1e-6"
        elif pd.api.types.is_datetime64_any_dtype(a):
            assert (a.fillna(pd.Timestamp("1900-01-01"))
                    == b.fillna(pd.Timestamp("1900-01-01"))).all(), \
                f"{label}.{c}: datetime mismatch"
        else:
            assert (a.fillna("__NA__").astype(str)
                    == b.fillna("__NA__").astype(str)).all(), \
                f"{label}.{c}: value mismatch"
    print(f"  {label}: {len(old)} old rows reproduced, max float diff "
          f"{worst:.3g}")
    return worst


def main():
    os.makedirs(WORK, exist_ok=True)
    os.makedirs(STAGED, exist_ok=True)
    os.makedirs(STAGE_DIR, exist_ok=True)
    os.makedirs(os.path.expanduser("~/workspace/tmp-engine"), exist_ok=True)

    # ---------------------------------------------------------- backups
    os.makedirs(BACKUP, exist_ok=True)
    for src, name in ORIGINALS.items():
        dst = os.path.join(BACKUP, name)
        if not os.path.exists(dst):
            shutil.copy2(src, dst)
            print(f"backed up {name}")
    # the other three DUCK-02 receipts must still verify against disk
    receipts = json.loads(open(RECEIPTS).read())
    for rel, want in receipts["inputs"].items():
        if rel.endswith("player_game_repaired.parquet"):
            continue
        got = sha256(os.path.join(B, rel))
        assert got == want, f"receipt drift on untouched input {rel}"

    # ------------------------------------------------- extension frames
    pg_ext = pd.read_parquet(os.path.join(WORK, "pg_ext.parquet"))
    tg_ext = pd.read_parquet(os.path.join(WORK, "tg_ext.parquet"))
    ext_games = set(int(g) for g in tg_ext["game_id"].unique())
    assert ext_games == set(int(g) for g in pg_ext["game_id"].unique())

    pg_cur = pd.read_parquet(DUCK02_PG)
    tg_cur = pd.read_parquet(f"{TABLES}/team_game.parquet")
    live_ext = set(int(g) for g in
                   tg_cur.loc[tg_cur["season"] == "2026-27", "game_id"])
    strip = ext_games | live_ext
    pg_base = pg_cur[~pg_cur["game_id"].isin(strip)].copy()
    tg_base = tg_cur[~tg_cur["game_id"].isin(strip)].copy()
    print(f"extension games: {len(ext_games)} (previously installed: "
          f"{len(live_ext)}); base pg {len(pg_base)}, base tg {len(tg_base)}")

    pg_new = pd.concat([pg_base, align_dtypes(pg_base, pg_ext)],
                       ignore_index=True)
    assert not pg_new.duplicated(["game_id", "person_id"]).any(), \
        "duplicate (game_id, person_id) in extended player_game table"
    tg_new = pd.concat([tg_base, align_dtypes(tg_base, tg_ext)],
                       ignore_index=True)
    pg_new.to_parquet(DUCK02_PG, index=False)
    tg_new.to_parquet(f"{TABLES}/team_game.parquet", index=False)
    print(f"appended: pg {len(pg_base)} -> {len(pg_new)}, "
          f"tg {len(tg_base)} -> {len(tg_new)}")

    # ------------------------------------------------------- receipts
    receipts["inputs"]["refit-program/duck02/player_game_repaired.parquet"] \
        = sha256(DUCK02_PG)
    tmp = RECEIPTS + ".tmp"
    with open(tmp, "w") as f:
        json.dump(receipts, f, indent=2)
    os.replace(tmp, RECEIPTS)
    print("receipts.json updated for player_game_repaired.parquet only")

    # ------------------------------------------------- staged stage runs
    shutil.copy2(f"{TABLES}/team_game.parquet",
                 os.path.join(STAGED, "team_game.parquet"))
    common = open(f"{ENG_CODE}/common.py").read()
    common = common.replace(
        'TABLES = os.path.join(ENG, "tables")',
        f'TABLES = r"{STAGED}"')
    assert STAGED in common
    open(os.path.join(STAGE_DIR, "common.py"), "w").write(common)

    def cut_at_comment(text, needle):
        lines = text.splitlines(keepends=True)
        for i, ln in enumerate(lines):
            if ln.lstrip().startswith("#") and needle in ln:
                return "".join(lines[:i])
        raise AssertionError(f"cut marker not found: {needle}")

    s1 = open(f"{ENG_CODE}/stage1_priors.py").read()
    s1 = cut_at_comment(s1, "grading on the holdout")
    open(os.path.join(STAGE_DIR, "stage1_priors.py"), "w").write(s1)

    s2 = open(f"{ENG_CODE}/stage2_t1.py").read()
    s2 = s2.replace('C.save_json(res, "t1_metrics.json")',
                    'print("metrics dump redirected in extension copy")')
    s2 += (
        "\nimport json as _j\n"
        "open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"
        " 't1_params.json'), 'w').write(_j.dumps({"
        "'hca': hca, 'sigma_global': sigma_global, 'sigma_tot': sigma_tot,"
        " 'sigma_pace': sigma_pace, 'p_2ot': p_2ot, 'c_ot': c_ot,"
        " 'chosen_halflife': str(chosen_final)}, indent=1))\n")
    open(os.path.join(STAGE_DIR, "stage2_t1.py"), "w").write(s2)

    s3 = open(f"{ENG_CODE}/stage3_t2.py").read()
    s3 = cut_at_comment(s3, "grading")
    open(os.path.join(STAGE_DIR, "stage3_t2.py"), "w").write(s3)

    for stage in ("stage1_priors.py", "stage2_t1.py", "stage3_t2.py"):
        print(f"running {stage} ...")
        r = subprocess.run([PY, os.path.join(STAGE_DIR, stage)],
                           capture_output=True, text=True, cwd=STAGE_DIR)
        tail = "\n".join((r.stdout + r.stderr).splitlines()[-6:])
        print(tail)
        assert r.returncode == 0, f"{stage} failed"

    params = json.loads(open(os.path.join(STAGE_DIR, "t1_params.json")).read())
    t1m = json.loads(open(f"{B}/engine-build/outputs/t1_metrics.json").read())
    for k in ("hca", "sigma_global", "sigma_tot"):
        assert abs(params[k] - t1m[k]) < 1e-9, f"T1 param {k} drifted"
    assert params["chosen_halflife"] == t1m["chosen_halflife"]
    print("T1 fit-window parameters reproduce t1_metrics.json exactly")

    # ------------------------------------------- verify, then install
    snap_old = pd.read_parquet(f"{TABLES}/priors_v2_snapshots.parquet")
    snap_new = pd.read_parquet(os.path.join(STAGED,
                                            "priors_v2_snapshots.parquet"))
    t1_old = pd.read_parquet(f"{TABLES}/t1_game_priors.parquet")
    t1_new = pd.read_parquet(os.path.join(STAGED, "t1_game_priors.parquet"))
    t2_old = pd.read_parquet(f"{TABLES}/t2_minutes_mixture.parquet")
    t2_new = pd.read_parquet(os.path.join(STAGED,
                                          "t2_minutes_mixture.parquet"))
    diffs = {}
    diffs["snapshots"] = compare(
        snap_old[~snap_old["game_id"].isin(strip)], snap_new,
        ["game_id", "person_id"], "priors_v2_snapshots")
    diffs["t1"] = compare(
        t1_old[~t1_old["game_id"].isin(strip)], t1_new,
        ["game_id", "team_id"], "t1_game_priors")
    diffs["t2"] = compare(
        t2_old[~t2_old["game_id"].isin(strip)], t2_new,
        ["game_id", "person_id"], "t2_minutes_mixture")
    assert int((t1_new["reject_reason"].notna()).sum()) == \
        int((t1_old["reject_reason"].notna()).sum()), "T1 rejects changed"
    assert int((t2_new["reject_reason"].notna()).sum()) == 0
    ext_counts = {
        "snapshots": int(snap_new["game_id"].isin(ext_games).sum()),
        "t1": int(t1_new["game_id"].isin(ext_games).sum()),
        "t2": int(t2_new["game_id"].isin(ext_games).sum()),
    }
    print("extension rows by table:", ext_counts)
    assert all(v > 0 for v in ext_counts.values())

    for name in ("priors_v2_snapshots.parquet", "priors_v2_final.parquet",
                 "t1_game_priors.parquet", "t2_minutes_mixture.parquet"):
        shutil.copy2(os.path.join(STAGED, name), os.path.join(TABLES, name))
    print("installed extended trunk tables")

    summary = {"ext_games": len(ext_games), "pg_rows_added": int(len(pg_ext)),
               "tg_rows_added": int(len(tg_ext)), "ext_rows": ext_counts,
               "max_old_row_diffs": diffs, "t1_params": params}
    with open(os.path.join(WORK, "extend_summary.json"), "w") as f:
        f.write(json.dumps(summary, indent=1, default=str))
    print(json.dumps(summary, indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
