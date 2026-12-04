"""
Parametric rebuild of BTMS_module_S4P46 (SolidCraft) with CadQuery.

The SolidCraft file (cad/BTMS_module_S4P46.sc) is the master model. This
script rebuilds the same 32-feature timeline from params/module.yaml so
the geometry can be exported to neutral formats (STEP, STL, GLB) and
rendered headlessly for the README. Every body name matches the
SolidCraft body names.

Usage
-----
    python cad/build_model.py            # writes cad/export/*.step|stl|glb
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import cadquery as cq
import yaml

ROOT = Path(__file__).resolve().parents[1]

# body group -> RGBA (0-1) used for STEP colours, GLB and renders
COLOURS = {
    "cells":      (0.23, 0.43, 0.56, 1.0),
    "ribbons":    (0.80, 0.82, 0.85, 1.0),
    "pads":       (0.88, 0.48, 0.18, 1.0),
    "headers":    (0.62, 0.66, 0.70, 1.0),
    "holders":    (0.17, 0.17, 0.18, 1.0),
    "base":       (0.36, 0.40, 0.44, 1.0),
    "busbars":    (0.72, 0.45, 0.20, 1.0),
    "endplates":  (0.29, 0.33, 0.38, 1.0),
}


@dataclass
class Derived:
    pitch: float        # cell pitch along y
    row_off: float      # y offset of the staggered row
    row_sp: float       # x spacing between the two rows of a brick
    cx: float           # module centre x
    cy: float           # module centre y


def load_params(path: Path | None = None) -> dict:
    path = path or ROOT / "params" / "module.yaml"
    with open(path) as fh:
        return yaml.safe_load(fh)


def derived(g: dict) -> Derived:
    pitch = g["cell_D"] + g["cell_gap"]
    row_off = pitch / 2
    row_sp = pitch * math.sin(math.radians(60))
    x_max = (g["N_series"] - 1) * g["brick_pitch"] + row_sp
    y_max = (g["cells_per_row"] - 1) * pitch + row_off
    return Derived(pitch, row_off, row_sp, x_max / 2, y_max / 2)


def cell_centres(g: dict) -> list[tuple[int, str, int, float, float]]:
    """(brick, row 'A'|'B', index along y, x, y) for every cell."""
    d = derived(g)
    out = []
    for b in range(g["N_series"]):
        for j in range(g["cells_per_row"]):
            out.append((b, "A", j, b * g["brick_pitch"], j * d.pitch))
            out.append((b, "B", j, b * g["brick_pitch"] + d.row_sp, j * d.pitch + d.row_off))
    return out


def ribbon_x(g: dict) -> list[float]:
    """x centre of each coolant ribbon (between bricks)."""
    d = derived(g)
    x0 = d.row_sp + g["cell_D"] / 2 + g["pad_t"] + g["ribbon_t"] / 2
    return [x0 + k * g["brick_pitch"] for k in range(g["N_series"] - 1)]


def _box(lx, ly, lz, c):
    return cq.Workplane("XY").box(lx, ly, lz).translate(c)


def build(params: dict | None = None) -> dict[str, list[tuple[str, cq.Shape]]]:
    """Return {group: [(body_name, shape), ...]} matching the SolidCraft bodies."""
    p = params or load_params()
    g = p["geometry"]
    d = derived(g)
    H, D = g["cell_H"], g["cell_D"]
    zc = H / 2
    hold_len = (g["N_series"] - 1) * g["brick_pitch"] + d.row_sp + D       # 169.21
    hold_w = (g["cells_per_row"] - 1) * d.pitch + d.row_off + D            # 516
    groups: dict[str, list] = {k: [] for k in COLOURS}

    # --- cells -------------------------------------------------------
    centres = cell_centres(g)
    for b, row, j, x, y in centres:
        cyl = cq.Workplane("XY").circle(D / 2).extrude(H).translate((x, y, 0))
        groups["cells"].append((f"CELL_{row}_b{b}_{j:02d}", cyl.val()))

    # --- holders with cell holes --------------------------------------
    holes = None
    for _, _, _, x, y in centres:
        c = cq.Workplane("XY").circle(g["holder_hole_D"] / 2).extrude(H + 20).translate((x, y, -10))
        holes = c if holes is None else holes.union(c, clean=False)
    for name, z in (("HOLDER_BOTTOM", -g["holder_t"] / 2), ("HOLDER_TOP", H + g["holder_t"] / 2)):
        plate = _box(hold_len, hold_w, g["holder_t"], (d.cx, d.cy, z)).cut(holes)
        groups["holders"].append((name, plate.val()))

    # --- busbars (one per brick, top and bottom) ----------------------
    bb_len = d.row_sp + D
    for b in range(g["N_series"]):
        xc = b * g["brick_pitch"] + d.row_sp / 2
        groups["busbars"].append((f"BUSBAR_BOTTOM_{b}", _box(bb_len, hold_w, g["busbar_t"],
                                   (xc, d.cy, -g["holder_t"] - g["busbar_t"] / 2)).val()))
        groups["busbars"].append((f"BUSBAR_TOP_{b}", _box(bb_len, hold_w, g["busbar_t"],
                                   (xc, d.cy, H + g["holder_t"] + g["busbar_t"] / 2)).val()))

    # --- base plate ---------------------------------------------------
    base_len = hold_len + 2 * g["endplate_t"]
    base_w = hold_w + 2 * (1.0 + g["hdr_w"]) + 10.0                         # 556
    zb = -g["holder_t"] - g["busbar_t"] - g["base_t"] / 2
    groups["base"].append(("BASE_PLATE", _box(base_len, base_w, g["base_t"], (d.cx, d.cy, zb)).val()))

    # --- headers (hollow, open in x; end plates close them) -----------
    y_in = -D / 2 - 1.0 - g["hdr_w"] / 2
    y_out = (g["cells_per_row"] - 1) * d.pitch + d.row_off + D / 2 + 1.0 + g["hdr_w"] / 2
    channel_cut = None
    for xr in ribbon_x(g):
        c = _box(g["channel_w"], g["ribbon_len"] + 5.0, g["channel_h"], (xr, d.cy, zc))
        channel_cut = c if channel_cut is None else channel_cut.union(c)
    for name, yh in (("HEADER_IN", y_in), ("HEADER_OUT", y_out)):
        outer = _box(hold_len, g["hdr_w"], g["hdr_h"], (d.cx, yh, zc))
        inner = _box(hold_len, g["hdr_w"] - 2 * g["hdr_wall"], g["hdr_h"] - 2 * g["hdr_wall"], (d.cx, yh, zc))
        groups["headers"].append((name, outer.cut(inner).cut(channel_cut).val()))

    # --- ribbons + pads -----------------------------------------------
    for k, xr in enumerate(ribbon_x(g)):
        rib = _box(g["ribbon_t"], g["ribbon_len"], g["ribbon_h"], (xr, d.cy, zc)).cut(channel_cut)
        groups["ribbons"].append((f"COOLANT_RIBBON_{k}", rib.val()))
        off = g["ribbon_t"] / 2 + g["pad_t"] / 2
        for side, sx in (("A", -1), ("B", 1)):
            pad = _box(g["pad_t"], hold_w, g["ribbon_h"], (xr + sx * off, d.cy, zc))
            groups["pads"].append((f"PAD_{side}_{k}", pad.val()))

    # --- end plates ----------------------------------------------------
    ep_h = H + 2 * (g["holder_t"] + g["busbar_t"]) + g["base_t"]            # 79
    ep_zc = -g["holder_t"] - g["busbar_t"] - g["base_t"] + ep_h / 2
    for name, xe in (("END_PLATE_A", -D / 2 - g["endplate_t"] / 2),
                     ("END_PLATE_B", hold_len - D / 2 + g["endplate_t"] / 2)):
        groups["endplates"].append((name, _box(g["endplate_t"], base_w, ep_h, (xe, d.cy, ep_zc)).val()))

    return groups


def export_all(groups, outdir: Path) -> None:
    outdir.mkdir(parents=True, exist_ok=True)
    asm = cq.Assembly(name="BTMS_module_S4P46")
    for grp, items in groups.items():
        col = cq.Color(*COLOURS[grp])
        for name, shp in items:
            asm.add(shp, name=name, color=col)
    asm.save(str(outdir / "BTMS_module_S4P46.step"))
    allshapes = cq.Compound.makeCompound([s for items in groups.values() for _, s in items])
    cq.exporters.export(allshapes, str(outdir / "BTMS_module_S4P46.stl"), tolerance=0.08, angularTolerance=0.35)


if __name__ == "__main__":
    grps = build()
    n = {k: len(v) for k, v in grps.items()}
    print("bodies per group:", n, "total", sum(n.values()))
    export_all(grps, ROOT / "cad" / "export")
    print("exported to cad/export/")
