"""Laminar flow and heat transfer in the ribbon slot.

Correlations
------------
Shah & London (1978), fully developed laminar flow in a rectangular duct of
aspect ratio alpha = short/long side:

    f_F Re = 24 (1 - 1.3553a + 1.9467a^2 - 1.7012a^3 + 0.9564a^4 - 0.2537a^5)
    Nu_H1  = 8.235 (1 - 2.0421a + 3.0853a^2 - 2.4765a^3 + 1.0578a^4 - 0.1861a^5)
    Nu_T   = 7.541 (1 - 2.610a  + 4.970a^2  - 5.119a^3  + 2.702a^4  - 0.548a^5)

f_F is the Fanning friction factor (Darcy f_D = 4 f_F).

Thermal entry region: parallel plates, simultaneously developing flow,
Stephan correlation (constant wall temperature), x* = L / (Dh Re Pr):

    Nu_m = 7.55 + 0.024 x*^-1.14 / (1 + 0.0358 Pr^0.17 x*^-0.64)

Entrance length estimates: L_h ~ 0.05 Re Dh, L_t ~ 0.05 Re Pr Dh.
Incremental pressure-drop number for parallel plates K(inf) = 0.674.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict

from .geometry import geom, rect_duct
from .properties import coolant

LPM = 1e-3 / 60.0


def fRe_fanning(alpha: float) -> float:
    a = min(alpha, 1 / alpha)
    return 24 * (1 - 1.3553 * a + 1.9467 * a**2 - 1.7012 * a**3 + 0.9564 * a**4 - 0.2537 * a**5)


def nu_H1(alpha: float) -> float:
    a = min(alpha, 1 / alpha)
    return 8.235 * (1 - 2.0421 * a + 3.0853 * a**2 - 2.4765 * a**3 + 1.0578 * a**4 - 0.1861 * a**5)


def nu_T(alpha: float) -> float:
    a = min(alpha, 1 / alpha)
    return 7.541 * (1 - 2.610 * a + 4.970 * a**2 - 5.119 * a**3 + 2.702 * a**4 - 0.548 * a**5)


def nu_developing_plates(x_star: float, Pr: float) -> float:
    return 7.55 + 0.024 * x_star**-1.14 / (1 + 0.0358 * Pr**0.17 * x_star**-0.64)


@dataclass
class ChannelResult:
    Q_total_Lpm: float
    Q_ch_m3s: float
    m_dot_ch: float
    A: float
    Dh: float
    alpha: float
    v: float
    Re: float
    Pr: float
    L_hydro: float
    L_therm: float
    x_star: float
    Gz: float
    fRe: float
    Nu_fd: float
    Nu_dev: float
    h_fd: float
    h_dev: float
    dp_friction: float
    dp_developing: float
    dp_minor: float
    dp_channel: float

    def dict(self):
        return asdict(self)


def channel(p: dict, flow_Lpm: float | None = None, share: float | None = None) -> ChannelResult:
    """One ribbon. `share` = fraction of total flow in this ribbon (default 1/n_ribbons).
    V1 has one 1.2 x 55.2 mm slot; V2 has n_ports ports of 1.2 x port_h in parallel, each carrying
    an equal share of the ribbon flow (identical ports in parallel). Results are per port, except
    Q_ch_m3s and m_dot_ch, which are per ribbon (used for the coolant energy balance)."""
    G = geom(p)
    f = coolant(p)
    Qt = p["coolant"]["flow_Lpm"] if flow_Lpm is None else flow_Lpm
    share = 1.0 / G.n_ribbons if share is None else share
    q_rib = Qt * LPM * share
    q = q_rib / G.n_ports
    A, _, Dh = rect_duct(G.ch_w, G.port_h)
    alpha = G.ch_w / G.port_h
    v = q / A
    Re = f.rho * v * Dh / f.mu
    Pr = f.Pr
    C = fRe_fanning(alpha)
    dp_f = 2 * C * f.mu * G.L * v / Dh**2                 # = 4 f_F (L/Dh) rho v^2/2
    dp_dev = 0.674 * f.rho * v**2 / 2                      # apparent-friction increment, entry region
    dp_minor = (0.5 + 1.0) * f.rho * v**2 / 2              # header->slot contraction + slot->header expansion
    # V1: wide slot -> parallel-plate Dh for the entry correlation; V2: the port's own Dh
    Dh_pp = 2 * G.ch_w if G.n_ports == 1 else Dh
    x_star = G.L / (Dh_pp * (f.rho * v * Dh_pp / f.mu) * Pr)
    Nu_fd = nu_H1(alpha)
    Nu_dev = nu_developing_plates(x_star, Pr)
    return ChannelResult(
        Q_total_Lpm=Qt, Q_ch_m3s=q_rib, m_dot_ch=f.rho * q_rib, A=A, Dh=Dh, alpha=alpha, v=v, Re=Re, Pr=Pr,
        L_hydro=0.05 * Re * Dh, L_therm=0.05 * Re * Pr * Dh, x_star=x_star, Gz=1 / x_star,
        fRe=C, Nu_fd=Nu_fd, Nu_dev=Nu_dev, h_fd=Nu_fd * f.k / Dh,
        # entry-region enhancement applied as a ratio to the duct value (the Stephan correlation is for plates)
        h_dev=Nu_fd * f.k / Dh * max(Nu_dev / 7.541, 1.0) if G.n_ports > 1 else Nu_dev * f.k / Dh_pp,
        dp_friction=dp_f, dp_developing=dp_dev, dp_minor=dp_minor, dp_channel=dp_f + dp_dev + dp_minor,
    )


def laminar_resistance(p: dict, a: float, b: float, length: float) -> float:
    """Hydraulic resistance R [Pa s/m^3] of a rectangular duct in fully developed laminar flow:
    dp = R Q,  R = 2 (f_F Re) mu L / (A Dh^2)."""
    f = coolant(p)
    A, _, Dh = rect_duct(a, b)
    return 2 * fRe_fanning(a / b) * f.mu * length / (A * Dh**2)
