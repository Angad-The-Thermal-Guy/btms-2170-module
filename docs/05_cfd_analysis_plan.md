# 05 CFD analysis plan

> **Status: planned, not yet run.** I will run these in Ansys Fluent 2025 R2 on my workstation (full licence,
> about 8 M cells). Results go in `results/results.yaml`; `python results/build_results.py` writes the comparison.

## 1. What the CFD has to answer

| # | Question | Hand-calc answer | Model |
|---|---|---|---|
| Q1 | Is $R_{cf}$ (pad + wall + finned-wall convection) right? | V1 1.57, V2 1.05 K/W | M0 |
| Q2 | Is the 2D cell interior right (strip-cooled cell)? | strip to hottest point 3.86 K/W, to far side 2.24 K/W (V2) | M0 |
| Q3 | Which $Nu$ applies in the ports: fully developed (5.47) or developing (about 5.9)? | Design uses fully developed | M0, M1 |
| Q4 | Hottest cell and coolant rise along a full ribbon | V2 at 3C: hottest point 55.6 C | M1 |
| Q5 | Outer-row penalty, air vs potting (V1) | 86.7 C (> 60 C, outside the model) vs 35.0 C at 2C | M2 |
| Q6 | Flow split and module pressure drop | maldistribution < 0.01 %; 5.88 kPa (V2) | M3 |
| Q7 | Does the whole V2 module behave like the sum of its strips? | hottest can at 2C 35.4 C | M4 |
| Q8 | How far is a 3C pulse from the steady 3C value? | steady is an upper bound | M5 |

## 2. Model ladder

| Model | Domain | Physics | Cells (half) | Runs |
|---|---|---|---|---|
| **M0** unit strip | 3 cell pitches (66 mm) of ribbon R1 with the cells and pads on both sides | Steady CHT | 0.21 / 0.71 / 2.4 M (GCI) | V1 and V2 at 2C; 3 meshes each |
| **M1** ribbon strip | Ribbon R1 + the 46 cells it touches, full 518 mm, 30 mm inlet extension | Steady CHT | 1.64 M (V1), 1.72 M (V2) | 1C, 2C, 3C at 4 L/min; 2 and 6 L/min at 2C |
| **M2** outer-row strip | Ribbon R0 + brick S1 + row S2-A (69 cells) | Steady CHT, gap air or potting | 2.14 M | V1, 2C, air and potting |
| **M3** hydraulics | Fluid only: header hollows + all ports or slots | Steady laminar, isothermal | 2.18 M (V1), 2.27 M (V2) | V2 Z-flow; V1 end-face inlet |
| **M4** full module | V2, everything except the base plate | Steady CHT | 7.35 M | 2C and 3C at 4 L/min |
| **M5** transient | M1 V2 | Transient, $\dot q'''(t)$ as a named expression | 1.72 M | 3C pulse, 10 min, $\Delta t = 1$ s |

Order: M0 first (it sets the mesh sizes through the GCI), then M3 (cheap, checks the flow split), M1, M2, M4, M5.

## 3. When the z = 35 mm symmetry is valid

Halving every model is valid only if the problem is mirror-symmetric about z = 35 mm:

| Condition | Holds? |
|---|---|
| Cells, ribbons, pads, potting, headers and ports symmetric about z = 35 mm | Yes: cells 0-70, ribbon 7-63, headers 4-66, holders -2..0 / 70..72, ports on z = 35 |
| Heat source uniform in z | Yes (uniform $\dot q'''$) |
| Gravity / buoyancy off | Yes ($Ri \approx 6 \times 10^{-4}$) |
| Base plate (z = -6 to -3, no partner at the top) | **No: remove it and make its face adiabatic** (conservative) |
| Temperature-dependent coolant properties | Symmetric anyway (same temperature field above and below) |

## 4. Mesh independence

GCI on M0 (doc 03, section 4). Then every later model reuses the M0 sizes, and M1 is run at one coarser mesh as a spot
check that the result moves by less than the M0 GCI.

## 5. Acceptance criteria

These are the criteria `results/build_results.py` applies. Temperatures are compared as **rises above the inlet**, so a
25 C offset cannot hide an error.

| Quantity | Criterion | Why this tolerance |
|---|---|---|
| $R_{cf}$, mean $h$ | within 15 % | Correlations for idealised boundary conditions; the strip is neither H1 nor T |
| Strip to hottest point / far side (2D) | within 25 % | 2D model ignores axial spreading and the 80 % ribbon height |
| Hottest can rise (M1) | within 15 % | |
| Hottest point rise (M1, M2) | within 20 % | |
| Outlet temperature rise | within 5 % | Pure energy balance |
| Pressure drop, ribbon and module | within 10 % | Minor-loss coefficients are estimates |
| Flow split | maldistribution < 1 % | |
| Energy balance in every run | < 0.1 % | Otherwise the run is not converged |

A miss is a result too: it goes in the table with its reason, and the hand calculation is corrected, not the criterion.

## 6. Risks

| Risk | Effect | Mitigation |
|---|---|---|
| 184 cylindrical-orthotropic materials (one axis each) | Setup time, error-prone by hand | Scripted in `setup_and_run.py` from the CAD cell centres |
| Thin layers next to large cells | Poor quality at the strip, slow convergence | Thin-volume meshing, shared topology, solid time-scale factor |
| Contact resistance unknown | Shifts $R_{cf}$ by up to $5 \times 10^{-4}$ / 2.4e-4 m2 = 2 K/W | Run 0 and 5e-4 m2K/W as a bracket |
| M4 above 8 M cells | Out of memory | Coarsen the potting in z first (doc 03) |
| PyFluent API differs from 2025 R2 | Script errors | Each settings path checked with tab completion before the first run |
