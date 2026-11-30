"""Route-discovery probes, round 3: the typeahead endpoint found in nav.js.

GET /frontend/ajax/search-players.php?searchTerm=<name>&sport=NBA
"""
import time, json, os
import requests

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
HEADERS = {"User-Agent": UA}
OUT = os.path.expanduser("~/workspace/beezy/rotowire-fix-evidence")
URL = "https://www.rotowire.com/frontend/ajax/search-players.php"
s = requests.Session()

names = ["Joel Embiid", "Kawhi Leonard", "Paolo Banchero"]
results = []
for i, name in enumerate(names):
    if i:
        time.sleep(2.5)
    try:
        r = s.get(URL, params={"searchTerm": name, "sport": "NBA"}, headers=HEADERS, timeout=30)
        body = r.text or ""
        path = os.path.join(OUT, f"probe3_{name.split()[-1].lower()}.json")
        with open(path, "w", encoding="utf-8") as f:
            f.write(body)
        entry = {"name": name, "status": r.status_code, "bytes": len(body), "saved": path}
        try:
            payload = r.json()
            entry["json_keys"] = sorted(payload.keys()) if isinstance(payload, dict) else type(payload).__name__
            players = payload.get("players") if isinstance(payload, dict) else None
            if players is not None:
                entry["n_players"] = len(players)
                entry["players"] = players[:5]
        except Exception as e:
            entry["json_error"] = f"{type(e).__name__}: {e}"
            entry["body_head"] = body[:300]
        results.append(entry)
    except Exception as e:
        results.append({"name": name, "error": f"{type(e).__name__}: {e}"})
print(json.dumps(results, indent=1))
