# CFD validation plan: ANSYS Fluent conjugate heat transfer

> **Status: setup defined, simulations not yet run.** This document is the complete
> pre-processing and solver specification. Results will be added to `cfd/results/`
> and compared against the analytical model in [`analysis/`](../analysis).

## 1. Objectives

The analytical model in `analysis/btms_sizing` makes four simplifications. The CFD
is set up to test each one, not just to produce contour plots.

| # | Analytical assumption | What the CFD measures | Pass criterion |
|---|---|---|---|
| 1 | Fully developed laminar Nu = 7.88 in the slot (conservative); developing-flow Nu = 8.38 | Local h(y) on both slot walls, mean Nu | Mean Nu within 10 % of the 7.88-8.38 band |
| 2 | 1-D fin model of the 0.4 mm wall; flat contact strip 2a = 3.5 mm | Cell-to-coolant resistance R_cf per cell | R_cf within 15 % of 1.57 K/W |
| 3 | Outer-row heat path through the 1 mm gap only (shape factor, holders neglected) | Outer-row T_max, air vs potted | Same ranking; magnitude within 20 % |
| 4 | Laminar resistance network for the headers (momentum neglected) | Flow split across the 3 ribbons, module dp | Maldistribution < 1 %, dp within 10 % of 4.77 kPa |

Every quantity above is computed by `analysis/run_all.py` and stored in `results/summary.json`.

## 2. Simulation matrix

A full 184-cell conjugate model with a thin-gap mesh is about 25-40 M cells, which is a
workstation job. The questions above split into three smaller models that run on a laptop:

| Model | Domain | Physics | Purpose | Est. mesh |
|---|---|---|---|---|
| **A: ribbon strip** | Middle ribbon R1 + the two rows it touches (S2-B, S3-A): 46 cells, pads, ribbon, full 518 mm length, 30 mm inlet/outlet extensions | Steady CHT, laminar | Objectives 1 and 2; mesh-independence study | ~2.4 M |
| **B: outer-row strip** | Ribbon R0 + brick S1 (both rows) + row S2-A: 69 cells | Steady CHT, laminar; gap filled with stagnant air *or* potting | Objective 3 | ~3.5 M |
| **C: module hydraulics** | Fluid only: both header hollows + 3 slots | Steady laminar, isothermal | Objective 4 (Z-flow and U-flow) | ~3 M |
| D (stretch) | Full module CHT | Steady + transient | Final check on a workstation / HPC | 25-40 M |

Cases for A and B: 1C, 2C, 3C at 4 L/min module flow (1.33 L/min per ribbon), 25 C inlet.
Flow sweep at 2C: 2, 4, 6 L/min.

## 3. Geometry preparation (SpaceClaim / Discovery)

1. **Import** `cad/export/BTMS_module_S4P46.step` (body names are kept: `CELL_*`, `COOLANT_RIBBON_k`, `PAD_*`, `HEADER_*`, ...).
2. **Extract the fluid volume.** *Volume Extract* from the slot faces (Models A, B) or from the header + slot faces (Model C), capping the open header ends at the end-plate planes.
3. **Fix the line contact.** In the CAD the pads are exactly tangent to the cells, which gives a zero-thickness sliver contact that cannot be meshed. Move each pad 0.15 mm towards its cell row (the same pad compression as in the analysis, `pad.compression = 0.30`) and subtract the cells from the pad. This leaves a 3.5 mm wide flat contact strip, the same geometry as the analytical model.
4. **Defeature** (record each item in the report):
   - Busbars removed. They have a 2 mm air gap above the cells in the CAD, so they are not a heat path.
   - Holder holes kept (holders are a weak but real conduction path).
   - End plates kept as solid zones in B; removed in A.
5. **Gap zones (Model B only).** Create the interstitial volume between cells as its own body (enclosure minus cells minus holders), so it can be set to air or potting without remeshing.
6. **Share topology** across all bodies so every solid-solid and solid-fluid interface is conformal (no non-conformal interfaces on heat paths).
7. **Named Selections** (these names are used in the PyFluent script):
   `inlet`, `outlet`, `fluid_slot`, `fluid_header_in`, `fluid_header_out`, `solid_cells` (all cell bodies), `solid_ribbon`, `solid_pads`, `solid_holders`, `solid_gap`, `wall_external`, `sym_cut` (strip side planes in A/B).

## 4. Meshing (Fluent Meshing, watertight workflow)

The thin layers set the mesh: the slot is 1.2 mm wide, the walls 0.4 mm, the pads 0.5 mm. In laminar flow the first-cell height is set by the thermal boundary layer, not by y+.

| Region | Method | Size | Target |
|---|---|---|---|
| Slot fluid | Thin-volume (stacked) mesh across the gap | 12 layers across 1.2 mm; 0.5 mm in z; 1.0 mm along y | Resolves the parabolic velocity and temperature profiles |
| Ribbon walls | Thin-volume | 2 layers through 0.4 mm | Conduction through and along the wall |
| Pads | Thin-volume | 3 layers through 0.5 mm | Through-thickness gradient |
| Contact strip | Local face sizing on the shared face | 0.15 mm (>= 20 faces across the 3.5 mm strip) | Captures the constriction resistance |
| Cells | Poly-hexcore | 1.0 mm core, 0.3 mm near contact | Radial gradient inside the jelly roll |
| Headers (Model C) | Poly-hexcore + 5 inflation layers | 0.5 mm, growth 1.2 | Laminar header flow, Re ~ 640 |

Quality targets: orthogonal quality > 0.2, aspect ratio < 50 in the slot.

**Mesh independence.** Three meshes per Model A with a refinement ratio of about 1.5 (coarse / medium / fine). Monitor T_max, dp and mean h. Report the Grid Convergence Index (Celik et al., *J. Fluids Eng.* 130, 2008) using Richardson extrapolation. Accept when GCI_fine < 2 % for T_max and < 3 % for dp.

## 5. Physics models and why each was chosen

| Setting | Choice | Justification (numbers from `results/summary.json`) |
|---|---|---|
| Solver | Pressure-based, steady, **double precision** | Conductivity ratio Al/coolant ~ 400 and sub-millimetre layers: double precision avoids round-off in the energy equation |
| Viscous | **Laminar** | Re_slot = 265, Re_header = 641, both well below 2300 (the inlet is fed through the header end face, see section 7) |
| Energy | On | Conjugate heat transfer |
| Gravity / buoyancy | Off | Richardson number in the slot, Gr/Re^2 ~ 6e-4, so forced convection dominates |
| Gap air (Model B) | Stagnant solid zone, k = 0.026 W/m-K | Rayleigh number in a 1 mm gap at dT = 50 K is ~5, far below the 1708 onset for convection |
| Radiation | Off | Enclosed, small temperature differences, surfaces mostly in contact |

## 6. Materials

| Zone | Material | rho [kg/m3] | cp [J/kg-K] | k [W/m-K] | Notes |
|---|---|---|---|---|---|
| Coolant | 50/50 ethylene glycol-water | piecewise-linear (below) | piecewise-linear | piecewise-linear | Viscosity drops ~57 % from 15 to 45 C, so it must be temperature-dependent |
| Cells | Homogenised 2170 jelly roll | 2805 (= 68 g / 24.25 cm3) | 1050 | **cylindrical-orthotropic**: radial 0.5, tangential 30, axial 30 | Layers are spiral-wound: through-plane (radial) is low, in-plane (tangential, axial) is high |
| Ribbon, headers | AA3003-H14 | 2730 | 893 | 160 | Brazing alloy |
| Pads | Silicone gap pad | 3000 | 1000 | 3.0 | Sensitivity 1-8 W/m-K |
| Holders | Polycarbonate | 1200 | 1200 | 0.2 | |
| Base, end plates | AA6061 | 2700 | 896 | 167 | |
| Gap fill (B) | Air **or** potting | 1.16 / 1500 | 1007 / 1200 | 0.026 / 0.7 | Two runs |

Coolant properties (CoolProp `INCOMP::MEG-50%`, 2 bar):

| T [C] | rho [kg/m3] | cp [J/kg-K] | k [W/m-K] | mu [mPa-s] |
|---|---|---|---|---|
| 15 | 1067.5 | 3285 | 0.3861 | 4.376 |
| 25 | 1062.2 | 3338 | 0.3922 | 3.156 |
| 35 | 1056.5 | 3388 | 0.3984 | 2.384 |
| 45 | 1050.3 | 3436 | 0.4046 | 1.872 |

Optional refinement: model the 0.2 mm steel can (k = 16 W/m-K) as **shell conduction** on the cell walls. This tests whether the can spreads heat circumferentially away from the contact strip, an effect the 1-D model ignores.

## 7. Boundary conditions

| Boundary | Type | Value |
|---|---|---|
| `inlet` (A, B) | Mass-flow inlet, 30 mm upstream extension so the profile develops before the cells | 0.02360 kg/s per ribbon (4 L/min module), T = 25 C |
| `inlet` (C) | Mass-flow inlet on the inlet-header end face (x = min) | 0.07081 kg/s, T = 25 C |
| `outlet` | Pressure outlet | 0 Pa gauge, backflow T = 25 C |
| `outlet` position (C) | Z-flow: outlet-header face at x = max; U-flow: x = min | Port positions are not in the CAD, so both are run, the same as the analytical network |
| `solid_cells` | Volumetric heat source, uniform | 1C: 20,623 W/m3; 2C: 82,490 W/m3; 3C: 185,603 W/m3 (= I^2 R / V_cell, V_cell = 24.245 cm3) |
| Solid-solid and solid-fluid interfaces | Coupled walls | Pad-to-can: thin-wall contact resistance R'' = 1e-4 m2K/W (sensitivity 0 to 5e-4) |
| `wall_external` | Adiabatic (baseline, conservative for an enclosed pack) | Sensitivity: h = 5 W/m2K to 25 C |
| `sym_cut` (A, B) | Symmetry | Strip side planes run through the inter-row gap |

## 8. Solution methods and convergence

- Pressure-velocity coupling: **Coupled**, pseudo-time method; increase the solid time-scale factor if the solid temperatures lag (normal in CHT, where the solids respond much more slowly than the fluid).
- Spatial: least-squares cell-based gradients; second-order pressure; second-order upwind momentum and energy.
- Initialisation: hybrid, then patch the solid temperatures to 30 C to shorten the CHT transient.
- **Convergence** (all must hold):
  - Scaled residuals: continuity < 1e-5, momentum < 1e-6, energy < 1e-8
  - Monitors flat for 200 iterations: max cell temperature, mass-weighted outlet temperature, inlet-outlet dp
  - Global energy balance: | sum(Q_source) - (net heat out of the outlet) | < 0.1 % of sum(Q_source) (Reports, Fluxes, Total Heat Transfer Rate)
  - Mass imbalance < 1e-4 of the inlet mass flow

## 9. Post-processing and deliverables

1. Contours of cell-surface temperature (all cases); the hottest cell identified by row and position.
2. Temperature and velocity on the slot mid-plane (x = ribbon centre) and on z-sections through the cells.
3. Local h(y) = q''_w / (T_w - T_bulk(y)) along both slot walls, plotted against the 7.88 / 8.38 Nu bands.
4. Per-cell R_cf = (T_can - T_bulk) / q_cell for the middle cell, compared with the 1.57 K/W breakdown in `docs/images/fig_resistances.png`.
5. Model B: outer-row T_max, air vs potted, compared with the network values (86.7 C / 35.0 C at 2C).
6. Model C: flow share per ribbon (surface integrals of mass flow on each slot inlet) and module dp.
7. A validation table in `cfd/results/validation.md` (CFD | analytical | difference | within criterion?).

## 10. Next phase: transient

- **3C fast-charge pulse and a drive-cycle current profile.** The heat source is defined as a Fluent *named expression*, q'''(t) = I(t)^2 R / V_cell, with I(t) from a profile file. Time step 1 s, second-order implicit.
- **Fluent Battery Model (MSMD, ECM sub-model).** Needs cell tabs and electrical connections, which this CAD does not model (its busbars do not touch the cells). This is the step that turns the thermal model into a coupled electro-thermal one.
- Thermal-runaway propagation is out of scope.

## 11. Automation

`cfd/pyfluent_setup.py` scripts sections 5-8 from `params/module.yaml`, so a parameter change
re-runs the same case without manual GUI steps. *Template: written against the PyFluent
settings API and not yet executed. Check each settings path with tab-completion in your
Fluent version before the first run.*
