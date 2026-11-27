"""OPS-20 (C): the structural odds-quarantine.

Modules designated MARKET-FREE below carry a contract: they compute ratings / statistics /
features from game data only and must never read book, market or exchange data. That contract
used to be procedural (a comment, a convention). This test makes it structural: it AST-scans
every designated module and fails the build if the module

  * imports an odds / market / exchange module (any import path segment or substring match), or
  * carries a non-docstring string literal that references an odds/market table, file or book
    (dict keys, SQL, file paths, column names -- the places data references actually live).

Docstrings are excluded from the string scan on purpose: several designated modules DECLARE
their market-freedom in prose ("no market-derived feature ... is used anywhere"), and prose
about the contract is not a data reference. The scan also cannot catch INDIRECT leakage (a
feed that infers starters from line movement, a shared feature table that grows an
implied-prob column upstream): the quarantine is a floor, not a guarantee (RUL-20261127c).

Designation honesty matters more than coverage: a module is listed ONLY if its contract is
genuinely market-free today. Considered and REJECTED (do not add without re-auditing):
  * ev.daily_projections -- the serving engine; blending against market consensus is its job.
  * nhl.props.negbin -- pure math itself, but it re-exports its p_over scalar from
    mlb.analysis.gen_preds, a general prediction runner outside the pure-stats contract.
  * mlb.analysis.gen_preds -- general prediction CLI with caller-supplied storage inputs.
  * nhl.props.saves_hardening -- imports nhl.props.market.blend_regression; market
    recalibration is part of its job by design.
  * nhl.props.bp_eval, nhl.props.eval_serving, nhl.props.study, nhl.props.paper_track --
    evaluation harnesses that join BettingPros market data by design.
  * nhl.xg.evaluate -- imports nhl.props.market.
  * nfl.props.kneel -- imports mlb_core.odds.props_residual.
  * nfl.props.residual -- a market-residual model; imports mlb_core.odds.
  * mlb_core.risk.calibration -- its pre-blend calibrators are fit against market
    probabilities; market-aware by design.
"""
from __future__ import annotations

import ast
import importlib.util
import re

# --------------------------------------------------------------------------------------
# THE DESIGNATION LIST -- the one obvious place. module -> its market-free contract.
# --------------------------------------------------------------------------------------
MARKET_FREE_MODULES: dict[str, str] = {
    "nhl.xg.aggregate": "shot-event aggregation for expected goals; box-score/shot data only",
    "nhl.xg.features": "xG feature construction from shot data only",
    "nhl.xg.model": "xG model fit/predict on shot features only",
    "nhl.xg.data": "loads NHL box-score masters (games/skaters/goalies/teams) only",
    "nhl.xg.build": "walk-forward xG table builder wiring the nhl.xg modules above",
    "nhl.props.countmodel": "walk-forward count-model fitting on caller-supplied game-data frames",
    "nhl.props.hierarchical": "NHL hierarchical prop model (incl. SavesMixture); stdlib/numpy/scipy only",
    "nhl.props.xgfeat": "feature tables for the trained NHL models; its docstring asserts no market-derived feature",
    "nhl.props.trained": "fits/serves the trained NHL count models from masters + xG tables",
    "nhl.props.live_features": "pre-game live feature builder (training feature code on placeholder rows)",
    "nba.props.dist": "distribution math for NBA props; numpy/scipy only",
    "nba.props.features": "NBA prop feature construction from game logs only",
    "nba.props.team_context": "NBA team context from game logs; stdlib/numpy only",
    "nba.props.hierarchical": "NBA hierarchical prop building blocks; docstring-declared pure/offline",
}

# Import paths are forbidden when any dotted segment is one of these, or the path contains
# any of these substrings (compound module names like odds_board / early_market).
FORBIDDEN_IMPORT_SEGMENTS = frozenset({
    "odds", "market", "markets", "book", "books", "exchange", "exchanges",
    "bettingpros", "kalshi", "novig", "prophetx", "sportsbook", "sportsbooks",
})
FORBIDDEN_IMPORT_SUBSTRINGS = (
    "odds_board", "early_market", "market_eval", "game_odds", "bettingpros",
    "kalshi", "novig", "prophetx",
)
# Non-docstring string literals referencing market tables/files/books.
FORBIDDEN_STRING_RE = re.compile(
    r"bettingpros|kalshi|novig|prophetx|pinnacle|draftkings|fanduel|betmgm|caesars"
    r"|game_odds|odds_board|book_fair|implied_prob|consensus",
    re.IGNORECASE,
)


def _docstring_node_ids(tree: ast.AST) -> set[int]:
    ids: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.body and isinstance(node.body[0], ast.Expr) and \
                    isinstance(node.body[0].value, ast.Constant) and \
                    isinstance(node.body[0].value.value, str):
                ids.add(id(node.body[0].value))
    return ids


def _import_paths(node: ast.AST, package: str) -> list[str]:
    """Absolute dotted paths an import node can pull in (ImportFrom aliases included: a
    `from pkg import market` imports the pkg.market submodule)."""
    out: list[str] = []
    if isinstance(node, ast.Import):
        out.extend(a.name for a in node.names)
    elif isinstance(node, ast.ImportFrom):
        base = node.module or ""
        if node.level:
            parts = package.split(".")[: len(package.split(".")) - node.level + 1] if package else []
            base = ".".join([p for p in parts if p] + ([base] if base else []))
        out.append(base)
        out.extend(f"{base}.{a.name}" for a in node.names if a.name != "*")
    return out


def _path_is_forbidden(path: str) -> bool:
    segs = path.split(".")
    return any(s in FORBIDDEN_IMPORT_SEGMENTS for s in segs) or \
        any(b in path for b in FORBIDDEN_IMPORT_SUBSTRINGS)


def scan_source(source: str, package: str = "") -> list[str]:
    """Violations in one module's source: forbidden imports + market string references."""
    tree = ast.parse(source)
    doc_ids = _docstring_node_ids(tree)
    violations: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            for path in _import_paths(node, package):
                if path and _path_is_forbidden(path):
                    violations.append(f"line {node.lineno}: forbidden import {path!r}")
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            if id(node) not in doc_ids and FORBIDDEN_STRING_RE.search(node.value):
                violations.append(f"line {node.lineno}: market reference in string {node.value[:60]!r}")
    return violations


def _module_source(module: str) -> str:
    spec = importlib.util.find_spec(module)
    assert spec is not None and spec.origin, f"designated module {module} not found"
    with open(spec.origin) as fh:
        return fh.read()


def test_designated_modules_are_market_free():
    failures = {}
    for module in MARKET_FREE_MODULES:
        violations = scan_source(_module_source(module), package=module.rpartition(".")[0])
        if violations:
            failures[module] = violations
    assert not failures, f"odds-quarantine violated: {failures}"


def test_designation_list_is_not_empty_and_every_entry_has_a_contract():
    assert len(MARKET_FREE_MODULES) >= 10
    assert all(isinstance(v, str) and len(v) > 20 for v in MARKET_FREE_MODULES.values())


def test_scanner_flags_an_odds_import():
    assert scan_source("import ev.odds_board\n")
    assert scan_source("from mlb_core.odds import props_residual\n")
    assert scan_source("from nhl.props import market\n")
    assert scan_source("from . import kalshi_map\n", package="ev")


def test_scanner_flags_a_market_table_string():
    assert scan_source('QUERY = "select * from game_odds where book = \'draftkings\'"\n')
    assert scan_source('BOOKS = {"pinnacle": 1}\n')


def test_scanner_allows_clean_code_and_contract_docstrings():
    clean = '"""No market-derived feature (line, price, consensus) is used anywhere."""\n' \
            "import numpy as np\nfrom nhl.props import countmodel\nX = 'shots_against'\n"
    assert scan_source(clean) == []
