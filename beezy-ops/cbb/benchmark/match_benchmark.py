"""Match Action Network closing lines to ESPN games.

Match key: game date (AN start_time converted to America/New_York) + team
location names, normalized. Neutral-site designation flips are allowed and
recorded (lines are re-expressed in ESPN home/away orientation).

Output: benchmark/an_matched.parquet + printed match-rate report.
"""
import os
import re

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")

ALIASES = {
    "connecticut": "uconn",
    "massachusetts": "umass",
    "mississippi": "ole miss",
    "pittsburgh": "pitt",
    "southern california": "usc",
    "central florida": "ucf",
    "brigham young": "byu",
    "texas christian": "tcu",
    "southern methodist": "smu",
    "virginia commonwealth": "vcu",
    "nevada las vegas": "unlv",
    "texas el paso": "utep",
    "texas san antonio": "utsa",
    "alabama birmingham": "uab",
    "north carolina state": "nc state",
    "louisiana state": "lsu",
    "st johns": "st john's",
    "saint johns": "st john's",
    "mt st marys": "mount st mary's",
    "miami fl": "miami",
    "miami florida": "miami",
    "pennsylvania": "penn",
    "long island": "liu",
    "texas a&m corpus christi": "texas a&m-corpus christi",
    "southeast missouri state": "southeast missouri",
    "southern illinois edwardsville": "siu edwardsville",
    "east tennessee state": "etsu",
    "middle tennessee state": "middle tennessee",
    "stephen f austin": "stephen f. austin",
    "sam houston state": "sam houston",
    "houston christian": "houston baptist",
    "utah tech": "dixie state",
    "queens": "queens university",
    "west georgia": "west georgia",
    "fdu": "fairleigh dickinson",
    "tennessee martin": "ut martin",
    "grambling state": "grambling",
    "seattle": "seattle u",
    "siue": "siu edwardsville",
    "north carolina wilmington": "uncw",
    "florida international": "fiu",
    "illinois chicago": "uic",
    "missouri kansas city": "kansas city",
    "umkc": "kansas city",
    "nebraska omaha": "omaha",
    "wisconsin milwaukee": "milwaukee",
    "wisconsin green bay": "green bay",
    "arkansas little rock": "little rock",
    "ualr": "little rock",
    "pennsylvania state": "penn state",
}


def norm(name):
    if not isinstance(name, str):
        return ""
    import unicodedata
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    s = s.lower().strip()
    s = re.sub(r"\([^)]*\)", " ", s)  # Miami (FL) -> miami
    s = s.replace("&", "and")
    s = re.sub(r"[.\-']", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = ALIASES.get(s, s)
    return s


def main():
    an = pd.read_parquet(os.path.join(HERE, "an_closes.parquet"))
    games = pd.read_parquet(os.path.join(DATA, "games.parquet"))
    games = games[games["completed"]].copy()
    games["nh"] = games["home_name"].map(norm)
    games["na"] = games["away_name"].map(norm)
    games["date"] = games["game_date"]

    an["start_ts"] = pd.to_datetime(an["start_time_utc"], utc=True, errors="coerce")
    an["date"] = an["start_ts"].dt.tz_convert("America/New_York").dt.date.astype(str)
    an["nh"] = an["home_name"].map(norm)
    an["na"] = an["away_name"].map(norm)

    gidx = {}
    for _, r in games.iterrows():
        gidx[(r["date"], r["nh"], r["na"])] = r["game_id"]
        gidx[(r["date"], r["na"], r["nh"])] = ("SWAP", r["game_id"])

    matched, unmatched = [], []
    for _, r in an.iterrows():
        key = (r["date"], r["nh"], r["na"])
        hit = gidx.get(key)
        if hit is None or (isinstance(r["nh"], float) or r["nh"] == ""):
            unmatched.append(r)
            continue
        swapped = isinstance(hit, tuple)
        gid = hit[1] if swapped else hit
        rec = r.to_dict()
        rec["game_id"] = gid
        rec["swapped"] = swapped
        if swapped:
            rec["ml_home"], rec["ml_away"] = r["ml_away"], r["ml_home"]
            if pd.notna(r["spread_home"]):
                rec["spread_home"] = -r["spread_home"]
            rec["spread_home_price"], rec["spread_away_price"] = \
                r["spread_away_price"], r["spread_home_price"]
        matched.append(rec)
    m = pd.DataFrame(matched)
    u = pd.DataFrame(unmatched)
    print(f"AN events: {len(an)} | matched: {len(m)} ({100*len(m)/max(len(an),1):.1f}%) | unmatched: {len(u)}")
    if len(m):
        gm = games.set_index("game_id")["season"]
        m["espn_season"] = m["game_id"].map(gm)
        print(m.groupby("espn_season").size())
        print("swapped:", int(m["swapped"].sum()))
        dup = m["game_id"].duplicated().sum()
        print("duplicate game_id matches:", int(dup))
        m = m.drop_duplicates("game_id", keep="first")
    if len(u):
        print("sample unmatched:", u[["date", "away_name", "home_name"]].head(15).to_dict("records"))
    m.to_parquet(os.path.join(HERE, "an_matched.parquet"), index=False)
    print("wrote an_matched.parquet:", len(m))


if __name__ == "__main__":
    main()
