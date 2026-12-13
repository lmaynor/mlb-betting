"""
ev.sgp_market_blend -- market-implied SGP correlation blend table & lookup (OPS-134).

Provenance:
  * Table v1 (`ev/data/sgp_market_implied_v1.csv`) was mined in OPS-128 from the Dec 8 2026
    banked Kalshi RFQ tape.
  * The next tape refresh ships a new versioned CSV file with no code change required
    (pass `path` or update `DEFAULT_TABLE_PATH` / `TABLE_VERSION`).

Blend rule:
  * For each same-game pair whose family `(sport, leg_family, pair_type, scope)` has a
    usable market read, blend the derived copula rho with the market-implied rho:
        rho_blend = read.weight * read.rho_market + (1 - read.weight) * rho_derived
    where `read.weight` comes from `blend_weight_market` and `read.rho_market` comes
    from `rho_market_used`.

Exclusions:
  * Only rows with `n_market > 0` AND `excluded == 0` are loaded into the lookup table.
  * One row in v1 (`nba, NBA_PROP, points x pra, diff_player`) has `excluded == 1`
    (a known boundary artifact) and is excluded on load.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

TABLE_VERSION = "v1"
DEFAULT_TABLE_PATH = Path(__file__).resolve().parent / "data" / "sgp_market_implied_v1.csv"


@dataclass(frozen=True)
class MarketRead:
    sport: str
    leg_family: str
    pair_type: str
    scope: str
    n_market: int
    rho_market: float
    allowance_market: float
    weight: float


@lru_cache(maxsize=16)
def _load_market_table_cached(resolved_path: str) -> dict[tuple[str, str, str, str], MarketRead]:
    path = Path(resolved_path)
    if not path.is_file():
        raise FileNotFoundError(f"Market-implied SGP correlation table not found: {path}")
    table: dict[tuple[str, str, str, str], MarketRead] = {}
    with path.open("r", newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            n_market = int(row["n_market"])
            excluded = int(row["excluded"])
            if n_market <= 0 or excluded != 0:
                continue
            read = MarketRead(
                sport=row["sport"],
                leg_family=row["leg_family"],
                pair_type=row["pair_type"],
                scope=row["scope"],
                n_market=n_market,
                rho_market=float(row["rho_market_used"]),
                allowance_market=float(row["allowance_market"]),
                weight=float(row["blend_weight_market"]),
            )
            key = (read.sport, read.leg_family, read.pair_type, read.scope)
            table[key] = read
    return table


def load_market_table(path: str | Path | None = None) -> dict[tuple[str, str, str, str], MarketRead]:
    """Load usable market reads (`n_market > 0` and `excluded == 0`) from the CSV table."""
    target = DEFAULT_TABLE_PATH if path is None else Path(path)
    resolved = target.resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"Market-implied SGP correlation table not found: {resolved}")
    return _load_market_table_cached(str(resolved))


def family_key(sport: str, a, b, relation: str) -> tuple[str, str, str, str]:
    """Build the `(sport, leg_family, pair_type, scope)` lookup key for two duck-typed legs."""
    pair_type = " x ".join(sorted((a.stat, b.stat)))
    leg_family = f"{sport.upper()}_PROP" if (a.player_norm is not None or b.player_norm is not None) else "GAME_LINE"
    if relation == "same_player":
        scope = "same_player"
    elif a.player_norm is None and b.player_norm is None:
        scope = "no_player"
    else:
        scope = "diff_player"
    return (sport, leg_family, pair_type, scope)


def market_read_for(sport: str, a, b, relation: str, path: str | Path | None = None) -> MarketRead | None:
    """Return the `MarketRead` for `(sport, a, b, relation)`, or None if unmeasured/excluded."""
    return load_market_table(path).get(family_key(sport, a, b, relation))


def blend_rho(rho_derived: float, read: MarketRead) -> float:
    """Blend a derived correlation with a market-implied `MarketRead`."""
    return read.weight * read.rho_market + (1.0 - read.weight) * rho_derived
