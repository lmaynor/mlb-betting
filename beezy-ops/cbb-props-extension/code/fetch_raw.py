"""Fetch the sportsdataverse MBB release files this lane needs (player box, team box,
schedule) for 2021-22 .. 2026-27, same source/pin policy as beezy-ops/cbb/build_scripts/download_raw.py.
Usage: python fetch_raw.py <raw_dir>   (writes <raw_dir>/SHA256SUMS.txt; skips files already present)
"""
import hashlib, os, sys, urllib.request

UA = {"User-Agent": "Beezy Research (beezy.fyi; research@beezy.fyi)"}
BASE = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download"
SETS = [("espn_mens_college_basketball_player_boxscores", "player_box_{s}.parquet"),
        ("espn_mens_college_basketball_team_boxscores", "team_box_{s}.parquet"),
        ("espn_mens_college_basketball_schedules", "mbb_schedule_{s}.parquet")]


def main(raw):
    os.makedirs(raw, exist_ok=True)
    sums = []
    for s in range(2022, 2028):
        for tag, tpl in SETS:
            fn = tpl.format(s=s)
            dest = os.path.join(raw, fn)
            if not os.path.exists(dest):
                req = urllib.request.Request(f"{BASE}/{tag}/{fn}", headers=UA)
                with urllib.request.urlopen(req, timeout=300) as r, open(dest, "wb") as f:
                    f.write(r.read())
            h = hashlib.sha256(open(dest, "rb").read()).hexdigest()
            sums.append(f"{h}  {fn}")
            print(fn, os.path.getsize(dest), h[:12], flush=True)
    open(os.path.join(raw, "SHA256SUMS.txt"), "w").write("\n".join(sums) + "\n")


if __name__ == "__main__":
    main(sys.argv[1])
