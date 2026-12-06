# 06 How AI was used in this project

I built this project with an AI assistant (Anthropic's Claude) connected to my CAD tool (SolidCraft) and to a
Python workspace. The AI did most of the typing: CAD commands, Python, first drafts of the documents. I set the
architecture and the assumptions, chose the methods from the options it laid out, checked the results and
decided what to keep. This page records who did what, how each output was verified, and every issue that came up
in review, including who caught it. **Bold** marks my own calls and catches.

## Division of work

| Stage | What the AI did | What I did | How it was verified |
|---|---|---|---|
| Concept | Pulled public teardown facts on the Model 3 pack (46-cell bricks, ribbon cooling) | **Chose the architecture: the 2170 format, a 4-brick (4S46P) slice, a deliberately simple cold-ribbon design** | Facts cross-checked against the cited sources |
| V1 CAD (SolidCraft) | Ran the parametric feature commands through SolidCraft's MCP interface | **Defined the parameter table and the layout rules; reviewed the geometry** | Feature tree and parameter table inspected |
| Assumptions | Listed what was not public (cell resistance, conductivities, pad properties) | **Set the assumptions and their values; decided to keep R_dc = 20 mOhm and lead with the sensitivity, because the project's purpose is to show the method, not to model a specific cell** | Every one is tagged `ASSUMPTION` in `params/` and swept in the tornado study |
| Sizing method | Proposed several candidate methods for each step and implemented the chosen ones as `btms_sizing` | **Chose among the proposed methods** (AI proposed, Angad chose): Bernardi heat, Shah & London duct flow, thermal-entry check, contact strip + fin model, cylinder-pair shape factor, laminar header network, Roark plate check | 27 `pytest` checks against textbook limits, hand values and energy balances |
| V1 audit | Parsed the `.sc` file, replayed its timeline in SolidCraft and measured every body | Reviewed the findings | 208/208 bodies matched to 6.8e-7 (`cad/verification.json`) |
| Geometry V2 | Proposed the S0 -> S3 path (potting, better pad, multiport ribbon), then built V2 in SolidCraft and in CadQuery | **Decided to build S3 as a real Geometry V2 rather than leave it as a what-if** | 211/211 bodies matched to 1e-10 between the two independent builds |
| Analysis additions | Proposed and wrote the 2D cell-interior solver, the tornado study, the radiation estimate and the GCI code | **Approved the plan; confirmed I have a full Ansys licence, which set the CFD model sizes** | Analytic limit (2.8e-7), Celik et al. (2008) worked example, energy balances |
| CFD plan | Drafted the setup, the model ladder, the mesh budget and the PyFluent driver | **Set the hardware budget (up to ~8 M cells); will run Fluent myself** | Not yet run; every CFD file is marked "written, not executed" |
| Documents | Drafted the README and docs | Edited and approved | n/a |

## Issues found during review, and who caught them

1. **Caught by me: a first-pass geometry estimate was 1 mm off.** An early hand estimate put the ribbon end at
   y = 507.5 mm. Comparing the rebuilt body's bounding box with the SolidCraft feature showed the right value,
   506.5 mm (518 mm centred on 247.5). Lesson: check derived coordinates against the model, not against mental arithmetic.
2. **Caught by me: the first turntable animation was static.** It had 48 identical frames because the camera was not
   updating between screenshots. I found it by looking at the frames, not by trusting that "the script ran".
3. **Caught by me: the first-pass friction factor was rounded.** The early estimate used the parallel-plate Darcy value
   96/Re. The Shah & London value for alpha = 0.0217 is 4 x 23.31 = 93.3/Re, about 3 % less pressure drop. The correlation
   was kept and a test added for its limits.
4. Caught by the AI: an over-tight test tolerance. The mass-conservation test failed at 1.4e-12 because of
   floating-point round-off, not physics. The tolerance was relaxed to 1e-9 after confirming the cause.
5. **Caught by me: the naming.** I had first called the design a PCHE (printed-circuit heat exchanger) in my prompt. That was
   my own wording error; a PCHE is a diffusion-bonded, chemically etched plate exchanger. I corrected it to a
   cold-ribbon design everywhere.
6. **Caught by me: the "more flow" intuition.** The sweep showed that doubling the coolant flow buys under 2 K, because the
   interface resistance dominates. I had the conclusions rewritten around the interface instead of the coolant.
   (Docs 01 and 05 now show why: in fully developed laminar flow h does not change with flow at all.)
7. Caught by the AI (V2 session): a dead feature in my V1 model. `HOLDER_BOTTOM_HOLES` cuts at z = 0 to 3 mm, but the
   holder is at z = -2 to 0, so it removes nothing. SolidCraft confirmed it: "182 of 182 cut copies remove no material".
   `HOLDER_BOTTOM_HOLES_V2` is the feature that actually cuts. It is harmless, and kept in V1 as built.
8. Caught by the AI (V2 session): tangent contacts. When V2 was first built, SolidCraft split the potting into three
   bodies. The two corner cells are tangent to two faces of the potting block, which leaves two isolated slivers of
   1,656 mm3 each. The same tangency exists between V1's outer cells and its end plates, a knife-edge contact that
   meshers cannot handle. V2 adds a 1 mm edge gap. *AI proposed; Angad to confirm before publishing.*
9. Caught by the AI (V2 session): the mass formula left out the six slot penetrations through the header walls
   (596 mm3). It was found by checking the formula against SolidCraft's volumes group by group, and fixed.
10. Found by the AI's 2D check (V2 session): the network's centre-rise formula assumes the whole can is cooled. With a
   4 % contact strip, the inside of the cell adds 1.67 K/W, about as much as the whole cell-to-coolant chain. This
   changed the V2 story: the cell interior, not the coolant, is now the limit at 3C.

## Rules I apply before accepting AI-generated engineering work

- Every equation has a source, and the code has a test against a known limit or a hand value.
- Every number in the README is regenerated by `analysis/run_all.py` and checked against `results/summary.json`.
- Geometry is checked against the CAD model body by body (volumes and bounding boxes), not against a description of it.
- Assumptions are labelled `ASSUMPTION` in `params/` and swept where they matter.
- Anything not yet run (the CFD) is labelled as planned, never presented as a result.
- If I cannot explain a number in an interview, it does not go in the README.
