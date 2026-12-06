"""Header flow distribution across the three ribbons.

The inlet and outlet headers are modelled as chains of laminar duct segments
between ribbon take-offs; each ribbon is a laminar resistance. Mass
conservation at every node gives a linear system K p = b for the node
pressures (Hardy-Cross style network, linear because everything is laminar).

Port positions are NOT in the CAD (the headers are sealed by the end plates),
so two arrangements are compared:
  U-flow : inlet and outlet ports both at the x = min end (END_PLATE_A side)
  Z-flow : inlet at x = min, outlet at x = max
Momentum (pressure-recovery) effects in the headers are neglected; the ratio
header dynamic pressure / channel pressure drop is reported to show that this
is justified.
"""
from __future__ import annotations

import numpy as np

from .geometry import geom, MM
from .hydraulics import laminar_resistance, channel, LPM
from .properties import coolant


def ribbon_positions(p: dict) -> np.ndarray:
    g = p["geometry"]
    G = geom(p)
    x0 = G.row_sp + G.D / 2 + G.pad_t + G.ribbon_t / 2
    return np.array([x0 + k * G.brick_pitch for k in range(G.n_ribbons)])


def solve(p: dict, layout: str = "Z", flow_Lpm: float | None = None) -> dict:
    G = geom(p)
    Qt = (p["coolant"]["flow_Lpm"] if flow_Lpm is None else flow_Lpm) * LPM
    xs = ribbon_positions(p)
    x_min = -G.D / 2
    x_max = x_min + G.hdr_len
    n = len(xs)
    R_ch = laminar_resistance(p, G.ch_w, G.port_h, G.L) / G.n_ports     # ports in parallel

    def seg(l):
        return laminar_resistance(p, G.hdr_in_w, G.hdr_in_h, l)

    # nodes: inlet port(0), inlet takeoffs 1..n, outlet takeoffs n+1..2n, outlet port 2n+1 (p = 0)
    N = 2 * n + 2
    edges = []
    xin = np.r_[x_min, xs]
    for i in range(n):
        edges.append((i, i + 1, seg(xin[i + 1] - xin[i])))
    for i in range(n):
        edges.append((1 + i, n + 1 + i, R_ch))
    if layout.upper() == "U":
        xo = np.r_[x_min, xs]
        port_conn = [(2 * n + 1, n + 1, seg(xo[1] - xo[0]))]
        for i in range(n - 1):
            port_conn.append((n + 1 + i, n + 2 + i, seg(xs[i + 1] - xs[i])))
    else:
        xo = np.r_[xs, x_max]
        port_conn = [(n + 1 + i, n + 2 + i, seg(xs[i + 1] - xs[i])) for i in range(n - 1)]
        port_conn.append((2 * n, 2 * n + 1, seg(xo[-1] - xo[-2])))
    edges += port_conn

    K = np.zeros((N, N)); b = np.zeros(N)
    for i, j, R in edges:
        g = 1 / R
        K[i, i] += g; K[j, j] += g; K[i, j] -= g; K[j, i] -= g
    b[0] = Qt
    # outlet port: p = 0 (Dirichlet)
    K[2 * n + 1, :] = 0; K[2 * n + 1, 2 * n + 1] = 1; b[2 * n + 1] = 0
    pres = np.linalg.solve(K, b)
    q = np.array([(pres[1 + i] - pres[n + 1 + i]) / R_ch for i in range(n)])
    f = coolant(p)
    v_hdr = Qt / (G.hdr_in_w * G.hdr_in_h)
    ch = channel(p, Qt / LPM)
    return {
        "layout": layout.upper(),
        "share": q / Qt,
        "maldistribution_pct": 100 * (q.max() - q.min()) / q.mean(),
        "dp_total_Pa": pres[0],
        "v_header": v_hdr,
        "Re_header": f.rho * v_hdr * (4 * G.hdr_in_w * G.hdr_in_h / (2 * (G.hdr_in_w + G.hdr_in_h))) / f.mu,
        "dyn_header_over_dp_channel": (0.5 * f.rho * v_hdr**2) / ch.dp_channel,
    }
