"""Unit conversion for the GHG calculator.

All conversion factors live in data/unit_conversions.csv, with a source for each.
Each row gives one direction (from_unit -> to_unit). The reverse direction is added
automatically, and conversions can be chained (for example scf -> cubic metre -> ...).
"""
from __future__ import annotations

import csv
from collections import deque
from functools import lru_cache
from pathlib import Path

DATA_DIR = Path(__file__).parent / "data"

# Friendly spellings people type or paste. Everything is compared in lower case.
ALIASES = {
    "liter": "litre", "liters": "litre", "litres": "litre", "l": "litre",
    "gal": "gallon", "gallons": "gallon", "us gallon": "gallon",
    "m3": "cubic metre", "m³": "cubic metre", "cubic meter": "cubic metre",
    "cubic metres": "cubic metre", "cubic meters": "cubic metre",
    "cf": "scf", "cubic foot": "scf", "cubic feet": "scf",
    "short tons": "short ton", "us ton": "short ton",
    "tonnes": "tonne", "metric ton": "tonne", "metric tons": "tonne",
    "lbs": "lb", "pound": "lb", "pounds": "lb",
    "therms": "therm", "kilogram": "kg", "kilograms": "kg",
    "miles": "mile", "kilometre": "km", "kilometer": "km",
}


class UnitError(ValueError):
    """Raised when a unit is unknown or no conversion path exists."""


def norm(unit: str) -> str:
    u = (unit or "").strip().lower()
    return ALIASES.get(u, u)


@lru_cache(maxsize=4)
def _graph(path: str) -> dict:
    graph: dict[str, dict[str, float]] = {}
    with open(Path(path) / "unit_conversions.csv", newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            a, b = norm(row["from_unit"]), norm(row["to_unit"])
            m = float(row["multiplier"])
            graph.setdefault(a, {})[b] = m
            graph.setdefault(b, {})[a] = 1.0 / m
    return graph


def known_units(data_dir=None) -> list[str]:
    return sorted(_graph(str(data_dir or DATA_DIR)))


def factor(from_unit: str, to_unit: str, data_dir=None) -> float:
    """Multiplier that turns one `from_unit` into `to_unit`."""
    a, b = norm(from_unit), norm(to_unit)
    if a == b:
        return 1.0
    graph = _graph(str(data_dir or DATA_DIR))
    if a not in graph:
        raise UnitError(f"Unknown unit '{from_unit}'.")
    if b not in graph:
        raise UnitError(f"Unknown unit '{to_unit}'.")
    seen = {a: 1.0}
    queue = deque([a])
    while queue:
        cur = queue.popleft()
        for nxt, m in graph[cur].items():
            if nxt not in seen:
                seen[nxt] = seen[cur] * m
                if nxt == b:
                    return seen[nxt]
                queue.append(nxt)
    raise UnitError(f"Cannot convert '{from_unit}' to '{to_unit}'.")


def convert(amount: float, from_unit: str, to_unit: str, data_dir=None) -> float:
    return amount * factor(from_unit, to_unit, data_dir)


def can_convert(from_unit: str, to_unit: str, data_dir=None) -> bool:
    try:
        factor(from_unit, to_unit, data_dir)
        return True
    except UnitError:
        return False
