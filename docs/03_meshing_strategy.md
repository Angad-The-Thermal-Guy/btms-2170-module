# 03 Meshing strategy

> **Status: planned, not yet meshed.** Sizes and counts are targets; the counts come from
> `analysis/btms_sizing/mesh_budget.py` (estimates, +/-30 %).

## 1. Geometry preparation (SpaceClaim / Discovery)

1. **Import** `cad/export/v2/BTMS_module_S4P46_V2.step` (or `cad/export/BTMS_module_S4P46.step` for V1). Body names are kept:
   `CELL_A_b1_07`, `COOLANT_RIBBON_1`, `PAD_B_1`, `HEADER_IN`, `PORT_IN`, `POTTING`, ...
2. **Contact geometry.** V2 already has the 0.225 mm pad imprint, so pad and can share a 4.32 mm wide face; nothing to fix.
   V1 has tangent pads: move each pad 0.15 mm towards its row and subtract the cells (30 % compression, the same
   $2a = 3.54$ mm strip as the analysis).
3. **Symmetry.** Split every body at z = 35 mm and keep z >= 35 (validity conditions in doc 05, section 3). Delete the
   base plate (it is the only part below the cells that breaks the symmetry; its face becomes adiabatic).
4. **Fluid volumes.** *Volume Extract* from the port (or slot) faces and the header hollows. Cap the header ends at the end
   plates; V2 inlet and outlet are the port-stub end faces; V1 uses the header end faces.
5. **Strip models (M0, M1, M2).** Cut the module with planes through the gap between rows (x) and, for M0, through the
   gaps between cells (y). The cut faces become symmetry planes (heat cannot cross them in the periodic interior).
6. **Defeature** and record it: busbars removed (2 mm air gap to the cells in the CAD, not a heat path); holders kept as
   solid zones (weak but real path); end plates kept only in M4.
7. **Share topology** across all bodies, so every solid-solid and solid-fluid interface is conformal.
8. **Named selections** (used by `cfd/pyfluent/setup_and_run.py`): one zone per cell in lower case
   (`cell_a_b1_07`), `ribbon_*`, `pad_*`, `potting` or `gap_air`, `holder_*`, `fluid_ports` (V1 `fluid_slot`),
   `fluid_header_in`, `fluid_header_out`, `inlet`, `outlet`, `sym_z`, `sym_cut`.

## 2. What sets the sizes

The layers are thin: ports 1.2 mm wide, walls 0.4 mm, pads 0.5 mm, gaps 1 mm. The flow is laminar ($Re$ = 235-265), so
the first cell height comes from the thermal boundary layer, not $y^+$. With $Pr = 26.9$ the thermal profile develops slowly
($L_t = 0.05\,Re\,Pr\,D_h = 0.62$ m in a V2 port, longer than the 0.518 m ribbon), so the wall-normal resolution matters
more than the streamwise one: 12 cells across each port, 1 mm along the flow (aspect ratio about 10, fine for laminar flow).

| Region | Method | Size | Reason |
|---|---|---|---|
| Ports (V2) | Thin-volume across the gap | 12 layers across 1.2 mm; 0.43 mm in z (12 per 5.16 mm port); 1.0 mm along y | Parabolic velocity and temperature profiles in each port |
| Slot (V1) | Thin-volume | 12 layers across 1.2 mm; 0.5 mm in z; 1.0 mm along y | Same |
| Ribbon walls, webs | Thin-volume | 2 layers through 0.4 mm | Conduction through and along the wall (fin effect) |
| Pads | Thin-volume | 3 layers through 0.5 mm | Through-thickness gradient at the strip |
| Contact strip | Face sizing on the shared face | 0.15 mm (>= 25 faces across 4.3 mm) | The constriction is the dominant resistance |
| Cells | Poly-hexcore | 1.2 mm core, 0.3 mm at the strip | Radial and circumferential gradients (the 2D finding) |
| Potting / air gaps | Poly, thin regions | 0.5 mm in plane (2 across 1 mm), 1.5 mm in z | The gaps carry the outer-row heat |
| Headers | Poly-hexcore + 5 inflation layers | 0.5 mm core, growth 1.2 | Laminar header flow, $Re$ = 641 |

Quality targets: orthogonal quality > 0.2 everywhere, > 0.4 in the ports; aspect ratio < 50 in the thin layers.

## 3. Budget (half models, z-symmetry)

| Model | V1 | V2 | Largest part |
|---|---|---|---|
| M0 unit strip (3 pitches of 22 mm) | 0.21 M | 0.22 M | gap fill |
| M1 ribbon strip (46 cells, full length) | 1.64 M | 1.72 M | gap fill, cells |
| M2 outer-row strip (69 cells) | 2.14 M | - | gap fill |
| M3 module hydraulics (fluid only) | 2.18 M | 2.27 M | headers, ports |
| M4 full module CHT | - | 7.35 M | gap fill 2.5 M, cells 1.7 M |

All fit my 8 M-cell budget. M4 is the only one near the limit; if it runs over, coarsen the potting in z (1.5 -> 2.5 mm
saves about 1 M; axial gradients in the potting are small).

## 4. Mesh independence

M0 is small enough to do properly: three meshes with a refinement ratio of 1.5 in every direction,
about 0.21 M / 0.71 M / 2.4 M cells. For each monitored quantity, $h = (V/N)^{1/3}$ and the Grid Convergence Index
(Celik et al. 2008, implemented in `analysis/btms_sizing/gci.py`, tested against their worked example):

$$p = \frac{\left|\ln|\varepsilon_{32}/\varepsilon_{21}| + q(p)\right|}{\ln r_{21}},\quad
q(p) = \ln\frac{r_{21}^p - s}{r_{32}^p - s},\quad
GCI_{fine}^{21} = \frac{1.25\, e_a^{21}}{r_{21}^p - 1}$$

Monitored: $R_{cf}$ of the middle cell, the rise from the strip to the hottest point in that cell, mean $h$ on the heated
port walls. Accept when $GCI_{fine} < 2\,\%$ for temperatures and $< 3\,\%$ for $h$ and pressure drop. The chosen sizes are then
reused for M1-M4.

The same procedure already runs on my own 2D cell solver (`results/summary.json`, `conduction2d.grid_study_v1`):
35x180, 70x360 and 140x720 grids give 3.9755, 3.9433 and 3.9374 K/W, so $p = 2.45$ and $GCI_{fine} = 0.04\,\%$.
