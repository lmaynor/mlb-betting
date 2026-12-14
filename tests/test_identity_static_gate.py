"""Static CI gate: forbid fuzzy matching or string-distance imports/calls in mlb_core/identity/.

OPS-213 section 6, second half (Dec 14, 2026): the gate also scans the
CONSUMERS of the master resolver. A module that imports
mlb_core.identity may not reintroduce a raw string join on player or
team identity: no legacy matching machinery (the player_names matching
entry points, first-name compatibility scans), no alias or diminutive
tables defined outside the resolver, and no joins keyed or compared
on raw name spellings (raw "player" columns, raw_name values, pandas
merges on raw name columns). Joins in consumers go through the
resolver and compare canonical ids; exact matching on NORMALIZED
names (player_norm columns, norm_name output) is the sanctioned
tier-0 path and is not flagged.

Consumers are discovered by import, so a new consumer is scanned
automatically. Violations fail closed and are reported as
file:line: pattern: detail.

One allowlisted remainder, documented in
OPS-213-CUTOVER-2026-12-13.md: run_card._first_compatible and its use
inside run_card._api_player_matches serve the OPS-211 verify-on-hit
ParlayAPI description matcher (API descriptions vs card rows), a
different join that sits outside the OPS-213 parity gate. Any other
compat-scan or token-join comparison, in any consumer, fails.
"""
from __future__ import annotations

import ast
import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
IDENTITY_DIR = REPO_ROOT / "mlb_core" / "identity"

FORBIDDEN_MODULES = {
    "difflib",
    "levenshtein",
    "python_levenshtein",
    "rapidfuzz",
    "fuzzywuzzy",
    "thefuzz",
    "jaro",
    "jellyfish",
    "textdistance",
}

FORBIDDEN_CALLS = {
    "SequenceMatcher",
    "get_close_matches",
    "levenshtein",
    "jaro",
    "jaro_winkler",
    "jaro_distance",
    "jaro_winkler_similarity",
    "edit_distance",
    "damerau_levenshtein",
    "fuzz",
}


def _iter_identity_py_files() -> list[Path]:
    return sorted(IDENTITY_DIR.glob("*.py"))


def test_no_fuzzy_matching_imports_in_identity_package():
    py_files = _iter_identity_py_files()
    assert py_files, f"No Python files found in {IDENTITY_DIR}"

    for path in py_files:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0].lower()
                    assert top not in FORBIDDEN_MODULES, f"Forbidden fuzzy import {alias.name!r} in {path.name}"
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    top = node.module.split(".")[0].lower()
                    assert top not in FORBIDDEN_MODULES, f"Forbidden fuzzy import from {node.module!r} in {path.name}"


def test_no_string_distance_calls_in_resolver():
    resolver_path = IDENTITY_DIR / "resolver.py"
    source = resolver_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(resolver_path))

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                assert node.func.id not in FORBIDDEN_CALLS, f"Forbidden call {node.func.id!r} in resolver.py"
            elif isinstance(node.func, ast.Attribute):
                assert node.func.attr not in FORBIDDEN_CALLS, f"Forbidden call {node.func.attr!r} in resolver.py"


# ---------------------------------------------------------------------
# Consumer-side gate (OPS-213 section 6): no raw string joins outside
# the resolver.
# ---------------------------------------------------------------------

# Names that were the pre-OPS-213 local matching machinery. Importing
# any of them (from any module) reintroduces a local matcher.
LEGACY_MATCH_NAMES = {
    "_first_compatible",
    "first_compatible",
    "_first_compatible_ext",
    "first_compatible_ext",
    "PlayerResolver",
}

# Raw (un-normalized) name spellings. A subscript into one of these
# columns, or a bare raw_name/player_name value, is a raw spelling;
# player_norm / model_player_norm columns and canonical ids are the
# sanctioned join keys and are not in these sets.
RAW_NAME_COLUMNS = {"player", "player_name", "raw_name"}
RAW_NAME_IDENTS = {"raw_name", "player_name"}

ALIAS_NAME_TOKENS = ("alias", "diminutive", "nickname")

# (file name, pattern, enclosing function) -> why the hit is allowed.
# Every entry must name the governing decision; an unexplained hit
# fails the gate.
CONSUMER_ALLOWLIST = {
    ("run_card.py", "compat-function", "_first_compatible"):
        "OPS-211 ParlayAPI matcher remainder (OPS-213-CUTOVER-2026-12-13.md)",
    ("run_card.py", "compat-function", "_api_player_matches"):
        "OPS-211 ParlayAPI matcher remainder (OPS-213-CUTOVER-2026-12-13.md)",
    ("run_card.py", "name-token-join-compare", "_api_player_matches"):
        "OPS-211 ParlayAPI matcher remainder (OPS-213-CUTOVER-2026-12-13.md)",
}

KNOWN_CONSUMERS = {
    "beezy-ops/sog-book-channel/code/run_card.py",
    "beezy-ops/sog-book-channel/code/run_card_goalie.py",
    "beezy-ops/live-sniper-signals/nba/props_taker_desk/witness.py",
}


def _is_raw_name_expr(node: ast.AST) -> bool:
    """True for an expression that reads a raw name spelling."""
    if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant):
        return isinstance(node.slice.value, str) and node.slice.value in RAW_NAME_COLUMNS
    if isinstance(node, ast.Name):
        return node.id in RAW_NAME_IDENTS
    if isinstance(node, ast.Attribute):
        return node.attr in RAW_NAME_IDENTS
    return False


def _person_name_shaped(s: str) -> bool:
    """'jake guentzel' shape: 2+ alphabetic tokens, not a code table.

    Team-code tables (CODE_SYNONYMS, bestbook_query ALIASES) key on
    short all-uppercase tokens and are a separate, documented seam;
    a person-name key always carries a token that is not an
    all-uppercase code.
    """
    toks = s.split()
    if len(toks) < 2:
        return False
    if not all(t.replace(".", "").isalpha() for t in toks):
        return False
    return any(not t.isupper() for t in toks)


def _str_or_str_collection(node: ast.AST) -> bool:
    if isinstance(node, ast.Constant):
        return isinstance(node.value, str)
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        return all(
            isinstance(e, ast.Constant) and isinstance(e.value, str)
            for e in node.elts
        )
    return False


def scan_consumer_source(source: str, filename: str) -> list[tuple[int, str, str]]:
    """Return (line, pattern, detail) violations in one consumer file."""
    tree = ast.parse(source, filename=filename)
    violations: list[tuple[int, str, str]] = []

    def add(node: ast.AST, pattern: str, detail: str, func: str = "") -> None:
        if (Path(filename).name, pattern, func) in CONSUMER_ALLOWLIST:
            return
        violations.append((getattr(node, "lineno", 0), pattern, detail))

    def visit(node: ast.AST, func: str = "") -> None:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            func = node.name
            if "compatible" in node.name:
                add(node, "compat-function", f"def {node.name}", func)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0].lower() in FORBIDDEN_MODULES:
                    add(node, "fuzzy-import", alias.name, func)
                if alias.name.split(".")[-1] == "player_names":
                    add(node, "legacy-match-import",
                        f"wholesale import of {alias.name}", func)
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if module.split(".")[0].lower() in FORBIDDEN_MODULES:
                add(node, "fuzzy-import", module, func)
            for alias in node.names:
                if alias.name in LEGACY_MATCH_NAMES:
                    add(node, "legacy-match-import",
                        f"{module}.{alias.name}", func)
                elif module.split(".")[-1] == "player_names" and alias.name != "norm_name":
                    # player_names is the legacy matching module; the
                    # shared normalization primitive norm_name is the
                    # one sanctioned import from it.
                    add(node, "legacy-match-import",
                        f"{module}.{alias.name} (only norm_name may be imported)",
                        func)
        elif isinstance(node, ast.Dict):
            named = [
                (k, v) for k, v in zip(node.keys, node.values)
                if isinstance(k, ast.Constant) and isinstance(k.value, str)
                and _person_name_shaped(k.value)
            ]
            if len(named) >= 2 and all(_str_or_str_collection(v) for _, v in named):
                add(node, "alias-table",
                    f"{len(named)} person-name keys, e.g. {named[0][0].value!r}",
                    func)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            value = node.value
            if isinstance(value, ast.Dict) and len(value.keys) >= 3:
                target_name = ""
                for target in targets:
                    if isinstance(target, ast.Name):
                        target_name = target.id
                    elif isinstance(target, ast.Attribute):
                        target_name = target.attr
                if any(tok in target_name.lower() for tok in ALIAS_NAME_TOKENS):
                    pairs = [
                        (k, v) for k, v in zip(value.keys, value.values)
                        if isinstance(k, ast.Constant) and isinstance(k.value, str)
                        and k.value.islower()
                        and isinstance(v, ast.Constant) and isinstance(v.value, str)
                        and v.value.islower()
                    ]
                    if len(pairs) >= 3:
                        add(node, "alias-table-diminutive",
                            f"{target_name}: {len(pairs)} lowercase name pairs",
                            func)
        elif isinstance(node, ast.Subscript):
            if _is_raw_name_expr(node.slice):
                add(node, "raw-name-key", ast.dump(node.slice)[:60], func)
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Attribute) and node.func.attr == "get" \
                    and node.args and _is_raw_name_expr(node.args[0]):
                add(node, "raw-name-key",
                    ".get(" + ast.dump(node.args[0])[:50], func)
            if isinstance(node.func, ast.Attribute) and node.func.attr == "merge":
                for keyword in node.keywords:
                    if keyword.arg in ("on", "left_on", "right_on"):
                        cols: list = []
                        if isinstance(keyword.value, ast.Constant):
                            cols = [keyword.value.value]
                        elif isinstance(keyword.value, (ast.List, ast.Tuple)):
                            cols = [
                                e.value for e in keyword.value.elts
                                if isinstance(e, ast.Constant)
                            ]
                        bad = [c for c in cols if c in RAW_NAME_COLUMNS]
                        if bad:
                            add(node, "raw-name-merge", f"merge on={bad}", func)
            call_name = None
            if isinstance(node.func, ast.Name):
                call_name = node.func.id
            elif isinstance(node.func, ast.Attribute):
                call_name = node.func.attr
            if call_name and "compatible" in call_name:
                add(node, "compat-function", f"call {call_name}", func)
        elif isinstance(node, ast.Compare):
            sides = [node.left, *node.comparators]
            raw_sides = [s for s in sides if _is_raw_name_expr(s)]
            if any(isinstance(op, (ast.Eq, ast.NotEq)) for op in node.ops) \
                    and len(raw_sides) >= 2:
                add(node, "raw-name-equality",
                    " == ".join(ast.dump(r)[:30] for r in raw_sides), func)
            if any(isinstance(op, (ast.In, ast.NotIn)) for op in node.ops) \
                    and _is_raw_name_expr(node.left):
                add(node, "raw-name-membership", ast.dump(node.left)[:50], func)
            if any(isinstance(op, (ast.Eq, ast.NotEq)) for op in node.ops):
                for side in sides:
                    if isinstance(side, ast.Call) \
                            and isinstance(side.func, ast.Attribute) \
                            and side.func.attr == "join" \
                            and isinstance(side.func.value, ast.Constant) \
                            and isinstance(side.func.value.value, str):
                        add(node, "name-token-join-compare",
                            "' '.join(...) compared for equality", func)
        for child in ast.iter_child_nodes(node):
            visit(child, func)

    visit(tree)
    return violations


def find_identity_consumers() -> list[Path]:
    """Every repo module that imports mlb_core.identity.

    The identity package itself and the tests directory are excluded;
    discovery is by AST import, so a future consumer is scanned from
    the day it starts importing the resolver.
    """
    consumers: list[Path] = []
    skip_dirs = {".git", "__pycache__", "node_modules", ".venv", "venv"}
    for dirpath, dirnames, filenames in os.walk(REPO_ROOT):
        dirnames[:] = sorted(d for d in dirnames if d not in skip_dirs)
        for name in sorted(filenames):
            if not name.endswith(".py"):
                continue
            path = Path(dirpath) / name
            rel = path.relative_to(REPO_ROOT)
            if rel.parts[0] == "tests" or IDENTITY_DIR in path.parents:
                continue
            try:
                tree = ast.parse(
                    path.read_text(encoding="utf-8-sig"), filename=str(path)
                )
            except (SyntaxError, UnicodeDecodeError):
                # Not parseable by this interpreter, so it cannot be a
                # live consumer; the known-consumers test below keeps
                # discovery fail-closed where it matters.
                continue
            for node in ast.walk(tree):
                module = ""
                if isinstance(node, ast.ImportFrom):
                    module = node.module or ""
                elif isinstance(node, ast.Import):
                    module = ",".join(a.name for a in node.names)
                if "mlb_core.identity" in module:
                    consumers.append(path)
                    break
    return consumers


def test_consumer_discovery_finds_cutover_channels():
    found = {
        p.relative_to(REPO_ROOT).as_posix() for p in find_identity_consumers()
    }
    missing = KNOWN_CONSUMERS - found
    assert not missing, (
        "Static gate discovery failed closed: known identity consumers "
        f"not found by import scan: {sorted(missing)}"
    )


def test_no_raw_string_joins_in_identity_consumers():
    consumers = find_identity_consumers()
    assert consumers, "Static gate found no identity consumers; discovery is broken"

    failures: list[str] = []
    for path in consumers:
        rel = path.relative_to(REPO_ROOT).as_posix()
        for line, pattern, detail in scan_consumer_source(
            path.read_text(encoding="utf-8"), str(path)
        ):
            failures.append(f"{rel}:{line}: {pattern}: {detail}")
    assert not failures, (
        "Raw string joins on identity are forbidden outside "
        "mlb_core.identity (OPS-213 section 6). Resolve through the "
        "master resolver and join on canonical ids:\n" + "\n".join(failures)
    )


def test_consumer_gate_catches_a_planted_raw_join():
    planted = (
        "PANEL_ALIASES = {\n"
        "    'jacob guentzel': 'jake guentzel',\n"
        "    'james snuggerud': 'jimmy snuggerud',\n"
        "}\n"
        "def lookup(panel, row):\n"
        "    return panel.get(row['player'])\n"
    )
    patterns = {pattern for _, pattern, _ in scan_consumer_source(planted, "planted.py")}
    assert "alias-table" in patterns
    assert "raw-name-key" in patterns
