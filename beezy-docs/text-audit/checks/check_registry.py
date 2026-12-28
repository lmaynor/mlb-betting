#!/usr/bin/env python3
"""REGISTRY check: WORKSTREAMS.md integrity. Inventory rows 85 and 88.

- A definition row is a table row whose first cell is a registry ID
  (PREFIX-NN, optional letter suffix). Definition IDs must be unique:
  numbers are never recycled.
- Every .md file path cited in a definition row must exist on disk.
  Resolution, in order: ~/ expansion; absolute path as-is, then relative
  to home; relative to the beezy root; relative to the workspace root;
  finally a basename match anywhere under the beezy root (rows often
  cite a bare filename whose file lives in a work subdirectory).
  Tokens that are templates, not literal paths (containing {, }, *, or
  date placeholders such as YYYY / MM-DD), are skipped and counted.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import BEEZY, WORKSPACE, HOME, result, print_result, read_lines

ROW_RX = re.compile(r'^\|\s*([A-Z]{2,6}-\d{2,}[a-z]?)\s*\|')
PATH_RX = re.compile(r'[~/\w.\-{}*,]+\.md')
SKIP_INDEX_DIRS = {'.git', 'node_modules', '__pycache__'}


def default_config():
    return {'registry': os.path.join(BEEZY, 'WORKSTREAMS.md'),
            'beezy': BEEZY, 'workspace': WORKSPACE}


def _is_template(tok):
    return any(c in tok for c in '{}*') or 'YYYY' in tok or 'MM-DD' in tok


def _basename_index(beezy):
    """Basename -> paths for every .md under beezy. This index uses its
    own walk (not the shared content-scan walk): existence is the claim,
    so the text-audit tree itself is included. Pruned: VCS/dependency
    dirs and the shared data/cache/retro patterns, except tape-layer
    (a cited report lives directly in it)."""
    from common import SKIP_DIR_RX
    idx = {}
    for dirpath, dirnames, filenames in os.walk(beezy):
        dirnames[:] = [d for d in dirnames
                       if d not in SKIP_INDEX_DIRS
                       and (d == 'tape-layer' or not SKIP_DIR_RX.search(d))]
        for fn in filenames:
            if fn.endswith('.md'):
                idx.setdefault(fn, []).append(os.path.join(dirpath, fn))
    return idx


def _in_sibling_repo(ws, tok):
    """Registry rows also cite artifacts of the beezy-ops repo, whose
    working copies live as ~/workspace/mlb-betting-* worktrees. A cited
    path (or its basename) at a worktree root or docs/ dir counts."""
    import glob as _glob
    base = os.path.basename(tok)
    for repo in _glob.glob(os.path.join(ws, 'mlb-betting-*')):
        if not os.path.isdir(repo):
            continue
        for cand in (os.path.join(repo, tok), os.path.join(repo, base),
                     os.path.join(repo, 'docs', base)):
            if os.path.exists(cand):
                return True
    return False


def run(config=None):
    cfg = config or default_config()
    registry, beezy, ws = cfg['registry'], cfg['beezy'], cfg['workspace']
    lines = read_lines(registry)
    violations, warnings = [], []
    ids = {}
    cited = []  # (lineno, token)
    for i, line in enumerate(lines, 1):
        m = ROW_RX.match(line)
        if not m:
            continue
        ids.setdefault(m.group(1), []).append(i)
        for tok in PATH_RX.findall(line):
            cited.append((i, tok.strip('`')))
    for rid, rows in sorted(ids.items()):
        if len(rows) > 1:
            violations.append((registry, rows[0],
                               f'duplicate registry ID {rid} defined on lines '
                               f'{rows}'))
    idx = _basename_index(beezy)
    templates = 0
    for lineno, tok in cited:
        if _is_template(tok):
            templates += 1
            continue
        cands = []
        if tok.startswith('~/'):
            cands.append(os.path.expanduser(tok))
        elif tok.startswith('/'):
            cands.append(tok)
            cands.append(os.path.join(HOME, tok.lstrip('/')))
        else:
            cands.append(os.path.join(beezy, tok))
            cands.append(os.path.join(ws, tok))
        if any(os.path.exists(c) for c in cands):
            continue
        if os.path.basename(tok) in idx:
            continue
        if _in_sibling_repo(ws, tok):
            continue
        violations.append((registry, lineno,
                           f'cited path does not exist on disk: {tok}'))
    res = result('registry', violations, warnings, 1)
    res['detail'] = (f"{len(ids)} definition rows, {len(cited)} cited .md "
                     f"paths, {templates} template token(s) skipped")
    return res


if __name__ == '__main__':
    r = run()
    print(r.get('detail', ''))
    sys.exit(print_result(r))
