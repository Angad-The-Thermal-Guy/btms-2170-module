# Interview questions I should be able to answer

Answers are short on purpose: the long versions are in the docs.

**1. Why is the coolant flow almost irrelevant here?**
In fully developed laminar duct flow, $Nu$ is a constant (5.47 in a V2 port), so $h = Nu\,k/D_h$ does not depend on flow.
Doubling the flow only halves the coolant's bulk rise, $Q/(\dot m c_p)$: at 3C that is 3.8 -> 1.9 K out of a 30.6 K total rise,
for 4x the pump power (0.78 -> 3.2 W). The resistance is in the interface and inside the cell.

**2. What is the single largest uncertainty, and how did you handle it?**
The cell's DC resistance. I assumed 20 mOhm. Every heat source is $I^2 R_{dc}$ and the network is linear, so every
temperature rise scales with it: +/-50 % moves the V2 hottest point at 3C from 40.3 to 71.0 C. I kept it as an
assumption and made the sensitivity the headline, because the project shows the method, not a specific cell.

**3. How did you get the contact width?**
A cylinder of radius $r$ pressed $\delta$ into a flat pad touches over the chord $2a$ with $a = \sqrt{2r\delta - \delta^2}$.
V1: $\delta$ = 0.15 mm, $2a$ = 3.54 mm. V2: $\delta$ = 0.225 mm, $2a$ = 4.32 mm. In V2 that imprint is real geometry.

**4. Why model the wall as a fin?**
Heat enters the 0.4 mm wall along a 4 mm strip but the coolant wets the whole wall. The wall spreads it sideways like a
fin of length $L_f = (p - 2a)/2$ with $m = \sqrt{h/(k t)}$: $\eta_f$ = 0.66 (V1), 0.71 (V2). Without it, $R_{conv}$ would be about 4x too high.

**5. Your 2D model says the cell interior is the biggest resistance. Why trust it?**
It reproduces the analytic $q'''R^2/4k$ for full contact to 3e-7, closes energy to 1e-10 and converges at $p$ = 2.45
(GCI 0.04 %). The physics is simple: the jelly roll conducts 60x better along its layers than through them, so heat from
the far side runs round the can to the 4 % strip. The CFD (model M0) will test it.

**6. Why does V2 need webs every 5.16 mm?**
A clamped strip under pressure has $\sigma = p b^2/(2 t^2)$. After brazing, AA3003 anneals towards O temper (40 MPa yield);
with a safety factor of 2, $b \le t\sqrt{2\sigma_{allow}/p}$ = 5.66 mm. Ten ports give 5.16 mm: 0.83x the allowable.

**7. What did the multiport cost thermally?**
Almost nothing. $Nu$ falls from 7.88 to 5.47 because the port is no longer a wide slot ($\alpha$ 0.022 -> 0.233), but the webs
add wetted area (62.4 vs 55.2 mm per side). $R_{conv}$ went from 0.88 to 0.86 K/W. Pressure drop rose 4.8 -> 5.9 kPa.

**8. Why is potting the biggest single improvement?**
46 cells (rows S1-A and S4-B) touch no ribbon. Their only path is the 1 mm gap to two neighbours: with air,
$R = 1/(2kS) = 26.9$ K/W; with $k$ = 0.7 potting, 1.0 K/W. At 2C that is 54 K vs 2 K of rise. It costs 2.31 kg (209 -> 182 Wh/kg).

**9. How do you know the CAD rebuild matches your SolidCraft model?**
I replayed the SolidCraft timeline in SolidCraft and measured every body, then rebuilt it independently in CadQuery and
compared body by body. V1: 208/208 within 6.8e-7 (the residual is a length typed as 169.2102 instead of the exact 169.21024).
V2: 211/211 within 1e-10.

**10. Why should the CFD use z-symmetry, and when is it wrong?**
Everything is symmetric about mid-height except the base plate, and buoyancy is negligible ($Ri \approx 6 \times 10^{-4}$).
Remove the base plate (adiabatic) and the half model is exact; it halves every mesh, so the full V2 module fits in about 7.4 M cells.

**11. Why compare temperature rises, not temperatures, against the CFD?**
Because every temperature carries the 25 C inlet. A 10 % error in a 10 K rise is only 1 K on 35 C, which looks like 3 %.

**12. What would you do differently on a real program?**
Get cell data first ($R_{dc}(T, SOC)$, entropic coefficient, anisotropic $k$), because they dominate. Then a formed ribbon:
my 2D estimate says a 60-degree wrap cuts the strip-to-far-side resistance from 2.24 to 1.67 K/W.

**13. Is 3C steady state realistic?**
No. 3C is a fast-charge peak, so steady state is an upper bound. The transient model M5 quantifies the gap. For the outer
rows of V1 the lumped time constant is 32 min with air and 1.2 min with potting.

**14. What did you catch that the AI missed?**
The static turntable (48 identical frames), a 1 mm coordinate error, the rounded friction factor, the wrong name (my own
PCHE wording), and the "more flow" conclusion, which the sweep disproved. The AI caught the tangent contacts, the dead
holder feature and the 2D interior effect. All of it is in doc 06.

**15. What does the 1 mm edge gap fix?**
Tangency. Cells tangent to a flat face make zero-thickness contacts: SolidCraft split the potting into three bodies, and a
mesher cannot resolve a knife edge. One cell-gap of clearance removes every such contact.

**16. Why 12 cells across a 1.2 mm port?**
To resolve the parabolic velocity profile and the thermal boundary layer in laminar flow; $y^+$ does not apply. The GCI
on model M0 decides whether 12 is enough.
