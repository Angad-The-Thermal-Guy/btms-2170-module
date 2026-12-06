"""2D conduction inside one cell, cooled only through its contact strip.

Why this exists
---------------
The network treats the cell as a node whose surface is at one temperature, and adds a
centre rise  dT = Q / (4 pi k_r H)  that assumes the WHOLE can surface is cooled evenly.
In this module the can touches the pad along a strip only 2a wide (4.3 % of the
circumference in V1, 5.2 % in V2), so heat from the far side has to travel round the
can and the outer windings first. This solver measures that extra (constriction) rise.

Model
-----
Cross-section of one cell (per unit length, so 2D in r-theta), finite volumes:

    jelly roll  0 <= r <= r_j        orthotropic: k_r (through the layers), k_theta (along them)
    can         r_j <= r <= R        isotropic steel, k_can
    source      q''' = Q / (pi r_j^2 H) in the jelly roll
    boundary    r = R, |theta| <= theta_c = a / R :  T = 0  (the strip, i.e. the network's can node)
                elsewhere on r = R                  :  adiabatic (air gap; conservative for V2)

Linear in Q, so the result is reported as resistances [K/W] from the strip to the
hottest point inside (R_core_2d) and to the hottest point on the can surface (R_surf_2d).

Verification (tests/): with theta_c = pi and one isotropic material the solver must give
the textbook  T_max = q''' R^2 / (4 k).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy.sparse import lil_matrix
from scipy.sparse.linalg import spsolve


@dataclass(frozen=True)
class Cell2D:
    R: float = 10.5e-3         # m, outer radius
    t_can: float = 0.25e-3     # m, can wall              ASSUMPTION (typical 2170 can 0.2-0.3 mm)
    k_r: float = 0.5           # W/m-K, jelly roll through the layers
    k_t: float = 30.0          # W/m-K, jelly roll along the layers
    k_can: float = 50.0        # W/m-K, nickel-plated steel  ASSUMPTION
    H: float = 0.070           # m, cell height


def solve(cell: Cell2D, Q: float, theta_c: float, n_r: int = 70, n_t: int = 360) -> dict:
    """Temperatures relative to the strip, for a cell generating Q watts."""
    R, rj = cell.R, cell.R - cell.t_can
    # radial faces: fine in the can (4 cells), uniform in the jelly roll
    n_can = 4
    faces = np.r_[np.linspace(0, rj, n_r + 1), np.linspace(rj, R, n_can + 1)[1:]]
    rc = 0.5 * (faces[:-1] + faces[1:])
    dr = np.diff(faces)
    nr = len(rc)
    in_can = rc > rj
    kr = np.where(in_can, cell.k_can, cell.k_r)
    kt = np.where(in_can, cell.k_can, cell.k_t)
    dth = 2 * math.pi / n_t
    th = (np.arange(n_t) + 0.5) * dth - math.pi
    q3 = Q / (math.pi * rj**2 * cell.H)              # W/m3 in the jelly roll
    lo, hi = th - dth / 2, th + dth / 2
    wet = np.clip((np.minimum(hi, theta_c) - np.maximum(lo, -theta_c)) / dth, 0.0, 1.0)   # strip fraction per edge cell
    N = nr * n_t
    A = lil_matrix((N, N)); b = np.zeros(N)
    idx = lambda i, j: i * n_t + (j % n_t)  # noqa: E731
    for i in range(nr):
        for j in range(n_t):
            n = idx(i, j)
            vol = rc[i] * dr[i] * dth
            if not in_can[i]:
                b[n] += q3 * vol
            # circumferential neighbours
            g_t = kt[i] * dr[i] / (rc[i] * dth)
            for jj in (j - 1, j + 1):
                A[n, n] += g_t; A[n, idx(i, jj)] -= g_t
            # radial neighbours (series conduction to the shared face)
            if i + 1 < nr:
                rf = faces[i + 1]
                g_r = rf * dth / (0.5 * dr[i] / kr[i] + 0.5 * dr[i + 1] / kr[i + 1])
                A[n, n] += g_r; A[n, idx(i + 1, j)] -= g_r
                A[idx(i + 1, j), idx(i + 1, j)] += g_r; A[idx(i + 1, j), n] -= g_r
            # outer surface: the strip covers a fraction of the edge cells, so its width is exact on any grid
            if i == nr - 1 and wet[j] > 0:
                g_b = wet[j] * kr[i] * R * dth / (0.5 * dr[i])
                A[n, n] += g_b
    T = spsolve(A.tocsr(), b).reshape(nr, n_t)
    T_surf = T[-1]                                    # outermost ring ~ can surface
    removed = sum(wet[j] * kr[-1] * R * dth / (0.5 * dr[-1]) * T[-1, j] for j in range(n_t)) * cell.H
    return {"T": T, "r": rc, "theta": th, "T_max": float(T.max()), "T_surf_max": float(T_surf.max()),
            "T_centre": float(T[0].mean()), "Q_removed": float(removed), "theta_c": theta_c,
            "contact_fraction": theta_c / math.pi}


def resistances(cell: Cell2D, a: float, n_r: int = 70, n_t: int = 360) -> dict:
    """R [K/W] from the strip to the hottest internal point and to the hottest can-surface point,
    compared with the uniform-surface 1D estimate used by the network."""
    s = solve(cell, 1.0, a / cell.R, n_r, n_t)
    R1d = 1.0 / (4 * math.pi * cell.k_r * cell.H)
    return {"R_core_2d": s["T_max"], "R_surf_2d": s["T_surf_max"], "R_core_1d_uniform": R1d,
            "R_extra_core": s["T_max"] - R1d, "contact_fraction": s["contact_fraction"],
            "energy_balance_err": s["Q_removed"] - 1.0}


def cell_from_params(p: dict) -> Cell2D:
    c, g = p["cell"], p["geometry"]
    return Cell2D(R=g["cell_D"] / 2 * 1e-3, t_can=c.get("can_t_mm", 0.25) * 1e-3, k_r=c["k_radial"],
                  k_t=c["k_axial"], k_can=c.get("can_k", 50.0), H=g["cell_H"] * 1e-3)
