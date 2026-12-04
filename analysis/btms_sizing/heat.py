"""Cell heat generation.

Bernardi (1985), simplified for a single cell at constant current:

    q = I^2 R  -  I T (dU_ocv/dT)        [W]   (I > 0 on discharge)

The first term (Joule + polarisation, lumped into a DC resistance) is always
positive. The second (reversible, entropic) term changes sign with SOC and
current direction; with dU/dT = 0 the estimate is the irreversible heat only,
which is the usual starting point for sizing a cooling system.
"""
from __future__ import annotations


def cell_current(p: dict, C_rate: float) -> float:
    return C_rate * p["cell"]["Q_Ah"]


def cell_heat(p: dict, C_rate: float, T_K: float = 298.15) -> float:
    I = cell_current(p, C_rate)
    R = p["cell"]["R_dc_mOhm"] * 1e-3
    dUdT = p["cell"]["dUdT_mV_K"] * 1e-3
    return I**2 * R - I * T_K * dUdT


def module_electrical(p: dict) -> dict:
    g, c = p["geometry"], p["cell"]
    n_p = g["cells_per_row"] * g["rows_per_brick"]
    V = g["N_series"] * c["V_nom"]
    Ah = n_p * c["Q_Ah"]
    return {"n_parallel": n_p, "n_series": g["N_series"], "n_cells": n_p * g["N_series"],
            "V_nom": V, "Ah": Ah, "kWh": V * Ah / 1000.0}
