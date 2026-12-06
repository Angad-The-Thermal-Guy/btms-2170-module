"""Mass and energy-density roll-up.

rollup(p)          closed-form volumes from the parameters (V1 bodies are prisms and cylinders)
from_cad(p, ver)   volumes measured by SolidCraft on the verified model (cad/solidcraft/<ver>_measured.json)
                   x material densities; used for V2, whose potting and imprinted pads have no simple formula.
tests/ checks that the two agree for V1 group by group.

Material assumptions (not specified in the CAD):
  ribbons, headers, base plate, end plates : aluminium, 2700 kg/m3
  busbars                                  : aluminium, 2700 kg/m3
  holders                                  : polycarbonate, 1200 kg/m3
  thermal pads                             : silicone gap pad, 3000 kg/m3
  coolant inventory                        : 50/50 EG-water
"""
from __future__ import annotations

import math

from .geometry import MM
from .heat import module_electrical
from .properties import coolant

RHO = {"al": 2700.0, "pc": 1200.0, "pad": 3000.0}

GROUP_OF_PREFIX = [("CELL", "cells"), ("COOLANT_RIBBON", "ribbons"), ("PAD", "pads"), ("HEADER", "headers"),
                   ("HOLDER", "holders"), ("BASE", "base"), ("BUSBAR", "busbars"), ("END_PLATE", "endplates"),
                   ("POTTING", "potting"), ("PORT", "ports")]
DENSITY = {"ribbons": RHO["al"], "headers": RHO["al"], "base": RHO["al"], "endplates": RHO["al"], "busbars": RHO["al"],
           "ports": RHO["al"], "holders": RHO["pc"], "pads": RHO["pad"]}


def cad_volumes(version: str) -> dict:
    """mm3 per group, summed from SolidCraft's own body measurements."""
    import json
    from .params import ROOT
    data = json.loads((ROOT / "cad" / "solidcraft" / f"{version}_measured.json").read_text())
    out: dict = {}
    for name, b in data.items():
        grp = next(g for pre, g in GROUP_OF_PREFIX if name.startswith(pre))
        out[grp] = out.get(grp, 0.0) + b["volume_mm3"]
    return out


def from_cad(p: dict, version: str) -> dict:
    g = p["geometry"]
    e = module_electrical(p)
    v = cad_volumes(version)
    kg = {"cells": e["n_cells"] * p["cell"]["mass_g"] / 1000}
    for grp, vol in v.items():
        if grp == "cells":
            continue
        rho = p["interstitial"]["potting_rho"] if grp == "potting" else DENSITY[grp]
        kg[grp] = vol * 1e-9 * rho
    # coolant inventory: ribbon ports + header hollows
    pitch = g["cell_D"] + g["cell_gap"]
    row_sp = pitch * math.sin(math.radians(60))
    hold_len = (g["N_series"] - 1) * g["brick_pitch"] + row_sp + g["cell_D"] + 2 * g.get("edge_gap", 0.0)
    n_ports = g.get("n_ports", 1)
    port_area = g["channel_w"] * (g["port_h"] if n_ports > 1 else g["channel_h"]) * n_ports
    v_cool = (g["N_series"] - 1) * port_area * g["ribbon_len"] + 2 * hold_len * (g["hdr_w"] - 2 * g["hdr_wall"]) * (g["hdr_h"] - 2 * g["hdr_wall"])
    kg["coolant"] = v_cool * 1e-9 * coolant(p).rho
    total = sum(kg.values())
    env = {"x": hold_len + 2 * g["endplate_t"], "y": (g["cells_per_row"] - 1) * pitch + pitch / 2 + g["cell_D"] + 2 * (1 + g["hdr_w"]) + 10,
           "z": g["cell_H"] + 2 * (g["holder_t"] + g["busbar_t"]) + g["base_t"]}
    vol_L = env["x"] * env["y"] * env["z"] * 1e-6
    return {"kg": kg, "total_kg": total, "cell_mass_fraction": kg["cells"] / total,
            "Wh_per_kg": e["kWh"] * 1000 / total, "envelope_mm": env, "Wh_per_L": e["kWh"] * 1000 / vol_L,
            "coolant_volume_mL": v_cool * 1e-3, "volumes_mm3": v,
            "note": "envelope = base plate footprint x height; the V2 port stubs (15 mm) are not counted"}


def rollup(p: dict) -> dict:
    g = p["geometry"]
    e = module_electrical(p)
    n = e["n_cells"]
    pitch = g["cell_D"] + g["cell_gap"]
    row_sp = pitch * math.sin(math.radians(60))
    hold_len = (g["N_series"] - 1) * g["brick_pitch"] + row_sp + g["cell_D"]
    hold_w = (g["cells_per_row"] - 1) * pitch + pitch / 2 + g["cell_D"]
    nr = g["N_series"] - 1
    v = {}  # mm3
    v["ribbons"] = nr * (g["ribbon_t"] * g["ribbon_len"] * g["ribbon_h"] - g["channel_w"] * g["ribbon_len"] * g["channel_h"])
    v["headers"] = 2 * hold_len * (g["hdr_w"] * g["hdr_h"] - (g["hdr_w"] - 2 * g["hdr_wall"]) * (g["hdr_h"] - 2 * g["hdr_wall"])) \
        - 2 * nr * g["channel_w"] * g["channel_h"] * g["hdr_wall"]          # slot penetrations through the inner wall
    base_len, base_w = hold_len + 2 * g["endplate_t"], hold_w + 2 * (1 + g["hdr_w"]) + 10
    v["base"] = base_len * base_w * g["base_t"]
    v["endplates"] = 2 * g["endplate_t"] * base_w * (g["cell_H"] + 2 * (g["holder_t"] + g["busbar_t"]) + g["base_t"])
    v["busbars"] = 2 * g["N_series"] * (row_sp + g["cell_D"]) * hold_w * g["busbar_t"]
    v["holders"] = 2 * (hold_len * hold_w - n * math.pi * (g["holder_hole_D"] / 2) ** 2) * g["holder_t"]
    v["pads"] = 2 * nr * g["pad_t"] * hold_w * g["ribbon_h"]
    v_cool = nr * g["channel_w"] * g["ribbon_len"] * g["channel_h"] + 2 * hold_len * (g["hdr_w"] - 2 * g["hdr_wall"]) * (g["hdr_h"] - 2 * g["hdr_wall"])
    kg = {
        "cells": n * p["cell"]["mass_g"] / 1000,
        "ribbons": v["ribbons"] * 1e-9 * RHO["al"], "headers": v["headers"] * 1e-9 * RHO["al"],
        "base": v["base"] * 1e-9 * RHO["al"], "endplates": v["endplates"] * 1e-9 * RHO["al"],
        "busbars": v["busbars"] * 1e-9 * RHO["al"], "holders": v["holders"] * 1e-9 * RHO["pc"],
        "pads": v["pads"] * 1e-9 * RHO["pad"], "coolant": v_cool * 1e-9 * coolant(p).rho,
    }
    total = sum(kg.values())
    env = {"x": base_len, "y": base_w, "z": g["cell_H"] + 2 * (g["holder_t"] + g["busbar_t"]) + g["base_t"]}
    vol_L = env["x"] * env["y"] * env["z"] * 1e-6
    return {"kg": kg, "total_kg": total, "cell_mass_fraction": kg["cells"] / total,
            "Wh_per_kg": e["kWh"] * 1000 / total, "envelope_mm": env, "Wh_per_L": e["kWh"] * 1000 / vol_L,
            "coolant_volume_mL": v_cool * 1e-3, "volumes_mm3": v}
