import json, subprocess, sys

def fetch(owner_repo, path):
    owner, repo = owner_repo.split('/')
    p = subprocess.run(["/opt/hatch/bin/github","call-read-tool","--name","get_file_contents",
                        "--arguments-json", json.dumps({"owner": owner, "repo": repo, "path": path})],
                       capture_output=True, text=True)
    try:
        out = json.loads(p.stdout)
        txt = out["result"]["content"][0]["text"]
        return txt
    except Exception as e:
        return f"ERROR {e}: {(p.stdout or '')[:200]} {(p.stderr or '')[:200]}"

if __name__ == "__main__":
    print(fetch(sys.argv[1], sys.argv[2])[:9000])
