"""Aerodynamic drag and electric drag-makeup propulsion.

Units are SI: drag force in N, velocity and delta-v in m/s, mass in kg,
time in days (converted internally to s), power in W.

Drag-makeup assumes the thruster cancels the along-track drag force, so the
required delta-v over a step is ``(drag_force / mass) * dt`` and the
propellant burn follows Tsiolkovsky. Duty cycle and power are evaluated at
the rated thrust point.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .atmosphere import AtmosphereState
from .config import PropulsionConfig, SpacecraftConfig
from .constants import g_0

SECONDS_PER_DAY = 86400.0


@dataclass(frozen=True)
class DragMakeupStepState:
    """Drag and drag-makeup state after one time step.

    Attributes:
        drag_force_n: Aerodynamic drag force [N].
        delta_v_step_m_s: Required drag-makeup delta-v [m/s].
        propellant_used_step_kg: Propellant burned this step [kg].
        propellant_remaining_kg: Propellant left, clamped at >= 0 [kg].
        cumulative_delta_v_m_s: Total drag-makeup delta-v [m/s].
        cumulative_propellant_used_kg: Total propellant burned [kg].
        required_duty_cycle: Thruster on-fraction, drag / rated thrust [-].
        input_power_w: Peak electrical power while firing [W].
        is_thrust_limited: True if drag exceeds rated thrust.
        is_power_limited: True if peak power exceeds the power budget.
        is_propellant_exhausted: True once no propellant remains.
    """

    drag_force_n: float
    delta_v_step_m_s: float
    propellant_used_step_kg: float
    propellant_remaining_kg: float
    cumulative_delta_v_m_s: float
    cumulative_propellant_used_kg: float
    required_duty_cycle: float
    input_power_w: float
    is_thrust_limited: bool
    is_power_limited: bool
    is_propellant_exhausted: bool


def aerodynamic_drag_n(
    atmo: AtmosphereState,
    orbital_velocity_m_s: float,
    spacecraft: SpacecraftConfig,
) -> float:
    """Aerodynamic drag force [N] in the ram direction."""
    return (
        0.5
        * atmo.total_density_kg_m3
        * orbital_velocity_m_s**2
        * spacecraft.drag_coefficient
        * spacecraft.frontal_area_m2
    )


def compute_drag_makeup_step(
    atmo: AtmosphereState,
    orbital_velocity_m_s: float,
    spacecraft: SpacecraftConfig,
    propulsion: PropulsionConfig,
    dt_days: float,
    prev_propellant_used_kg: float = 0.0,
    prev_delta_v_m_s: float = 0.0,
) -> DragMakeupStepState:
    """Advance drag and drag-makeup propellant use by ``dt_days``.

    Args:
        atmo: Atmosphere state (total mass density).
        orbital_velocity_m_s: Spacecraft speed [m/s].
        spacecraft: Mass, geometry and coating config.
        propulsion: Thruster config.
        dt_days: Time step [day], must be >= 0.
        prev_propellant_used_kg: Propellant burned before this step [kg].
        prev_delta_v_m_s: Delta-v accumulated before this step [m/s].

    Raises:
        ValueError: If a time step or previous total is negative.
    """
    if dt_days < 0.0:
        raise ValueError(f"dt_days must be >= 0, got {dt_days}")
    if prev_propellant_used_kg < 0.0:
        raise ValueError(
            f"prev_propellant_used_kg must be >= 0, got {prev_propellant_used_kg}"
        )
    if prev_delta_v_m_s < 0.0:
        raise ValueError(f"prev_delta_v_m_s must be >= 0, got {prev_delta_v_m_s}")

    available_propellant_kg = max(
        spacecraft.propellant_mass_kg - prev_propellant_used_kg, 0.0
    )
    m_curr = spacecraft.dry_mass_kg + available_propellant_kg

    drag_force_n = aerodynamic_drag_n(atmo, orbital_velocity_m_s, spacecraft)
    dt_s = dt_days * SECONDS_PER_DAY
    delta_v_step_m_s = (drag_force_n / m_curr) * dt_s

    v_e = propulsion.specific_impulse_s * g_0
    m_burn_ideal = m_curr * (1.0 - math.exp(-delta_v_step_m_s / v_e))
    propellant_used_step_kg = min(m_burn_ideal, available_propellant_kg)

    cumulative_propellant_used_kg = (
        prev_propellant_used_kg + propellant_used_step_kg
    )
    propellant_remaining_kg = max(
        spacecraft.propellant_mass_kg - cumulative_propellant_used_kg, 0.0
    )
    input_power_w = (
        0.5 * propulsion.thrust_n * v_e / propulsion.thruster_efficiency
    )

    return DragMakeupStepState(
        drag_force_n=drag_force_n,
        delta_v_step_m_s=delta_v_step_m_s,
        propellant_used_step_kg=propellant_used_step_kg,
        propellant_remaining_kg=propellant_remaining_kg,
        cumulative_delta_v_m_s=prev_delta_v_m_s + delta_v_step_m_s,
        cumulative_propellant_used_kg=cumulative_propellant_used_kg,
        required_duty_cycle=drag_force_n / propulsion.thrust_n,
        input_power_w=input_power_w,
        is_thrust_limited=drag_force_n > propulsion.thrust_n,
        is_power_limited=input_power_w > propulsion.max_power_w,
        is_propellant_exhausted=propellant_remaining_kg <= 0.0,
    )
