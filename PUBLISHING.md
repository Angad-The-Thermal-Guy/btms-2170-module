# Publishing checklist (GitHub Desktop)

The repository already exists at https://github.com/Angad-The-Thermal-Guy/btms-2170-module with one commit.
This update changes many files; publish it as a second commit.

## 1. Before you commit (things only I can check)

- [ ] Read `docs/06_ai_workflow.md` and `docs/decision_log.md`: every "Angad" line must be true. Decisions 11-13
      (1 mm edge gap, port sizes, potting density) are marked "Angad to confirm": confirm or change them.
- [ ] Open the V2 model in SolidCraft (step 2) and look at it.
- [ ] Be able to explain every number in the README "In 30 seconds" block (`docs/interview_QA.md` helps).
- [ ] `pytest -q` passes (27 tests) and `python analysis/run_all.py` runs.

## 2. Make the V2 SolidCraft file

V2 was built and verified in a headless SolidCraft session that could not write into this folder, so the repo holds
the build itself rather than the `.sc` file:

- `cad/v2/BTMS_module_S4P46_V2.build_steps.json`: the exact 86 commands that were run (parameters + 41 features).
- `cad/v2/BTMS_module_S4P46_V2.solidcraft.json`: SolidCraft's own export of the same timeline (`timeline.export_script`, format solidcraft/76), kept as the archival copy.

To get the `.sc` file:

1. Open SolidCraft (the app, so you can see it).
2. Ask Claude, with SolidCraft open, to run `cad/v2/BTMS_module_S4P46_V2.build_steps.json` as a batch (or `solidcraft-cli run` on it).
3. Check: 211 bodies, total volume 7,071,576 mm3, one `POTTING` body.
4. Save as `cad/v2/BTMS_module_S4P46_V2.sc`.

## 3. Commit and push

1. GitHub Desktop: File > Add local repository > this folder (already a git repo).
2. Review the changed files. Large binaries: STEP V2 9 MB, STL V2 5.9 MB, GIFs up to 3.5 MB: all under GitHub's 100 MB limit.
3. Summary: `Geometry V2, body-by-body CAD verification, 2D cell model, sensitivity, CFD plan`. Commit to main, then Push origin.

## 4. GitHub Pages (the 3D viewer)

The viewer is `docs/index.html` and was not live when checked.

1. Repository Settings > Pages > Source: Deploy from a branch > Branch: `main`, folder: `/docs` > Save.
2. After about a minute: https://angad-the-thermal-guy.github.io/btms-2170-module/

## 5. About box and pin

- Description: *Liquid-cooled 2170 battery module (4S46P): verified parametric CAD (V1 and V2), first-principles thermal sizing, 2D cell model, Ansys Fluent CFD plan.*
- Website: the Pages URL above.
- Topics: `thermal-management`, `battery`, `cfd`, `ansys-fluent`, `heat-transfer`, `cadquery`, `mechanical-engineering`, `pyfluent`.
- Profile > Customize your pins > pin `btms-2170-module`.

## 6. Optional clean-up

These files are now one-line pointers and can be deleted: `cfd/CFD_SETUP.md`, `cfd/pyfluent_setup.py`, `docs/AI_WORKFLOW.md`.
