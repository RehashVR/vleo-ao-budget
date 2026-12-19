"""VLEO residual atmosphere and solar-cycle model.

Units are SI (kg/m**3, m**-3, K) except where a name says otherwise
(F10.7 in sfu, altitude in km).

The density and composition baseline is a **surrogate**: a reference table
for 150-400 km, calibrated near F10.7 = 150 sfu, interpolated log-linearly
in altitude. It is meant for budget-level trade studies, not navigation or
certification. An optional NRLMSISE-00 backend can be swapped in later
behind :func:`get_atmosphere` without changing callers.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .config import OrbitConfig
from .constants import R_E, mu_E

# Solar-minimum floor for the F10.7 index [sfu].
F107_FLOOR_SFU = 65.0
# Surrogate calibration point [sfu].
F107_REF_SFU = 150.0

# Reference table at F10.7 = 150 sfu. Values are literature-order
# placeholders for a quiet-to-moderate thermosphere (see module docstring).
# TODO: replace with NRLMSISE-00 output once the backend is added.
_REFERENCE_ALTITUDES_KM = np.array([150.0, 200.0, 250.0, 300.0, 350.0, 400.0])
_REFERENCE_TOTAL_DENSITY_KG_M3 = np.array(
    [2.0e-9, 2.2e-10, 4.5e-11, 1.4e-11, 6.0e-12, 3.0e-12]
)
_REFERENCE_N_O_M3 = np.array([3.0e16, 5.0e15, 1.5e15, 5.0e14, 2.0e14, 1.0e14])
_REFERENCE_TEMPERATURE_K = np.array([630.0, 720.0, 790.0, 840.0, 880.0, 920.0])

# Solar-activity scale: scale = exp(k * (f107 - 150) / 100), with k rising
# mildly with altitude so the upper thermosphere responds more strongly.
_K_SOLAR_BASE = 0.5
_K_SOLAR_GROWTH = 0.5  # added over the 150-400 km span


@dataclass(frozen=True)
class AtmosphereState:
    """Residual-atmosphere state at one altitude and solar flux.

    Attributes:
        altitude_km: Altitude above mean Earth radius [km].
        f107_sfu: Solar flux index [sfu].
        total_density_kg_m3: Total mass density [kg/m**3].
        n_o_m3: Atomic oxygen number density [m**-3].
        n_o_cm3: Atomic oxygen number density [cm**-3].
        temperature_k: Thermospheric temperature [K].
    """

    altitude_km: float
    f107_sfu: float
    total_density_kg_m3: float
    n_o_m3: float
    n_o_cm3: float
    temperature_k: float


def solar_flux_f107(t_days: float, orbit: OrbitConfig) -> float:
    """F10.7 [sfu] on a sinusoidal solar cycle, floored at 65 sfu.

    ``t_days`` is time since mission start [day]; the cycle is evaluated in
    years (365.25 days).
    """
    t_years = t_days / 365.25
    f107 = orbit.solar_flux_f107_mean + orbit.solar_flux_f107_amp * math.sin(
        2.0 * math.pi * t_years / orbit.solar_cycle_period_years
    )
    return max(f107, F107_FLOOR_SFU)


def get_atmosphere(altitude_km: float, f107_sfu: float = 150.0) -> AtmosphereState:
    """Interpolate the atmosphere surrogate at ``altitude_km`` and F10.7.

    Total density and atomic-oxygen density are interpolated log-linearly in
    altitude, then scaled by a smooth solar-activity factor relative to
    150 sfu. Temperature is interpolated linearly and stays at its
    150 sfu baseline.

    Raises:
        ValueError: If ``altitude_km`` is outside 150-400 km.
    """
    if not 150.0 <= altitude_km <= 400.0:
        raise ValueError(f"altitude_km must be within 150-400 km, got {altitude_km}")

    k_solar = _K_SOLAR_BASE + _K_SOLAR_GROWTH * (altitude_km - 150.0) / 250.0
    scale = math.exp(k_solar * (f107_sfu - F107_REF_SFU) / 100.0)

    total_density = float(
        np.exp(
            np.interp(
                altitude_km,
                _REFERENCE_ALTITUDES_KM,
                np.log(_REFERENCE_TOTAL_DENSITY_KG_M3),
            )
        )
    )
    n_o = float(
        np.exp(
            np.interp(
                altitude_km, _REFERENCE_ALTITUDES_KM, np.log(_REFERENCE_N_O_M3)
            )
        )
    )
    temperature = float(
        np.interp(altitude_km, _REFERENCE_ALTITUDES_KM, _REFERENCE_TEMPERATURE_K)
    )

    n_o_m3 = n_o * scale
    return AtmosphereState(
        altitude_km=altitude_km,
        f107_sfu=f107_sfu,
        total_density_kg_m3=total_density * scale,
        n_o_m3=n_o_m3,
        n_o_cm3=n_o_m3 * 1e-6,
        temperature_k=temperature,
    )


def orbital_velocity_m_s(altitude_km: float) -> float:
    """Circular orbital speed [m/s] at ``altitude_km`` above mean Earth radius."""
    radius_m = R_E + altitude_km * 1000.0
    return math.sqrt(mu_E / radius_m)
