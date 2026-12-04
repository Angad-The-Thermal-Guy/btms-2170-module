"""Coolant properties. Uses CoolProp's incompressible MEG-50% (50/50 ethylene glycol-water)
when available; otherwise falls back to fixed 25 C values from the same source."""
from __future__ import annotations

from dataclasses import dataclass

try:
    import CoolProp.CoolProp as CP
except ImportError:  # pragma: no cover
    CP = None

FALLBACK_25C = dict(rho=1062.2, cp=3338.1, k=0.3922, mu=3.156e-3)


@dataclass(frozen=True)
class Fluid:
    rho: float   # kg/m3
    cp: float    # J/kg-K
    k: float     # W/m-K
    mu: float    # Pa-s

    @property
    def Pr(self) -> float:
        return self.mu * self.cp / self.k


def coolant(p: dict, T_C: float | None = None) -> Fluid:
    c = p["coolant"]
    T = (c["T_in_C"] if T_C is None else T_C) + 273.15
    if CP is None:
        return Fluid(**FALLBACK_25C)
    f, P = c["fluid"], c["p_abs_Pa"]
    return Fluid(rho=CP.PropsSI("D", "T", T, "P", P, f), cp=CP.PropsSI("C", "T", T, "P", P, f),
                 k=CP.PropsSI("L", "T", T, "P", P, f), mu=CP.PropsSI("V", "T", T, "P", P, f))
