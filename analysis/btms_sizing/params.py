from __future__ import annotations

import copy
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
DEFAULT = ROOT / "params" / "module.yaml"


def load(path: str | Path | None = None, **overrides) -> dict:
    """Load module.yaml. Overrides use dotted keys, e.g. load(**{"pad.k": 5.0})."""
    with open(path or DEFAULT) as fh:
        p = yaml.safe_load(fh)
    for key, val in overrides.items():
        set_path(p, key, val)
    return p


def set_path(p: dict, dotted: str, val) -> None:
    node = p
    *head, last = dotted.split(".")
    for k in head:
        node = node[k]
    node[last] = val


def variant(p: dict, **overrides) -> dict:
    q = copy.deepcopy(p)
    for key, val in overrides.items():
        set_path(q, key, val)
    return q
