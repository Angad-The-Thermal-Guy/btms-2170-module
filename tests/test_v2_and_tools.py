"""Checks added with Geometry V2: GCI, 2D conduction, multiport hydraulics, CAD traceability.  Run:  pytest -q"""
import json
import math
import re
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
import btms_sizing as bs  # noqa: E402
from btms_sizing import gci, conduction2d as c2, hydraulics as hy, structural as st, mass as ms, thermal_network as tn  # noqa: E402

P1, P2 = bs.load("v1"), bs.load("v2")


# ---------------------------------------------------------------- verification tools
def test_gci_reproduces_celik_2008_worked_example():
    # Celik et al. (2008) Table 1, first column: N = 18000, 8000, 4500 (2D); phi = 6.063, 5.972, 5.863
    h = tuple(gci.cell_size(n, 1.0, 2) for n in (18000, 8000, 4500))
    r = gci.gci(h, (6.063, 5.972, 5.863))
    assert r["r21"] == pytest.approx(1.5)
    assert r["p"] == pytest.approx(1.53, abs=0.005)
    assert r["phi_ext21"] == pytest.approx(6.1685, abs=1e-3)
    assert r["e_a21"] == pytest.approx(0.015, abs=5e-4)
    assert r["e_ext21"] == pytest.approx(0.017, abs=5e-4)
    assert r["GCI_fine21"] == pytest.approx(0.022, abs=5e-4)


def test_conduction2d_matches_analytic_full_contact():
    cell = c2.Cell2D(k_r=0.5, k_t=0.5, k_can=0.5)
    s = c2.solve(cell, 1.0, math.pi)
    rj = cell.R - cell.t_can
    exact = 1 / (math.pi * rj**2 * cell.H) * rj**2 / (4 * 0.5) + (1 / cell.H) * math.log(cell.R / rj) / (2 * math.pi * 0.5)
    assert s["T_max"] == pytest.approx(exact, rel=1e-5)


def test_conduction2d_energy_balance_strip():
    r = c2.resistances(c2.Cell2D(), 1.7685e-3)
    assert abs(r["energy_balance_err"]) < 1e-8
    assert r["R_core_2d"] > r["R_core_1d_uniform"]          # strip cooling must be worse than uniform cooling


# ---------------------------------------------------------------- physics of V2
def test_laminar_h_does_not_depend_on_flow():
    for p in (P1, P2):
        assert hy.channel(p, 4.0).h_fd == pytest.approx(hy.channel(p, 8.0).h_fd, rel=1e-12)


def test_v2_ports_and_wall():
    g = P2["geometry"]
    assert g["port_h"] == pytest.approx((g["channel_h"] - (g["n_ports"] - 1) * g["web_t"]) / g["n_ports"])
    w = st.wall_check(P2, span_m=g["port_h"] * 1e-3)
    assert g["port_h"] <= w["b_max_mm_O"]                   # web spacing satisfies the brazed (O temper) limit
    assert w["util_O"] < 1.0


def test_v2_pitch_follows_pad_imprint():
    g = P2["geometry"]
    row_sp = (g["cell_D"] + g["cell_gap"]) * math.sin(math.radians(60))
    assert g["brick_pitch"] == pytest.approx(row_sp + g["cell_D"] + 2 * g["pad_t"] + g["ribbon_t"] - 2 * g["pad_imprint"], abs=1e-9)
    assert g["pad_imprint"] == pytest.approx(P2["pad"]["compression"] * g["pad_t"])


@pytest.mark.parametrize("C", [1.0, 2.0, 3.0])
def test_v2_energy_balance(C):
    r = tn.solve(P2, C, filler="potting")
    assert abs(r["energy_balance_err"]) < 1e-9


# ---------------------------------------------------------------- CAD traceability
def test_mass_formula_matches_solidcraft_volumes_v1():
    f, c = ms.rollup(P1)["volumes_mm3"], ms.cad_volumes("v1")
    for grp, v in f.items():
        assert v == pytest.approx(c[grp], rel=1e-6), grp       # residual is SolidCraft's typed 169.2102 mm


def test_cad_verification_report_passes():
    path = ROOT / "cad" / "verification.json"
    if not path.exists():
        pytest.skip("run python cad/verify_geometry.py first (needs CadQuery)")
    rep = json.loads(path.read_text())
    for ver in ("v1", "v2"):
        assert rep[ver]["pass"], ver
        assert rep[ver]["worst_rel_volume_err"] < 1e-6


def _sc_params():
    with zipfile.ZipFile(ROOT / "cad" / "BTMS_module_S4P46.sc") as z:
        doc = json.loads(z.read("document.json"))
    vals = {q["name"]: q["expr"] for q in doc["params"]}
    pitch = next(f["pattern"]["spacing2"] for f in doc["features"] if f["name"] == "CELL_ARRAY")
    return vals, float(pitch)


def test_v1_yaml_matches_solidcraft_parameter_table():
    vals, pitch = _sc_params()
    g = P1["geometry"]
    literal = {k: float(v) for k, v in vals.items() if re.fullmatch(r"[0-9.]+", v)}
    pairs = {"cell_D": "cell_D", "cell_H": "cell_H", "cell_gap": "cell_gap", "cells_per_row": "cells_per_row",
             "N_series": "N_series", "ribbon_t": "ribbon_t", "ribbon_wall": "ribbon_wall", "ribbon_h": "ribbon_h",
             "pad_t": "pad_t", "holder_t": "holder_t", "busbar_t": "busbar_t", "base_t": "base_t",
             "endplate_t": "endplate_t", "hdr_w": "hdr_w", "hdr_wall": "hdr_wall", "hdr_h": "hdr_h", "rows_per_grp": "rows_per_brick"}
    for sc, yk in pairs.items():
        assert literal[sc] == pytest.approx(g[yk]), sc
    assert pitch == pytest.approx(g["brick_pitch"])


def test_v2_yaml_matches_solidcraft_v2_script():
    script = json.loads((ROOT / "cad" / "v2" / "BTMS_module_S4P46_V2.solidcraft.json").read_text())
    vals = {c["params"]["name"]: c["params"]["expression"] for c in script["commands"] if c["command"] == "parameters.add"}
    g = P2["geometry"]
    for sc, yk in {"cell_D": "cell_D", "ribbon_t": "ribbon_t", "ribbon_wall": "ribbon_wall", "ribbon_h": "ribbon_h",
                   "ribbon_len": "ribbon_len", "pad_t": "pad_t", "n_ports": "n_ports", "web_t": "web_t",
                   "edge_gap": "edge_gap", "port_od": "port_od", "port_id": "port_id", "port_len": "port_len",
                   "port_inset": "port_inset"}.items():
        assert float(vals[sc]) == pytest.approx(g[yk]), sc
    assert float(vals["pad_comp"]) == pytest.approx(P2["pad"]["compression"])


def test_results_pipeline_with_synthetic_cfd(tmp_path):
    """Fill results.yaml with the hand-calc values themselves: every row must come out 'yes'."""
    import yaml
    sys.path.insert(0, str(ROOT / "results"))
    import build_results as br
    data = yaml.safe_load(open(ROOT / "results" / "results.yaml"))
    for run in data["runs"]:
        pred = br.predictions(run)
        for k in list(run):
            if k in pred:
                run[k] = [float(x) for x in pred[k]] if isinstance(pred[k], list) else float(pred[k])
        run["mesh_cells"], run["energy_balance_rel"] = 1e6, 1e-4
    for g in data["gci"]:
        g["cells"], g["values"] = [18000, 8000, 4500], [6.063, 5.972, 5.863]
    src = tmp_path / "r.yaml"; src.write_text(yaml.safe_dump(data))
    done, total, text = br.main(src, tmp_path / "R.md")
    assert done == total and "| NO |" not in text and "| pending |" not in text
