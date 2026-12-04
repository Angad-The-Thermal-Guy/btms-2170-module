"""
PyFluent driver for Model A (ribbon strip, steady conjugate heat transfer).

TEMPLATE - not yet executed. Written against the PyFluent settings API
(ansys-fluent-core 0.2x). Settings paths change between Fluent releases:
check each one with tab-completion (solver.settings.setup.<TAB>) before
the first run. Named selections must match cfd/CFD_SETUP.md section 3.

    python cfd/pyfluent_setup.py --mesh model_A_medium.msh.h5 --crate 2 --flow 4
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from btms_sizing import heat  # noqa: E402
from btms_sizing.properties import coolant  # noqa: E402


def case_values(p: dict, c_rate: float, flow_lpm: float) -> dict:
    g = p["geometry"]
    v_cell = math.pi * (g["cell_D"] * 1e-3 / 2) ** 2 * g["cell_H"] * 1e-3
    f = coolant(p)
    n_rib = g["N_series"] - 1
    return {
        "q_vol": heat.cell_heat(p, c_rate) / v_cell,                       # W/m3
        "mdot_ribbon": f.rho * flow_lpm / 60000.0 / n_rib,                  # kg/s
        "T_in_K": p["coolant"]["T_in_C"] + 273.15,
        "cell_rho": p["cell"]["mass_g"] / 1000 / v_cell,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mesh", required=True)
    ap.add_argument("--crate", type=float, default=2.0)
    ap.add_argument("--flow", type=float, default=4.0, help="module flow, L/min")
    ap.add_argument("--procs", type=int, default=8)
    ap.add_argument("--iters", type=int, default=3000)
    a = ap.parse_args()

    p = yaml.safe_load(open(ROOT / "params" / "module.yaml"))
    cv = case_values(p, a.crate, a.flow)
    print("case:", cv)

    import ansys.fluent.core as pyfluent
    solver = pyfluent.launch_fluent(mode="solver", precision="double", dimension=3, processor_count=a.procs)
    s = solver.settings
    s.file.read_mesh(file_name=a.mesh)
    s.mesh.check()

    # ---- models (CFD_SETUP section 5) -----------------------------------
    s.setup.models.energy.enabled = True
    s.setup.models.viscous.model = "laminar"

    # ---- materials (section 6) ------------------------------------------
    mats = s.setup.materials
    mats.solid.create("cell_2170")
    cell = mats.solid["cell_2170"]
    cell.density.value = cv["cell_rho"]
    cell.specific_heat.value = p["cell"]["cp"]
    cell.thermal_conductivity.option = "cylindrical-orthotropic"
    cell.thermal_conductivity.cylindrical_orthotropic = {
        "axis_origin": [0, 0, 0], "axis_direction": [0, 0, 1],
        "radial_conductivity": p["cell"]["k_radial"],
        "tangential_conductivity": p["cell"]["k_axial"],
        "axial_conductivity": p["cell"]["k_axial"],
    }  # NOTE: each cell needs its own axis origin -> set per cell zone or use a UDF/expression

    mats.solid.create("al3003")
    mats.solid["al3003"].density.value = 2730
    mats.solid["al3003"].specific_heat.value = 893
    mats.solid["al3003"].thermal_conductivity.value = p["ribbon_material"]["k"]

    mats.solid.create("gap_pad")
    mats.solid["gap_pad"].density.value = 3000
    mats.solid["gap_pad"].specific_heat.value = 1000
    mats.solid["gap_pad"].thermal_conductivity.value = p["pad"]["k"]

    mats.fluid.create("meg50")
    meg = mats.fluid["meg50"]
    # piecewise-linear in T [K] (CFD_SETUP section 6 table)
    T = [288.15, 298.15, 308.15, 318.15]
    meg.density.option = "piecewise-linear"
    meg.density.piecewise_linear = {"data_points": list(zip(T, [1067.5, 1062.2, 1056.5, 1050.3]))}
    meg.specific_heat.option = "piecewise-linear"
    meg.specific_heat.piecewise_linear = {"data_points": list(zip(T, [3285, 3338, 3388, 3436]))}
    meg.thermal_conductivity.option = "piecewise-linear"
    meg.thermal_conductivity.piecewise_linear = {"data_points": list(zip(T, [0.3861, 0.3922, 0.3984, 0.4046]))}
    meg.viscosity.option = "piecewise-linear"
    meg.viscosity.piecewise_linear = {"data_points": list(zip(T, [4.376e-3, 3.156e-3, 2.384e-3, 1.872e-3]))}

    # ---- cell zones ------------------------------------------------------
    cz = s.setup.cell_zone_conditions
    cz.fluid["fluid_slot"].general.material = "meg50"
    for name in cz.solid.keys():
        zone = cz.solid[name]
        if name.startswith("solid_cells"):
            zone.general.material = "cell_2170"
            zone.sources.enable = True
            zone.sources.terms = {"energy": [{"option": "value", "value": cv["q_vol"]}]}
        elif name.startswith("solid_ribbon"):
            zone.general.material = "al3003"
        elif name.startswith("solid_pads"):
            zone.general.material = "gap_pad"

    # ---- boundary conditions (section 7) -------------------------------
    bc = s.setup.boundary_conditions
    bc.set_zone_type(zone_list=["inlet"], new_type="mass-flow-inlet")
    inl = bc.mass_flow_inlet["inlet"]
    inl.momentum.mass_flow_rate.value = cv["mdot_ribbon"]
    inl.thermal.total_temperature.value = cv["T_in_K"]
    out = bc.pressure_outlet["outlet"]
    out.momentum.gauge_pressure.value = 0.0
    out.thermal.backflow_total_temperature.value = cv["T_in_K"]
    # external walls adiabatic = default zero heat flux; sym_cut planes set as symmetry in meshing

    # ---- methods (section 8) ---------------------------------------------
    m = s.solution.methods
    m.p_v_coupling.flow_scheme = "Coupled"
    m.pseudo_time_method.formulation.coupled_solver = "global-time-step"
    m.gradient_scheme = "least-square-cell-based"
    m.spatial_discretization.discretization_scheme = {"pressure": "second-order", "mom": "second-order-upwind",
                                                      "temperature": "second-order-upwind"}
    res = s.solution.monitor.residual.equations
    res["continuity"].absolute_criteria = 1e-5
    res["energy"].absolute_criteria = 1e-8

    # ---- report definitions ------------------------------------------------
    rd = s.solution.report_definitions
    rd.volume.create("t_max_cells"); rd.volume["t_max_cells"].report_type = "volume-max"
    rd.volume["t_max_cells"].field = "temperature"; rd.volume["t_max_cells"].cell_zones = [z for z in cz.solid.keys() if z.startswith("solid_cells")]
    rd.surface.create("t_out"); rd.surface["t_out"].report_type = "surface-massavg"
    rd.surface["t_out"].field = "temperature"; rd.surface["t_out"].surface_names = ["outlet"]
    rd.surface.create("p_in"); rd.surface["p_in"].report_type = "surface-areaavg"
    rd.surface["p_in"].field = "total-pressure"; rd.surface["p_in"].surface_names = ["inlet"]

    # ---- run ------------------------------------------------------------------
    s.solution.initialization.hybrid_initialize()
    s.solution.run_calculation.iterate(iter_count=a.iters)
    tag = f"modelA_{a.crate:g}C_{a.flow:g}Lpm"
    s.file.write(file_type="case-data", file_name=str(ROOT / "cfd" / "results" / f"{tag}.cas.h5"))
    print("done:", tag)
    solver.exit()


if __name__ == "__main__":
    main()
