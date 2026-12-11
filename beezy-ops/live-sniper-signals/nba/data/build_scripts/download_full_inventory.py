#!/usr/bin/env python3
"""Download the FULL shufinskiy/nba_data NBA inventory: all seven
families (nbastatsv3, cdnnba, shotdetail, matchups, nbastats,
pbpstats, datanba), regular season + playoffs, every season in the
repo index (list_data.txt). WNBA-prefixed entries are excluded (out
of scope for the NBA lane; counted in the manifest for the record).

Archives stay as .tar.xz (extraction is selective: the training
window's core families are already extracted by the build). Every
archive is verified openable (tar listing) after download; a sample
archive per family gets a CSV row count. Results land in
raw/shufinskiy/inventory_manifest.json.
"""
import json
import subprocess
import tarfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = Path("/home/hatch/workspace/beezy/live-sniper-signals/nba/data")
RAW = BASE / "raw" / "shufinskiy"
UA = "Beezy Research (beezy.fyi; research@beezy.fyi)"
FAMILIES = ["nbastatsv3", "cdnnba", "shotdetail", "matchups",
            "nbastats", "pbpstats", "datanba"]


def parse_index():
    entries, wnba = {}, 0
    for line in (RAW / "list_data.txt").read_text().splitlines():
        if "=" not in line:
            continue
        name, url = line.split("=", 1)
        name = name.strip()
        if name.startswith("wnba_"):
            wnba += 1
            continue
        fam = name.split("_")[0]
        if fam in FAMILIES:
            entries[name] = url.strip()
    return entries, wnba


def fetch(item):
    name, url = item
    dest = RAW / f"{name}.tar.xz"
    if dest.exists() and dest.stat().st_size > 0:
        return name, "present", dest.stat().st_size
    r = subprocess.run(["curl", "-sS", "-L", "--max-time", "900",
                        "-A", UA, "-o", str(dest), url],
                       capture_output=True, text=True)
    if r.returncode != 0 or not dest.exists() or dest.stat().st_size == 0:
        return name, f"FAILED: {r.stderr.strip()[:120]}", 0
    return name, "downloaded", dest.stat().st_size


def verify(name):
    path = RAW / f"{name}.tar.xz"
    try:
        with tarfile.open(path, "r:xz") as tf:
            members = tf.getnames()
        return name, True, members
    except Exception as e:  # noqa: BLE001
        return name, False, str(e)[:120]


def main():
    entries, wnba_count = parse_index()
    print(f"NBA entries in index: {len(entries)}; WNBA excluded: {wnba_count}")
    results = {}
    with ThreadPoolExecutor(max_workers=4) as ex:
        for name, status, size in ex.map(fetch, sorted(entries.items())):
            results[name] = {"status": status, "bytes": size}
            print(f"{name}: {status} {size}", flush=True)
    manifest = {"families": {}, "wnba_entries_excluded": wnba_count,
                "total_archives": len(results)}
    # verify openability on every archive; row-count one sample/family
    sample_rows = {}
    fams_seen = set()
    for name in sorted(results):
        _, ok, info = verify(name)
        results[name]["openable"] = bool(ok)
        results[name]["members"] = info if ok else []
        results[name]["verify_error"] = None if ok else info
        fam = name.split("_")[0]
        fams_seen.add(fam)
    for fam in sorted(fams_seen):
        # sample: a mid-coverage regular-season archive of the family
        cands = [n for n in sorted(results)
                 if n.startswith(fam + "_") and "_po_" not in n]
        if not cands:
            continue
        sample = cands[len(cands) // 2]
        try:
            with tarfile.open(RAW / f"{sample}.tar.xz", "r:xz") as tf:
                member = tf.getnames()[0]
                f = tf.extractfile(member)
                n = sum(1 for _ in f) - 1
            sample_rows[fam] = {"sample_archive": sample, "csv_rows": n}
        except Exception as e:  # noqa: BLE001
            sample_rows[fam] = {"sample_archive": sample, "error": str(e)[:120]}
    for name, r in results.items():
        fam = name.split("_")[0]
        manifest["families"].setdefault(fam, {})[name] = r
    manifest["sample_row_counts"] = sample_rows
    manifest["total_bytes"] = sum(r["bytes"] for r in results.values())
    manifest["not_openable"] = [n for n, r in results.items()
                                if not r["openable"]]
    (RAW / "inventory_manifest.json").write_text(json.dumps(manifest, indent=1))
    print(f"total archives={len(results)} bytes={manifest['total_bytes']} "
          f"not_openable={manifest['not_openable']}")
    print(json.dumps(sample_rows, indent=1))


if __name__ == "__main__":
    main()
