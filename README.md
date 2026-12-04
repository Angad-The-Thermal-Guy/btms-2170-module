# Liquid-Cooled 2170 Battery Module (4S46P), Cold-Ribbon BTMS

**A simplified concept module based on the Tesla Model 3 battery architecture: parametric CAD, first-principles thermal-hydraulic sizing, and a full CFD validation plan.**

![Python](https://img.shields.io/badge/python-3.11%2B-3776ab)
![CAD](https://img.shields.io/badge/CAD-SolidCraft%20%7C%20CadQuery%20%7C%20STEP-555)
![Tests](https://img.shields.io/badge/hand--calc%20tests-13%20passing-2e7d32)
![CFD](https://img.shields.io/badge/ANSYS%20Fluent%20CFD-setup%20defined%2C%20runs%20pending-f47230)
![License](https://img.shields.io/badge/license-MIT-lightgrey)

<p align="center">
  <img src="docs/images/turntable.gif" width="720" alt="Turntable render of the 4S46P module">
</p>

| | | | |
|---|---|---|---|
| **Cells** | 184 x 2170 (21 x 70 mm) | **Configuration** | 4S46P: four 46-cell bricks in series |
| **Nominal** | 14.4 V, 230 Ah, 3.31 kWh | **Mass (est.)** | 15.8 kg, 209 Wh/kg, 426 Wh/L |
| **Cooling** | 3 aluminium ribbons, 50/50 glycol, 4 L/min | **Pressure drop / pump power** | 4.8 kPa / 0.64 W |
| **Max cell temp, 2C steady** | 35.0 C potted, 86.7 C as modelled (air gaps) | **Coolant rise, 2C** | 1.56 K |

### Key findings

1. **The bottleneck is the contact between the cells and the ribbon, not the coolant.** A flat ribbon touches each cylindrical cell along one line. The contact strip is 3.5 mm wide, which is 4.3 % of the cell's side surface. Pad conduction plus wall convection make up 99 % of the 1.57 K/W cell-to-coolant resistance. At 3C, doubling the flow from 4 to 8 L/min lowers the hottest cooled cell by only **1.9 K** and costs 4x the pump power. A better interface (8 W/m-K pad at 45 % compression) lowers it by **4.7 K**, and with potting that brings the whole module to 42.6 C, inside the 45 C target.
2. **The 46 outer-row cells set the module limit.** Three ribbons serve four bricks, so the outer row of S1 and the outer row of S4 never touch a ribbon. Through the 1 mm air gaps in the CAD, those cells reach 86.7 C at continuous 2C. Potting the gaps (k = 0.7 W/m-K) brings them to 35.0 C. This is the analytical reason production packs pot their cells.
3. **The single-slot ribbon is a thermal placeholder, not a pressure vessel.** At 2 bar, a 0.4 mm wall spanning the 55.2 mm slot would reach about 13x the yield strength of AA3003-H14 (small-deflection estimate). A production multiport ribbon needs internal webs no more than **5.7 mm** apart (brazed O-temper, safety factor 2).

---

## Contents
1. [Reference design](#1-reference-design)
2. [CAD model](#2-cad-model)
3. [Requirements and assumptions](#3-requirements-and-assumptions)
4. [Sizing methodology](#4-sizing-methodology)
5. [Results](#5-results)
6. [Simplifications and what they cost](#6-simplifications-and-what-they-cost)
7. [CFD validation plan (ANSYS Fluent)](#7-cfd-validation-plan-ansys-fluent)
8. [How AI was used](#8-how-ai-was-used)
9. [Repository layout and how to reproduce](#9-repository-layout-and-how-to-reproduce)
10. [References](#10-references)

---

## 1. Reference design

The Model 3 Long Range pack uses 4,416 2170 cells in a 96s46p arrangement [1]. They're grouped into 46-cell "bricks", with 23 or 25 bricks per module [2]. Coolant runs through manifold-fed channels between the rows of cells [3], and the cells are bonded directly to the cooling ribbon [4].

This project models a **4-brick slice** of that architecture and simplifies it on purpose, to show the sizing method on a geometry that can be calculated by hand.

| Feature | Tesla Model 3 module | This model | Effect (quantified below) |
|---|---|---|---|
| Cells per brick | 46 | 46 | Same |
| Cell format | 2170 | 2170 (21 x 70 mm) | Same |
| Coolant routing | Manifold-fed ribbons between rows | 2 headers feeding 3 straight ribbons | Same idea, simpler path |
| Cell-to-ribbon interface | Ribbon wraps the cells; cells glued to it | Flat ribbon + 0.5 mm gap pad, line contact | Contact strip covers 4.3 % of the can |
| Ribbon internals | Multiport channels | Single 1.2 x 55.2 mm slot | Thermally fine; structurally needs webs |
| Ribbon coverage | A ribbon at every brick face | 3 ribbons for 4 bricks | 46 outer cells cooled only indirectly |
| Gap fill | Potted | Empty (air) | Outer rows +52 K at 2C |
| Electrical | Wire-bonded fusible links | Plate busbars, 2 mm above the cells | Out of scope for thermal sizing |

---

## 2. CAD model

The master model is a **32-feature parametric SolidCraft design** ([`cad/BTMS_module_S4P46.sc`](cad/BTMS_module_S4P46.sc)). Everything is driven by a 21-entry parameter table: cell size, gap, pitch, ribbon and pad thicknesses, header dimensions. [`cad/build_model.py`](cad/build_model.py) rebuilds the same 208 bodies from [`params/module.yaml`](params/module.yaml) for neutral export and rendering. Every body's bounding box matches the SolidCraft feature list.

| Isometric (top holder shown, busbars hidden)  | Top view (holders removed): hex packing and ribbons |
| --------------------------------------------- | --------------------------------------------------- |
| ![iso](docs/images/01_iso.png)                | ![top](docs/images/02_top.png)                      |
| **Exploded**                                  | **Section at mid-length: 3 ribbons, 8 cell rows**   |
| ![exploded](docs/images/04_exploded.png)      | ![section](docs/images/05_section_mid.png)          |
| **Closed module with end plates and busbars** | **Detail drawing, generated from the parameters**   |
| ![closed](docs/images/03_iso_closed.png)      | ![detail](docs/images/fig_section_detail.png)       |

**Explore in 3D:** [rotate the STL in GitHub's viewer](cad/export/BTMS_module_S4P46.stl), open the interactive viewer with an exploded toggle ([`docs/index.html`](docs/index.html); enable GitHub Pages from `/docs` and it is served at `https://<username>.github.io/btms-2170-module/`), or load the [STEP assembly](cad/export/BTMS_module_S4P46.step) into any CAD package.

<details>
<summary><b>Layout logic and parameter table</b></summary>

- Cell pitch along a row: $p = D + g = 21 + 1 = 22$ mm. The second row of a brick is offset by $p/2 = 11$ mm in y and by $p\sin 60^\circ = 19.05$ mm in x (hexagonal close packing).
- Brick pitch: $43.05 = 19.05 + 21 + 0.5 + 2 + 0.5$ mm. That is row spacing + cell diameter + pad + ribbon + pad, so each pad is exactly tangent to the next cell row.
- Ribbon $k$ sits between row B of brick $k$ and row A of brick $k+1$. The slot is $t_r - 2t_w = 1.2$ mm wide and $h_r - 2t_w = 55.2$ mm tall.
- The headers are 14 x 62 mm with 1.5 mm walls. The slot cut runs 2.5 mm into each header hollow.

| Parameter | Value | Parameter | Value |
|---|---|---|---|
| `cell_D` x `cell_H` | 21 x 70 mm | `ribbon_t` / `ribbon_wall` | 2.0 / 0.4 mm |
| `cell_gap` | 1.0 mm | `ribbon_h` | 56 mm (80 % of the cell height) |
| `cells_per_row` x rows x `N_series` | 23 x 2 x 4 | `pad_t` | 0.5 mm |
| `cell_pitch` | 22 mm | `hdr_w` x `hdr_h` / `hdr_wall` | 14 x 62 / 1.5 mm |
| `row_spacing` | 19.053 mm | holder / busbar / base / end plate | 2 / 1 / 3 / 4 mm |

</details>

---

## 3. Requirements and assumptions

| Item | Value | Basis |
|---|---|---|
| Duty cases | 1C, 2C, 3C constant current, steady state | Sizing envelope; 3C is roughly a fast-charge peak |
| Cell max temperature target | <= 45 C continuous | Typical for NCA cells (ageing) |
| Coolant | 50/50 ethylene glycol-water, 25 C inlet, 4 L/min | Automotive standard; CoolProp `INCOMP::MEG-50%` |
| Cell | 3.6 V, 5.0 Ah, 68 g, **R_dc = 20 mOhm** | Teardown-reported capacity; **resistance and mass are assumptions, to be replaced with datasheet values** |
| Jelly roll conductivity | 0.5 W/m-K radial, 30 W/m-K in-plane | Mid-range of published values |
| Gap pad | k = 3 W/m-K, compressed 30 % at contact | Assembly assumption (tangent in the CAD) |
| Ribbon | AA3003, k = 160 W/m-K | Brazing alloy |
| Design pressure | 2 bar gauge | Typical coolant loop |

---

## 4. Sizing methodology

Every equation below is implemented in [`analysis/btms_sizing`](analysis/btms_sizing), checked by [`tests/test_hand_calcs.py`](tests/test_hand_calcs.py), and worked through step by step in the [**sizing notebook**](analysis/sizing.ipynb).

```mermaid
flowchart LR
  Y[params/module.yaml] --> CAD["SolidCraft model<br/>+ CadQuery rebuild"]
  Y --> HG[Heat generation<br/>Bernardi]
  HG --> NET[Row-resolved<br/>thermal network]
  Y --> HY["Slot hydraulics<br/>Shah and London"]
  HY --> NET
  Y --> CON["Contact mechanics<br/>+ fin model"]
  CON --> NET
  Y --> MAN[Header network<br/>flow split]
  MAN --> NET
  NET --> R[results/ + figures]
  Y --> ST[Wall stress check]
  CAD --> CFD[Fluent CHT<br/>validation plan]
  R --> CFD
```

<details>
<summary><b>4.1 Heat generation</b></summary>

Bernardi's energy balance at constant current:

$$\dot q_{cell} = I^2 R_{dc} - I\,T\,\frac{\partial U_{ocv}}{\partial T}$$

The entropic term is set to zero, so only irreversible heat is counted (the usual sizing basis). With $I = C \cdot 5$ A:

| Case | I [A] | q per cell [W] | Q module [W] |
|---|---|---|---|
| 1C | 5 | 0.50 | 92 |
| 2C | 10 | 2.00 | 368 |
| 3C | 15 | 4.50 | 828 |

</details>

<details>
<summary><b>4.2 Coolant energy balance</b></summary>

$$\Delta T_{cool} = \frac{Q}{\dot m c_p} = \frac{368}{(1062 \times 4/60000)(3338)} = 1.56\ \text{K at 2C}$$

The coolant barely warms up, so the cell temperature is set by the resistances between the cell and the coolant, not by coolant capacity.

</details>

<details>
<summary><b>4.3 Slot hydraulics</b></summary>

$$D_h = \frac{4A}{P} = \frac{4(1.2)(55.2)}{2(1.2 + 55.2)} = 2.349\ \text{mm}, \qquad \alpha = \frac{1.2}{55.2} = 0.0217$$

At 1.33 L/min per ribbon: $v = 0.335$ m/s, $Re = \rho v D_h/\mu = 265$ (**laminar**), $Pr = 26.9$.

Entry lengths: $L_h \approx 0.05\,Re\,D_h = 31$ mm (hydrodynamically developed almost immediately). $L_t \approx 0.05\,Re\,Pr\,D_h = 837$ mm, which is **longer than the 518 mm ribbon**, so the flow is thermally developing along its whole length.

Fully developed friction for a rectangular duct (Shah & London):

$$f_F Re = 24(1 - 1.3553\alpha + 1.9467\alpha^2 - 1.7012\alpha^3 + 0.9564\alpha^4 - 0.2537\alpha^5) = 23.31$$

$$\Delta p = \underbrace{\frac{2(f_F Re)\,\mu L v}{D_h^2}}_{4635\ \text{Pa}} + \underbrace{K(\infty)\frac{\rho v^2}{2}}_{40\ \text{Pa}} + \underbrace{(K_c + K_e)\frac{\rho v^2}{2}}_{90\ \text{Pa}} = 4.77\ \text{kPa}$$

Pump power is $\dot V \Delta p / \eta = 0.64$ W (taking $\eta$ = 0.5).

</details>

<details>
<summary><b>4.4 Heat-transfer coefficient</b></summary>

For heating from both walls with fully developed flow:

$$Nu_{H1} = 8.235(1 - 2.0421\alpha + 3.0853\alpha^2 - \dots) = 7.88 \quad\Rightarrow\quad h = \frac{Nu\,k}{D_h} = 1316\ \text{W/m}^2\text{K}$$

Thermal development (Stephan, parallel plates, $x^* = L/(D_h Re Pr) = 0.030$, $Gz = 33.7$) gives a mean $Nu = 8.38$ and $h = 1370$ W/m²K. **The design uses the lower, fully developed value**, and the CFD is set up to show which one is closer.

</details>

<details>
<summary><b>4.5 Contact mechanics and the resistance chain</b></summary>

A flat pad against a cylinder of radius $r$, compressed by $\delta = 0.3 \times 0.5 = 0.15$ mm, forms a contact strip of half-width

$$a = \sqrt{2r\delta - \delta^2} = \sqrt{2(10.5)(0.15) - 0.15^2} = 1.77\ \text{mm}$$

The mean pad thickness over the strip is $\bar t = t_0 - \delta + a^2/6r \approx t_0 - 2\delta/3$. The 0.4 mm wall spreads heat sideways like a fin of length $L_f = (p - 2a)/2 = 9.2$ mm:

$$m = \sqrt{\frac{h}{k_{Al}t_w}}, \qquad \eta_f = \frac{\tanh(mL_f)}{mL_f} = 0.66$$

$$R_{cf} = \underbrace{\frac{\bar t}{k_{pad}A_c}}_{0.67} + \underbrace{\frac{t_w}{k_{Al}A_c}}_{0.013} + \underbrace{\frac{1}{h\,(2a + 2\eta_f L_f)\,h_{ch}}}_{0.88} = 1.57\ \text{K/W per cell}$$

![resistances](docs/images/fig_resistances.png)

</details>

<details>
<summary><b>4.6 The outer rows: conduction across the gap</b></summary>

Cells with no ribbon contact pass their heat across the 1 mm gap to the two hex neighbours in the cooled row. The conduction shape factor between parallel cylinders is

$$S = \frac{2\pi L}{\cosh^{-1}\!\left(\dfrac{d^2 - 2r^2}{2r^2}\right)} = \frac{2\pi(0.07)}{\cosh^{-1}(1.195)} = 0.71\ \text{m}, \qquad R_{gap} = \frac{1}{2kS}$$

| Gap fill | k [W/m-K] | R_gap [K/W] | Steady rise at 2C | Time constant $\tau = R\,m c_p$ | Rise after one full 2C discharge (30 min) |
|---|---|---|---|---|---|
| Air (as modelled) | 0.026 | 26.9 | 53.8 K | 32 min | 32.7 K |
| Potting | 0.7 | 1.00 | 2.0 K | 1.2 min | 2.0 K |

The stagnant-air assumption holds: $Ra \approx 5$ in a 1 mm gap at $\Delta T$ = 50 K, far below the convection onset at 1708.

![transient](docs/images/fig_transient_outer_row.png)

</details>

<details>
<summary><b>4.7 Row-resolved network, marched along the flow</b></summary>

Each cell position along the flow is an 8-node cross-section (2 rows x 4 bricks):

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

At each slice, $\mathbf{K}\,\mathbf{T} = \mathbf{q} + \mathbf{G}_c T_f$ is solved for the 8 can temperatures. The coolant is then advanced: $T_{f,k}(y+\Delta y) = T_{f,k}(y) + q_k/(\dot m_k c_p)$. The global energy balance closes to $10^{-15}$. The core rise is estimated as $\Delta T_{core} = q/(4\pi k_r H)$ (4.5 K at 2C). Holders and busbars are left out as heat paths, which is conservative.

</details>

<details>
<summary><b>4.8 Header flow distribution</b></summary>

The headers (11 x 59 mm hollow, $Re$ = 641) and slots form a laminar resistance network, solved for node pressures ($\Delta p = RQ$, $R = 2(f_F Re)\mu L / (A D_h^2)$). Ports are not in the CAD, so two layouts are compared:

| Layout | Flow share R0 / R1 / R2 | Maldistribution |
|---|---|---|
| Z-flow (inlet and outlet at opposite ends) | 33.335 / 33.331 / 33.335 % | 0.011 % |
| U-flow (both at the same end) | 33.346 / 33.331 / 33.323 % | 0.068 % |

The header's dynamic pressure is 0.12 % of the slot $\Delta p$. With so much resistance in the slots relative to the headers, the flow splits evenly whatever the port layout.

</details>

<details>
<summary><b>4.9 Ribbon wall under pressure</b></summary>

Treating the wall as a long plate strip clamped along both edges (Roark):

$$\sigma_{max} = \frac{p b^2}{2t^2}, \qquad w_{max} = \frac{p b^4}{384 D}, \qquad b_{max} = t\sqrt{\frac{2\sigma_{allow}}{p}}$$

| | Span b | sigma at 2 bar | Verdict |
|---|---|---|---|
| Single slot (as modelled) | 55.2 mm | 1,904 MPa, w/t = 29 | Small-deflection theory no longer applies; the wall would balloon |
| Webbed, AA3003-H14 (SF 2) | <= 10.8 mm | <= 72 MPa | OK |
| Webbed, after brazing (O temper, SF 2) | **<= 5.7 mm** | <= 20 MPa | OK, and this is the governing case |

</details>

<details>
<summary><b>4.10 Mass and energy density</b></summary>

| Cells | Base | End plates | Busbars | Coolant | Pads | Headers | Ribbons | Holders | **Total** |
|---|---|---|---|---|---|---|---|---|---|
| 12.51 | 0.80 | 0.95 | 0.45 | 0.34 | 0.26 | 0.20 | 0.19 | 0.14 | **15.84 kg** |

Cell mass fraction is 79 %. That gives 209 Wh/kg and 426 Wh/L over the 177 x 556 x 79 mm envelope.

</details>

---

## 5. Results

![heatmap](docs/images/fig_heatmap_2C.png)

| Case (4 L/min, 25 C in) | Cooled rows, max | Outer rows, air | Outer rows, potted | Core max, potted | Within 45 C? |
|---|---|---|---|---|---|
| 1C (92 W) | 27.0 C | 40.4 C | 27.5 C | 28.6 C | Yes |
| 2C (368 W) | 33.0 C | **86.7 C** | 35.0 C | 39.5 C | Only if potted |
| 3C (828 W) | 42.9 C | **163.9 C** | 47.4 C | 57.6 C | No; yes (42.6 C) with an 8 W/m-K pad at 45 % compression |

![crate](docs/images/fig_crate_sweep.png)

**Where the next kelvin comes from.** More flow buys little: at 2C, 4 to 8 L/min lowers the cooled-row maximum by 0.8 K (1.9 K at 3C) and raises pump power from 0.64 to 2.6 W. The interface buys a lot: at 3C, going from a 3 to an 8 W/m-K pad gives -3.8 K, and from 15 % to 45 % compression gives -6.1 K.

![flow](docs/images/fig_flow_sweep.png)
![pad](docs/images/fig_pad_sweep.png)

Raw data: [`results/summary.json`](results/summary.json), [`results/sweep_*.csv`](results).

---

## 6. Simplifications and what they cost

| Simplification | Cost (from section 4) | What a production version would do |
|---|---|---|
| Flat ribbon, line contact | 4.3 % contact area; pad + convection = 1.55 K/W | Formed (wavy) ribbon wrapping about 60 deg of each cell, bonded with thermally conductive adhesive |
| 3 ribbons for 4 bricks | 46 cells cooled only through a gap | A ribbon at every brick face, or pot the module |
| Empty gaps | R_gap = 26.9 K/W; outer rows +52 K at 2C | Potting compound (also gives structure and vibration damping) |
| Single slot | Wall stress ~13x yield (H14) at 2 bar | Multiport extrusion, webs <= 5.7 mm apart |
| No ports | Flow split unaffected (0.07 % worst case) | Ports placed for packaging; Z-flow preferred |
| Busbars not touching cells | No electrical or thermal path through the tabs | Wire-bonded fusible links (and a modest extra heat path) |

---

## 7. CFD validation plan (ANSYS Fluent)

> Status: **setup fully specified, runs pending.** Full specification: [`cfd/CFD_SETUP.md`](cfd/CFD_SETUP.md). Automation template: [`cfd/pyfluent_setup.py`](cfd/pyfluent_setup.py).

The CFD tests each analytical assumption against a stated pass criterion. A full 184-cell thin-gap model would be 25-40 M cells, so the questions are split across three models that run on a laptop:

| Model | Domain | Tests |
|---|---|---|
| A: ribbon strip (~2.4 M cells) | Ribbon R1 + 46 cells it touches, full length | Nu in the slot; R_cf = 1.57 K/W; mesh independence (GCI) |
| B: outer-row strip (~3.5 M) | Ribbon R0 + brick S1 + row S2-A, gap = air / potting | Outer-row penalty (86.7 / 35.0 C at 2C) |
| C: module hydraulics (~3 M) | Fluid only: headers + 3 slots, Z and U | Flow split, 4.77 kPa |

Setup highlights:
- **Laminar** model, justified by $Re_{slot}$ = 265 and $Re_{hdr}$ = 641.
- **Double precision**, because the Al/coolant conductivity ratio is about 400 and the layers are under 1 mm.
- Buoyancy off ($Ri \approx 6\times10^{-4}$).
- **Cylindrical-orthotropic** cell conductivity: radial 0.5, in-plane 30 W/m-K.
- Temperature-dependent glycol viscosity (it drops 57 % from 15 to 45 C).
- Thin-volume mesh: 12 layers across the 1.2 mm slot, 3 through the pad, 2 through the wall.
- The tangent pad-cell contact is remodelled as a 0.15 mm imprint, giving the same 3.5 mm strip as the analysis.
- Volumetric cell sources of 20.6 / 82.5 / 185.6 kW/m³.
- Energy balance closed to < 0.1 %. Mesh independence by GCI (Celik 2008).

---

## 8. How AI was used

This project was built with an AI assistant (Claude) working **under my direction and review**. I set the architecture, the assumptions and the methods, and accepted each result only after checking it against a hand calculation or a geometric check. The full log, including what the AI got wrong and how it was caught, is in [**`docs/AI_WORKFLOW.md`**](docs/AI_WORKFLOW.md).

```mermaid
flowchart LR
  ME["Me: requirements,<br/>method choice"] --> AI["AI: drafts code,<br/>CAD ops, docs"]
  AI --> CHK{"Verification:<br/>hand calcs, tests,<br/>bbox and energy balance"}
  CHK -- fails --> ME
  CHK -- passes --> REPO[Committed]
```

---

## 9. Repository layout and how to reproduce

```
btms-2170-module/
├── params/module.yaml          single source of truth (geometry, cell, materials, cases)
├── cad/
│   ├── BTMS_module_S4P46.sc     SolidCraft master model (32 features, parametric)
│   ├── build_model.py          CadQuery rebuild -> STEP / STL
│   ├── render_views.py         headless renders, turntable GIF, GLB
│   └── export/                 STEP assembly (named, coloured), STL
├── analysis/
│   ├── btms_sizing/            heat, hydraulics, manifold, thermal_network, structural, mass
│   ├── run_all.py              all cases, sweeps, figures -> results/, docs/images/
│   └── sizing.ipynb            step-by-step worked calculation
├── tests/test_hand_calcs.py    13 checks against closed-form results
├── cfd/                        Fluent setup specification + PyFluent template
├── results/                    summary.json, sweep CSVs
└── docs/                       images, AI workflow, 3D viewer (GitHub Pages)
```

```bash
pip install -r requirements.txt
pytest -q                          # 13 hand-calc checks
python analysis/run_all.py         # all numbers and figures
python cad/build_model.py          # STEP + STL from params/module.yaml
python cad/render_views.py         # renders, GIF, GLB
```

Change any value in `params/module.yaml` (pad conductivity, ribbon height, flow, cell resistance) and re-run. The CAD exports, figures and tables all update from the same file.

---

## 10. References

1. CleanTechnica, *Tesla Model 3 & Chevy Bolt battery packs examined* (2018): 4,416 cells, 96s46p. https://cleantechnica.com/2018/07/08/tesla-model-3-chevy-bolt-battery-packs-examined
2. CleanTechnica, *Tesla Model 3 has "most advanced large-scale lithium battery ever produced"* (2018): 46-cell bricks, 23/25 bricks per module. https://cleantechnica.com/2018/07/09/tesla-model-3-has-most-advanced-large-scale-lithium-battery-ever-produced-battery-expert-notes/
3. CleanTechnica, *Tesla Model 3 battery pack & cell teardown* (2019): manifold-based channels between cell rows. https://cleantechnica.com/2019/01/28/tesla-model-3-battery-pack-cell-teardown-highlights-performance-improvements
4. InsideEVs, *Tesla Model 3 battery cooling much improved*: cells glued to the cooling ribbon. https://insideevs.com/news/338711/tesla-model-3-battery-cooling-much-improved-track-mode/
5. Shah, R. K. and London, A. L., *Laminar Flow Forced Convection in Ducts*, Academic Press, 1978.
6. Bernardi, D., Pawlikowski, E. and Newman, J., "A general energy balance for battery systems", *J. Electrochem. Soc.* 132 (1985) 5-12.
7. Incropera, F. P. et al., *Fundamentals of Heat and Mass Transfer*: fin efficiency, conduction shape factors.
8. Young, W. C. and Budynas, R. G., *Roark's Formulas for Stress and Strain*: long rectangular plates under uniform pressure.
9. Celik, I. B. et al., "Procedure for estimation and reporting of uncertainty due to discretization in CFD applications", *J. Fluids Eng.* 130 (2008).
10. Bell, I. H. et al., CoolProp, *Ind. Eng. Chem. Res.* 53 (2014): incompressible MEG-50% properties.

---

**Angad**, MEng Mechanical & Industrial Engineering, University of Toronto. Simulation engineering / CAE + AI.
Tesla and Model 3 are trademarks of Tesla, Inc.; this is an independent educational study based on public teardown information.
