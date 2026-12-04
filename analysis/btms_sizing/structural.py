"""Ribbon wall check under coolant pressure.

Each 0.4 mm side wall of the slot is a long plate strip of span b (the
unsupported height between internal supports), clamped along both long edges
and loaded by gauge pressure p. Classical small-deflection plate theory
(Roark, long rectangular plate, all edges fixed):

    sigma_max = p b^2 / (2 t^2)                  (bending stress at the clamped edge)
    w_max     = p b^4 / (384 D),   D = E t^3 / (12 (1 - nu^2))

Inverting the stress equation for an allowable stress gives the maximum span,
i.e. the web spacing a production multiport extrusion would need:

    b_max = t sqrt(2 sigma_allow / p)
"""
from __future__ import annotations

import math

from .geometry import geom


def wall_check(p: dict, span_m: float | None = None, safety_factor: float = 2.0) -> dict:
    G = geom(p)
    m = p["ribbon_material"]
    pg = p["coolant"]["design_pressure_bar"] * 1e5
    t = G.wall
    b = G.ch_h if span_m is None else span_m
    E = m["E_GPa"] * 1e9
    D = E * t**3 / (12 * (1 - m["nu"] ** 2))
    sigma = pg * b**2 / (2 * t**2)
    w = pg * b**4 / (384 * D)
    out = {"p_Pa": pg, "t_mm": t * 1e3, "span_mm": b * 1e3, "sigma_MPa": sigma / 1e6, "w_mm": w * 1e3,
           "w_over_t": w / t, "gap_mm": G.ch_w * 1e3}
    for temper in ("H14", "O"):
        allow = m[f"yield_MPa_{temper}"] * 1e6 / safety_factor
        out[f"b_max_mm_{temper}"] = t * math.sqrt(2 * allow / pg) * 1e3
        out[f"util_{temper}"] = sigma / allow
    return out
