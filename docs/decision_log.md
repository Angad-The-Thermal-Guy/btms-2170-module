# Decision log

Who made each call, and why. **Bold** = my own decision. "AI proposed, Angad approved" = the assistant suggested it and
I accepted it after review. "AI proposed, Angad to confirm" = built into the repo but still awaiting my review.

| # | Date | Decision | Who | Why / evidence |
|---|---|---|---|---|
| 1 | 2026-12-01 | **Model a 4-brick (4S46P) slice of the Model 3 architecture, kept deliberately simple** | Angad | Small enough to size by hand, big enough to show row-to-row effects |
| 2 | 2026-12-01 | **Keep the V1 CAD as designed and quantify each simplification instead of redesigning it** | Angad | Shows judgement about what a simplification costs (README section 6) |
| 3 | 2026-12-01 | Sizing methods: Bernardi, Shah & London, Stephan entry, contact strip + fin, cylinder-pair shape factor, laminar header network, Roark plate | AI proposed the options, **Angad chose** | Each one is standard and testable against a textbook limit |
| 4 | 2026-12-01 | **Design to the fully developed Nu (7.88), not the developing value (8.38)** | Angad | Conservative; the CFD decides which is closer |
| 5 | 2026-12-01 | **Rewrite the conclusions around the interface, not the coolant flow** | Angad | Flow sweep: 4 -> 8 L/min buys < 2 K |
| 6 | 2026-12-05 | **Keep R_dc = 20 mOhm (assumed) and lead with a sensitivity study rather than search for a datasheet value** | Angad | The project shows the method; the tornado shows R_dc is the dominant unknown |
| 7 | 2026-12-05 | **Build S3 as a real Geometry V2 in CAD** (not only an analysis what-if) | Angad | A released design that is verified, exported and ready to mesh |
| 8 | 2026-12-05 | V2 content: potting (S1), 8 W/m-K pad at 45 % compression (S2), 10-port ribbon with 9 webs (S3) | AI proposed, Angad approved | Each stage fixes one V1 finding: outer rows, interface, wall stress |
| 9 | 2026-12-05 | Model the 45 % pad compression as a real 0.225 mm imprint, so the brick pitch shrinks to 42.60 mm | AI proposed, Angad approved (part of the V2 scope) | Gives the CFD a meshable contact strip of the same width the analysis uses |
| 10 | 2026-12-05 | Make the brick pitch a parameter expression in V2 (V1 types 43.05256 in 7 places) | AI proposed, Angad approved | V2 then matches CadQuery to 1e-10 instead of 7e-7 |
| 11 | 2026-12-05 | 1 mm edge gap between the outer cells and the holders, end plates and potting edge | AI proposed, **Angad to confirm** | Removes the tangent contacts that split the potting and would break the mesh (AI workflow, issue 8) |
| 12 | 2026-12-05 | Z-flow ports: 10 mm OD / 8 mm bore, 15 mm stubs, 15 mm from each header end | AI proposed, **Angad to confirm** | The header network shows maldistribution < 0.01 % in either layout, so the position is a packaging choice |
| 13 | 2026-12-05 | Potting density 1600 kg/m3 (filled polyurethane, k = 0.7) | AI proposed, Angad to confirm | Costs 2.31 kg: 209 -> 182 Wh/kg; the main trade-off of V2 |
| 14 | 2026-12-05 | Add a 2D conduction model of one cell's cross-section | AI proposed, Angad approved | The network assumed uniform surface cooling; the strip is 4-5 % of the circumference |
| 15 | 2026-12-05 | **CFD sized for a full Ansys licence, budget ~8 M cells** | Angad | My workstation; sets the model ladder M0-M5 |
| 16 | 2026-12-05 | Use the z = 35 mm mid-plane symmetry in every CHT model, with the base plate removed | AI proposed, Angad approved | Halves every model; the full V2 module then fits in ~7.4 M cells |
| 17 | 2026-12-05 | Report temperatures above 60 C as "outside the model" instead of as predictions | AI proposed, Angad approved | R_dc(T) and NCA side reactions make the model meaningless there |
