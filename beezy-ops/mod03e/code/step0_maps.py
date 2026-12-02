"""Extract person/team maps from the shufinskiy matchups archives (read-only source).
Outputs: data/person_map.parquet (person_id, full_name, norm_name, position_mode),
         data/team_map.parquet (team_id, tricode)."""
import io, os, re, tarfile, unicodedata
import pandas as pd

RAW = os.path.expanduser("~/workspace/beezy/live-sniper-signals/nba/data/raw/shufinskiy")
OUT = os.path.expanduser("~/workspace/beezy/mod03e/data")
os.makedirs(OUT, exist_ok=True)

def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", " ").replace("'", "").replace("-", " ")
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s)
    return re.sub(r"\s+", " ", s).strip()

persons, teams, pos = {}, {}, {}
for yr in range(2017, 2026):
    for suf in ["", "_po"]:
        p = os.path.join(RAW, f"matchups_{yr}{suf}.tar.xz")
        if not os.path.exists(p):
            continue
        with tarfile.open(p) as tf:
            name = tf.getnames()[0]
            f = tf.extractfile(name)
            df = pd.read_csv(io.BytesIO(f.read()),
                             usecols=["team_id", "team_tricode", "person_id",
                                      "first_name", "family_name", "position",
                                      "matchups_person_id", "matchups_first_name",
                                      "matchups_family_name"])
        for tid, tri in df[["team_id", "team_tricode"]].drop_duplicates().itertuples(index=False):
            teams[int(tid)] = tri
        for pid, fn, ln in df[["person_id", "first_name", "family_name"]].drop_duplicates().itertuples(index=False):
            persons[int(pid)] = f"{fn} {ln}"
        for pid, fn, ln in df[["matchups_person_id", "matchups_first_name", "matchups_family_name"]].drop_duplicates().itertuples(index=False):
            persons.setdefault(int(pid), f"{fn} {ln}")
        pp = df.dropna(subset=["position"])
        for pid, pz in pp[["person_id", "position"]].itertuples(index=False):
            pos.setdefault(int(pid), {})
            pos[int(pid)][pz] = pos[int(pid)].get(pz, 0) + 1
        print("done", p, len(df))

pm = pd.DataFrame([{"person_id": k, "full_name": v, "norm_name": norm(v),
                    "position": (max(pos[k].items(), key=lambda kv: kv[1])[0] if k in pos else None)}
                   for k, v in persons.items()])
pm.to_parquet(os.path.join(OUT, "person_map.parquet"), index=False)
tm = pd.DataFrame([{"team_id": k, "tricode": v} for k, v in teams.items()])
tm.to_parquet(os.path.join(OUT, "team_map.parquet"), index=False)
print(pm.shape, tm.shape)
print("name collisions:", pm.duplicated("norm_name").sum())
print(pm[pm.duplicated("norm_name", keep=False)].sort_values("norm_name").head(20).to_string(index=False))
