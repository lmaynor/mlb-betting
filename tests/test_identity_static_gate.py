"""Static CI gate: forbid fuzzy matching or string-distance imports/calls in mlb_core/identity/."""
from __future__ import annotations

import ast
from pathlib import Path

IDENTITY_DIR = Path(__file__).resolve().parent.parent / "mlb_core" / "identity"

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
