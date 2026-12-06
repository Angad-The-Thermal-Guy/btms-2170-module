<h1 align="center">Liquid-Cooled 2170 Battery Module (4S46P): Cold-Ribbon BTMS</h1>

<p align="center"><b>184 cells, three cooling ribbons, two verified geometry versions, and the numbers that say where the heat really gets stuck.</b><br>
Parametric CAD (SolidCraft + CadQuery), first-principles thermal-hydraulic sizing, a 2D cell model, and a full Ansys Fluent plan.</p>

<p align="center">
<img src="https://img.shields.io/badge/status-Geometry%20V2%20released%20%7C%20CFD%20planned-257de0" alt="status">
<img src="https://img.shields.io/badge/python-3.11%2B-3776ab" alt="python">
<img src="https://img.shields.io/badge/CAD-SolidCraft%20%7C%20CadQuery%20%7C%20STEP-555" alt="CAD">
<img src="https://img.shields.io/badge/tests-27%20passing-2e7d32" alt="tests">
<img src="https://img.shields.io/badge/CAD%20check-419%2F419%20bodies%20match-2e7d32" alt="CAD verification">
<img src="https://img.shields.io/badge/Ansys%20Fluent%202025%20R2-setup%20written%2C%20runs%20pending-f47230" alt="Fluent">
<img src="https://img.shields.io/badge/license-MIT%20%2B%20CC%20BY%204.0-lightgrey" alt="license">
</p>

<p align="center">
<img src="docs/images/turntable_v2.gif" width="49%" alt="Geometry V2 turntable">
<img src="docs/images/exploded_v2.gif" width="49%" alt="Geometry V2 exploding into its parts">
</p>

## In 30 seconds

- **The coolant is not the problem.** Flow is laminar ($Re$ = 235-265), so $h$ does not change with flow: doubling it buys 1.9 K at 3C for 4x the pump power.
- **V1 as I designed it:** 46 outer-row cells touch no ribbon and reach > 60 C at 2C through air gaps; the 0.4 mm ribbon wall would see 95x its allowable stress at 2 bar.
- **V2 (released):** potting, an 8 W/m-K pad pressed 45 %, a 10-port ribbon. Hottest can at 2C: **86.7 -> 35.4 C**; cell-to-coolant resistance **1.57 -> 1.05 K/W**; wall **95x -> 0.83x** allowable. Cost: +2.3 kg (209 -> 182 Wh/kg), +1.1 kPa.
- **The new limit is inside the cell.** A 2D model shows the 4 % contact strip adds 3.86 K/W from strip to core: more than the whole cooling path.
- **The biggest unknown is the cell, not the design:** +/-50 % on the assumed 20 mOhm resistance moves the V2 hotspot at 3C from 40 to 71 C.
- **Verified geometry:** both versions rebuilt independently and matched to SolidCraft body by body (V1 6.8e-7, V2 1e-10).

| | Geometry V1 (as designed) | Geometry V2 (released) |
|---|---|---|
| Cells, configuration | 184 x 2170, 4S46P, 14.4 V, 230 Ah, 3.31 kWh | same |
| Cell-to-coolant resistance | 1.57 K/W | **1.05 K/W** |
| Hottest can, steady 2C | > 60 C (86.7 C as computed, outer rows) | **35.4 C** |
| Hottest point inside a cell, steady 3C | > 60 C | 55.6 C |
| Ribbon wall at 2 bar (brazed, SF 2) | 95x allowable | **0.83x** |
| Pressure drop / pump power (4 L/min) | 4.77 kPa / 0.64 W | 5.88 kPa / 0.78 W |
| Mass, energy density | 15.84 kg, 209 Wh/kg | 18.15 kg, 182 Wh/kg |
| Bodies (verified against SolidCraft) | 208, worst error 6.8e-7 | 211, worst error 1e-10 |

---

## Contents

1. [Reference design](#1-reference-design)
2. [CAD and verification](#2-cad-and-verification)
3. [Geometry evolution: V1 to V2](#3-geometry-evolution-v1-to-v2)
4. [Sizing method](#4-sizing-method)
5. [Results](#5-results)
6. [Inside the cell: the 2D check](#6-inside-the-cell-the-2d-check)
7. [Which assumption matters most](#7-which-assumption-matters-most)
8. [CFD plan (Ansys Fluent)](#8-cfd-plan-ansys-fluent)
9. [How I used AI](#9-how-i-used-ai)
10. [Reproduce it](#10-reproduce-it)
11. [Documents](#11-documents)

---

## 1. Reference design

The Model 3 Long Range pack holds 4,416 2170 cells in 96s46p; the 46-cell "bricks" are cooled by aluminium ribbons that run
between the cell rows, and the cells are bonded to them [1-4]. I modelled a **4-brick slice** and simplified it on purpose, so
every number can be checked by hand ([doc 01](docs/01_design_rationale.md)).

| Feature | Real pack | My V1 | My V2 | Effect (quantified below) |
|---|---|---|---|---|
| Cells per brick, format | 46, 2170 | same | same | - |
| Ribbon | Wavy, wraps the cans, multiport | Flat, one 1.2 x 55.2 mm slot | Flat, 10 ports of 1.2 x 5.16 mm | Wall stress 95x -> 0.83x |
| Cell-to-ribbon | Adhesive over an arc | 0.5 mm pad, tangent line | Pad compressed 45 % (real imprint) | Strip 3.5 -> 4.3 mm wide |
| Ribbons per brick face | One at every face | 3 ribbons for 4 bricks | same | 46 cells with no ribbon |
| Gaps between cells | Potted | Air | Potted | Outer rows > 60 C -> 35 C |
| Ports | Manifolds | None | Z-flow, 10 mm OD | Flow split < 0.01 % either way |

---

## 2. CAD and verification

V1 is my 32-feature parametric SolidCraft model ([`cad/BTMS_module_S4P46.sc`](cad/BTMS_module_S4P46.sc)). V2 is built twice,
independently: in SolidCraft (41 features, every dimension a parameter expression, [`cad/v2/`](cad/v2)) and in CadQuery
from [`params/module_v2.yaml`](params/module_v2.yaml).

| V2 isometric (potting shown translucent) | V1 section at y = 250 mm (eight cell rows, three ribbons) |
|---|---|
| ![V2 isometric](docs/images/v2_01_iso.png) | ![V1 section](docs/images/05_section_mid.png) |
| **V1, the 46 cells with no ribbon (red)** | **V2 inlet: port stub, header and ribbon ports** |
| ![V1 outer rows](docs/images/closeup_outer_rows_v1.png) | ![V2 header and port](docs/images/closeup_header_port_v2.png) |

**How I know the rebuild is the model.** I replayed each SolidCraft timeline in SolidCraft, measured every body with its
own kernel ([`cad/solidcraft/`](cad/solidcraft)), rebuilt each version in CadQuery from the YAML, and paired the bodies by
position ([`cad/verify_geometry.py`](cad/verify_geometry.py) -> [`cad/verification.json`](cad/verification.json)):

| Version | Bodies matched | Worst body volume error | Worst bounding-box error | Why not zero |
|---|---|---|---|---|
| V1 | 208 / 208 | 6.8e-7 | 3.9e-5 mm | SolidCraft has the holder length typed as `169.2102`; the exact value is 169.21024 |
| V2 | 211 / 211 | 1.0e-10 | 1.3e-10 mm | Every V2 dimension is an expression, so both tools compute the same numbers |

Two findings came out of this check: a dead feature in V1 (`HOLDER_BOTTOM_HOLES` cuts above the holder; SolidCraft:
"182 of 182 cut copies remove no material") and tangent contacts that split V2's first potting body into three. The second
is why V2 has a 1 mm edge gap ([doc 02](docs/02_geometry_evolution.md)).

**Explore in 3D:** [interactive viewer with V1/V2 and exploded toggles](https://angad-the-thermal-guy.github.io/btms-2170-module/) (GitHub Pages),
or rotate a part in GitHub's STL viewer: [V2 ribbon with pads](cad/export/v2/parts/BTMS_module_S4P46_V2_ribbon_with_pads.stl),
[V2 header and port](cad/export/v2/parts/BTMS_module_S4P46_V2_header_in.stl), [one cell](cad/export/v2/parts/BTMS_module_S4P46_V2_cell.stl).
STEP assemblies: [V1](cad/export/BTMS_module_S4P46.step), [V2](cad/export/v2/BTMS_module_S4P46_V2.step).

---

## 3. Geometry evolution: V1 to V2

```mermaid
flowchart LR
  S0["S0 = Geometry V1<br/>air gaps, line contact,<br/>single 55.2 mm slot"] -->|potting| S1["S1<br/>outer rows<br/>86.7 -> 37.6 C"]
  S1 -->|"8 W/m-K pad, 45 %"| S2["S2<br/>R_cf 1.57 -> 1.04 K/W"]
  S2 -->|"10 ports + webs,<br/>ports, edge gap"| S3["S3 = Geometry V2<br/>wall 95x -> 0.83x"]
  S3 -.->|roadmap| S4["S4 formed ribbon<br/>(estimate only)"]
```

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/fig_evolution_dark.png"><img src="docs/images/fig_evolution.png" alt="Hottest can and hottest point for stages S0 to S3 at 2C and 3C"></picture>

Each step fixes one V1 finding. S1 and S2 are analysis variants of the V1 geometry; S3 is the built V2.

| V1: one slot, walls unsupported over 55.2 mm | V2: ten 5.16 mm ports, potting around the cells |
|---|---|
| ![V1 ribbon section](docs/images/closeup_ribbon_section_v1.png) | ![V2 ribbon section](docs/images/closeup_ribbon_section_v2.png) |
| **V1: pad tangent to the can (a line)** | **V2: cells pressed 0.225 mm into the pad** |
| ![V1 contact](docs/images/closeup_contact_v1.png) | ![V2 contact](docs/images/closeup_contact_v2.png) |

---

## 4. Sizing method

Every equation is in [`analysis/btms_sizing`](analysis/btms_sizing), checked by [`tests/`](tests) and worked step by step in
the [sizing notebook](analysis/sizing.ipynb). Assumptions are listed with their ranges in
[`analysis/assumptions.yaml`](analysis/assumptions.yaml).

```mermaid
flowchart LR
  Y["params/module.yaml<br/>params/module_v2.yaml"] --> CAD["SolidCraft + CadQuery<br/>(verified body by body)"]
  Y --> HG[Heat generation<br/>Bernardi]
  Y --> HY["Port hydraulics<br/>Shah and London"]
  Y --> CON["Contact strip<br/>+ fin model"]
  Y --> MAN[Header network]
  HG --> NET[Row-resolved<br/>thermal network]
  HY --> NET
  CON --> NET
  MAN --> NET
  NET --> C2D["2D cell interior"]
  C2D --> R[results/ + figures]
  NET --> TOR["+/-50 % sensitivity"]
  Y --> ST[Wall stress check]
  CAD --> CFD[Fluent plan M0-M5]
  R --> CFD
```

<details>
<summary><b>4.1 Heat generation</b></summary>

Bernardi's energy balance at constant current, with the entropic term set to zero (irreversible heat only):

$$\dot q_{cell} = I^2 R_{dc} - I\,T\,\frac{\partial U_{ocv}}{\partial T} \approx I^2 R_{dc}$$

| Case | I [A] | q per cell [W] | Q module [W] |
|---|---|---|---|
| 1C | 5 | 0.50 | 92 |
| 2C | 10 | 2.00 | 368 |
| 3C | 15 | 4.50 | 828 |

</details>

<details>
<summary><b>4.2 Coolant energy balance</b></summary>

$$\Delta T_{cool} = \frac{Q}{\dot m c_p} = \frac{368}{(1062 \times 4/60000)(3338)} = 1.56\ \text{K at 2C}$$

The coolant barely warms, so the cell temperature is set by the resistances between the cell and the coolant.

</details>

<details>
<summary><b>4.3 Port hydraulics (V1 slot and V2 ports)</b></summary>

| | V1 slot | V2 port |
|---|---|---|
| Section | 1.2 x 55.2 mm | 1.2 x 5.16 mm (10 per ribbon) |
| $D_h = 4A/P$ | 2.349 mm | 1.947 mm |
| $\alpha$ | 0.0217 | 0.2326 |
| $Re = \rho v D_h/\mu$ | 265 | 235 |
| $f_F Re$ (Shah & London) | 23.31 | 18.51 |
| $Nu_{H1}$, fully developed | 7.88 | 5.47 |
| $h = Nu\,k/D_h$ | 1,316 W/m2K | 1,101 W/m2K |
| $L_t \approx 0.05\,Re\,Pr\,D_h$ | 837 mm | 615 mm |
| Ribbon $\Delta p$ | 4.77 kPa | 5.88 kPa |

$$f_F Re = 24(1 - 1.3553\alpha + 1.9467\alpha^2 - 1.7012\alpha^3 + 0.9564\alpha^4 - 0.2537\alpha^5)$$
$$Nu_{H1} = 8.235(1 - 2.0421\alpha + 3.0853\alpha^2 - 2.4765\alpha^3 + 1.0578\alpha^4 - 0.1861\alpha^5)$$
$$\Delta p = \frac{2(f_F Re)\,\mu L v}{D_h^2} + K(\infty)\frac{\rho v^2}{2} + (K_c + K_e)\frac{\rho v^2}{2}$$

$L_t$ is longer than the 518 mm ribbon, so the flow is thermally developing everywhere; the design uses the lower,
fully developed $Nu$ (conservative) and the CFD will show which is closer.

**Why flow barely matters.** In fully developed laminar flow $Nu$ is a constant, so $h$ is independent of flow. Flow only
changes the coolant's bulk rise $Q/(\dot m c_p)$:

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/fig_flow_decomposition_dark.png"><img src="docs/images/fig_flow_decomposition.png" alt="Temperature of the hottest cell split into inlet, coolant rise, cell to coolant and inside the cell"></picture>

</details>

<details>
<summary><b>4.4 Contact strip and the resistance chain</b></summary>

A cylinder of radius $r$ pressed $\delta$ into a flat pad touches over a strip of half-width

$$a = \sqrt{2r\delta - \delta^2}\qquad V1:\ \delta = 0.15,\ a = 1.77\ \text{mm};\quad V2:\ \delta = 0.225,\ a = 2.16\ \text{mm}$$

The 0.4 mm wall spreads heat sideways like a fin of length $L_f = (p - 2a)/2$:

$$m = \sqrt{\frac{h}{k_{Al}t_w}},\qquad \eta_f = \frac{\tanh(mL_f)}{mL_f}$$

$$R_{cf} = \underbrace{\frac{\bar t}{k_{pad}A_c}}_{pad} + \underbrace{\frac{t_w}{k_{Al}A_c}}_{wall} + \underbrace{\frac{1}{h\,(2a + 2\eta_f L_f)\,h_{wet}}}_{convection}$$

| | Pad | Wall | Convection | $R_{cf}$ | $\eta_f$ | $h_{wet}$ per side |
|---|---|---|---|---|---|---|
| V1 (3 W/m-K, 30 %) | 0.67 | 0.01 | 0.88 | **1.57 K/W** | 0.66 | 55.2 mm |
| V2 (8 W/m-K, 45 %) | 0.18 | 0.01 | 0.86 | **1.05 K/W** | 0.71 | 62.4 mm (ports + web faces) |

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/fig_resistances_dark.png"><img src="docs/images/fig_resistances.png" alt="Resistance chain per cell, V1 and V2"></picture>

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/fig_section_detail_dark.png"><img src="docs/images/fig_section_detail.png" alt="V1 section through a ribbon and plan view of the line contact"></picture>

</details>

<details>
<summary><b>4.5 Outer rows: conduction across the gap</b></summary>

A cell with no ribbon passes its heat across the 1 mm gap to its two hex neighbours. Shape factor of two parallel cylinders:

$$S = \frac{2\pi L}{\cosh^{-1}\!\left(\dfrac{d^2 - 2r^2}{2r^2}\right)} = 0.71\ \text{m},\qquad R_{gap} = \frac{1}{2kS}$$

| Gap fill | k [W/m-K] | $R_{gap}$ [K/W] | Steady rise at 2C | $\tau = R\,m c_p$ | Rise after a 30 min 2C discharge |
|---|---|---|---|---|---|
| Air (V1) | 0.026 | 26.9 | 53.8 K | 32 min | 32.7 K |
| Potting (V2) | 0.7 | 1.00 | 2.0 K | 1.2 min | 2.0 K |

Air stays stagnant ($Ra \approx 5$ in a 1 mm gap, onset 1708). Radiation would add about 23 % to the air conductance
($h_{rad} = 4\varepsilon_{eff}\sigma T_m^3 = 5.6$ W/m2K, $\varepsilon$ = 0.8 assumed): V1's outer rows would still be far above 60 C.

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/fig_transient_outer_row_dark.png"><img src="docs/images/fig_transient_outer_row.png" alt="Outer-row transient over a 2C discharge"></picture>

</details>

<details>
<summary><b>4.6 Row-resolved network, marched along the flow</b></summary>

Each position along the flow is an 8-node cross-section (2 rows x 4 bricks):

```mermaid
flowchart LR
  A1((S1-A)) ---|gap| B1((S1-B)) -->|R_cf| R0[[Ribbon 0]]
  A2((S2-A)) -->|R_cf| R0
  A2 ---|gap| B2((S2-B)) -->|R_cf| R1[[Ribbon 1]]
  A3((S3-A)) -->|R_cf| R1
  A3 ---|gap| B3((S3-B)) -->|R_cf| R2[[Ribbon 2]]
  A4((S4-A)) -->|R_cf| R2
  A4 ---|gap| B4((S4-B))
```

At each slice $\mathbf{K}\,\mathbf{T} = \mathbf{q} + \mathbf{G}_c T_f$ is solved for the 8 can temperatures, then the coolant is
advanced: $T_{f,k}(y+\Delta y) = T_{f,k}(y) + q_k/(\dot m_k c_p)$. The global energy balance closes to $10^{-15}$. Holders and
busbars are left out as heat paths (conservative).

</details>

<details>
<summary><b>4.7 Header flow distribution</b></summary>

Headers (11 x 59 mm hollow, $Re$ = 641) and ribbons form a laminar resistance network ($\Delta p = RQ$,
$R = 2(f_F Re)\mu L/(A D_h^2)$). Maldistribution: V1 0.011 % (Z) / 0.068 % (U); V2 0.009 % / 0.054 %. The header's dynamic
pressure is about 0.1 % of the ribbon $\Delta p$, so the flow splits evenly whatever the port layout.

</details>

<details>
<summary><b>4.8 Ribbon wall under pressure</b></summary>

Long plate strip, clamped edges (Roark): $\sigma_{max} = p b^2/(2t^2)$, so the largest allowed span is $b_{max} = t\sqrt{2\sigma_{allow}/p}$.

| | Span b | $\sigma$ at 2 bar | x allowable, H14 (72.5 MPa) | x allowable, brazed O temper (20 MPa) |
|---|---|---|---|---|
| V1 single slot | 55.2 mm | 1,904 MPa | 26 | **95** |
| V2 ports | 5.16 mm | 16.6 MPa | 0.23 | **0.83** |
| Limit | $b_{max}$ = 10.8 mm (H14), **5.66 mm (O)** | | | |

</details>

<details>
<summary><b>4.9 Mass and energy density (from SolidCraft's measured volumes)</b></summary>

| kg | Cells | Potting | Base | End plates | Busbars | Coolant | Pads | Ribbons | Headers | Holders | Ports | **Total** |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| V1 | 12.51 | - | 0.80 | 0.95 | 0.45 | 0.34 | 0.26 | 0.19 | 0.20 | 0.14 | - | **15.84** |
| V2 | 12.51 | 2.31 | 0.80 | 0.95 | 0.45 | 0.34 | 0.25 | 0.21 | 0.20 | 0.15 | 0.002 | **18.15** |

V1: 209 Wh/kg, 426 Wh/L; V2: 182 Wh/kg, 424 Wh/L (base footprint x 79 mm). The closed-form roll-up matches SolidCraft's
volumes group by group (a test).

</details>

---

## 5. Results

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/fig_heatmap_2C_dark.png"><img src="docs/images/fig_heatmap_2C.png" alt="Can temperature map at 2C, V1 and V2"></picture>

| Case (4 L/min, 25 C in) | V1 contact rows, max | V1 outer rows, air | V2 hottest can | V2 hottest point in a cell | Within 45 C (can)? |
|---|---|---|---|---|---|
| 1C (92 W) | 27.0 C | 40.4 C | 27.6 C | 28.4 C | V1 yes, V2 yes |
| 2C (368 W) | 33.0 C | > 60 C (86.7) | 35.4 C | 38.6 C | V1 no, **V2 yes** |
| 3C (828 W) | 42.9 C | > 60 C (164) | 48.4 C | 55.6 C | V1 no, V2 no (steady; 3C is a peak) |

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/fig_crate_sweep_dark.png"><img src="docs/images/fig_crate_sweep.png" alt="Max temperatures vs C-rate"></picture>

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/fig_flow_sweep_dark.png"><img src="docs/images/fig_flow_sweep.png" alt="Flow sweep: hottest point, pressure drop and pump power"></picture>

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/fig_pad_sweep_dark.png"><img src="docs/images/fig_pad_sweep.png" alt="Pad conductivity and compression sweep"></picture>

Raw data (the table view of every chart): [`results/summary.json`](results/summary.json), [`results/*.csv`](results).

---

## 6. Inside the cell: the 2D check

The network's core rise $Q/(4\pi k_r H)$ assumes the whole can is cooled. Here only a strip of half-angle $\theta_c = a/R$ is, so
the heat from the far side runs round the can and the outer windings first. [`conduction2d.py`](analysis/btms_sizing/conduction2d.py)
solves the orthotropic heat equation in one cell's cross-section:

$$\frac{1}{r}\frac{\partial}{\partial r}\!\left(k_r r \frac{\partial T}{\partial r}\right) + \frac{1}{r^2}\frac{\partial}{\partial\theta}\!\left(k_\theta\frac{\partial T}{\partial\theta}\right) + \dot q''' = 0,\qquad
T(R, |\theta|\le\theta_c) = 0,\ \ \partial_r T = 0\ \text{elsewhere}$$

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/fig_cell2d_v2_3C_dark.png"><img src="docs/images/fig_cell2d_v2_3C.png" alt="Temperature field inside one V2 cell at 3C"></picture>

| | Uniform cooling (1D) | V1 strip (5.4 % of the circumference) | V2 strip (6.6 %) |
|---|---|---|---|
| Strip to hottest point | 2.27 K/W | **3.94 K/W** | **3.86 K/W** |
| Strip to far side of the can | 0 | 2.33 K/W | 2.24 K/W |

Checks: full contact reproduces $\dot q''' R^2/4k$ to 3e-7; energy closes to 1e-10; three grids give $p$ = 2.45 and
GCI = 0.04 % (Celik et al. 2008). A formed ribbon would help (60 deg wrap: 2.24 -> 1.67 K/W to the far side), but the 2.27 K/W
set by the jelly roll's own radial conductivity stays: at 3C, the cell is the limit.

---

## 7. Which assumption matters most

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/fig_tornado_v2_3C_dark.png"><img src="docs/images/fig_tornado_v2_3C.png" alt="Tornado chart of the V2 hottest point at 3C"></picture>

Every heat source is $I^2 R_{dc}$ and the network is linear, so the assumed cell resistance scales every rise. It swings the
V2 hotspot at 3C by **30.6 K**; the jelly roll's radial conductivity is next (16.2 K). Both are cell properties, not design
choices. I kept $R_{dc}$ = 20 mOhm as a stated assumption: this project shows the method, and the tornado shows exactly what
real cell data would change.

---

## 8. CFD plan (Ansys Fluent)

> **Status: written, not executed.** Setup in [doc 03](docs/03_meshing_strategy.md), [04](docs/04_fluent_setup.md) and
> [05](docs/05_cfd_analysis_plan.md); every setting in [`cfd/case.yaml`](cfd/case.yaml); driver
> [`cfd/pyfluent/setup_and_run.py`](cfd/pyfluent/setup_and_run.py). Results template: [`results/RESULTS.md`](results/RESULTS.md).

| Model | Tests | Cells (half, z-symmetry) |
|---|---|---|
| M0 unit strip (3 pitches) | $R_{cf}$, the 2D interior, $Nu$; GCI on 3 meshes | 0.21 / 0.71 / 2.4 M |
| M1 ribbon strip, V1 and V2 | Hottest cell, coolant rise, $h(y)$ | 1.6 / 1.7 M |
| M2 outer-row strip, air vs potting | Outer-row penalty | 2.1 M |
| M3 module hydraulics, V1 and V2 | Flow split, module $\Delta p$ | 2.2 / 2.3 M |
| M4 full V2 module | Whole-module check | 7.4 M |
| M5 transient 3C pulse | Peak vs steady | 1.7 M |

Highlights: laminar ($Re$ = 235-641), double precision (Al/coolant $k$ ratio 410), buoyancy off ($Ri \approx 6 \times 10^{-4}$),
one cylindrical-orthotropic material per cell (scripted from the CAD cell centres), temperature-dependent glycol properties,
energy balance < 0.1 %, and a mid-plane symmetry that is exact once the base plate is removed. Temperatures are compared with
the hand calculations as **rises above the inlet**, against acceptance criteria fixed before the runs.

---

## 9. How I used AI

I built this with an AI assistant (Claude) connected to SolidCraft and a Python workspace. I set the architecture and the
assumptions and chose the methods from the options it laid out; it did most of the typing. I caught five issues in review
(a 1 mm coordinate error, a static animation, a rounded friction factor, my own wrong name for the design, and a "more flow"
conclusion the data disproved). It caught others (a dead CAD feature, tangent contacts, the cell-interior effect). The full
record, including who caught what, is in [doc 06](docs/06_ai_workflow.md) and the [decision log](docs/decision_log.md).

```mermaid
flowchart LR
  ME["Me: architecture, assumptions,<br/>method choice, review"] --> AI["AI: CAD commands, code,<br/>first drafts"]
  AI --> CHK{"Checks: hand calcs, 27 tests,<br/>body-by-body CAD match,<br/>energy balances"}
  CHK -- fails --> ME
  CHK -- passes --> REPO[Committed]
```

---

## 10. Reproduce it

```bash
pip install -r requirements.txt
pytest -q                            # 27 checks: textbook limits, Celik GCI example, CAD traceability
python analysis/run_all.py           # every number and figure (light + dark), ~15 s
python cad/build_model.py            # V1 and V2 -> STEP, STL, per-part STL
python cad/verify_geometry.py        # body-by-body match against SolidCraft -> cad/verification.json
python cad/render_views.py           # renders, GIFs, GLB for the viewer (~2 min)
python results/build_results.py      # hand calc vs CFD table (CFD values pending)
```

Change any value in `params/module_v2.yaml` (pad conductivity, port count, flow, cell resistance) and re-run: the CAD,
figures and tables all follow from the same file.

```
btms-2170-module/
├── params/            module.yaml (V1), module_v2.yaml (V2): single source of truth
├── cad/               V1 .sc, V2 SolidCraft build, CadQuery rebuild, verification, exports (STEP, STL, parts)
├── analysis/          btms_sizing package, run_all.py, assumptions.yaml, sizing notebook
├── tests/             27 pytest checks
├── cfd/               case.yaml, PyFluent driver
├── results/           summary.json, sweeps, results template, RESULTS.md
└── docs/              01-06, decision log, sources, interview Q&A, images, 3D viewer
```

---

## 11. Documents

| | |
|---|---|
| [01 Design rationale](docs/01_design_rationale.md) | Why the module looks the way it does, with numbers |
| [02 Geometry evolution](docs/02_geometry_evolution.md) | S0 -> S3, V2 feature by feature, the tangent-contact catch, roadmap |
| [03 Meshing strategy](docs/03_meshing_strategy.md) | Geometry prep, sizes, mesh budget, GCI |
| [04 Fluent setup](docs/04_fluent_setup.md) | Models, materials, boundary conditions, convergence, with derivations |
| [05 CFD analysis plan](docs/05_cfd_analysis_plan.md) | Questions, model ladder, symmetry conditions, acceptance criteria, risks |
| [06 AI workflow](docs/06_ai_workflow.md) | Who did what and who caught what |
| [Decision log](docs/decision_log.md) | Every decision, and whose it was |
| [Assumptions and sources](docs/assumptions_and_sources.md) | Public facts, assumptions, references |
| [Interview Q&A](docs/interview_QA.md) | 16 questions I should be able to answer |
| [Case study (PDF)](docs/case_study.pdf) | One page |

**References:** [1-4] public teardown reporting on the Model 3 pack, [5] Shah & London (1978), [6] Bernardi et al. (1985),
[7] Incropera, [8] Roark, [9] Celik et al. (2008), [10] CoolProp; full list in
[assumptions_and_sources.md](docs/assumptions_and_sources.md).

---

**Angad**, MEng Mechanical & Industrial Engineering, University of Toronto. Simulation engineering / CAE + AI.<br>
<sub>Independent educational study based on public teardown information; not affiliated with Tesla, Inc. "Tesla" and "Model 3" are
trademarks of Tesla, Inc., used only to identify the product. Code: MIT. Docs and images: CC BY 4.0.</sub>
