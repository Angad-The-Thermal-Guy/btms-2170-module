# 02 Geometry evolution

Naming: **S0, S1, ...** are evolution steps; **Geometry V1 / V2** are released, built and verified versions.
S0 = V1 and S3 = V2. S1 and S2 are analysis variants of the V1 geometry: the network evaluates them, but they were
not built as CAD.

## 1. Stage table (4 L/min, 25 C inlet; from `results/geometry_evolution.csv`)

| Stage | Change | Status | $R_{cf}$ [K/W] | Hottest can, 2C | Hottest point, 2C | Hottest can, 3C | Hottest point, 3C | Ribbon dp | Wall, x allowable (O) |
|---|---|---|---|---|---|---|---|---|---|
| S0 | V1 as designed: air gaps, 3 W/m-K pad at 30 %, single slot | built (V1) | 1.57 | > 60 C (86.7) | > 60 C (91.3) | > 60 C (164) | > 60 C (174) | 4.77 kPa | 95 |
| S1 | + potting between the cells | analysis | 1.57 | 37.6 C | 40.8 C | 53.4 C | > 60 C (60.6) | 4.77 kPa | 95 |
| S2 | + 8 W/m-K pad at 45 % compression | analysis | 1.04 | 35.3 C | 38.6 C | 48.2 C | 55.5 C | 4.77 kPa | 95 |
| S3 | + 10-port ribbon, Z-flow ports, 1 mm edge gap | **built (V2)** | 1.05 | 35.4 C | 38.6 C | 48.4 C | 55.6 C | 5.88 kPa | 0.83 |

"Hottest can" includes the far side of a strip-cooled can (2D model); "hottest point" is inside a cell. Values above
60 C are outside the model (constant $R_{dc}$, no side reactions) and are shown only as computed.

Each stage does one job. S1 removes the outer-row runaway; S2 halves the interface resistance; S3 makes the ribbon a
pressure vessel at no thermal cost (multiport $Nu$ falls from 7.88 to 5.47 at $\alpha = 0.233$, but the webs add wetted area,
62.4 mm per side instead of 55.2 mm).

```mermaid
flowchart LR
  S0["S0 = Geometry V1<br/>air gaps, line contact,<br/>single 55.2 mm slot"] -->|potting| S1["S1<br/>outer rows 86.7 -> 37.6 C"]
  S1 -->|"8 W/m-K pad, 45 %"| S2["S2<br/>R_cf 1.57 -> 1.04 K/W"]
  S2 -->|"10 ports + webs,<br/>ports, edge gap"| S3["S3 = Geometry V2<br/>wall 95x -> 0.83x allowable"]
  S3 -.->|roadmap| S4["S4 formed ribbon<br/>(estimate only)"]
```

## 2. V1 history inside the timeline (found in the audit)

Replaying my V1 timeline in SolidCraft showed one dead feature: `HOLDER_BOTTOM_HOLES` cuts from z = 0 to 3 mm, but the
bottom holder sits at z = -2 to 0, so all 182 patterned copies remove nothing (SolidCraft: "182 of 182 cut copies remove
no material"). The working cut is `HOLDER_BOTTOM_HOLES_V2` (z = -3 to 1). It is harmless and kept in V1 as built; V2 has
only the working pattern.

## 3. Geometry V2, feature by feature

V2 is built twice, independently: in SolidCraft (`cad/v2/BTMS_module_S4P46_V2.solidcraft.json`, 41 features, every
dimension a parameter expression) and in CadQuery (`cad/build_model.py` from `params/module_v2.yaml`). The two agree on
all 211 bodies to a relative volume error of 1e-10 (`cad/verification.json`).

| Change | Parameter | Value | Why |
|---|---|---|---|
| Pad imprint | `pad_imprint = pad_t * pad_comp` | 0.225 mm | 45 % compression as real geometry; the contact strip ($2a = 4.32$ mm) is meshable |
| Brick pitch | `row_spacing + D + 2 pad_t + ribbon_t - 2 pad_imprint` | 42.6026 mm | Follows the compression; V1 had 43.05256 typed in 7 places |
| Ports | `n_ports`, `web_t`, `port_h = (55.2 - 9 x 0.4)/10` | 10, 0.4, 5.16 mm | $b \le t\sqrt{2\sigma_{allow}/p} = 5.66$ mm (O temper, SF 2) |
| Potting | one `POTTING` body = block - cells - pads - ribbon envelopes | 1.44 L, 2.31 kg | Outer rows; also stiffens the module |
| Edge gap | `edge_gap` | 1 mm | Removes tangent contacts (below) |
| Ports | `port_od / port_id / port_len / port_inset` | 10 / 8 / 15 / 15 mm | Z-flow; flow split is insensitive to the layout (< 0.01 %) |

**The tangent-contact catch.** The first V2 build split the potting into three bodies. The two corner cells were tangent to
two faces of the potting block, leaving two isolated slivers of $(r^2 - \pi r^2/4) \times 70 = 1{,}656$ mm3. Every outer cell
was tangent to the block, and in V1 the outer cells are tangent to the end plates: zero-thickness contacts that a mesher
cannot resolve. A 1 mm edge gap (the same as the cell-to-cell gap) removes all of them.

| | V1 | V2 |
|---|---|---|
| Bodies | 208 | 211 (+ potting, 2 ports) |
| Envelope (base footprint x height) | 177.2 x 556 x 79 mm | 177.9 x 556 x 79 mm (+ 15 mm port stubs) |
| Mass | 15.84 kg | 18.15 kg |
| Energy density | 209 Wh/kg, 426 Wh/L | 182 Wh/kg, 424 Wh/L |
| Ribbon dp / module dp at 4 L/min | 4.77 / 4.77 kPa | 5.88 / 5.88 kPa |

## 4. Close-ups

| V1 | V2 |
|---|---|
| ![V1 ribbon section](images/closeup_ribbon_section_v1.png) | ![V2 ribbon section](images/closeup_ribbon_section_v2.png) |
| One 1.2 x 55.2 mm slot, walls unsupported over 55.2 mm | Ten 1.2 x 5.16 mm ports; potting around the cells |
| ![V1 contact](images/closeup_contact_v1.png) | ![V2 contact](images/closeup_contact_v2.png) |
| Pad tangent to the can: a line in the CAD | Cells pressed 0.225 mm into the pad |

## 5. Work in progress and roadmap

**S4, formed ribbon (estimate only, not built).** The 2D cell model shows where the next kelvin is:

| Ribbon wrap around each can | Strip to hottest point | Strip to far side of the can |
|---|---|---|
| 24 deg (V2 strip) | 3.85 K/W | 2.24 K/W |
| 60 deg | 3.31 K/W | 1.67 K/W |
| 90 deg | 3.03 K/W | 1.36 K/W |
| 120 deg | 2.82 K/W | 1.11 K/W |
| Uniform (360 deg) | 2.27 K/W | 0 |

A 60 deg wrap would bring the far side of the can at 3C from about 48 C to about 46 C, and the wider contact also cuts
$R_{pad}$ and $R_{conv}$, which this table does not count. Even a full wrap leaves $Q/(4\pi k_r H) = 2.27$ K/W inside the
cell, set by the jelly roll itself: at 3C, the cell becomes the limit, whatever the cooling.

Other next steps: a ribbon at every brick face (removes the uncooled outer rows without relying on potting), real cell
data for $R_{dc}(T, SOC)$ and the entropic term, and the CFD in [05_cfd_analysis_plan.md](05_cfd_analysis_plan.md).
