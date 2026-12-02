"""Loads the country rule tables. Every rate the engines use comes from these YAML files."""
from functools import lru_cache
from pathlib import Path

import yaml

RULE_DIR = Path(__file__).resolve().parent.parent / "config" / "rules_2026"


@lru_cache(maxsize=None)
def load(country: str) -> dict:
    with open(RULE_DIR / f"{country.lower()}.yaml") as fh:
        return yaml.safe_load(fh)


def r2(x: float) -> float:
    """Round half up to 2 decimals (payroll convention)."""
    return float(int(x * 100 + (0.5 if x >= 0 else -0.5))) / 100
