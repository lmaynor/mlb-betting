import json, subprocess, sys

def search(query, per_page=10, fields=None):
    args = {"query": query, "perPage": per_page}
    if fields: args["fields"] = fields
    p = subprocess.run(["/opt/hatch/bin/github","call-read-tool","--name","search_code",
                        "--arguments-json", json.dumps(args)], capture_output=True, text=True)
    try:
        out = json.loads(p.stdout)
        res = json.loads(out["result"]["content"][0]["text"])
    except Exception as e:
        return {"error": str(e), "raw": (p.stdout or "")[:300], "stderr": (p.stderr or "")[:200]}
    items = [{"repo": i["repository"], "path": i["path"],
              "tm": [m.get("fragment","")[:160] for m in i.get("text_matches",[])][:2]} for i in res.get("items",[])]
    return {"total": res.get("total_count"), "items": items}

if __name__ == "__main__":
    q = sys.argv[1]; pp = int(sys.argv[2]) if len(sys.argv) > 2 else 10
    tm = len(sys.argv) > 3 and sys.argv[3] == "tm"
    r = search(q, pp, None if tm else ["repository","path"])
    print(json.dumps(r, indent=1)[:4000])
