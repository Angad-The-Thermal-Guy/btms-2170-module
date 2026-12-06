"""Row-resolved steady thermal network, marched along the flow direction.

Cross-section (one 'slice' = one cell position j along y, 8 rows across x):

    S1-A  S1-B |R0| S2-A  S2-B |R1| S3-A  S3-B |R2| S4-A  S4-B
     o-----o   ||   o-----o    ||   o-----o    ||   o-----o
   (none)  R0       R0    R1        R1    R2        R2  (none)

Each cell node carries its heat Q. A cell touching a ribbon is connected to
that ribbon's local coolant temperature through

    R_cf = R_pad + R_wall + R_conv
    R_pad  = t_mean / (k_pad A_c)               contact strip of width 2a, a = sqrt(2 r delta)
    R_wall = t_wall / (k_Al A_c)
    R_conv = 1 / (h A_eff),  A_eff = (2a + 2 eta_f L_f) h_ch     wall acts as a fin either side of the strip
             eta_f = tanh(m L_f)/(m L_f),  m = sqrt(h / (k_Al t_wall)),  L_f = (pitch - 2a)/2

The two rows of a brick are coupled across their 1 mm gap by conduction
(two hex neighbours, shape factor of a cylinder pair, filled with air or potting).
Coolant temperature in ribbon k rises along y:  dT_f/dy = q'_k / (m_dot_k cp).
Holder and busbar conduction are neglected (conservative).
"""
from __future__ import annotations

import math

import numpy as np

from .geometry import geom, contact_half_width, mean_pad_thickness, cylinder_pair_shape_factor, ribbon_of_row, row_labels
from .heat import cell_heat
from .hydraulics import channel
from .manifold import solve as manifold_solve
from .properties import coolant


def contact_resistance(p: dict, h: float) -> dict:
    G = geom(p)
    r = G.D / 2
    delta = p["pad"]["compression"] * G.pad_t
    a = contact_half_width(r, delta)
    w_c = 2 * a
    A_c = w_c * G.ribbon_h
    k_al = p["ribbon_material"]["k"]
    R_pad = mean_pad_thickness(G.pad_t, r, delta) / (p["pad"]["k"] * A_c)
    R_wall = G.wall / (k_al * A_c)
    m = math.sqrt(h / (k_al * G.wall))
    L_f = (G.pitch - w_c) / 2
    eta = math.tanh(m * L_f) / (m * L_f)
    A_eff = (w_c + 2 * eta * L_f) * G.h_wet            # V1: h_wet = 55.2 mm slot wall; V2: ports + web faces
    R_conv = 1 / (h * A_eff)
    return {"a_mm": a * 1e3, "contact_width_mm": w_c * 1e3, "A_contact_mm2": A_c * 1e6,
            "contact_fraction_of_can": A_c / (math.pi * G.D * G.H),
            "fin_eff": eta, "A_eff_mm2": A_eff * 1e6,
            "R_pad": R_pad, "R_wall": R_wall, "R_conv": R_conv, "R_total": R_pad + R_wall + R_conv}


def gap_conductance(p: dict, filler: str = "air") -> float:
    """Conductance [W/K] from one cell to the adjacent row of its brick (2 hex neighbours)."""
    G = geom(p)
    k = p["interstitial"]["air_k"] if filler == "air" else p["interstitial"]["potting_k"]
    S = cylinder_pair_shape_factor(G.D / 2, G.pitch, G.H)
    return 2 * k * S


def core_rise(p: dict, Q: float) -> float:
    """Centre-to-surface rise of a cylinder with uniform generation and uniform surface temperature:
    dT = q''' r^2 / (4 k_r) = Q / (4 pi k_r H)."""
    G = geom(p)
    return Q / (4 * math.pi * p["cell"]["k_radial"] * G.H)


def solve(p: dict, C_rate: float = 2.0, flow_Lpm: float | None = None, filler: str = "air",
          h_basis: str = "fd", layout: str = "Z") -> dict:
    G = geom(p)
    f = coolant(p)
    T_in = p["coolant"]["T_in_C"]
    shares = manifold_solve(p, layout, flow_Lpm)["share"]
    chans = [channel(p, flow_Lpm, s) for s in shares]
    h_factor = p.get("model", {}).get("h_factor", 1.0)        # sensitivity knob, 1.0 = correlation as published
    hs = [(c.h_fd if h_basis == "fd" else c.h_dev) * h_factor for c in chans]
    Rc = [contact_resistance(p, h) for h in hs]
    Gc = [1 / r["R_total"] for r in Rc]
    mcp = [c.m_dot_ch * f.cp for c in chans]
    g_gap = gap_conductance(p, filler)
    rib = ribbon_of_row(G.n_s)
    nrow = 2 * G.n_s
    Q = cell_heat(p, C_rate)

    T = np.zeros((nrow, G.n_row))
    Tf = np.zeros((G.n_ribbons, G.n_row))
    q_rib = np.zeros((G.n_ribbons, G.n_row))
    absorbed = np.zeros(G.n_ribbons)                        # heat picked up upstream of slice j
    for j in range(G.n_row):
        tf = np.array([T_in + absorbed[k] / mcp[k] for k in range(G.n_ribbons)])
        for _ in range(4):                                    # fixed-point on mid-slice coolant temperature
            K = np.zeros((nrow, nrow)); b = np.full(nrow, Q)
            for i in range(nrow):
                if rib[i] is not None:
                    K[i, i] += Gc[rib[i]]; b[i] += Gc[rib[i]] * tf[rib[i]]
            for bk in range(G.n_s):
                a_, b_ = 2 * bk, 2 * bk + 1
                K[a_, a_] += g_gap; K[b_, b_] += g_gap; K[a_, b_] -= g_gap; K[b_, a_] -= g_gap
            Tj = np.linalg.solve(K, b)
            qk = np.zeros(G.n_ribbons)
            for i in range(nrow):
                if rib[i] is not None:
                    qk[rib[i]] += Gc[rib[i]] * (Tj[i] - tf[rib[i]])
            tf = np.array([T_in + (absorbed[k] + qk[k] / 2) / mcp[k] for k in range(G.n_ribbons)])
        T[:, j] = Tj; Tf[:, j] = tf; q_rib[:, j] = qk
        absorbed += qk

    T_core = T + core_rise(p, Q)
    Q_gen = Q * G.n_cells
    return {
        "C_rate": C_rate, "Q_cell_W": Q, "Q_module_W": Q_gen, "filler": filler, "h_basis": h_basis,
        "rows": row_labels(G.n_s), "ribbon_of_row": rib,
        "T_can": T, "T_core": T_core, "T_fluid": Tf, "q_ribbon": q_rib,
        "T_out": T_in + absorbed / np.array(mcp),
        "energy_balance_err": (absorbed.sum() - Q_gen) / Q_gen,
        "T_can_max": T.max(), "T_can_min": T.min(), "T_core_max": T_core.max(),
        "spread_can": T.max() - T.min(),
        "T_max_cooled": max(T[i].max() for i in range(nrow) if rib[i] is not None),
        "T_max_uncooled": max((T[i].max() for i in range(nrow) if rib[i] is None), default=float("nan")),
        "contact": Rc[0], "h": hs, "shares": shares, "g_gap": g_gap,
        "dp_channel": chans[0].dp_channel,
    }


def lumped_transient(Q: float, R: float, m_kg: float, cp: float, t_s: float) -> float:
    """Temperature rise above the heat-sink node of a lumped cell after t seconds:
    dT(t) = Q R (1 - exp(-t / (R m cp)))."""
    tau = R * m_kg * cp
    return Q * R * (1 - math.exp(-t_s / tau))
