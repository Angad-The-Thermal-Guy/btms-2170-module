# 04 Fluent setup

> **Status: written, not executed.** Ansys Fluent 2025 R2 (full licence). Every setting below is also in
> [`cfd/case.yaml`](../cfd/case.yaml), which `cfd/pyfluent/setup_and_run.py` reads.

## 1. Solver

| Setting | Choice | Justification |
|---|---|---|
| Type | Pressure-based, steady (M5 transient) | Incompressible liquid, low speed |
| Precision | **Double** | Conductivity ratio Al / coolant = 160 / 0.39 = 410 and sub-millimetre layers: single precision loses digits in the energy equation |
| Coupling | Coupled, pseudo-time (global time step), solid time-scale factor 10 | In conjugate heat transfer the solids respond far more slowly than the fluid |

## 2. Models

| Model | Setting | Derivation |
|---|---|---|
| Viscous | **Laminar** | $Re = \rho v D_h/\mu$: V1 slot 265, V2 port 235, headers 641; all far below 2300 |
| Energy | On | Conjugate heat transfer |
| Gravity | Off | $Ri = Gr/Re^2 \approx 6 \times 10^{-4}$: forced convection dominates by three orders of magnitude |
| Gap air (V1) | Stagnant solid, $k = 0.026$ | $Ra = g\beta\Delta T \delta^3/(\nu\alpha) \approx 5$ for a 1 mm gap at 50 K, far below the 1708 onset |
| Radiation | Off | Estimated: across the V1 air gap at about 60 C, $h_{rad} = 4\varepsilon_{eff}\sigma T_m^3 = 5.6$ W/m2K ($\varepsilon = 0.8$ assumed), 23 % of the air conduction. It would cut the V1 outer-row rise by about a fifth; the conclusion is unchanged, and in V2 the gaps are potted |

## 3. Materials

| Zone | Material | $\rho$ | $c_p$ | $k$ [W/m-K] |
|---|---|---|---|---|
| Coolant | 50/50 ethylene glycol-water (CoolProp `INCOMP::MEG-50%`) | piecewise-linear in T | piecewise-linear | piecewise-linear; $\mu$ falls 57 % from 15 to 45 C |
| Cells | Homogenised jelly roll, **one material per cell** (Fluent sets the orthotropic axis per material) | 2805 (68 g / 24.25 cm3) | 1050 | cylindrical-orthotropic: radial 0.5, tangential 30, axial 30 |
| Can (option) | Shell conduction, 0.25 mm steel | 7850 | 470 | 50 |
| Ribbons, headers, ports | AA3003 | 2730 | 893 | 160 |
| Pads | Gap pad: V1 / V2 | 3000 | 1000 | 3 / 8 |
| Potting (V2) | Filled polyurethane | 1600 | 1200 | 0.7 |
| Holders | Polycarbonate | 1200 | 1200 | 0.2 |

| T [C] | $\rho$ [kg/m3] | $c_p$ [J/kg-K] | $k$ [W/m-K] | $\mu$ [mPa s] |
|---|---|---|---|---|
| 15 | 1067.5 | 3285 | 0.3861 | 4.376 |
| 25 | 1062.2 | 3338 | 0.3922 | 3.156 |
| 35 | 1056.5 | 3388 | 0.3984 | 2.384 |
| 45 | 1050.3 | 3436 | 0.4046 | 1.872 |

## 4. Boundary conditions

**Heat source.** Uniform in each cell, irreversible heat only (entropic term set to zero, see assumptions):

$$\dot q''' = \frac{I^2 R_{dc}}{V_{cell}},\quad V_{cell} = \pi (0.0105)^2 (0.070) = 24.245\ \text{cm}^3$$

| Case | $I$ [A] | $q$ per cell [W] | $\dot q'''$ [W/m3] |
|---|---|---|---|
| 1C | 5 | 0.5 | 20,623 |
| 2C | 10 | 2.0 | 82,490 |
| 3C | 15 | 4.5 | 185,603 |

**Inlet.** Mass-flow inlet at 25 C. For the module flow $\dot V = 4$ L/min: $\dot m = \rho \dot V = 1062.2 \times 4/60000 = 0.07081$ kg/s,
so 0.02360 kg/s per ribbon. **With the z-symmetry plane every model carries half of that** (0.03541 kg/s module,
0.01180 kg/s per ribbon). The heat source per unit volume is unchanged, because the half model holds half the cell volume.

| Boundary | Type | Value |
|---|---|---|
| `inlet` M0-M2 | Mass-flow inlet, 30 mm upstream extension | 0.01180 kg/s (half ribbon), 25 C |
| `inlet` M3, M4 (V2) | Mass-flow inlet on the inlet port end face | 0.03541 kg/s (half module), 25 C |
| `outlet` | Pressure outlet | 0 Pa gauge, backflow 25 C |
| Pad / can | Coupled wall + thin-wall contact resistance | $R'' = 1 \times 10^{-4}$ m2K/W (sensitivity 0 to $5 \times 10^{-4}$) |
| External walls | Adiabatic (baseline, conservative) | Sensitivity: $h$ = 5 W/m2K to 25 C |
| `sym_z`, `sym_cut` | Symmetry | Conditions in doc 05, section 3 |

## 5. Methods and convergence

- Gradients: least-squares cell-based. Pressure: second order. Momentum and energy: second-order upwind.
- Initialisation: hybrid, then patch the solids to 30 C to shorten the conjugate transient.
- **Converged when all of these hold:**
  - Scaled residuals: continuity < 1e-5, momentum < 1e-6, energy < 1e-8.
  - Monitors flat for 200 iterations: max cell temperature, mass-weighted outlet temperature, inlet-outlet pressure drop.
  - Global energy balance: $|\sum Q_{source} - \dot m c_p (T_{out} - T_{in})| / \sum Q_{source} < 0.1\,\%$ (Reports, Fluxes, Total Heat Transfer Rate).
  - Mass imbalance < 1e-4 of the inlet mass flow.

**Hand check of the energy balance before trusting a run.** M1 at 2C (half model): 46 half-cells x 1.0 W = 46 W into a
0.01180 kg/s stream, so $\Delta T = 46/(0.01180 \times 3338) = 1.17$ K. The full-model network gives the same 1.17 K for
the middle ribbon (V1, 2C: outlet 26.17 C).
