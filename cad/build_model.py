"""
Parametric rebuild of BTMS_module_S4P46 (SolidCraft) with CadQuery.

The SolidCraft files are the master models:
    V1  cad/BTMS_module_S4P46.sc                (32 features, 208 bodies, as I designed it)
    V2  cad/v2/BTMS_module_S4P46_V2.build_steps.json (SolidCraft commands that built V2: potting,
        compressed pads, multiport ribbon, ports, edge gap; 211 bodies). Run it in SolidCraft and save as .sc.
This script rebuilds both independently from params/module.yaml and params/module_v2.yaml,
so the geometry can be exported to neutral formats and rendered headlessly.
cad/verify_geometry.py checks every body's volume against SolidCraft's own measurement.

Usage
-----
    python cad/build_model.py            # V1 -> cad/export/, V2 -> cad/export/v2/ (STEP, STL, per-part STL)
    python cad/build_model.py v2         # one version only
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
    "potting":    (0.93, 0.87, 0.62, 1.0),
    "ports":      (0.45, 0.52, 0.60, 1.0),
}


@dataclass
class Derived:
    pitch: float        # cell pitch along y
    row_off: float      # y offset of the staggered row
    row_sp: float       # x spacing between the two rows of a brick
    cx: float           # module centre x
    cy: float           # module centre y


def params_path(version: str = "v1") -> Path:
    return ROOT / "params" / ("module.yaml" if version == "v1" else f"module_{version}.yaml")


def load_params(path: Path | None = None) -> dict:
    path = path or params_path("v1")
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
    """x centre of each coolant ribbon (between bricks). With a pad imprint (V2) the
    ribbon moves towards row B by the imprint depth."""
    d = derived(g)
    x0 = d.row_sp + g["cell_D"] / 2 + g["pad_t"] - g.get("pad_imprint", 0.0) + g["ribbon_t"] / 2
    return [x0 + k * g["brick_pitch"] for k in range(g["N_series"] - 1)]


def port_z(g: dict) -> list[tuple[float, float]]:
    """(z centre, height) of each coolant port in a ribbon. V1: one 55.2 mm slot.
    V2: n_ports ports of height port_h separated by webs of web_t."""
    zc = g["cell_H"] / 2
    n = g.get("n_ports", 1)
    if n == 1:
        return [(zc, g["channel_h"])]
    h, w = g["port_h"], g["web_t"]
    z0 = zc - g["channel_h"] / 2 + h / 2
    return [(z0 + i * (h + w), h) for i in range(n)]


def _box(lx, ly, lz, c):
    return cq.Workplane("XY").box(lx, ly, lz).translate(c)


def _cyl(r, h, base, axis):
    return cq.Solid.makeCylinder(r, h, cq.Vector(*base), cq.Vector(*axis))


def layout(g: dict) -> dict:
    d = derived(g)
    D = g["cell_D"]
    hold_len = (g["N_series"] - 1) * g["brick_pitch"] + d.row_sp + D
    hold_w = (g["cells_per_row"] - 1) * d.pitch + d.row_off + D
    e = g.get("edge_gap", 0.0)            # V2: clearance between the outer cells and the enclosure
    return {"hold_len": hold_len, "hold_w": hold_w, "env_len": hold_len + 2 * e, "env_w": hold_w + 2 * e, "e": e,
            "x0": -D / 2 - e, "x1": hold_len - D / 2 + e,
            "y_in": -D / 2 - 1.0 - g["hdr_w"] / 2,
            "y_out": (g["cells_per_row"] - 1) * d.pitch + d.row_off + D / 2 + 1.0 + g["hdr_w"] / 2}


def build(params: dict | None = None, version: str = "v1") -> dict[str, list[tuple[str, cq.Shape]]]:
    """Return {group: [(body_name, shape), ...]} matching the SolidCraft bodies.
    The geometry follows params; `version` only labels the build."""
    p = params or load_params()
    g = p["geometry"]
    d = derived(g)
    H, D = g["cell_H"], g["cell_D"]
    zc = H / 2
    L = layout(g)
    hold_len, hold_w = L["hold_len"], L["hold_w"]
    env_len, env_w, e = L["env_len"], L["env_w"], L["e"]
    groups: dict[str, list] = {k: [] for k in COLOURS}

    # --- cells -------------------------------------------------------
    centres = cell_centres(g)
    cells = []
    for b, row, j, x, y in centres:
        cyl = cq.Workplane("XY").circle(D / 2).extrude(H).translate((x, y, 0))
        cells.append(cyl.val())
        groups["cells"].append((f"CELL_{row}_b{b}_{j:02d}", cyl.val()))

    # --- holders with cell holes (each hole cut separately, never as one fused compound) ---
    holes = [cq.Solid.makeCylinder(g["holder_hole_D"] / 2, H + 20, cq.Vector(x, y, -10)) for _, _, _, x, y in centres]
    for name, z in (("HOLDER_BOTTOM", -g["holder_t"] / 2), ("HOLDER_TOP", H + g["holder_t"] / 2)):
        plate = _box(env_len, env_w, g["holder_t"], (d.cx, d.cy, z)).val().cut(*holes)
        groups["holders"].append((name, plate))

    # --- busbars (one per brick, top and bottom) ----------------------
    bb_len = d.row_sp + D
    for b in range(g["N_series"]):
        xc = b * g["brick_pitch"] + d.row_sp / 2
        groups["busbars"].append((f"BUSBAR_BOTTOM_{b}", _box(bb_len, hold_w, g["busbar_t"],
                                   (xc, d.cy, -g["holder_t"] - g["busbar_t"] / 2)).val()))
        groups["busbars"].append((f"BUSBAR_TOP_{b}", _box(bb_len, hold_w, g["busbar_t"],
                                   (xc, d.cy, H + g["holder_t"] + g["busbar_t"] / 2)).val()))

    # --- base plate ---------------------------------------------------
    base_len = env_len + 2 * g["endplate_t"]
    base_w = hold_w + 2 * (1.0 + g["hdr_w"]) + 10.0                         # 556
    zb = -g["holder_t"] - g["busbar_t"] - g["base_t"] / 2
    groups["base"].append(("BASE_PLATE", _box(base_len, base_w, g["base_t"], (d.cx, d.cy, zb)).val()))

    # --- coolant port cuts (V1: one slot; V2: 10 ports between 9 webs) ---------
    port_cuts = [_box(g["channel_w"], g["ribbon_len"] + 5.0, h, (xr, d.cy, z)).val()
                 for xr in ribbon_x(g) for z, h in port_z(g)]

    # --- headers (hollow, open in x; end plates close them) -----------
    y_in, y_out = L["y_in"], L["y_out"]
    for name, yh in (("HEADER_IN", y_in), ("HEADER_OUT", y_out)):
        outer = _box(env_len, g["hdr_w"], g["hdr_h"], (d.cx, yh, zc)).val()
        inner = _box(env_len, g["hdr_w"] - 2 * g["hdr_wall"], g["hdr_h"] - 2 * g["hdr_wall"], (d.cx, yh, zc)).val()
        shp = outer.cut(inner).cut(*port_cuts)
        if g.get("port_od"):                          # V2: Z-flow ports, inlet at x-min, outlet at x-max
            if name == "HEADER_IN":
                xp, yw, s = L["x0"] + g["port_inset"], yh - g["hdr_w"] / 2, -1
            else:
                xp, yw, s = L["x1"] - g["port_inset"], yh + g["hdr_w"] / 2, 1
            bore = _cyl(g["port_id"] / 2, g["port_len"] + g["hdr_wall"] + 1.0,
                        (xp, yw - s * (g["hdr_wall"] + 0.5), zc), (0, s, 0))
            shp = shp.cut(bore)
            tube = _cyl(g["port_od"] / 2, g["port_len"], (xp, yw, zc), (0, s, 0)).cut(bore)
            groups.setdefault("ports", []).append((f"PORT_{name.split('_')[1]}", tube))
        groups["headers"].append((name, shp))

    # --- ribbons + pads -----------------------------------------------
    imprint = g.get("pad_imprint", 0.0)
    for k, xr in enumerate(ribbon_x(g)):
        rib = _box(g["ribbon_t"], g["ribbon_len"], g["ribbon_h"], (xr, d.cy, zc)).val()
        rib = rib.cut(*[c for c in port_cuts if abs(c.Center().x - xr) < 1e-6])
        groups["ribbons"].append((f"COOLANT_RIBBON_{k}", rib))
        off = g["ribbon_t"] / 2 + g["pad_t"] / 2
        for side, sx in (("A", -1), ("B", 1)):
            pad = _box(g["pad_t"], hold_w, g["ribbon_h"], (xr + sx * off, d.cy, zc)).val()
            if imprint > 0:                           # V2: cells press into the pad
                near = [c for c in cells if abs(abs(c.Center().x - xr) - (g["ribbon_t"] / 2 + g["pad_t"] + D / 2 - imprint)) < 1e-6
                        and (c.Center().x - xr) * sx > 0]
                pad = pad.cut(*near)
            groups["pads"].append((f"PAD_{side}_{k}", pad))

    # --- potting (V2): fills everything between the holders that is not cell, pad or ribbon ---
    if g.get("potting"):
        pot = _box(env_len, env_w, H, (d.cx, d.cy, zc)).val()
        envelopes = [_box(g["ribbon_t"], g["ribbon_len"], g["ribbon_h"], (xr, d.cy, zc)).val() for xr in ribbon_x(g)]
        pads = [s for _, s in groups["pads"]]
        pot = pot.cut(*cells, *envelopes, *pads)
        groups.setdefault("potting", []).append(("POTTING", pot))

    # --- end plates ----------------------------------------------------
    ep_h = H + 2 * (g["holder_t"] + g["busbar_t"]) + g["base_t"]            # 79
    ep_zc = -g["holder_t"] - g["busbar_t"] - g["base_t"] + ep_h / 2
    for name, xe in (("END_PLATE_A", -D / 2 - e - g["endplate_t"] / 2),
                     ("END_PLATE_B", hold_len - D / 2 + e + g["endplate_t"] / 2)):
        groups["endplates"].append((name, _box(g["endplate_t"], base_w, ep_h, (xe, d.cy, ep_zc)).val()))

    return {k: v for k, v in groups.items() if v}


def export_all(groups, outdir: Path, stem: str) -> None:
    """STEP assembly (named, coloured bodies), one STL of the whole module and per-part STLs
    (GitHub renders each .stl as a rotatable 3D viewer)."""
    outdir.mkdir(parents=True, exist_ok=True)
    asm = cq.Assembly(name=stem)
    for grp, items in groups.items():
        col = cq.Color(*COLOURS[grp])
        for name, shp in items:
            asm.add(shp, name=name, color=col)
    asm.save(str(outdir / f"{stem}.step"))
    allshapes = cq.Compound.makeCompound([s for items in groups.values() for _, s in items])
    cq.exporters.export(allshapes, str(outdir / f"{stem}.stl"), tolerance=0.08, angularTolerance=0.35)


def export_parts(groups, outdir: Path, stem: str) -> None:
    """Small per-part STLs: one cell, one ribbon (+ its two pads) and one header."""
    outdir.mkdir(parents=True, exist_ok=True)
    pick = {
        "cell": groups["cells"][0][1],
        "ribbon_with_pads": cq.Compound.makeCompound([groups["ribbons"][1][1]] + [s for n, s in groups["pads"] if n.endswith("_1")]),
        "header_in": groups["headers"][0][1],
    }
    if "ports" in groups:
        pick["header_in"] = cq.Compound.makeCompound([groups["headers"][0][1], groups["ports"][0][1]])
    for k, s in pick.items():
        cq.exporters.export(s, str(outdir / f"{stem}_{k}.stl"), tolerance=0.03, angularTolerance=0.2)


STEMS = {"v1": "BTMS_module_S4P46", "v2": "BTMS_module_S4P46_V2"}


if __name__ == "__main__":
    import sys
    for ver in sys.argv[1:] or ["v1", "v2"]:
        grps = build(load_params(params_path(ver)), version=ver)
        n = {k: len(v) for k, v in grps.items()}
        print(ver, "bodies per group:", n, "total", sum(n.values()))
        out = ROOT / "cad" / "export" if ver == "v1" else ROOT / "cad" / "export" / ver
        export_all(grps, out, STEMS[ver])
        export_parts(grps, out / "parts", STEMS[ver])
        print("exported to", out.relative_to(ROOT))
