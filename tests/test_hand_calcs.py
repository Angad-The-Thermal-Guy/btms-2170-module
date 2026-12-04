"""Hand-calculation checks for the sizing package.  Run:  pytest -q"""
import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
import btms_sizing as bs  # noqa: E402
from btms_sizing import geometry as ge, heat, hydraulics as hy, manifold as mf, thermal_network as tn, structural as st  # noqa: E402

P = bs.load()


def test_module_rating_matches_model3_brick():
    e = heat.module_electrical(P)
    assert e["n_cells"] == 184 and e["n_parallel"] == 46
    assert e["V_nom"] == pytest.approx(14.4)
    assert e["kWh"] == pytest.approx(3.312)


def test_cad_layout_is_consistent():
    g = P["geometry"]
    pitch = g["cell_D"] + g["cell_gap"]
    row_sp = pitch * math.sin(math.radians(60))
    # row B of brick k to row A of brick k+1 = D + pad + ribbon + pad
    assert g["brick_pitch"] - row_sp == pytest.approx(g["cell_D"] + 2 * g["pad_t"] + g["ribbon_t"], abs=1e-4)
    assert g["channel_w"] == pytest.approx(g["ribbon_t"] - 2 * g["ribbon_wall"])
    assert g["channel_h"] == pytest.approx(g["ribbon_h"] - 2 * g["ribbon_wall"])


def test_hydraulic_diameter():
    _, _, Dh = ge.rect_duct(1.2e-3, 55.2e-3)
    assert Dh == pytest.approx(4 * 1.2 * 55.2 / (2 * (1.2 + 55.2)) * 1e-3)


def test_shah_london_limits():
    assert hy.fRe_fanning(1e-9) == pytest.approx(24.0, rel=1e-6)       # parallel plates
    assert hy.fRe_fanning(1.0) == pytest.approx(14.23, rel=5e-3)       # square duct
    assert hy.nu_H1(1e-9) == pytest.approx(8.235, rel=1e-6)
    assert hy.nu_T(1e-9) == pytest.approx(7.541, rel=1e-6)


def test_flow_is_laminar_and_pressure_drop_matches_hand_calc():
    c = hy.channel(P)
    assert c.Re < 2300
    # dp = 2 C mu L v / Dh^2
    from btms_sizing.properties import coolant
    f = coolant(P)
    assert c.dp_friction == pytest.approx(2 * c.fRe * f.mu * 0.518 * c.v / c.Dh**2, rel=1e-9)


def test_heat_generation():
    assert heat.cell_heat(P, 2.0) == pytest.approx(10.0**2 * 0.020)


def test_contact_half_width():
    a = ge.contact_half_width(10.5e-3, 0.15e-3)
    assert a == pytest.approx(math.sqrt(2 * 10.5e-3 * 0.15e-3 - (0.15e-3) ** 2))


def test_manifold_conserves_mass_and_is_symmetric_for_Z():
    for layout in ("U", "Z"):
        r = mf.solve(P, layout)
        assert sum(r["share"]) == pytest.approx(1.0, abs=1e-9)
    rz = mf.solve(P, "Z")
    assert rz["share"][0] == pytest.approx(rz["share"][2], rel=1e-9)


@pytest.mark.parametrize("filler", ["air", "potting"])
def test_thermal_network_energy_balance(filler):
    r = tn.solve(P, 2.0, filler=filler)
    assert abs(r["energy_balance_err"]) < 1e-9
    assert r["T_can_min"] > P["coolant"]["T_in_C"]


def test_outer_rows_are_the_uncooled_ones():
    rib = ge.ribbon_of_row(4)
    assert rib[0] is None and rib[-1] is None
    assert rib[1:-1] == [0, 0, 1, 1, 2, 2]


def test_wall_stress_formula():
    w = st.wall_check(P, span_m=10e-3)
    assert w["sigma_MPa"] == pytest.approx(2e5 * 0.01**2 / (2 * 0.0004**2) / 1e6)


def test_cylinder_pair_shape_factor_limits_to_known_value():
    # S/L for d/r = 22/10.5: 2 pi / acosh(1.195)
    S = ge.cylinder_pair_shape_factor(10.5, 22.0, 1.0)
    assert S == pytest.approx(2 * math.pi / math.acosh((22**2 - 2 * 10.5**2) / (2 * 10.5**2)))
