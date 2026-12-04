"""Run every calculation, write results/ and the README figures.

    python analysis/run_all.py
"""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Circle, Rectangle, FancyArrowPatch
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import btms_sizing as bs  # noqa: E402
from btms_sizing import heat, hydraulics as hy, manifold as mf, thermal_network as tn, structural as st, mass as ms  # noqa: E402
from btms_sizing.geometry import geom, ribbon_of_row  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"; RES.mkdir(exist_ok=True)
IMG = ROOT / "docs" / "images"; IMG.mkdir(parents=True, exist_ok=True)

# palette (validated reference categorical slots 1-3, text inks, single-hue sequential)
C1, C2, C3 = "#257de0", "#f47230", "#00b894"
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
SEQ = LinearSegmentedColormap.from_list("temp", ["#fde9dc", "#f9b98f", "#f47230", "#c4500f", "#7a2e05"])

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": "#bdbdbd", "axes.labelcolor": INK,
    "xtick.color": INK2, "ytick.color": INK2, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
    "axes.spines.top": False, "axes.spines.right": False, "axes.titleweight": "bold", "axes.titlesize": 11,
    "axes.titlecolor": INK, "legend.frameon": False, "figure.dpi": 150, "lines.linewidth": 2,
})


def savefig(fig, name):
    fig.savefig(IMG / name, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("figure", name)


def main():
    p = bs.load()
    G = geom(p)
    summary: dict = {}

    # ---------- electrical + heat ------------------------------------
    summary["module"] = heat.module_electrical(p)
    summary["heat"] = [{"C_rate": c["C_rate"], "I_cell_A": heat.cell_current(p, c["C_rate"]),
                        "Q_cell_W": heat.cell_heat(p, c["C_rate"]),
                        "Q_module_W": heat.cell_heat(p, c["C_rate"]) * G.n_cells} for c in p["cases"]]

    # ---------- hydraulics + manifold ---------------------------------
    ch = hy.channel(p)
    summary["channel"] = ch.dict()
    summary["manifold"] = {L: {k: (v.tolist() if hasattr(v, "tolist") else v) for k, v in mf.solve(p, L).items()} for L in ("U", "Z")}
    Q_m3s = p["coolant"]["flow_Lpm"] * hy.LPM
    dp_total = ch.dp_channel + summary["manifold"]["Z"]["dp_total_Pa"] - hy.laminar_resistance(p, G.ch_w, G.ch_h, G.L) * Q_m3s / 3
    summary["dp_module_Pa"] = dp_total
    summary["pump_W"] = Q_m3s * dp_total / p["coolant"]["pump_eff"]

    # ---------- thermal network ---------------------------------------
    cases = {}
    for fill in ("air", "potting"):
        for c in p["cases"]:
            r = tn.solve(p, c["C_rate"], filler=fill)
            cases[f"{c['name']}_{fill}"] = {k: r[k] for k in ("Q_cell_W", "Q_module_W", "T_can_max", "T_can_min", "T_core_max",
                                                               "spread_can", "T_max_cooled", "T_max_uncooled", "energy_balance_err")}
            cases[f"{c['name']}_{fill}"]["T_out"] = r["T_out"].tolist()
    summary["thermal"] = cases
    summary["contact"] = tn.contact_resistance(p, ch.h_fd)
    summary["gap_R_KperW"] = {"air": 1 / tn.gap_conductance(p, "air"), "potting": 1 / tn.gap_conductance(p, "potting")}
    summary["core_rise_2C_K"] = tn.core_rise(p, heat.cell_heat(p, 2.0))
    m_cell, cp_cell = p["cell"]["mass_g"] / 1000, p["cell"]["cp"]
    summary["transient_outer_row_2C_30min_K"] = {
        f: tn.lumped_transient(heat.cell_heat(p, 2.0), summary["gap_R_KperW"][f], m_cell, cp_cell, 1800) for f in ("air", "potting")}
    summary["tau_outer_row_s"] = {f: summary["gap_R_KperW"][f] * m_cell * cp_cell for f in ("air", "potting")}

    # ---------- structural + mass --------------------------------------
    summary["wall_as_modelled"] = st.wall_check(p)
    summary["wall_1bar"] = st.wall_check(bs.params.variant(p, **{"coolant.design_pressure_bar": 1.0}))
    summary["mass"] = ms.rollup(p)

    with open(RES / "summary.json", "w") as fh:
        json.dump(summary, fh, indent=2, default=float)
    print("wrote results/summary.json")

    # ---------- sweeps -> CSV -------------------------------------------
    rows = []
    for q in p["sweeps"]["flow_Lpm"]:
        c_ = hy.channel(p, q)
        r = tn.solve(p, 2.0, q, filler="potting")
        rows.append({"flow_Lpm": q, "Re": c_.Re, "dp_channel_Pa": c_.dp_channel, "pump_W": q * hy.LPM * c_.dp_channel / p["coolant"]["pump_eff"],
                     "T_max_cooled_C": r["T_max_cooled"], "T_max_C": r["T_can_max"], "T_out_C": float(np.mean(r["T_out"]))})
    _csv(RES / "sweep_flow_2C.csv", rows); flow = rows

    rows = []
    for C in p["sweeps"]["C_rate"]:
        ra, rp = tn.solve(p, C, filler="air"), tn.solve(p, C, filler="potting")
        rows.append({"C_rate": C, "Q_module_W": ra["Q_module_W"], "T_max_cooled_C": ra["T_max_cooled"],
                     "T_max_outer_air_C": ra["T_max_uncooled"], "T_max_outer_potted_C": rp["T_max_uncooled"],
                     "T_core_max_potted_C": rp["T_core_max"]})
    _csv(RES / "sweep_crate.csv", rows); crate = rows

    rows = []
    for k in p["sweeps"]["pad_k"]:
        for comp in (0.15, 0.30, 0.45):
            q = bs.params.variant(p, **{"pad.k": k, "pad.compression": comp})
            r = tn.solve(q, 3.0, filler="potting")
            rows.append({"pad_k": k, "compression": comp, "R_cell_fluid_KperW": tn.contact_resistance(q, ch.h_fd)["R_total"],
                         "T_max_cooled_3C_C": r["T_max_cooled"]})
    _csv(RES / "sweep_pad.csv", rows); pad = rows

    # ---------- figures -------------------------------------------------
    fig_heatmap(p, G)
    fig_resistances(summary)
    fig_crate(crate)
    fig_flow(flow)
    fig_pad(pad)
    fig_transient(p, summary)
    fig_section_detail(p, G, summary)
    print_readme_tables(summary)


def _csv(path, rows):
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    print("wrote", path.relative_to(ROOT))


# ======================================================================
def fig_heatmap(p, G):
    res = {f: tn.solve(p, 2.0, filler=f) for f in ("air", "potting")}
    vmin = min(r["T_can"].min() for r in res.values()); vmax = max(r["T_can"].max() for r in res.values())
    fig, axes = plt.subplots(1, 2, figsize=(9.2, 6.4), sharey=True, gridspec_kw={"wspace": 0.08})
    xs_rows = [(b * G.brick_pitch + (G.row_sp if r else 0)) * 1e3 for b in range(G.n_s) for r in (0, 1)]
    rib_x = mf.ribbon_positions(p) * 1e3
    for ax, (fill, r) in zip(axes, res.items()):
        ax.set_aspect("equal"); ax.grid(False)
        for k, xr in enumerate(rib_x):
            ax.add_patch(Rectangle((xr - 1.5, -11.5), 3, 518, color="#9aa3ab", lw=0))
        for i, x in enumerate(xs_rows):
            yoff = 11 if i % 2 else 0
            for j in range(G.n_row):
                t = r["T_can"][i, j]
                ax.add_patch(Circle((x, j * 22 + yoff), 10.5, facecolor=SEQ((t - vmin) / (vmax - vmin)), edgecolor="white", lw=0.8))
        ax.set_xlim(-25, 175); ax.set_ylim(-35, 530)
        title = "Gaps as modelled (air)" if fill == "air" else "Gaps potted (k = 0.7 W/m-K)"
        ax.set_title(f"{title}\nmax {r['T_can_max']:.1f} C   spread {r['spread_can']:.1f} K", loc="left")
        ax.annotate("coolant in", xy=(74, -8), xytext=(74, -32), ha="center", color=INK2, fontsize=9,
                    arrowprops=dict(arrowstyle="->", color=INK2))
        for b in range(G.n_s):
            ax.text(b * G.brick_pitch * 1e3 + G.row_sp * 1e3 / 2, 522, f"S{b+1}", ha="center", color=INK2, fontsize=9)
        ax.set_xlabel("x [mm]")
    axes[0].set_ylabel("y (flow direction) [mm]")
    sm = plt.cm.ScalarMappable(cmap=SEQ, norm=plt.Normalize(vmin, vmax))
    cb = fig.colorbar(sm, ax=axes, shrink=0.85, pad=0.02); cb.set_label("cell can temperature [C]")
    fig.suptitle("Steady 2C, 4 L/min, 25 C inlet: cell temperature map (top view)", x=0.02, ha="left", fontweight="bold", color=INK)
    savefig(fig, "fig_heatmap_2C.png")


def fig_resistances(s):
    c = s["contact"]
    labels = ["Pad (contact strip)", "Ribbon wall", "Convection (finned wall)", "Gap to cooled row - air", "Gap to cooled row - potted"]
    vals = [c["R_pad"], c["R_wall"], c["R_conv"], s["gap_R_KperW"]["air"], s["gap_R_KperW"]["potting"]]
    cols = [C1, C1, C1, C2, C3]
    fig, ax = plt.subplots(figsize=(8, 3.4))
    y = np.arange(len(vals))[::-1]
    ax.barh(y, vals, color=cols, height=0.55)
    for yi, v in zip(y, vals):
        ax.text(v + 0.3, yi, f"{v:.2f} K/W", va="center", color=INK, fontsize=9)
    ax.set_yticks(y, labels); ax.set_xlabel("thermal resistance per cell [K/W]")
    ax.set_xlim(0, max(vals) * 1.2); ax.grid(axis="y", visible=False)
    ax.set_title(f"Where the temperature drop happens (cooled cell total = {c['R_total']:.2f} K/W)", loc="left")
    savefig(fig, "fig_resistances.png")


def fig_crate(rows):
    C = [r["C_rate"] for r in rows]
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    series = [("T_max_outer_air_C", "Outer rows, air gaps (as modelled)", C2),
              ("T_max_outer_potted_C", "Outer rows, potted", C3),
              ("T_max_cooled_C", "Ribbon-contact rows", C1)]
    for key, lab, col in series:
        v = [r[key] for r in rows]
        ax.plot(C, v, color=col, marker="o", ms=5, label=lab)
        if key == "T_max_outer_air_C":
            ax.annotate(f"{v[-1]:.0f} C", (C[-1], v[-1]), xytext=(6, 0), textcoords="offset points", va="center", color=INK, fontsize=9)
    ax.axhline(45, color=INK2, lw=1, ls=(0, (4, 3)))
    ax.text(C[0], 47, "45 C design target", color=INK2, fontsize=8)
    ax.set_xlabel("C-rate (constant current)"); ax.set_ylabel("max cell can temperature [C]")
    ax.set_xlim(C[0] - 0.1, C[-1] + 0.35)
    ax.legend(loc="upper left", fontsize=8)
    ax.set_title("Steady-state max cell temperature vs C-rate (4 L/min, 25 C inlet)", loc="left")
    savefig(fig, "fig_crate_sweep.png")


def fig_flow(rows):
    q = [r["flow_Lpm"] for r in rows]
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.6))
    specs = [("T_max_cooled_C", "max cell can temp [C]", "Max temperature, 2C"),
             ("dp_channel_Pa", "ribbon pressure drop [Pa]", "Pressure drop"),
             ("pump_W", "pump power [W]", "Pump power (eta = 0.5)")]
    for ax, (k, yl, t) in zip(axes, specs):
        ax.plot(q, [r[k] for r in rows], color=C1, marker="o", ms=5)
        ax.set_xlabel("module flow [L/min]"); ax.set_ylabel(yl); ax.set_title(t, loc="left")
    axes[0].axvline(4, color=INK2, lw=1, ls=(0, (4, 3))); axes[0].text(4.1, axes[0].get_ylim()[1] * 0.995, "baseline", color=INK2, fontsize=8, va="top")
    savefig(fig, "fig_flow_sweep.png")


def fig_pad(rows):
    fig, ax = plt.subplots(figsize=(7.5, 4.0))
    for comp, col in zip((0.15, 0.30, 0.45), (C1, C2, C3)):
        sub = [r for r in rows if r["compression"] == comp]
        ax.plot([r["pad_k"] for r in sub], [r["T_max_cooled_3C_C"] for r in sub], color=col, marker="o", ms=5,
                label=f"pad compression {int(comp*100)} %")
    ax.set_xlabel("pad conductivity [W/m-K]"); ax.set_ylabel("max cell can temp at 3C [C]")
    ax.legend(); ax.set_title("Interface design matters more than coolant flow", loc="left")
    savefig(fig, "fig_pad_sweep.png")


def fig_transient(p, s):
    Q = heat.cell_heat(p, 2.0); m, cp = p["cell"]["mass_g"] / 1000, p["cell"]["cp"]
    t = np.linspace(0, 1800, 181)
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    for f, col, lab in (("air", C2, "air gaps"), ("potting", C3, "potted")):
        R = s["gap_R_KperW"][f]
        ax.plot(t / 60, [tn.lumped_transient(Q, R, m, cp, ti) for ti in t], color=col, label=f"{lab}: tau = {R*m*cp/60:.0f} min")
    ax.set_xlabel("time into a 2C discharge [min]"); ax.set_ylabel("outer-row rise above its cooled neighbour [K]")
    ax.legend(); ax.set_title("Outer-row cells, lumped transient over one full 2C discharge", loc="left")
    savefig(fig, "fig_transient_outer_row.png")


def fig_section_detail(p, G, s):
    """2D detail drawing generated from the parameters (mm)."""
    g = p["geometry"]; c = s["contact"]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 5.6), gridspec_kw={"width_ratios": [1, 1.1]})
    # ---- (a) XZ section through a ribbon --------------------------------
    a1.set_aspect("equal"); a1.grid(False)
    xr = 0.0
    rt, pt, rh, ch_w, ch_h, H, D = g["ribbon_t"], g["pad_t"], g["ribbon_h"], g["channel_w"], g["channel_h"], g["cell_H"], g["cell_D"]
    for sx in (-1, 1):
        x0 = xr + sx * (rt / 2 + pt)
        a1.add_patch(Rectangle((x0 if sx > 0 else x0 - 6, 0), 6, H, facecolor="#3b6e8f", alpha=0.9, lw=0))   # cell (partial)
        a1.add_patch(Rectangle((xr + sx * rt / 2 if sx > 0 else xr - rt / 2 - pt, H / 2 - rh / 2), pt, rh, facecolor="#e07a2f", lw=0))
    a1.add_patch(Rectangle((xr - rt / 2, H / 2 - rh / 2), rt, rh, facecolor="#cdd1d6", lw=0))
    a1.add_patch(Rectangle((xr - ch_w / 2, H / 2 - ch_h / 2), ch_w, ch_h, facecolor="#cfe6ff", lw=0))
    a1.set_xlim(-30, 22); a1.set_ylim(-4, 76)
    a1.annotate("", xy=(9.0, 0), xytext=(9.0, H), arrowprops=dict(arrowstyle="<->", color=INK2))
    a1.text(9.8, H / 2, f"cell H = {H:.0f}", rotation=90, va="center", fontsize=8.5, color=INK)
    a1.annotate("", xy=(-9.0, H / 2 - rh / 2), xytext=(-9.0, H / 2 + rh / 2), arrowprops=dict(arrowstyle="<->", color=INK2))
    a1.text(-10.2, H / 2, f"ribbon h = {rh:.0f}", rotation=90, va="center", ha="right", fontsize=8.5, color=INK)
    a1.annotate(f"slot {ch_w} x {ch_h}\n(coolant, flow into page)", xy=(0, H / 2 + 12), xytext=(12.5, 66), fontsize=8.5, color=INK,
                arrowprops=dict(arrowstyle="->", color=INK2))
    a1.annotate(f"wall {g['ribbon_wall']} (AA3003)", xy=(-rt / 2 + 0.2, H / 2 - 20), xytext=(-29, 10), fontsize=8.5, color=INK,
                arrowprops=dict(arrowstyle="->", color=INK2))
    a1.annotate(f"gap pad {pt}", xy=(-rt / 2 - pt / 2, H / 2 + 20), xytext=(-29, 66), fontsize=8.5, color=INK,
                arrowprops=dict(arrowstyle="->", color=INK2))
    a1.text(-4.5, -3, "cell", ha="center", fontsize=8, color=INK2); a1.text(4.5, -3, "cell", ha="center", fontsize=8, color=INK2)
    a1.set_title("(a) Section through one ribbon (x-z), mm", loc="left")
    a1.set_xticks([]); a1.set_yticks([])
    # ---- (b) plan view of the line contact ------------------------------
    a2.set_aspect("equal"); a2.grid(False)
    r = D / 2; delta = p["pad"]["compression"] * pt
    xc = -(rt / 2 + pt) - r + delta
    for j in (-1, 0, 1):
        a2.add_patch(Circle((xc, j * 22), r, facecolor="#3b6e8f", alpha=0.9, lw=0))
    a2.add_patch(Rectangle((-rt / 2 - pt, -33), pt, 66, facecolor="#e07a2f", lw=0))
    a2.add_patch(Rectangle((-rt / 2, -33), rt, 66, facecolor="#cdd1d6", lw=0))
    a2.add_patch(Rectangle((-ch_w / 2, -33), ch_w, 66, facecolor="#cfe6ff", lw=0))
    a_ = c["a_mm"]; Lf = (22 - 2 * a_) / 2
    a2.add_patch(Rectangle((-rt / 2 - pt - 0.15, -a_), 0.3, 2 * a_, facecolor=INK, lw=0))
    a2.annotate(f"contact strip 2a = {2*a_:.1f} mm\n(a = sqrt(2 r delta), delta = {delta:.2f} mm)", xy=(-rt / 2 - pt, 0), xytext=(3.5, -3),
                fontsize=8.5, color=INK, arrowprops=dict(arrowstyle="->", color=INK2))
    a2.annotate("", xy=(0.2, a_), xytext=(0.2, a_ + Lf), arrowprops=dict(arrowstyle="<->", color=C1))
    a2.text(1.6, a_ + Lf / 2 + 2, f"wall acts as a fin either side:\nL_f = {Lf:.1f} mm, eta_f = {c['fin_eff']:.2f}", fontsize=8.5, color=INK, va="center")
    a2.text(3.5, -20, f"coolant: Re = {s['channel']['Re']:.0f} (laminar)\nh = {s['channel']['h_fd']:.0f} W/m2K (Nu = {s['channel']['Nu_fd']:.2f})",
            fontsize=8.5, color=INK)
    a2.text(xc, -22, "2170 cell\nr = 10.5", ha="center", fontsize=8.5, color="white")
    a2.set_xlim(-26, 18); a2.set_ylim(-34, 34)
    a2.set_title("(b) Plan view of the cell-to-ribbon line contact (x-y), mm", loc="left")
    a2.set_xticks([]); a2.set_yticks([])
    savefig(fig, "fig_section_detail.png")


def print_readme_tables(s):
    print("\n--- key numbers ---")
    for k in ("module", "heat"):
        print(k, s[k])
    t = s["thermal"]
    for k, v in t.items():
        print(f"{k:12s} Tmax {v['T_can_max']:.1f}  cooled {v['T_max_cooled']:.1f}  outer {v['T_max_uncooled']:.1f}  core {v['T_core_max']:.1f}  spread {v['spread_can']:.1f}  Tout {np.round(v['T_out'],2)}")
    print("dp_module", s["dp_module_Pa"], "pump", s["pump_W"])
    print("contact", s["contact"]); print("gap R", s["gap_R_KperW"], "tau", s["tau_outer_row_s"], "trans", s["transient_outer_row_2C_30min_K"])
    print("wall", s["wall_as_modelled"]); print("wall1bar", s["wall_1bar"]); print("mass", s["mass"])
    print("core 2C", s["core_rise_2C_K"])


if __name__ == "__main__":
    main()
