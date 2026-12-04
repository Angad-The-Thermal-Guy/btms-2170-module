"""btms_sizing - first-principles sizing of the 4S46P 2170 cold-ribbon module.

Modules
-------
params          load params/module.yaml
geometry        derived dimensions, contact mechanics, layout maps
properties      coolant properties (CoolProp, with constant fallback)
heat            cell heat generation
hydraulics      laminar rectangular-duct friction and heat transfer
manifold        header flow distribution (laminar resistance network)
thermal_network row-resolved conjugate network marching along the flow
structural      ribbon wall pressure check
mass            mass and energy-density roll-up
"""
from .params import load  # noqa: F401
