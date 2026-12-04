"""Route-discovery probes, round 4: matching edge cases on the typeahead route."""
import time, json, os
import requests

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
HEADERS = {"User-Agent": UA}
OUT = os.path.expanduser("~/workspace/beezy/rotowire-fix-evidence")
URL = "https://www.rotowire.com/frontend/ajax/search-players.php"
s = requests.Session()

names = ["Luka Doncic", "P.J. Tucker", "Zzzqqq Nnnexist"]
results = []
for i, name in enumerate(names):
    if i:
        time.sleep(2.5)
    try:
        r = s.get(URL, params={"searchTerm": name, "sport": "NBA"}, headers=HEADERS, timeout=30)
        body = r.text or ""
        fname = "probe4_" + "_".join(name.lower().replace(".", "").split()) + ".json"
        path = os.path.join(OUT, fname)
        with open(path, "w", encoding="utf-8") as f:
            f.write(body)
        entry = {"name": name, "status": r.status_code, "bytes": len(body), "saved": path}
        try:
            payload = r.json()
            entry["success"] = payload.get("success")
            entry["players"] = [{"name": p.get("name"), "rotoPlayerID": p.get("rotoPlayerID"),
                                 "link": p.get("link")} for p in payload.get("players", [])]
        except Exception as e:
            entry["json_error"] = f"{type(e).__name__}: {e}"
        results.append(entry)
    except Exception as e:
        results.append({"name": name, "error": f"{type(e).__name__}: {e}"})
print(json.dumps(results, indent=1))
