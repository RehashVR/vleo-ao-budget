"""Atomic-oxygen (AO) flux, fluence and surface erosion.

Units: flux in atoms/(cm**2*s) and atoms/(m**2*s), fluence in atoms/cm**2,
thickness and recession in um, time in days. Erosion yields are
``cm**3/atom`` (the conventional AO unit), so a fluence in atoms/cm**2
times a yield in cm**3/atom gives recession in cm.

The ram flux uses the ideal zero-thermal-spread approximation: every oxygen
atom arrives at the spacecraft's orbital velocity.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .atmosphere import AtmosphereState
from .constants import MaterialSpec

SECONDS_PER_DAY = 86400.0
# 1 cm = 1e4 um.
UM_PER_CM = 1e4


@dataclass(frozen=True)
class ErosionStepState:
    """Erosion state after one time step.

    Attributes:
        flux_ram_atoms_cm2_s: Incidence-projected AO flux [atoms/(cm**2*s)].
        flux_ram_atoms_m2_s: Incidence-projected AO flux [atoms/(m**2*s)].
        fluence_step_cm2: Incremental fluence [atoms/cm**2].
        erosion_step_um: Incremental surface recession [um].
        cumulative_fluence_cm2: Total fluence so far [atoms/cm**2].
        cumulative_erosion_um: Total recession so far [um].
        remaining_thickness_um: Coating left, clamped at >= 0 [um].
        is_coating_exhausted: True once cumulative erosion reaches the coating.
    """

    flux_ram_atoms_cm2_s: float
    flux_ram_atoms_m2_s: float
    fluence_step_cm2: float
    erosion_step_um: float
    cumulative_fluence_cm2: float
    cumulative_erosion_um: float
    remaining_thickness_um: float
    is_coating_exhausted: bool


def ao_ram_flux(
    atmo: AtmosphereState, orbital_velocity_m_s: float
) -> tuple[float, float]:
    """Ideal ram-facing AO flux, returning ``(atoms/(cm**2*s), atoms/(m**2*s))``.

    Assumes all O atoms arrive at ``orbital_velocity_m_s`` with no thermal
    spread.
    """
    flux_m2_s = atmo.n_o_m3 * orbital_velocity_m_s
    flux_cm2_s = flux_m2_s * 1e-4
    return flux_cm2_s, flux_m2_s


def compute_erosion_step(
    atmo: AtmosphereState,
    orbital_velocity_m_s: float,
    material: MaterialSpec,
    coating_thickness_um: float,
    dt_days: float,
    prev_fluence_cm2: float = 0.0,
    prev_erosion_um: float = 0.0,
    incidence_angle_deg: float = 0.0,
) -> ErosionStepState:
    """Advance AO fluence and erosion by ``dt_days``.

    Args:
        atmo: Atmosphere state (AO number density).
        orbital_velocity_m_s: Spacecraft speed [m/s].
        material: Coating material (erosion yield in cm**3/atom).
        coating_thickness_um: Initial coating thickness [um].
        dt_days: Time step [day], must be >= 0.
        prev_fluence_cm2: Cumulative fluence before this step [atoms/cm**2].
        prev_erosion_um: Cumulative recession before this step [um].
        incidence_angle_deg: Angle from normal ram, 0-90 [deg].

    Raises:
        ValueError: For a negative step, non-positive thickness, or an
            incidence angle outside 0-90 degrees.
    """
    if dt_days < 0.0:
        raise ValueError(f"dt_days must be >= 0, got {dt_days}")
    if coating_thickness_um <= 0.0:
        raise ValueError(
            f"coating_thickness_um must be > 0, got {coating_thickness_um}"
        )
    if not 0.0 <= incidence_angle_deg <= 90.0:
        raise ValueError(
            f"incidence_angle_deg must be within 0-90, got {incidence_angle_deg}"
        )

    # Grazing incidence is exactly zero; snap it so cos(90 deg) ~ 6e-17 does
    # not leak a tiny flux into the step.
    if incidence_angle_deg == 90.0:
        cos_theta = 0.0
    else:
        cos_theta = math.cos(math.radians(incidence_angle_deg))

    flux_cm2_s, flux_m2_s = ao_ram_flux(atmo, orbital_velocity_m_s)
    projected_flux_cm2_s = flux_cm2_s * cos_theta
    projected_flux_m2_s = flux_m2_s * cos_theta

    fluence_step_cm2 = projected_flux_cm2_s * dt_days * SECONDS_PER_DAY
    erosion_step_cm = fluence_step_cm2 * material.erosion_yield_cm3_atom
    erosion_step_um = erosion_step_cm * UM_PER_CM

    cumulative_fluence_cm2 = prev_fluence_cm2 + fluence_step_cm2
    cumulative_erosion_um = prev_erosion_um + erosion_step_um

    return ErosionStepState(
        flux_ram_atoms_cm2_s=projected_flux_cm2_s,
        flux_ram_atoms_m2_s=projected_flux_m2_s,
        fluence_step_cm2=fluence_step_cm2,
        erosion_step_um=erosion_step_um,
        cumulative_fluence_cm2=cumulative_fluence_cm2,
        cumulative_erosion_um=cumulative_erosion_um,
        remaining_thickness_um=max(coating_thickness_um - cumulative_erosion_um, 0.0),
        is_coating_exhausted=cumulative_erosion_um >= coating_thickness_um,
    )
