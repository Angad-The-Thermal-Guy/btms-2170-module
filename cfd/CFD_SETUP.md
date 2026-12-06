# Moved

The CFD specification is now split into three documents:

- [`docs/03_meshing_strategy.md`](../docs/03_meshing_strategy.md): geometry preparation, sizes, mesh budget
- [`docs/04_fluent_setup.md`](../docs/04_fluent_setup.md): models, materials, boundary conditions, methods, convergence
- [`docs/05_cfd_analysis_plan.md`](../docs/05_cfd_analysis_plan.md): questions, model ladder M0-M5, GCI, acceptance criteria

Every solver setting is in [`case.yaml`](case.yaml); the driver is [`pyfluent/setup_and_run.py`](pyfluent/setup_and_run.py).
