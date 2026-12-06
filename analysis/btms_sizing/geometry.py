"""Derived geometry, contact mechanics and the cooling layout of the module."""
from __future__ import annotations

import math
from dataclasses import dataclass

MM = 1e-3


@dataclass(frozen=True)
class Geom:
    D: float            # m, cell diameter
    H: float            # m, cell height
    pitch: float        # m, cell pitch along a row (y)
    row_sp: float       # m, x spacing of the two rows in a brick
    n_row: int          # cells per row
    n_s: int            # bricks in series
    n_cells: int
    ribbon_t: float
    wall: float
    ribbon_h: float
    L: float            # m, ribbon flow length
    ch_w: float         # m, slot width
    ch_h: float         # m, slot height
    pad_t: float
    n_ribbons: int
    hdr_in_w: float     # m, header hollow width
    hdr_in_h: float     # m, header hollow height
    hdr_len: float
    brick_pitch: float
    n_ports: int        # coolant ports per ribbon (V1: 1 slot, V2: 10)
    port_h: float       # m, height of one port (V1: = ch_h)
    web_t: float        # m, web thickness between ports (V2)
    h_wet: float        # m, wetted height per ribbon side used for convection (slot wall + web faces)

    @property
    def port_alpha(self) -> float:
        return self.ch_w / self.port_h


def geom(p: dict) -> Geom:
    g = p["geometry"]
    pitch = (g["cell_D"] + g["cell_gap"]) * MM
    return Geom(
        D=g["cell_D"] * MM, H=g["cell_H"] * MM, pitch=pitch,
        row_sp=pitch * math.sin(math.radians(60)),
        n_row=g["cells_per_row"], n_s=g["N_series"],
        n_cells=g["cells_per_row"] * g["rows_per_brick"] * g["N_series"],
        ribbon_t=g["ribbon_t"] * MM, wall=g["ribbon_wall"] * MM, ribbon_h=g["ribbon_h"] * MM,
        L=g["ribbon_len"] * MM, ch_w=g["channel_w"] * MM, ch_h=g["channel_h"] * MM,
        pad_t=g["pad_t"] * MM, n_ribbons=g["N_series"] - 1,
        hdr_in_w=(g["hdr_w"] - 2 * g["hdr_wall"]) * MM, hdr_in_h=(g["hdr_h"] - 2 * g["hdr_wall"]) * MM,
        hdr_len=g["hdr_len"] * MM, brick_pitch=g["brick_pitch"] * MM,
        n_ports=g.get("n_ports", 1),
        port_h=(g["port_h"] if g.get("n_ports", 1) > 1 else g["channel_h"]) * MM,
        web_t=g.get("web_t", 0.0) * MM,
        # per ribbon side: the wall height in contact with coolant plus one face of each web
        # (V1: 55.2 mm; V2: 10 x 5.16 + 9 x 1.2 = 62.4 mm)
        h_wet=(g.get("n_ports", 1) * (g["port_h"] if g.get("n_ports", 1) > 1 else g["channel_h"])
               + (g.get("n_ports", 1) - 1) * g["channel_w"]) * MM,
    )


def rect_duct(a: float, b: float) -> tuple[float, float, float]:
    """Area, wetted perimeter and hydraulic diameter of an a x b rectangle."""
    A = a * b
    P = 2 * (a + b)
    return A, P, 4 * A / P


def contact_half_width(r: float, delta: float) -> float:
    """Half-width a of the flat contact patch when a cylinder of radius r
    indents a compliant pad by delta (geometric chord):  a = sqrt(2 r delta - delta^2)."""
    return math.sqrt(max(2 * r * delta - delta**2, 0.0))


def mean_pad_thickness(t0: float, r: float, delta: float) -> float:
    """Mean pad thickness across the contact strip.
    t(x) = t0 - delta + x^2/(2r) for |x| <= a  ->  mean = t0 - delta + a^2/(6r) ~= t0 - 2*delta/3."""
    a = contact_half_width(r, delta)
    return t0 - delta + a**2 / (6 * r)


def cylinder_pair_shape_factor(r: float, centre_dist: float, length: float) -> float:
    """Conduction shape factor S between two parallel cylinders (radius r, centre distance d):
    S = 2 pi L / acosh((d^2 - 2 r^2) / (2 r^2))."""
    arg = (centre_dist**2 - 2 * r**2) / (2 * r**2)
    return 2 * math.pi * length / math.acosh(arg)


# ---------------------------------------------------------------------
# Cooling topology.
# Rows are ordered along x: index 2*b + (0 for row A, 1 for row B).
# Ribbon k sits between row (2k+1) and row (2k+2).
# ---------------------------------------------------------------------
def row_labels(n_s: int) -> list[str]:
    return [f"S{b+1}-{r}" for b in range(n_s) for r in ("A", "B")]


def ribbon_of_row(n_s: int) -> list[int | None]:
    """Which ribbon each row touches (None = no direct ribbon contact)."""
    out: list[int | None] = []
    for b in range(n_s):
        for r in (0, 1):
            idx = 2 * b + r
            if r == 1 and b < n_s - 1:
                out.append(b)          # row B of brick b touches ribbon b
            elif r == 0 and b > 0:
                out.append(b - 1)      # row A of brick b touches ribbon b-1
            else:
                out.append(None)
            assert len(out) == idx + 1
    return out
