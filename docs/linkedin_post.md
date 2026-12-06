# LinkedIn post (draft)

I spent the last few weeks on a battery-module thermal study: a simplified 4S46P module of 184 2170 cells with flat
cold-ribbon cooling, based on the public layout of the Tesla Model 3 pack.

The part I am proudest of is not the CAD. It is what the numbers said once I checked them properly:

- Doubling the coolant flow buys under 2 K. In laminar flow the heat-transfer coefficient does not depend on flow at all.
- The pad between cell and ribbon was 43 % of the cell-to-coolant resistance. A better pad at higher compression halved it.
- A 2D model of one cell showed the cell's own interior adds as much resistance as the whole cooling path, because the
  ribbon touches only about 4 % of the can.
- The biggest unknown is not a design choice at all: the cell's internal resistance. +/-50 % moves the hottest point by 30 K.

I built a second geometry version from those findings (potting, compressed pads, a 10-port ribbon that survives 2 bar),
checked both versions body by body against my CAD model, and wrote a full Ansys Fluent plan for the validation runs
I am doing next.

I used an AI assistant throughout, and the repo says exactly what it did and what I caught.

Repo: https://github.com/Angad-The-Thermal-Guy/btms-2170-module

#thermalengineering #CFD #batteries #ansys #mechanicalengineering
