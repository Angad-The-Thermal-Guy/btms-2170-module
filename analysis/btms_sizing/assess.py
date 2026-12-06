"""Higher-level assessments built on the network: hottest point including the cell interior,
the +/-50 % sensitivity study, the flow decomposition, the radiation estimate and validity flags.

Hottest point
-------------
The network gives each cell's can temperature at its contact strip (T_can). Inside the cell:
  ribbon-contact rows : T_hot = T_can + Q * R_core_2d   (2D strip-cooled conduction, conduction2d.py)
  rows with no ribbon : T_hot = T_can + Q / (4 pi k_r H) (heat leaves through a broad arc to two
                        neighbours, so the uniform-surface estimate is used)

Validity
--------
The model holds constant R_dc, constant properties and no side reactions. Above ~60 C (the usual
upper operating limit of NCA cells) none of that is true, so numbers above it are reported as
"> 60 C, outside the model" rather than as predictions.
"""
from __future__ import annotations

import copy
import math

import numpy as np

from . import conduction2d as c2
from .geometry import geom, contact_half_width
from .heat import cell_heat
from .hydraulics import channel, LPM
from .params import set_path
from . import thermal_network as tn

VALID_LIMIT_C = 60.0
SIGMA = 5.670374419e-8

_R2D_CACHE: dict = {}


def r2d(p: dict) -> dict:
    G = geom(p)
    a = contact_half_width(G.D / 2, p["pad"]["compression"] * G.pad_t)
    cell = c2.cell_from_params(p)
    key = (round(a, 9), cell)
    if key not in _R2D_CACHE:
        _R2D_CACHE[key] = c2.resistances(cell, a)
    return _R2D_CACHE[key]


def filler_of(p: dict) -> str:
    return p["interstitial"].get("filler", "air")


def hotspot(p: dict, C_rate: float, flow_Lpm: float | None = None, filler: str | None = None, h_basis: str = "fd") -> dict:
    filler = filler or filler_of(p)
    r = tn.solve(p, C_rate, flow_Lpm, filler=filler, h_basis=h_basis)
    Q = r["Q_cell_W"]
    R = r2d(p)
    cooled = [i for i, k in enumerate(r["ribbon_of_row"]) if k is not None]
    outer = [i for i, k in enumerate(r["ribbon_of_row"]) if k is None]
    T_core_cooled = max(r["T_can"][i].max() for i in cooled) + Q * R["R_core_2d"]
    T_surf_cooled = max(r["T_can"][i].max() for i in cooled) + Q * R["R_surf_2d"]
    T_core_outer = max(r["T_can"][i].max() for i in outer) + tn.core_rise(p, Q) if outer else -np.inf
    T_hot = max(T_core_cooled, T_core_outer)
    out = {"C_rate": C_rate, "filler": filler, "Q_cell_W": Q,
            "T_can_max": r["T_can_max"], "T_max_cooled": r["T_max_cooled"], "T_max_uncooled": r["T_max_uncooled"],
            "T_can_far_side_cooled": T_surf_cooled, "T_core_cooled_2d": T_core_cooled, "T_core_outer_1d": T_core_outer,
            "T_core_max_1d": r["T_core_max"], "T_hot": T_hot,
            "T_surface_max": max(r["T_can_max"], T_surf_cooled),
            "valid": T_hot <= VALID_LIMIT_C, "energy_balance_err": r["energy_balance_err"],
            "R_cf": r["contact"]["R_total"], "R_core_2d": R["R_core_2d"], "R_surf_2d": R["R_surf_2d"]}
    return {k: (float(v) if isinstance(v, (np.floating, float)) else (bool(v) if isinstance(v, np.bool_) else v)) for k, v in out.items()}


def fmt_T(T: float, digits: int = 1) -> str:
    return f"{T:.{digits}f} C" if T <= VALID_LIMIT_C else f"> 60 C (model invalid; {T:.0f} C as computed)"


# ----------------------------------------------------------------------------------------------
SENS_PARAMS = [
    # key, label, low factor, high factor (relative), note
    ("cell.R_dc_mOhm", "Cell DC resistance R_dc", 0.5, 1.5, "ASSUMED 20 mOhm"),
    ("cell.k_radial", "Jelly-roll k, through layers", 0.5, 1.5, "literature 0.2-1.0"),
    ("cell.k_axial", "Jelly-roll k, along layers", 0.5, 1.5, "literature 20-40"),
    ("pad.k", "Gap-pad conductivity", 0.5, 1.5, "datasheet class"),
    ("pad.compression", "Pad compression", 2 / 3, 4 / 3, "physical range 30-60 %"),
    ("coolant.flow_Lpm", "Coolant flow", 0.5, 1.5, "operating choice"),
    ("model.h_factor", "Convection coefficient h", 0.5, 1.5, "correlation"),
    ("interstitial.potting_k", "Potting conductivity", 0.5, 1.5, "product class"),
]


def get_path(p: dict, dotted: str, default=1.0):
    node = p
    for k in dotted.split("."):
        if k not in node:
            return default
        node = node[k]
    return node


def tornado(p: dict, C_rate: float, metric: str = "T_hot") -> dict:
    base = hotspot(p, C_rate)[metric]
    rows = []
    for key, label, lo, hi, note in SENS_PARAMS:
        v0 = get_path(p, key)
        out = {}
        for tag, f in (("low", lo), ("high", hi)):
            q = copy.deepcopy(p)
            q.setdefault("model", {})
            set_path(q, key, v0 * f)
            out[tag] = hotspot(q, C_rate)[metric]
        rows.append({"param": key, "label": label, "base_value": v0, "low_factor": lo, "high_factor": hi,
                     "T_low": out["low"], "T_high": out["high"], "swing_K": abs(out["high"] - out["low"]), "note": note})
    rows.sort(key=lambda r: -r["swing_K"])
    return {"C_rate": C_rate, "metric": metric, "base": base, "rows": rows}


def flow_decomposition(p: dict, C_rate: float, flows=(4.0, 8.0)) -> list[dict]:
    """Split the hottest ribbon-contact cell's temperature into its parts.
    In fully developed laminar flow Nu (hence h) does not depend on flow, so only the coolant
    bulk rise changes with flow."""
    out = []
    for q in flows:
        r = tn.solve(p, C_rate, q, filler=filler_of(p))
        Q = r["Q_cell_W"]
        cooled = [i for i, k in enumerate(r["ribbon_of_row"]) if k is not None]
        i, j = max(((i, int(np.argmax(r["T_can"][i]))) for i in cooled), key=lambda ij: r["T_can"][ij[0], ij[1]])
        k = r["ribbon_of_row"][i]
        T_in = p["coolant"]["T_in_C"]
        Tf = r["T_fluid"][k, j]
        Tcan = r["T_can"][i, j]
        R = r2d(p)
        ch = channel(p, q)
        out.append({"flow_Lpm": q, "h_W_m2K": ch.h_fd, "Re": ch.Re, "T_in": T_in, "coolant_rise": Tf - T_in,
                    "cell_to_coolant": Tcan - Tf, "cell_interior_2d": Q * R["R_core_2d"],
                    "T_hot_cooled": Tcan + Q * R["R_core_2d"],
                    "dp_Pa": ch.dp_channel, "pump_W": q * LPM * ch.dp_channel / p["coolant"]["pump_eff"]})
    return out


def radiation_gap(p: dict, T_hot_C: float, T_cold_C: float, eps: float = 0.8) -> dict:
    """Radiation between an uncooled outer cell and its two cooled neighbours across the 1 mm gap,
    compared with air conduction. Grey, diffuse; facing arcs of 60 deg on each neighbour; two
    close parallel surfaces, so eps_eff = eps / (2 - eps).  eps = 0.8  ASSUMED (bare/sleeved can)."""
    G = geom(p)
    Tm = 0.5 * (T_hot_C + T_cold_C) + 273.15
    eps_eff = eps / (2 - eps)
    h_rad = 4 * eps_eff * SIGMA * Tm**3
    A_face = 2 * (G.D / 2 * math.pi / 3) * G.H
    g_rad = h_rad * A_face
    g_air = tn.gap_conductance(p, "air")
    return {"eps": eps, "eps_eff": eps_eff, "T_mean_K": Tm, "h_rad": h_rad, "A_face_m2": A_face,
            "G_rad_W_K": g_rad, "G_air_W_K": g_air, "ratio": g_rad / g_air,
            "rise_reduction_factor": g_air / (g_air + g_rad)}
