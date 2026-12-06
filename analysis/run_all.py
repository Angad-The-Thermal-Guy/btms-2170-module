"""Run every calculation for Geometry V1 (as I designed it) and V2 (released design),
write results/ and every README figure in a light and a dark version.

    python analysis/run_all.py          # ~30 s
"""
from __future__ import annotations

import copy
import csv
import json
import math
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Circle, Rectangle, Patch
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import btms_sizing as bs  # noqa: E402
from btms_sizing import (heat, hydraulics as hy, manifold as mf, thermal_network as tn, structural as st,  # noqa: E402
                         mass as ms, assess as A, conduction2d as c2, gci)
from btms_sizing.geometry import geom, contact_half_width  # noqa: E402
from btms_sizing.params import variant  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"; RES.mkdir(exist_ok=True)
IMG = ROOT / "docs" / "images"; IMG.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------- themes (validated palette, both modes)
THEMES = {
    "light": dict(bg="#ffffff", ink="#191919", ink2="#666666", grid="#e6e6e6", axis="#bdbdbd",
                  s=["#257de0", "#f47230", "#00b894", "#f2a600"], muted="#9aa3ab",
                  seq=["#fde9dc", "#f9b98f", "#f47230", "#c4500f", "#7a2e05"], suffix=""),
    "dark": dict(bg="#191919", ink="#efefef", ink2="#9c9c9c", grid="#333333", axis="#555555",
                 s=["#338ced", "#e76624", "#00a888", "#d28e05"], muted="#6b737b",
                 seq=["#3a2417", "#7a3a14", "#c4500f", "#f47230", "#f9c9a8"], suffix="_dark"),
}
TH = THEMES["light"]


def set_theme(name):
    global TH
    TH = THEMES[name]
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": TH["axis"], "axes.labelcolor": TH["ink"],
        "xtick.color": TH["ink2"], "ytick.color": TH["ink2"], "axes.grid": True, "grid.color": TH["grid"],
        "grid.linewidth": 0.8, "axes.spines.top": False, "axes.spines.right": False, "axes.titleweight": "bold",
        "axes.titlesize": 11, "axes.titlecolor": TH["ink"], "legend.frameon": False, "figure.dpi": 150,
        "lines.linewidth": 2, "axes.facecolor": TH["bg"], "figure.facecolor": TH["bg"], "text.color": TH["ink"],
        "legend.labelcolor": TH["ink"], "axes.axisbelow": True,
    })


def seq_cmap():
    return LinearSegmentedColormap.from_list("temp_" + TH["suffix"], TH["seq"])


def savefig(fig, name):
    out = IMG / f"{name}{TH['suffix']}.png"
    fig.savefig(out, bbox_inches="tight", facecolor=TH["bg"])
    plt.close(fig)
    print("figure", out.name)


def both(fn, *a, **k):
    for mode in ("light", "dark"):
        set_theme(mode)
        fn(*a, **k)
    set_theme("light")


def _csv(path, rows):
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    print("wrote", path.relative_to(ROOT))


def jsonable(o):
    if isinstance(o, dict):
        return {k: jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [jsonable(v) for v in o]
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.floating, np.integer, np.bool_)):
        return o.item()
    return o


# ================================================================ calculations
def version_block(p: dict, version: str) -> dict:
    G = geom(p)
    s: dict = {"version": version}
    s["module"] = heat.module_electrical(p)
    s["heat"] = [{"C_rate": c["C_rate"], "I_cell_A": heat.cell_current(p, c["C_rate"]),
                  "Q_cell_W": heat.cell_heat(p, c["C_rate"]),
                  "Q_module_W": heat.cell_heat(p, c["C_rate"]) * G.n_cells} for c in p["cases"]]
    ch = hy.channel(p)
    s["channel"] = ch.dict()
    s["manifold"] = {L: mf.solve(p, L) for L in ("U", "Z")}
    Q_m3s = p["coolant"]["flow_Lpm"] * hy.LPM
    R_rib = hy.laminar_resistance(p, G.ch_w, G.port_h, G.L) / G.n_ports
    # module dp = header network (laminar) + the developing/minor losses of one ribbon
    s["dp_module_Pa"] = s["manifold"]["Z"]["dp_total_Pa"] + (ch.dp_channel - R_rib * Q_m3s / G.n_ribbons)
    s["pump_W"] = Q_m3s * s["dp_module_Pa"] / p["coolant"]["pump_eff"]
    fill = A.filler_of(p)
    s["filler"] = fill
    s["thermal"] = {}
    for f in (("air", "potting") if version == "v1" else ("potting",)):
        for c in p["cases"]:
            s["thermal"][f"{c['name']}_{f}"] = A.hotspot(p, c["C_rate"], filler=f)
    s["contact"] = tn.contact_resistance(p, ch.h_fd)
    s["cell_interior_2d"] = A.r2d(p)
    s["gap_R_KperW"] = {"air": 1 / tn.gap_conductance(p, "air"), "potting": 1 / tn.gap_conductance(p, "potting")}
    s["core_rise_1d_2C_K"] = tn.core_rise(p, heat.cell_heat(p, 2.0))
    m_cell, cp_cell = p["cell"]["mass_g"] / 1000, p["cell"]["cp"]
    s["transient_outer_row_2C_30min_K"] = {
        f: tn.lumped_transient(heat.cell_heat(p, 2.0), s["gap_R_KperW"][f], m_cell, cp_cell, 1800) for f in ("air", "potting")}
    s["tau_outer_row_s"] = {f: s["gap_R_KperW"][f] * m_cell * cp_cell for f in ("air", "potting")}
    span = G.port_h if G.n_ports > 1 else None
    s["wall"] = st.wall_check(p, span_m=span)
    s["mass"] = ms.from_cad(p, version)
    s["developing_flow_band"] = {c["name"]: A.hotspot(p, c["C_rate"], h_basis="dev")["T_hot"] for c in p["cases"]}
    return s


def evolution(p1: dict, p2: dict) -> list[dict]:
    """S0 -> S3. S1 and S2 are analysis variants of the V1 geometry; S3 is the built V2."""
    s1 = variant(p1, **{"interstitial.filler": "potting"})
    s2 = variant(s1, **{"pad.k": p2["pad"]["k"], "pad.compression": p2["pad"]["compression"]})
    stages = [("S0", "V1 as designed: air gaps, 3 W/m-K pad at 30 %, single slot", p1, "built (V1)"),
              ("S1", "+ potting between the cells", s1, "analysis variant"),
              ("S2", "+ 8 W/m-K pad at 45 % compression", s2, "analysis variant"),
              ("S3", "+ multiport ribbon, Z-flow ports, 1 mm edge gap = Geometry V2", p2, "built (V2)")]
    out = []
    for sid, desc, p, status in stages:
        G = geom(p)
        h2, h3 = A.hotspot(p, 2.0), A.hotspot(p, 3.0)
        ch = hy.channel(p)
        span = G.port_h if G.n_ports > 1 else None
        out.append({"stage": sid, "change": desc, "status": status,
                    "R_cf_KperW": h2["R_cf"], "T_surface_max_2C": h2["T_surface_max"], "T_hot_2C": h2["T_hot"],
                    "T_surface_max_3C": h3["T_surface_max"], "T_hot_3C": h3["T_hot"],
                    "dp_ribbon_kPa": ch.dp_channel / 1e3,
                    "wall_util_O": st.wall_check(p, span_m=span)["util_O"]})
    return out


def conduction_study(p1, p2) -> dict:
    cell = c2.cell_from_params(p1)
    out = {}
    a1 = contact_half_width(geom(p1).D / 2, p1["pad"]["compression"] * geom(p1).pad_t)
    grids = [(35, 180), (70, 360), (140, 720)]
    vals = [c2.resistances(cell, a1, nr, nt)["R_core_2d"] for nr, nt in grids]
    hs = [gci.cell_size(nr * nt, 1.0, 2) for nr, nt in grids][::-1]      # fine first
    out["grid_study_v1"] = {"grids_nr_ntheta": grids, "R_core_2d": vals,
                            "gci": gci.gci(tuple(hs), tuple(vals[::-1]))}
    wraps = []
    for deg in (12.0, 30.0, 45.0, 60.0):
        r = c2.resistances(cell, cell.R * math.radians(deg))
        wraps.append({"half_angle_deg": deg, "wrap_deg": 2 * deg, **r})
    out["wrap_estimate"] = wraps
    return out


# ================================================================ main
def main():
    p1, p2 = bs.load("v1"), bs.load("v2")
    S = {"v1": version_block(p1, "v1"), "v2": version_block(p2, "v2")}
    S["evolution"] = evolution(p1, p2)
    S["tornado_v2_3C"] = A.tornado(p2, 3.0)
    S["tornado_v2_2C"] = A.tornado(p2, 2.0)
    S["flow_decomposition_3C"] = {"v1": A.flow_decomposition(p1, 3.0), "v2": A.flow_decomposition(p2, 3.0)}
    v1air = S["v1"]["thermal"]["2C_air"]
    S["radiation_v1_2C"] = A.radiation_gap(p1, v1air["T_can_max"], v1air["T_max_cooled"])
    S["conduction2d"] = conduction_study(p1, p2)
    S["validity_limit_C"] = A.VALID_LIMIT_C
    with open(RES / "summary.json", "w") as fh:
        json.dump(jsonable(S), fh, indent=1)
    print("wrote results/summary.json")

    # ---------- sweeps -> CSV (the table view of every chart) ----------
    flow = []
    for ver, p in (("v1", variant(p1, **{"interstitial.filler": "potting"})), ("v2", p2)):
        for q in p1["sweeps"]["flow_Lpm"]:
            c_ = hy.channel(p, q); h = A.hotspot(p, 2.0, q)
            flow.append({"version": ver, "flow_Lpm": q, "Re": c_.Re, "h_W_m2K": c_.h_fd, "dp_ribbon_Pa": c_.dp_channel,
                         "pump_W": q * hy.LPM * c_.dp_channel / p["coolant"]["pump_eff"],
                         "T_can_max_2C": h["T_can_max"], "T_hot_2C": h["T_hot"]})
    _csv(RES / "sweep_flow_2C.csv", flow)

    crate = []
    for C in p1["sweeps"]["C_rate"]:
        a = A.hotspot(p1, C, filler="air"); b = A.hotspot(p2, C)
        crate.append({"C_rate": C, "Q_module_W": a["Q_cell_W"] * 184,
                      "v1_T_cooled_rows_C": a["T_max_cooled"], "v1_T_outer_rows_air_C": a["T_max_uncooled"],
                      "v2_T_surface_max_C": b["T_surface_max"], "v2_T_hot_C": b["T_hot"]})
    _csv(RES / "sweep_crate.csv", crate)

    pad = []
    for k in p1["sweeps"]["pad_k"]:
        for comp in (0.15, 0.30, 0.45):
            q = variant(p1, **{"pad.k": k, "pad.compression": comp, "interstitial.filler": "potting"})
            r = A.hotspot(q, 3.0)
            pad.append({"pad_k": k, "compression": comp, "R_cell_fluid_KperW": r["R_cf"], "T_can_max_3C_C": r["T_max_cooled"]})
    _csv(RES / "sweep_pad.csv", pad)
    _csv(RES / "tornado_v2_3C.csv", S["tornado_v2_3C"]["rows"])
    _csv(RES / "geometry_evolution.csv", S["evolution"])

    # ---------- figures, each in light and dark ----------
    both(fig_heatmap, p1, p2)
    both(fig_resistances, S)
    both(fig_crate, crate)
    both(fig_flow, flow)
    both(fig_pad, pad)
    both(fig_tornado, S["tornado_v2_3C"])
    both(fig_decomposition, S["flow_decomposition_3C"])
    both(fig_transient, p1, S["v1"])
    both(fig_cell2d, p2)
    both(fig_evolution, S["evolution"])
    both(fig_section_detail, p1, S["v1"])
    report(S)


# ================================================================ figures
def fig_heatmap(p1, p2):
    cases = [("V1 as designed (air gaps)", p1, "air"), ("V2 released design (potted, 8 W/m-K pad, multiport)", p2, "potting")]
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 6.6), sharey=True, gridspec_kw={"wspace": 0.35})
    cmap = seq_cmap()
    for ax, (title, p, fill) in zip(axes, cases):
        G = geom(p); r = tn.solve(p, 2.0, filler=fill)
        vmin, vmax = r["T_can"].min(), r["T_can"].max()
        xs_rows = [(b * G.brick_pitch + (G.row_sp if rr else 0)) * 1e3 for b in range(G.n_s) for rr in (0, 1)]
        ax.set_aspect("equal"); ax.grid(False)
        for xr in mf.ribbon_positions(p) * 1e3:
            ax.add_patch(Rectangle((xr - 1.5, -11.5), 3, 518, color=TH["muted"], lw=0))
        for i, x in enumerate(xs_rows):
            yoff = 11 if i % 2 else 0
            for j in range(G.n_row):
                t = r["T_can"][i, j]
                ax.add_patch(Circle((x, j * 22 + yoff), 10.5, facecolor=cmap((t - vmin) / (vmax - vmin)), edgecolor=TH["bg"], lw=0.8))
        ax.set_xlim(-25, 175); ax.set_ylim(-38, 530)
        ax.set_title(f"{title}\ncan max {r['T_can_max']:.1f} C, spread {r['spread_can']:.1f} K", loc="left", fontsize=10)
        ax.annotate("coolant in", xy=(74, -8), xytext=(74, -34), ha="center", color=TH["ink2"], fontsize=9,
                    arrowprops=dict(arrowstyle="->", color=TH["ink2"]))
        for b in range(G.n_s):
            ax.text(b * G.brick_pitch * 1e3 + G.row_sp * 1e3 / 2, 520, f"S{b+1}", ha="center", color=TH["ink2"], fontsize=9)
        ax.set_xlabel("x [mm]")
        sm = plt.cm.ScalarMappable(cmap=cmap, norm=plt.Normalize(vmin, vmax))
        cb = fig.colorbar(sm, ax=ax, shrink=0.8, pad=0.03); cb.set_label("can temperature [C]", color=TH["ink"])
        cb.ax.tick_params(colors=TH["ink2"]); cb.outline.set_edgecolor(TH["axis"])
    axes[0].set_ylabel("y, flow direction [mm]")
    fig.suptitle("Steady 2C, 4 L/min, 25 C inlet: can temperature at each cell's contact (own colour scale per panel)",
                 x=0.02, ha="left", fontweight="bold", color=TH["ink"], fontsize=10.5)
    savefig(fig, "fig_heatmap_2C")


def fig_resistances(S):
    labels = ["Gap pad (contact strip)", "Ribbon wall", "Convection (finned wall)", "Inside the cell: strip to far side of can",
              "Inside the cell: strip to hottest point"]
    def vals(v):
        c, r = S[v]["contact"], S[v]["cell_interior_2d"]
        return [c["R_pad"], c["R_wall"], c["R_conv"], r["R_surf_2d"], r["R_core_2d"]]
    fig, ax = plt.subplots(figsize=(8.8, 4.2))
    y = np.arange(len(labels))[::-1]; hgt = 0.36
    for k, (v, name) in enumerate((("v1", "V1"), ("v2", "V2"))):
        vv = vals(v); yy = y + (hgt / 2 + 0.02) * (1 if k == 0 else -1)
        ax.barh(yy, vv, color=TH["s"][k], height=hgt, label=name)
        for yi, x in zip(yy, vv):
            ax.text(x + 0.05, yi, f"{x:.2f}", va="center", color=TH["ink"], fontsize=8.5)
    ax.set_yticks(y, labels); ax.set_xlabel("thermal resistance per cell [K/W]")
    ax.set_xlim(0, 4.5); ax.grid(axis="y", visible=False); ax.legend(loc="upper right")
    c1, c2_ = S["v1"]["contact"]["R_total"], S["v2"]["contact"]["R_total"]
    ax.set_title(f"Cell-to-coolant chain {c1:.2f} -> {c2_:.2f} K/W; the cell interior is now the larger part", loc="left")
    savefig(fig, "fig_resistances")


def _end_label(ax, x, y, text, color_ink):
    ax.annotate(text, (x, y), xytext=(6, 0), textcoords="offset points", va="center", color=color_ink, fontsize=8.5)


def fig_crate(rows):
    C = [r["C_rate"] for r in rows]
    fig, ax = plt.subplots(figsize=(8.2, 4.4))
    series = [("v1_T_outer_rows_air_C", "V1 outer rows (air gaps)", 1, "-"),
              ("v1_T_cooled_rows_C", "V1 ribbon-contact rows", 0, "-"),
              ("v2_T_surface_max_C", "V2 hottest can surface", 2, "-"),
              ("v2_T_hot_C", "V2 hottest point inside a cell", 2, (0, (4, 2)))]
    for key, lab, ci, ls in series:
        v = [r[key] for r in rows]
        v_plot = [x if x <= 60 else np.nan for x in v]
        ax.plot(C, v_plot, color=TH["s"][ci], marker="o", ms=5, ls=ls, label=lab)
        last = max(i for i, x in enumerate(v_plot) if x == x)
        if last == len(C) - 1:
            _end_label(ax, C[-1], v_plot[-1], lab.split(" (")[0], TH["ink"])
        else:
            ax.annotate(f"V1 outer rows: {v[last + 1]:.0f} C at {C[last + 1]}C as computed,\nabove the 60 C validity limit",
                        xy=(C[last], v_plot[last]), xytext=(C[last] + 0.25, 64.5), color=TH["ink"], fontsize=8.5,
                        arrowprops=dict(arrowstyle="->", color=TH["ink2"]))
    ax.axhline(45, color=TH["ink2"], lw=1, ls=(0, (4, 3))); ax.text(C[0], 46, "45 C target (can)", color=TH["ink2"], fontsize=8)
    ax.axhline(60, color=TH["ink2"], lw=1, ls=(0, (1, 2))); ax.text(C[-1] + 0.05, 58.5, "60 C: model validity limit", color=TH["ink2"], fontsize=8)
    ax.set_xlabel("C-rate (constant current, steady state)"); ax.set_ylabel("temperature [C]")
    ax.set_xlim(C[0] - 0.1, C[-1] + 1.1); ax.set_ylim(24, 70)
    ax.legend(loc="upper left", fontsize=8, bbox_to_anchor=(0.0, 0.93))
    ax.set_title("Max temperatures vs C-rate (4 L/min, 25 C inlet)", loc="left")
    savefig(fig, "fig_crate_sweep")


def fig_flow(rows):
    fig, axes = plt.subplots(1, 3, figsize=(13.5, 3.8))
    specs = [("T_hot_2C", "hottest point at 2C [C]", "Hottest point, 2C"),
             ("dp_ribbon_Pa", "ribbon pressure drop [Pa]", "Pressure drop"),
             ("pump_W", "pump power [W]", "Pump power (eta = 0.5)")]
    for ax, (k, yl, t) in zip(axes, specs):
        for ci, (ver, name) in enumerate((("v1", "V1 (potted for comparison)"), ("v2", "V2"))):
            sub = [r for r in rows if r["version"] == ver]
            ax.plot([r["flow_Lpm"] for r in sub], [r[k] for r in sub], color=TH["s"][ci], marker="o", ms=5, label=name)
        ax.set_xlabel("module flow [L/min]"); ax.set_ylabel(yl); ax.set_title(t, loc="left")
        ax.axvline(4, color=TH["ink2"], lw=1, ls=(0, (4, 3)))
    axes[0].legend(fontsize=8)
    savefig(fig, "fig_flow_sweep")


def fig_pad(rows):
    fig, ax = plt.subplots(figsize=(7.8, 4.0))
    for ci, comp in enumerate((0.15, 0.30, 0.45)):
        sub = [r for r in rows if r["compression"] == comp]
        x, y = [r["pad_k"] for r in sub], [r["T_can_max_3C_C"] for r in sub]
        ax.plot(x, y, color=TH["s"][ci], marker="o", ms=5, label=f"compression {int(comp*100)} %")
        _end_label(ax, x[-1], y[-1], f"{int(comp*100)} %", TH["ink"])
    ax.set_xlabel("pad conductivity [W/m-K]"); ax.set_ylabel("max can temp (contact rows) at 3C [C]")
    ax.set_xlim(0.5, 9.2); ax.legend(fontsize=8)
    ax.set_title("V1 geometry, potted: the interface buys more than coolant flow", loc="left")
    savefig(fig, "fig_pad_sweep")


def fig_tornado(t):
    rows = t["rows"][::-1]; base = t["base"]
    fig, ax = plt.subplots(figsize=(8.8, 4.4))
    y = np.arange(len(rows))
    for yi, r in zip(y, rows):
        lo, hi = r["T_low"], r["T_high"]
        ax.barh(yi, lo - base, left=base, color=TH["s"][0], height=0.55)
        ax.barh(yi, hi - base, left=base, color=TH["s"][1], height=0.55)
        ax.text(min(lo, hi) - 0.4, yi, f"{min(lo, hi):.1f}", va="center", ha="right", color=TH["ink"], fontsize=8.5)
        ax.text(max(lo, hi) + 0.4, yi, f"{max(lo, hi):.1f}", va="center", ha="left", color=TH["ink"], fontsize=8.5)
    ax.axvline(base, color=TH["ink"], lw=1)
    ax.set_yticks(y, [f"{r['label']}" for r in rows]); ax.grid(axis="y", visible=False)
    ax.set_xlabel("hottest point in the module at 3C [C]")
    ax.set_xlim(base - 22, base + 22)
    ax.legend(handles=[Patch(color=TH["s"][0], label="input x 0.5 (compression x 2/3)"),
                       Patch(color=TH["s"][1], label="input x 1.5 (compression x 4/3)")], loc="lower right", fontsize=8)
    ax.set_title(f"V2 sensitivity, +/-50 % on each input (base {base:.1f} C): R_dc dominates", loc="left")
    savefig(fig, "fig_tornado_v2_3C")


def fig_decomposition(d):
    parts = [("T_in", "coolant inlet"), ("coolant_rise", "coolant rise"), ("cell_to_coolant", "cell to coolant (pad, wall, convection)"),
             ("cell_interior_2d", "inside the cell")]
    bars = [(f"{v.upper()} {r['flow_Lpm']:.0f} L/min", r) for v in ("v1", "v2") for r in d[v]]
    fig, ax = plt.subplots(figsize=(9.6, 3.6))
    y = np.arange(len(bars))[::-1]
    for yi, (lab, r) in zip(y, bars):
        left = 0
        for ci, (k, _) in enumerate(parts):
            w = r[k]
            ax.barh(yi, w - 0.25, left=left, color=TH["s"][ci], height=0.6)
            if w > 3:
                ax.text(left + w / 2, yi, f"{w:.1f}", ha="center", va="center", color="#ffffff" if ci != 3 else "#191919", fontsize=8)
            left += w
        ax.text(left + 0.6, yi, f"{left:.1f} C", va="center", color=TH["ink"], fontsize=9)
    ax.set_yticks(y, [b[0] for b in bars]); ax.grid(axis="y", visible=False)
    ax.set_xlabel("temperature of the hottest ribbon-contact cell at 3C [C]"); ax.set_xlim(0, 70)
    ax.legend(handles=[Patch(color=TH["s"][ci], label=name) for ci, (_, name) in enumerate(parts)],
              loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=4, fontsize=8)
    ax.set_title("Doubling the flow only shrinks the coolant rise (laminar: h does not change)", loc="left", pad=26)
    savefig(fig, "fig_flow_decomposition")


def fig_transient(p, s):
    Q = heat.cell_heat(p, 2.0); m, cp = p["cell"]["mass_g"] / 1000, p["cell"]["cp"]
    t = np.linspace(0, 1800, 181)
    fig, ax = plt.subplots(figsize=(7.8, 3.8))
    for ci, (f, lab) in ((1, ("air", "air gaps")), (2, ("potting", "potted"))):
        R = s["gap_R_KperW"][f]
        y = [tn.lumped_transient(Q, R, m, cp, ti) for ti in t]
        ax.plot(t / 60, y, color=TH["s"][ci], label=f"{lab}: tau = {R*m*cp/60:.0f} min")
        _end_label(ax, 30, y[-1], f"{y[-1]:.1f} K", TH["ink"])
    ax.set_xlabel("time into a 2C discharge [min]"); ax.set_ylabel("outer-row rise above neighbour [K]")
    ax.set_xlim(0, 34); ax.legend(fontsize=8)
    ax.set_title("V1 outer-row cells over one full 2C discharge (lumped)", loc="left")
    savefig(fig, "fig_transient_outer_row")


def fig_cell2d(p):
    cell = c2.cell_from_params(p); G = geom(p)
    a = contact_half_width(G.D / 2, p["pad"]["compression"] * G.pad_t)
    Q = heat.cell_heat(p, 3.0)
    s = c2.solve(cell, Q, a / cell.R)
    T = np.c_[s["T"], s["T"][:, :1]]; r = s["r"] * 1e3; th = np.r_[s["theta"], s["theta"][:1] + 2 * np.pi]   # close the seam
    R_, TH_ = np.meshgrid(r, th, indexing="ij")
    X, Y = R_ * np.cos(TH_), R_ * np.sin(TH_)
    fig, ax = plt.subplots(figsize=(8.4, 5.0))
    ax.set_aspect("equal"); ax.grid(False)
    for sp in ax.spines.values():
        sp.set_visible(False)
    cs = ax.contourf(X, Y, T, levels=14, cmap=seq_cmap())
    ax.contour(X, Y, T, levels=14, colors=TH["bg"], linewidths=0.3)
    ang = np.linspace(-a / cell.R, a / cell.R, 20)
    ax.plot(10.9 * np.cos(ang), 10.9 * np.sin(ang), color=TH["s"][0], lw=4, solid_capstyle="butt")
    ax.annotate(f"contact strip\n2a = {2*a*1e3:.1f} mm\n(the only way out)", xy=(10.9, 0), xytext=(14, -9), color=TH["ink"], fontsize=8.5,
                arrowprops=dict(arrowstyle="->", color=TH["ink2"]))
    i, j = np.unravel_index(np.argmax(T), T.shape)
    ax.plot(X[i, j], Y[i, j], marker="o", ms=7, mfc=TH["bg"], mec=TH["ink"])
    ax.annotate(f"hottest point\n+{T.max():.1f} K", xy=(X[i, j], Y[i, j]), xytext=(-27, 8), color=TH["ink"], fontsize=8.5,
                arrowprops=dict(arrowstyle="->", color=TH["ink2"]))
    ax.text(-27, -11.5, f"far side of the can\n+{s['T_surf_max']:.1f} K", color=TH["ink"], fontsize=8.5)
    cb = fig.colorbar(cs, ax=ax, shrink=0.8); cb.set_label("rise above the contact strip [K]", color=TH["ink"])
    cb.ax.tick_params(colors=TH["ink2"]); cb.outline.set_edgecolor(TH["axis"])
    ax.set_xlim(-28, 27); ax.set_ylim(-14, 14); ax.set_xticks([]); ax.set_yticks([])
    fig.suptitle(f"Inside one V2 cell at 3C ({Q:.1f} W): 2D conduction, cooled only at the contact strip",
                 x=0.02, ha="left", fontweight="bold", color=TH["ink"], fontsize=10.5)
    savefig(fig, "fig_cell2d_v2_3C")


def fig_evolution(ev):
    fig, axes = plt.subplots(1, 2, figsize=(12, 3.9), gridspec_kw={"wspace": 0.3})
    x = np.arange(len(ev))
    for ax, C in zip(axes, ("2C", "3C")):
        surf = [min(e[f"T_surface_max_{C}"], 75) for e in ev]; hot = [min(e[f"T_hot_{C}"], 75) for e in ev]
        ax.bar(x - 0.19, surf, width=0.36, color=TH["s"][0], label="hottest can surface")
        ax.bar(x + 0.19, hot, width=0.36, color=TH["s"][1], label="hottest point inside a cell")
        for xi, (a, b), e in zip(x, zip(surf, hot), ev):
            for dx, v, raw in ((-0.19, a, e[f"T_surface_max_{C}"]), (0.19, b, e[f"T_hot_{C}"])):
                ax.text(xi + dx, v + 1, f"{raw:.0f}" if raw <= 60 else ">60", ha="center", color=TH["ink"], fontsize=8)
        ax.axhline(45, color=TH["ink2"], lw=1, ls=(0, (4, 3)))
        ax.set_xticks(x, [e["stage"] for e in ev]); ax.set_ylim(0, 82); ax.grid(axis="x", visible=False)
        ax.set_ylabel("temperature [C]"); ax.set_title(f"Steady {C}", loc="left")
    axes[0].legend(fontsize=8, loc="upper right")
    fig.suptitle("Geometry evolution S0 -> S3 (bars above 60 C are clipped: outside the model)", x=0.02, ha="left",
                 fontweight="bold", color=TH["ink"], fontsize=10.5)
    savefig(fig, "fig_evolution")


def fig_section_detail(p, s):
    g = p["geometry"]; c = s["contact"]
    ink, ink2 = TH["ink"], TH["ink2"]
    cell_c, pad_c, rib_c, cool_c = "#3b6e8f", "#e07a2f", "#cdd1d6" if TH["suffix"] == "" else "#8a9099", "#cfe6ff" if TH["suffix"] == "" else "#4b6f99"
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 5.6), gridspec_kw={"width_ratios": [1, 1.1]})
    a1.set_aspect("equal"); a1.grid(False)
    rt, pt, rh, ch_w, ch_h, H = g["ribbon_t"], g["pad_t"], g["ribbon_h"], g["channel_w"], g["channel_h"], g["cell_H"]
    for sx in (-1, 1):
        x0 = sx * (rt / 2 + pt)
        a1.add_patch(Rectangle((x0 if sx > 0 else x0 - 6, 0), 6, H, facecolor=cell_c, lw=0))
        a1.add_patch(Rectangle((rt / 2 if sx > 0 else -rt / 2 - pt, H / 2 - rh / 2), pt, rh, facecolor=pad_c, lw=0))
    a1.add_patch(Rectangle((-rt / 2, H / 2 - rh / 2), rt, rh, facecolor=rib_c, lw=0))
    a1.add_patch(Rectangle((-ch_w / 2, H / 2 - ch_h / 2), ch_w, ch_h, facecolor=cool_c, lw=0))
    a1.set_xlim(-30, 22); a1.set_ylim(-4, 76)
    a1.annotate("", xy=(9.0, 0), xytext=(9.0, H), arrowprops=dict(arrowstyle="<->", color=ink2))
    a1.text(9.8, H / 2, f"cell H = {H:.0f}", rotation=90, va="center", fontsize=8.5, color=ink)
    a1.annotate("", xy=(-9.0, H / 2 - rh / 2), xytext=(-9.0, H / 2 + rh / 2), arrowprops=dict(arrowstyle="<->", color=ink2))
    a1.text(-10.2, H / 2, f"ribbon h = {rh:.0f}", rotation=90, va="center", ha="right", fontsize=8.5, color=ink)
    a1.annotate(f"slot {ch_w} x {ch_h}\n(coolant, flow into page)", xy=(0, H / 2 + 12), xytext=(12.5, 66), fontsize=8.5, color=ink,
                arrowprops=dict(arrowstyle="->", color=ink2))
    a1.annotate(f"wall {g['ribbon_wall']} (AA3003)", xy=(-rt / 2 + 0.2, H / 2 - 20), xytext=(-29, 10), fontsize=8.5, color=ink,
                arrowprops=dict(arrowstyle="->", color=ink2))
    a1.annotate(f"gap pad {pt}", xy=(-rt / 2 - pt / 2, H / 2 + 20), xytext=(-29, 66), fontsize=8.5, color=ink,
                arrowprops=dict(arrowstyle="->", color=ink2))
    a1.set_title("(a) V1 section through one ribbon (x-z), mm", loc="left")
    a1.set_xticks([]); a1.set_yticks([])
    a2.set_aspect("equal"); a2.grid(False)
    r = g["cell_D"] / 2; delta = p["pad"]["compression"] * pt
    xc = -(rt / 2 + pt) - r + delta
    for j in (-1, 0, 1):
        a2.add_patch(Circle((xc, j * 22), r, facecolor=cell_c, lw=0))
    a2.add_patch(Rectangle((-rt / 2 - pt, -33), pt, 66, facecolor=pad_c, lw=0))
    a2.add_patch(Rectangle((-rt / 2, -33), rt, 66, facecolor=rib_c, lw=0))
    a2.add_patch(Rectangle((-ch_w / 2, -33), ch_w, 66, facecolor=cool_c, lw=0))
    a_ = c["a_mm"]; Lf = (22 - 2 * a_) / 2
    a2.add_patch(Rectangle((-rt / 2 - pt - 0.15, -a_), 0.3, 2 * a_, facecolor=ink, lw=0))
    a2.annotate(f"contact strip 2a = {2*a_:.1f} mm\n(a = sqrt(2 r delta), delta = {delta:.2f} mm)", xy=(-rt / 2 - pt, 0), xytext=(3.5, -3),
                fontsize=8.5, color=ink, arrowprops=dict(arrowstyle="->", color=ink2))
    a2.annotate("", xy=(0.2, a_), xytext=(0.2, a_ + Lf), arrowprops=dict(arrowstyle="<->", color=TH["s"][0]))
    a2.text(1.6, a_ + Lf / 2 + 2, f"wall acts as a fin either side:\nL_f = {Lf:.1f} mm, eta_f = {c['fin_eff']:.2f}", fontsize=8.5, color=ink, va="center")
    a2.text(3.5, -20, f"coolant: Re = {s['channel']['Re']:.0f} (laminar)\nh = {s['channel']['h_fd']:.0f} W/m2K (Nu = {s['channel']['Nu_fd']:.2f})",
            fontsize=8.5, color=ink)
    a2.text(xc, -22, "2170 cell\nr = 10.5", ha="center", fontsize=8.5, color="white")
    a2.set_xlim(-26, 18); a2.set_ylim(-34, 34)
    a2.set_title("(b) V1 plan view of the cell-to-ribbon line contact (x-y), mm", loc="left")
    a2.set_xticks([]); a2.set_yticks([])
    for ax in (a1, a2):
        for sp in ax.spines.values():
            sp.set_visible(False)
    savefig(fig, "fig_section_detail")


def report(S):
    print("\n--- key numbers ---")
    for v in ("v1", "v2"):
        s = S[v]
        print(v, "R_cf %.3f  h %.0f  Re %.0f  dp_ribbon %.0f  dp_module %.0f  pump %.3f  mass %.2f kg  %.1f Wh/kg  %.1f Wh/L" % (
            s["contact"]["R_total"], s["channel"]["h_fd"], s["channel"]["Re"], s["channel"]["dp_channel"], s["dp_module_Pa"],
            s["pump_W"], s["mass"]["total_kg"], s["mass"]["Wh_per_kg"], s["mass"]["Wh_per_L"]))
        for k, h in s["thermal"].items():
            print(f"  {k:12s} can {h['T_can_max']:.1f} cooled {h['T_max_cooled']:.1f} outer {h['T_max_uncooled']:.1f} "
                  f"far-side {h['T_can_far_side_cooled']:.1f} hot {h['T_hot']:.1f}")
    for e in S["evolution"]:
        print(e)
    print("GCI 2D:", S["conduction2d"]["grid_study_v1"])


if __name__ == "__main__":
    set_theme("light")
    main()
