"""Grid Convergence Index, following Celik et al. (2008), J. Fluids Eng. 130, 078001.

Three grids, fine (1) -> coarse (3), with representative cell sizes h1 < h2 < h3:

    r21 = h2/h1,  r32 = h3/h2,  e21 = phi2 - phi1,  e32 = phi3 - phi2,  s = sign(e32/e21)
    p   = | ln|e32/e21| + q(p) | / ln r21,    q(p) = ln( (r21^p - s) / (r32^p - s) )   (fixed-point iteration)
    phi_ext21 = (r21^p phi1 - phi2) / (r21^p - 1)
    e_a21     = |(phi1 - phi2)/phi1|                 approximate relative error
    e_ext21   = |(phi_ext21 - phi1)/phi_ext21|       extrapolated relative error
    GCI_fine21 = 1.25 e_a21 / (r21^p - 1)

For a 3D mesh of N cells over volume V, h = (V/N)^(1/3); for 2D, h = (A/N)^(1/2).
tests/ reproduce the worked example in Celik et al. (2008), Table 1.
"""
from __future__ import annotations

import math


def cell_size(n_cells: float, volume: float = 1.0, dim: int = 3) -> float:
    return (volume / n_cells) ** (1.0 / dim)


def gci(h: tuple[float, float, float], phi: tuple[float, float, float], fs: float = 1.25,
        tol: float = 1e-12, max_iter: int = 500) -> dict:
    """h, phi ordered fine, medium, coarse."""
    h1, h2, h3 = h
    p1, p2, p3 = phi
    r21, r32 = h2 / h1, h3 / h2
    e21, e32 = p2 - p1, p3 - p2
    if e21 == 0 or e32 == 0:
        raise ValueError("solutions identical on two grids: GCI undefined")
    ratio = e32 / e21
    s = 1.0 if ratio > 0 else -1.0
    oscillatory = ratio < 0
    p = abs(math.log(abs(ratio))) / math.log(r21)      # starting guess (q = 0)
    for _ in range(max_iter):
        q = math.log((r21**p - s) / (r32**p - s))
        p_new = abs(math.log(abs(ratio)) + q) / math.log(r21)
        if abs(p_new - p) < tol:
            p = p_new
            break
        p = p_new
    phi_ext = (r21**p * p1 - p2) / (r21**p - 1)
    e_a = abs((p1 - p2) / p1)
    e_ext = abs((phi_ext - p1) / phi_ext)
    gci_fine = fs * e_a / (r21**p - 1)
    phi_ext32 = (r32**p * p2 - p3) / (r32**p - 1)
    gci_med = fs * abs((p2 - p3) / p2) / (r32**p - 1)
    return {"r21": r21, "r32": r32, "p": p, "phi_ext21": phi_ext, "e_a21": e_a, "e_ext21": e_ext,
            "GCI_fine21": gci_fine, "GCI_medium32": gci_med, "phi_ext32": phi_ext32,
            "asymptotic_ratio": gci_med / (r21**p * gci_fine), "oscillatory": oscillatory}
