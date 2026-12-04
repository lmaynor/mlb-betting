import json, pickle, sys
sys.path.insert(0, "/home/hatch/workspace/mlb-betting-rfq-taker")
from ev.kalshi_rfq_replay import load_combos, SPORT_PREFIXES

combos, _ = load_combos("/home/hatch/workspace/argon-evidence/combos_full.jsonl")

# non-sports check: any leg not starting with a sports prefix?
nonsports = {}
for c in combos:
    for tk, side in c["legs"]:
        if not tk.startswith(SPORT_PREFIXES):
            nonsports[tk.split("-")[0]] = nonsports.get(tk.split("-")[0], 0) + 1
print("non-sports leg series:", nonsports if nonsports else "NONE (pull was all-sports filtered)")

NBA_P = {"KXNBAPTS","KXNBAPTSPROT","KXNBAREB","KXNBAREBPROT","KXNBAAST","KXNBAASTPROT","KXNBA3PT","KXNBA3PTPROT","KXNBAPRA","KXNBASTL","KXNBABLK","KXNBA2D","KXNBA3D"}
NBA_G = {"KXNBAGAME","KXNBASPREAD","KXNBATOTAL","KXNBATEAMTOTAL"}
NHL_P = {"KXNHLGOAL","KXNHLPTS","KXNHLAST"}
NHL_G = {"KXNHLGAME","KXNHLSPREAD","KXNHLTOTAL"}
NFL_P = {"KXNFLTD","KXNFLTDPROT","KXNFLPASSYDS","KXNFLPASSYDSPROT","KXNFLPASSTDS","KXNFLPASSTDSPROT","KXNFLRECYDS","KXNFLRECYDSPROT","KXNFLREC","KXNFLRECPROT","KXNFLRSHYDS","KXNFLRSHYDSPROT","KXNFLRSHATT","KXNFLRRYDS","KXNFLPASSCOMP","KXNFLPASSATT","KXNFLPASSINT"}
NFL_G = {"KXNFLGAME","KXNFLSPREAD","KXNFLTOTAL","KXNFLTEAMTOTAL"}
BASE = NBA_P|NBA_G|NHL_P|NHL_G|NFL_P|NFL_G

def count(covered, days=("2026-10-24","2026-10-25")):
    n=0
    for c in combos:
        if c["close_time"][:10] not in days: continue
        legs=c["legs"]
        if not (2<=len(legs)<=4): continue
        if all(tk.split("-")[0] in covered for tk,_ in legs): n+=1
    return n

print("v1 full set:", count(BASE))
print("v2 minus 2D/3D:", count(BASE-{"KXNBA2D","KXNBA3D"}))
print("v3 minus TEAMTOTALs:", count(BASE-{"KXNBATEAMTOTAL","KXNFLTEAMTOTAL"}))
print("v4 minus PASSINT:", count(BASE-{"KXNFLPASSINT"}))
print("v5 minus 2D/3D+TEAMTOTAL:", count(BASE-{"KXNBA2D","KXNBA3D","KXNBATEAMTOTAL","KXNFLTEAMTOTAL"}))
print("v6 v5 minus PASSINT:", count(BASE-{"KXNBA2D","KXNBA3D","KXNBATEAMTOTAL","KXNFLTEAMTOTAL","KXNFLPASSINT"}))
print("v7 v1 plus FIRSTTD/FIRSTGOAL/RACE:", count(BASE|{"KXNFLFIRSTTD","KXNFLFIRSTTDTEAM","KXNFLTEAMFIRSTTD","KXNHLFIRSTGOAL","KXNBARACE"}))
print("target: 2085")

# pkl semantics + coverage
with open("/home/hatch/workspace/argon-evidence/all_leg_results.pkl","rb") as f:
    res = pickle.load(f)
print("\npkl legs:", len(res), "value distribution:", {v: list(res.values()).count(v) for v in set(res.values())})
# semantics: leg in a YES combo with side yes -> market result yes
agree=dis=0; checked=0
for c in combos[:40000]:
    if c["result"]!="yes": continue
    for tk, side in c["legs"]:
        if tk in res:
            checked+=1
            yes_won = (res[tk]==1)
            if (side=="yes") == yes_won: agree+=1
            else: dis+=1
print(f"pkl semantics check on yes-combos: checked={checked} agree={agree} disagree={dis} (agree => 1 means YES side won)")
# family coverage of pkl
from collections import Counter
pk_fam = Counter(tk.split("-")[0] for tk in res)
print("pkl series coverage (top 25):", pk_fam.most_common(25))
for probe in ("KXNBA1Q","KXNBA1QTOTAL","KXNCAAFGAME","KXNCAAFSPREAD","KXNFL1H","KXUCLGAME","KXMLBGAME"):
    print(f"  pkl has {probe}: {pk_fam.get(probe,0)}")
