import os, re, json, sys

ROOT = os.path.expanduser("~/workspace/clean-copy-review-wt/beezy-vip")
SKIP_DIRS = {"node_modules", ".next", "__tests__", "tests"}
PROP_RE = re.compile(r'\b(title|placeholder|aria-label|label|hint|caption|description|subtitle|emptyText|tooltip|heading|blurb|cta|helperText)\s*=\s*(?:\{\s*)?([\"\'])(.*?)\2')
JSX_TEXT_RE = re.compile(r'>\s*([A-Za-z][^<>{}\n]{2,120}?)\s*<')
STR_RE = re.compile(r'(?:toast|confirm|alert|setError|setMessage|message|notice)\w*\s*\(\s*([\"\'])(.*?)\1')

def surface_of(rel):
    p = rel.replace("\\", "/")
    if p.startswith("app/edge/") or p.startswith("app/dashboard/") and "cockpit" in p: return "edge-cockpit"
    if p.startswith("app/edge/"): return "edge-cockpit"
    if p.startswith("app/ev/"): return "ev-games"
    if p.startswith("app/tools/"): return "tools"
    if p.startswith("app/picks/") or p.startswith("app/results/") or p.startswith("app/analytics/"): return "tools"
    return "pages-shared"

out = {}
for dirpath, dirnames, filenames in os.walk(ROOT):
    dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
    for fn in filenames:
        if not (fn.endswith(".tsx") or fn.endswith(".ts")): continue
        full = os.path.join(dirpath, fn)
        rel = os.path.relpath(full, ROOT)
        if "/api/" in rel or rel.startswith("app/api/"): continue
        if ".test." in fn or ".spec." in fn: continue
        try: lines = open(full, encoding="utf-8").read().splitlines()
        except: continue
        surf = surface_of(rel)
        for i, line in enumerate(lines, 1):
            for m in PROP_RE.finditer(line):
                s = m.group(3).strip()
                if len(s) >= 2 and not s.startswith("http") and " " in s or m.group(1) in ("title","aria-label","placeholder"):
                    if len(s) >= 2 and not s.startswith("http"):
                        out.setdefault(surf, []).append({"f": rel, "l": i, "kind": m.group(1), "s": s, "ctx": line.strip()[:160]})
            for m in JSX_TEXT_RE.finditer(line):
                s = m.group(1).strip()
                if len(s) >= 3 and " " in s and not s.startswith("http"):
                    out.setdefault(surf, []).append({"f": rel, "l": i, "kind": "jsx-text", "s": s, "ctx": line.strip()[:160]})
            for m in STR_RE.finditer(line):
                s = m.group(2).strip()
                if len(s) >= 8 and " " in s:
                    out.setdefault(surf, []).append({"f": rel, "l": i, "kind": "toast/confirm", "s": s, "ctx": line.strip()[:160]})

# dedupe exact (f,l,s)
for surf in out:
    seen = set(); ded = []
    for e in out[surf]:
        k = (e["f"], e["l"], e["s"])
        if k in seen: continue
        seen.add(k); ded.append(e)
    out[surf] = sorted(ded, key=lambda e: (e["f"], e["l"]))

for surf, entries in out.items():
    path = os.path.expanduser(f"~/workspace/beezy/clean-copy-work/inventory-{surf}.json")
    json.dump(entries, open(path, "w"), indent=1)
    print(surf, len(entries))
print("TOTAL", sum(len(v) for v in out.values()))
