"""
PyFluent driver for the CFD ladder in docs/05_cfd_analysis_plan.md (models M0-M3, steady CHT / hydraulics).

    STATUS: WRITTEN, NOT YET EXECUTED.  Target: Ansys Fluent 2025 R2 (full licence), ansys-fluent-core 0.2x.
    Settings-API paths move between releases: before the first run, check each one with tab-completion
    (solver.settings.setup.<TAB>) and fix what differs. Every value comes from cfd/case.yaml and
    params/module*.yaml, so a parameter change re-runs the same case without GUI steps.

Usage
-----
    python cfd/pyfluent/setup_and_run.py --mesh M1_v2_medium.msh.h5 --model M1 --version v2 --crate 2 --flow 4

Mesh contract (docs/03_meshing_strategy.md): z = 35 mm symmetry plane named `sym_z`; zones named from the
STEP body names in lower case - one solid zone per cell (`cell_a_b1_07`, ...), `ribbon_*`, `pad_*`,
`potting` or `gap_air`, fluid `fluid_ports` (or `fluid_slot`), `fluid_header_in/out`; boundaries `inlet`, `outlet`.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "analysis"))
sys.path.insert(0, str(ROOT / "cad"))
import btms_sizing as bs  # noqa: E402
from btms_sizing import heat  # noqa: E402


def case_values(p: dict, case: dict, c_rate: float, flow_lpm: float, half: bool) -> dict:
    g = p["geometry"]
    v_cell = math.pi * (g["cell_D"] * 1e-3 / 2) ** 2 * g["cell_H"] * 1e-3
    m = case["materials"]["coolant"]
    rho_in = m["rho"][1]                                     # 25 C row
    n_rib = g["N_series"] - 1
    mdot_module = rho_in * flow_lpm / 60000.0
    k = 0.5 if half else 1.0                                 # half model carries half the flow and half the heat
    return {"q_vol": heat.cell_heat(p, c_rate) / v_cell,     # W/m3, unchanged by symmetry
            "mdot_ribbon": k * mdot_module / n_rib, "mdot_module": k * mdot_module,
            "T_in_K": case["operating_points"]["T_in_C"] + 273.15}


def cell_axes(p: dict) -> dict:
    """Zone name -> cell axis origin [m], for the per-cell cylindrical-orthotropic materials."""
    import build_model as bm                                 # same layout as the verified CAD
    out = {}
    for b, row, j, x, y in bm.cell_centres(p["geometry"]):
        out[f"cell_{row.lower()}_b{b}_{j:02d}"] = (x * 1e-3, y * 1e-3, 0.0)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mesh", required=True)
    ap.add_argument("--model", default="M1", choices=["M0", "M1", "M2", "M3"])
    ap.add_argument("--version", default="v2", choices=["v1", "v2"])
    ap.add_argument("--crate", type=float, default=2.0)
    ap.add_argument("--flow", type=float, default=4.0, help="module flow, L/min")
    ap.add_argument("--filler", default=None, help="air | potting (default from params)")
    ap.add_argument("--iters", type=int, default=4000)
    a = ap.parse_args()

    case = yaml.safe_load(open(ROOT / "cfd" / "case.yaml"))
    p = bs.load(a.version)
    filler = a.filler or p["interstitial"].get("filler", "air")
    half = case["boundary_conditions"]["symmetry_z35"]
    cv = case_values(p, case, a.crate, a.flow, half)
    print("case:", a.model, a.version, filler, cv)

    import ansys.fluent.core as pyfluent
    solver = pyfluent.launch_fluent(mode="solver", precision=case["solver"]["precision"], dimension=3,
                                    processor_count=case["solver"]["processes"])
    s = solver.settings
    s.file.read_mesh(file_name=a.mesh)
    s.mesh.check()

    # ---- models (docs/04 section 2) ---------------------------------------
    s.setup.models.energy.enabled = case["models"]["energy"]
    s.setup.models.viscous.model = case["models"]["viscous"]

    # ---- materials (docs/04 section 3) ------------------------------------
    M = case["materials"]
    mats = s.setup.materials
    for name, key in (("al3003", "aluminium_3003"), ("pad", "gap_pad_" + a.version), ("potting", "potting"),
                      ("air_stagnant", "air_stagnant"), ("holder_pc", "holder_pc")):
        mats.solid.create(name)
        mats.solid[name].density.value = M[key]["rho"]
        mats.solid[name].specific_heat.value = M[key]["cp"]
        mats.solid[name].thermal_conductivity.value = M[key]["k"]
    # one material per cell, so each has its own axis (Fluent defines the orthotropic axis per material)
    axes = cell_axes(p)
    for zone, origin in axes.items():
        mats.solid.create(f"m_{zone}")
        m = mats.solid[f"m_{zone}"]
        m.density.value = M["cell"]["rho"]; m.specific_heat.value = M["cell"]["cp"]
        m.thermal_conductivity.option = "cylindrical-orthotropic"
        m.thermal_conductivity.cylindrical_orthotropic = {
            "axis_origin": list(origin), "axis_direction": [0, 0, 1],
            "radial_conductivity": M["cell"]["k_radial"], "tangential_conductivity": M["cell"]["k_tangential"],
            "axial_conductivity": M["cell"]["k_axial"]}
    mats.fluid.create("meg50")
    meg = mats.fluid["meg50"]; c = M["coolant"]
    for prop, key in (("density", "rho"), ("specific_heat", "cp"), ("thermal_conductivity", "k"), ("viscosity", "mu")):
        getattr(meg, prop).option = "piecewise-linear"
        getattr(meg, prop).piecewise_linear = {"data_points": list(zip(c["T_K"], c[key]))}

    # ---- cell zones ------------------------------------------------------------
    cz = s.setup.cell_zone_conditions
    for name in cz.fluid.keys():
        cz.fluid[name].general.material = "meg50"
    for name in cz.solid.keys():
        zone = cz.solid[name]
        if name in axes:
            zone.general.material = f"m_{name}"
            zone.sources.enable = True
            zone.sources.terms = {"energy": [{"option": "value", "value": cv["q_vol"]}]}
        elif name.startswith("ribbon") or name.startswith("header") or name.startswith("port"):
            zone.general.material = "al3003"
        elif name.startswith("pad"):
            zone.general.material = "pad"
        elif name in ("potting", "gap_air", "gap"):
            zone.general.material = "potting" if filler == "potting" else "air_stagnant"
        elif name.startswith("holder"):
            zone.general.material = "holder_pc"

    # ---- boundary conditions (docs/04 section 4) ----------------------------
    bc = s.setup.boundary_conditions
    bc.set_zone_type(zone_list=["inlet"], new_type="mass-flow-inlet")
    inl = bc.mass_flow_inlet["inlet"]
    inl.momentum.mass_flow_rate.value = cv["mdot_module"] if a.model == "M3" else cv["mdot_ribbon"]
    inl.thermal.total_temperature.value = cv["T_in_K"]
    out = bc.pressure_outlet["outlet"]
    out.momentum.gauge_pressure.value = case["boundary_conditions"]["outlet"]["gauge_Pa"]
    out.thermal.backflow_total_temperature.value = cv["T_in_K"]
    # pad-to-can contact resistance: thin-wall resistance on the pad/cell interface walls
    r_c = case["boundary_conditions"]["pad_to_can_contact_m2K_W"]
    for name in bc.wall.keys():
        if "pad" in name and "cell" in name:
            w = bc.wall[name]
            w.thermal.material = "pad"
            w.thermal.wall_thickness.value = r_c * M["gap_pad_" + a.version]["k"]     # R'' = t / k
    # external walls: adiabatic (default zero heat flux); sym_z set as symmetry in the mesh

    # ---- methods and convergence (docs/04 section 5) ------------------------
    me = case["methods"]
    m = s.solution.methods
    m.p_v_coupling.flow_scheme = me["p_v_coupling"]
    m.pseudo_time_method.formulation.coupled_solver = me["pseudo_time"]
    m.gradient_scheme = me["gradient"]
    m.spatial_discretization.discretization_scheme = {"pressure": me["pressure"], "mom": me["momentum"],
                                                      "temperature": me["energy"]}
    for eq, crit in case["convergence"]["residuals"].items():
        s.solution.monitor.residual.equations[eq].absolute_criteria = crit

    # ---- reports used by results/build_results.py ------------------------------
    rd = s.solution.report_definitions
    cells = [z for z in cz.solid.keys() if z in axes]
    rd.volume.create("t_max_cells"); rd.volume["t_max_cells"].report_type = "volume-max"
    rd.volume["t_max_cells"].field = "temperature"; rd.volume["t_max_cells"].cell_zones = cells
    rd.surface.create("t_out"); rd.surface["t_out"].report_type = "surface-massavg"
    rd.surface["t_out"].field = "temperature"; rd.surface["t_out"].surface_names = ["outlet"]
    rd.surface.create("p_in"); rd.surface["p_in"].report_type = "surface-areaavg"
    rd.surface["p_in"].field = "total-pressure"; rd.surface["p_in"].surface_names = ["inlet"]

    # ---- run ------------------------------------------------------------------------
    s.solution.initialization.hybrid_initialize()
    s.solution.run_calculation.iterate(iter_count=a.iters)
    tag = f"{a.model}_{a.version}_{filler}_{a.crate:g}C_{a.flow:g}Lpm"
    s.file.write(file_type="case-data", file_name=str(ROOT / "cfd" / "results" / f"{tag}.cas.h5"))
    print("done:", tag, "-> fill results/results.yaml, then run python results/build_results.py")
    solver.exit()


if __name__ == "__main__":
    main()
