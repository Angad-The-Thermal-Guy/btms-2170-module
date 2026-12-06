# 01 Design rationale: why a cold-ribbon module looks the way it does

This is an independent study of a simplified module based on public information about the Tesla Model 3 pack.
It is not Tesla's design, and nothing here comes from Tesla documents. Facts about the real pack are cited in
[assumptions_and_sources.md](assumptions_and_sources.md).

## 1. What the real architecture does

The Model 3 Long Range pack holds 4,416 2170 cells in a 96s46p arrangement: 46 cells in parallel make a "brick",
and the bricks are wired in series. Coolant runs through thin aluminium ribbons that snake between the cell rows,
and the cells are bonded to the ribbon. The pack is potted. Three numbers explain most of this layout:

| Driver | Number (this model) | Consequence |
|---|---|---|
| Heat per cell at 2C | $q = I^2 R_{dc} = 10^2 \times 0.020 = 2.0$ W | Small per cell, but 184 cells give 368 W in a 7 L box |
| Jelly roll conductivity | 0.5 W/m-K through the layers, 30 W/m-K along them | Heat leaves a cell sideways much more easily than through its centre: cool the side of the can |
| Coolant capacity | $\dot m c_p = 1062 \times (4/60000) \times 3338 = 236$ W/K | The coolant warms only 1.6 K at 2C: the limit is the path from the cell to the coolant, not the coolant |

So the design problem is a **thermal-resistance problem at the cell-to-ribbon interface**, which is why the real
ribbon wraps part of each can and is glued to it.

## 2. What my model keeps and what it simplifies

| Feature | Real pack | My model (V1) | My model (V2) |
|---|---|---|---|
| Cell, brick | 2170, 46P | 2170 (21 x 70 mm), 46P | same |
| Ribbon | Wavy, wraps ~each can, multiport extrusion | Flat, 2 mm thick, one 1.2 x 55.2 mm slot | Flat, 10 ports of 1.2 x 5.16 mm |
| Cell to ribbon | Adhesive over a wide arc | 0.5 mm pad, tangent line contact | Pad compressed 45 %, 4.3 mm strip |
| Ribbon count | One at every brick face | 3 ribbons for 4 bricks | same |
| Gaps between cells | Potted | Air | Potted |
| Ports | Manifold connections | None (sealed headers) | Z-flow ports, 10 mm OD |

The flat ribbon is the deliberate simplification: it makes the contact a calculable strip (width
$2a = 2\sqrt{2r\delta - \delta^2}$) instead of a wrap, and it lets every result be checked by hand.

## 3. Why each V1 number matters

- **Line contact.** With 30 % pad compression, $\delta = 0.15$ mm and $a = \sqrt{2(10.5)(0.15) - 0.15^2} = 1.77$ mm, so the
  strip covers 4.3 % of the can (over the 56 mm ribbon height). Pad, wall and finned-wall convection in series give
  $R_{cf} = 0.67 + 0.01 + 0.88 = 1.57$ K/W per cell.
- **Uncooled outer rows.** Three ribbons serve four bricks, so rows S1-A and S4-B (46 cells) touch no ribbon. Through a
  1 mm air gap to two neighbours, $R_{gap} = 1/(2 k S) = 26.9$ K/W, and at 2C those cells reach 86.7 C as computed, which is
  above the 60 C limit of the model. Potting ($k = 0.7$) brings $R_{gap}$ to 1.0 K/W.
- **Unsupported wall.** A 0.4 mm wall spanning 55.2 mm at 2 bar sees $\sigma = p b^2/(2t^2) = 1{,}904$ MPa, 13x the H14 yield.
  The slot is a thermal placeholder, not a pressure vessel.

## 4. Why V2 is the released design

V2 fixes the three V1 findings one at a time (details in [02_geometry_evolution.md](02_geometry_evolution.md)):

| Finding in V1 | V2 change | Measured effect |
|---|---|---|
| Outer rows run away (86.7 C at 2C) | Potting | Hottest can at 2C: 35.4 C |
| Pad is 43 % of $R_{cf}$ | 8 W/m-K pad at 45 % compression | $R_{pad}$ 0.67 -> 0.18 K/W; $R_{cf}$ 1.57 -> 1.05 K/W |
| Wall 95x over the brazed (O temper) allowable | 10 ports, webs every 5.56 mm | 0.83x allowable, for +1.1 kPa |

What V2 does **not** fix is the inside of the cell: the 2D model shows the strip-cooled cell adds 3.86 K/W from the strip
to its hottest point, so at a steady 3C the far side of the can reaches 48.4 C. Section 5 of
[02_geometry_evolution.md](02_geometry_evolution.md) covers the next step (a formed ribbon), and why even that cannot remove the
2.27 K/W set by the jelly roll's own radial conductivity.
