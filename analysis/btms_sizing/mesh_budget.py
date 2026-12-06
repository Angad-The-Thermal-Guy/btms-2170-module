"""Cell-count estimates for each CFD model, from the verified geometry and the target sizes in
docs/03_meshing_strategy.md. Estimates, not meshes: expect +/-30 %. They exist to decide, before
opening Fluent Meshing, which models fit the budget (8 M cells on my workstation).

Counting rules
--------------
thin layers (slot/ports, walls, pads): N = (mid-surface area / (dy * dz)) * layers
bulk (cells, header fluid, gap fill):   N = V / (cell volume) * 1.3   (1.3 = near-wall refinement)
Every CHT model uses the z = 35 mm mid-plane symmetry (see docs/05 section 3), so counts are halved.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict

from .mass import cad_volumes

SIZES = {
    "slot_layers": 12, "slot_dy": 1.0, "slot_dz": 0.5,        # V1 slot: 12 across 1.2 mm
    "port_layers": 12, "port_dy": 1.0, "port_dz": 0.43,       # V2 port: 12 x 12 per 1.2 x 5.16 mm port
    "wall_layers": 2, "wall_dy": 1.0, "wall_dz": 0.5,
    "pad_layers": 3, "pad_dy": 1.0, "pad_dz": 0.5,
    "cell_core": 1.2,                                          # mm, poly-hexcore core size in the cells
    "gap_dxy": 0.5, "gap_dz": 1.5,                             # mm, gap fill: 2 cells across 1 mm, coarser in z
    "header_core": 0.5,
    "bulk_factor": 1.3,
}
GAP_VOLUME_V1 = 1.3470e6      # mm3, air between the cells in V1 (= V2 potting block on the V1 envelope, measured)


@dataclass
class Budget:
    model: str
    version: str
    cells: float
    slot_or_ports: float
    walls_webs: float
    pads: float
    gap_fill: float
    headers: float

    @property
    def total(self) -> float:
        return self.cells + self.slot_or_ports + self.walls_webs + self.pads + self.gap_fill + self.headers


def _parts(version: str, L: float, n_cells: int, n_ribbons: int, gap_frac: float, headers: bool, fluid_only=False) -> dict:
    s = SIZES
    v = cad_volumes(version)
    multiport = version == "v2"
    if multiport:
        flow = n_ribbons * 10 * s["port_layers"] * (5.16 / s["port_dz"]) * (L / s["port_dy"])
        webs = n_ribbons * 9 * 2 * 3 * (L / s["wall_dy"])
    else:
        flow = n_ribbons * s["slot_layers"] * (55.2 / s["slot_dz"]) * (L / s["slot_dy"])
        webs = 0.0
    walls = n_ribbons * 2 * s["wall_layers"] * (56 / s["wall_dz"]) * (L / s["wall_dy"]) + webs
    pads = n_ribbons * 2 * s["pad_layers"] * (56 / s["pad_dz"]) * (min(L, 516) / s["pad_dy"])
    cells = n_cells * 24245.24 / s["cell_core"] ** 3 * s["bulk_factor"]
    gap_v = v.get("potting", GAP_VOLUME_V1) if version == "v2" else GAP_VOLUME_V1
    gap = gap_frac * gap_v / (s["gap_dxy"] ** 2 * s["gap_dz"]) * s["bulk_factor"]
    hdr = 0.0
    if headers:
        hollow = 169.86 * 11 * 59
        hdr = 2 * hollow / s["header_core"] ** 3 * s["bulk_factor"]
    if fluid_only:
        cells = walls = pads = gap = 0.0
    return dict(cells=cells / 2, slot_or_ports=flow / 2, walls_webs=walls / 2, pads=pads / 2, gap_fill=gap / 2, headers=hdr / 2)


def all_models() -> list[Budget]:
    out = []
    for ver in ("v1", "v2"):
        out.append(Budget("M0 unit strip (3 pitches)", ver, **_parts(ver, 66.0, 6, 1, 6 / 184, False)))
        out.append(Budget("M1 ribbon strip", ver, **_parts(ver, 518.0, 46, 1, 46 / 184, False)))
    out.append(Budget("M2 outer-row strip", "v1", **_parts("v1", 518.0, 69, 1, 69 / 184, False)))
    for ver in ("v1", "v2"):
        out.append(Budget("M3 module hydraulics (fluid)", ver, **_parts(ver, 518.0, 0, 3, 0, True, fluid_only=True)))
    out.append(Budget("M4 full module CHT", "v2", **_parts("v2", 518.0, 184, 3, 1.0, True)))
    return out


def table() -> list[dict]:
    return [{**asdict(b), "total": b.total} for b in all_models()]
