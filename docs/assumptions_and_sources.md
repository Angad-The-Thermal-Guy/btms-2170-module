# Assumptions and sources

## Disclaimer

This is an independent educational study. It is not affiliated with, endorsed by or based on documents from Tesla, Inc.
"Tesla" and "Model 3" are trademarks of Tesla, Inc., used here only to identify the product whose public teardown
information inspired the layout. The model is deliberately simplified (see doc 01), and nothing in this repository
describes the real pack's performance. No company logos or product photos are used; every image is a render of my model.

## Public facts used (real product)

| Fact | Used as | Source |
|---|---|---|
| 4,416 cells, 96s46p (Long Range pack) | 46 cells per brick | [1] |
| 46-cell bricks, 23 or 25 bricks per module | 4-brick slice | [2] |
| Coolant through manifold-fed channels between cell rows | Header + ribbon layout | [3] |
| Cells bonded to the cooling ribbon; pack potted | V2 potting, pad compression | [4] |
| 2170 format, about 5 Ah per cell | 21 x 70 mm, 5.0 Ah | [1], [3] |

Sources disagree on module brick counts (23 vs 25 per module); my model is a 4-brick slice and does not depend on it.

## Assumptions (not public; every one is tagged `ASSUMPTION` in `params/`)

| Quantity | Value | Basis | Swept? |
|---|---|---|---|
| Cell DC resistance $R_{dc}$ | 20 mOhm | Typical order for a 2170 NCA cell at 25 C, mid SOC | Yes, +/-50 %: **the dominant unknown** (30.6 K swing at 3C) |
| Entropic coefficient $dU/dT$ | 0 | Irreversible heat only; the reversible term changes sign with SOC | No (stated limitation) |
| Cell mass | 68 g | Typical 2170 | Affects mass and transient only |
| Jelly roll $k_r$ / $k_\theta = k_{axial}$ | 0.5 / 30 W/m-K | Mid-range of published values (0.2-1.0 / 20-40) | Yes: $k_r$ is the second biggest unknown (16.2 K) |
| Can wall | 0.25 mm, $k = 50$ W/m-K | Nickel-plated steel, typical 0.2-0.3 mm | No |
| Pad | V1: 3 W/m-K, 30 %; V2: 8 W/m-K, 45 % | Gap-pad datasheet classes | Yes |
| Potting | $k = 0.7$ W/m-K, 1600 kg/m3 | Filled polyurethane class | Yes ($k$) |
| Ribbon | AA3003: 160 W/m-K, yield 145 MPa (H14) / 40 MPa (brazed, O) | Handbook | Structural check uses O temper |
| Coolant | 50/50 EG-water, 25 C, 4 L/min, 2 bar gauge design pressure | Typical automotive loop | Flow swept 1-8 L/min |
| Emissivity (radiation estimate) | 0.8 | Bare or sleeved can | Estimate only |
| V2 port geometry | 10 / 8 mm, 15 mm stubs, 15 mm from the header ends | Packaging choice (flow split insensitive) | No |

## References

1. CleanTechnica, *Tesla Model 3 & Chevy Bolt battery packs examined* (2018). https://cleantechnica.com/2018/07/08/tesla-model-3-chevy-bolt-battery-packs-examined
2. CleanTechnica, *Tesla Model 3 has "most advanced large-scale lithium battery ever produced"* (2018). https://cleantechnica.com/2018/07/09/tesla-model-3-has-most-advanced-large-scale-lithium-battery-ever-produced-battery-expert-notes/
3. CleanTechnica, *Tesla Model 3 battery pack & cell teardown* (2019). https://cleantechnica.com/2019/01/28/tesla-model-3-battery-pack-cell-teardown-highlights-performance-improvements
4. InsideEVs, *Tesla Model 3 battery cooling much improved*. https://insideevs.com/news/338711/tesla-model-3-battery-cooling-much-improved-track-mode/
5. Shah, R. K. and London, A. L., *Laminar Flow Forced Convection in Ducts*, Academic Press, 1978.
6. Bernardi, D., Pawlikowski, E. and Newman, J., "A general energy balance for battery systems", *J. Electrochem. Soc.* 132 (1985) 5-12.
7. Incropera, F. P. et al., *Fundamentals of Heat and Mass Transfer*: fin efficiency, conduction shape factors, radiation.
8. Young, W. C. and Budynas, R. G., *Roark's Formulas for Stress and Strain*: long rectangular plates.
9. Celik, I. B. et al., "Procedure for estimation and reporting of uncertainty due to discretization in CFD applications", *J. Fluids Eng.* 130 (2008) 078001.
10. Bell, I. H. et al., "Pure and pseudo-pure fluid thermophysical property evaluation and the open-source thermophysical property library CoolProp", *Ind. Eng. Chem. Res.* 53 (2014).
11. Stephan, K., "Warmeubergang und Druckabfall bei nicht ausgebildeter Laminarstromung in Rohren und ebenen Spalten", *Chem.-Ing.-Tech.* 31 (1959): entry-region Nu for parallel plates.
