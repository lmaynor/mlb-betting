#!/usr/bin/env python3
# Reads PR JSON from a local prs.json produced by: gh pr list --repo lmaynor/mlb-betting --state all --limit 2000 --json number,headRefName,state,mergedAt,headRefOid,baseRefName
"""C6 branch disposition classifier. Read-only: only git read commands.
Usage: classify.py <branches.txt> <out.json>
Compares each origin/<branch> to origin/main (M) and the docs branch (D)."""
import json, subprocess, sys, collections

REPO = "/Users/lmaynor/mlb-betting/.claude/worktrees/agent-aebcded58343a133b"
M = "origin/main"
D = "origin/beezy-ops/reference-docs-2026-12-27"


def git(*args, inp=None):
    r = subprocess.run(["git", "-C", REPO] + list(args), input=inp,
                       capture_output=True, text=True, errors="replace")
    return r.stdout, r.returncode


def lines(s):
    return [x for x in s.split("\n") if x]


def patch_ids_of_log(rev_args):
    """map patch-id -> list of commit shas, for non-merge commits in rev_args."""
    log, _ = git("log", "--no-merges", "-p", "--format=commit %H", *rev_args)
    # git patch-id wants diff text with 'commit <sha>' lines (as git log -p output)
    out = subprocess.run(["git", "-C", REPO, "patch-id", "--stable"], input=log,
                         capture_output=True, text=True, errors="replace").stdout
    m = collections.defaultdict(list)
    for ln in lines(out):
        pid, c = ln.split()[:2]
        m[pid].append(c)
    return m


# ---- global indexes on main and docs
main_commits = set(lines(git("rev-list", M)[0]))
docs_commits = set(lines(git("rev-list", D)[0]))
trees_docs = {}
for ln in lines(git("log", "--format=%T %H", D)[0]):
    t, c = ln.split()
    trees_docs.setdefault(t, c)
trees_main = {}
for ln in lines(git("log", "--format=%T %H", M)[0]):
    t, c = ln.split()
    trees_main.setdefault(t, c)

pid_docs = patch_ids_of_log([D])
pid_main = patch_ids_of_log([M])

# (path, blob) pairs that ever existed in docs lineage, plus main-only set
pb_docs = set()
pb_main = set()
raw, _ = git("log", "--raw", "--no-abbrev", "--no-renames", "--format=%H", D)
cur = None
for ln in raw.split("\n"):
    if not ln:
        continue
    if ln.startswith(":"):
        meta, path = ln.split("\t", 1)
        f = meta.split()
        newsha = f[3]
        pb_docs.add((path, newsha))
    # commit header lines ignored
raw, _ = git("log", "--raw", "--no-abbrev", "--no-renames", "--format=%H", M)
for ln in raw.split("\n"):
    if ln.startswith(":"):
        meta, path = ln.split("\t", 1)
        pb_main.add((path, meta.split()[3]))

# ---- PR index
prs = json.load(open("/private/tmp/claude-501/s/863724688725/scratchpad/c6/prs.json"))
pr_by_head = collections.defaultdict(list)
for p in prs:
    pr_by_head[p["headRefName"]].append(p)

ZERO = "0" * 40


def tip_blob_at(rev, path):
    o, rc = git("rev-parse", "-q", "--verify", f"{rev}:{path}")
    return o.strip() if rc == 0 else None


def classify(b):
    ref = "origin/" + b
    tip = git("rev-parse", ref)[0].strip()
    r = {"branch": b, "tip": tip}
    mb = git("merge-base", M, ref)[0].strip()
    r["merge_base"] = mb
    r["ahead_main"] = int(git("rev-list", "--count", f"{M}..{ref}")[0])
    r["behind_main"] = int(git("rev-list", "--count", f"{ref}..{M}")[0])
    r["ahead_docs"] = int(git("rev-list", "--count", f"{D}..{ref}")[0])
    r["ancestor_main"] = r["ahead_main"] == 0
    r["ancestor_docs"] = r["ahead_docs"] == 0
    r["tip_date"] = git("log", "-1", "--format=%cs", ref)[0].strip()
    r["tip_subject"] = git("log", "-1", "--format=%s", ref)[0].strip()[:90]
    # PR evidence
    prl = pr_by_head.get(b, [])
    r["prs"] = [{"n": p["number"], "state": p["state"], "base": p["baseRefName"],
                 "head_eq_tip": p["headRefOid"] == tip,
                 "merged_at": (p["mergedAt"] or "")[:10]} for p in prl]
    # tree match
    tree = git("rev-parse", f"{ref}^{{tree}}")[0].strip()
    r["tree"] = tree
    r["tree_match_main"] = trees_main.get(tree)
    r["tree_match_docs"] = trees_docs.get(tree)
    # changed files vs merge-base (branch's own work)
    ns, _ = git("diff", "--name-status", "--no-renames", mb, tip)
    changes = []
    for ln in lines(ns):
        st, path = ln.split("\t", 1)
        changes.append((st[0], path))
    r["files_changed"] = len(changes)
    # commit-level patch ids
    own = [] if r["ancestor_main"] else lines(git("rev-list", "--no-merges", f"{M}..{ref}")[0])
    r["own_commits"] = len(own)
    plog = patch_ids_of_log([f"{M}..{ref}"]) if own else {}
    pid2c = {}
    for pid, cs in plog.items():
        for c in cs:
            pid2c[c] = pid
    unmatched_commits = []
    matched_commits = 0
    for c in own:
        pid = pid2c.get(c)
        if pid is not None and pid in pid_docs:
            matched_commits += 1
        elif pid is None:
            # empty diff commit
            matched_commits += 1
        else:
            unmatched_commits.append(c)
    r["commits_patchid_on_docs"] = matched_commits
    r["commits_patchid_missing"] = unmatched_commits
    # cumulative patch id (squash merge)
    if not r["ancestor_main"]:
        diff, _ = git("diff", "--binary", mb, tip)
        out = subprocess.run(["git", "-C", REPO, "patch-id", "--stable"], input="commit x\n" + diff if False else diff,
                             capture_output=True, text=True, errors="replace").stdout
        pid = out.split()[0] if out.strip() else None
        r["cum_patchid"] = pid
        r["cum_patchid_main"] = pid_main.get(pid, [None])[0] if pid else None
        r["cum_patchid_docs"] = pid_docs.get(pid, [None])[0] if pid else None
    # per-file content reachability
    per = {"identical_at_docs_tip": 0, "same_path_blob_in_docs_history": 0,
           "deleted_and_absent_at_docs": 0, "unique": []}
    for st, path in changes:
        if st == "D":
            if tip_blob_at(D, path) is None:
                per["deleted_and_absent_at_docs"] += 1
            else:
                per["unique"].append([st, path, "deletion-not-on-docs"])
            continue
        tb = tip_blob_at(ref, path)
        if tb == tip_blob_at(D, path):
            per["identical_at_docs_tip"] += 1
        elif (path, tb) in pb_docs:
            per["same_path_blob_in_docs_history"] += 1
        else:
            per["unique"].append([st, path, "blob-not-in-docs-history"])
    r["per_file"] = {k: (v if k != "unique" else v) for k, v in per.items()}
    r["unique_files"] = per["unique"]

    # classification (first rule that holds; record all rule hits)
    hits = []
    if r["ancestor_main"]:
        hits.append("R1-ancestor-of-main")
    elif r["ancestor_docs"]:
        hits.append("R1b-ancestor-of-docs")
    if not r["ancestor_main"]:
        if r["tree_match_main"]:
            hits.append("R2-tree-identical-to-main-commit")
        elif r["tree_match_docs"]:
            hits.append("R2b-tree-identical-to-docs-commit")
        if r["own_commits"] and not unmatched_commits:
            hits.append("R3-all-commit-patchids-on-docs")
        if r.get("cum_patchid_main"):
            hits.append("R4-cumulative-patchid-equals-main-commit")
        elif r.get("cum_patchid_docs"):
            hits.append("R4b-cumulative-patchid-equals-docs-commit")
        if not r["unique_files"]:
            hits.append("R5-every-changed-file-blob-reachable-in-docs-history")
    r["rule_hits"] = hits
    r["classification"] = "delete-safe" if hits else "unique-work"
    return r


if __name__ == "__main__":
    brs = [x.strip() for x in open(sys.argv[1]) if x.strip()]
    res = [classify(b) for b in brs]
    json.dump({"main": git("rev-parse", M)[0].strip(), "docs": git("rev-parse", D)[0].strip(),
               "results": res}, open(sys.argv[2], "w"), indent=1)
    print(len(res), collections.Counter(r["classification"] for r in res))
