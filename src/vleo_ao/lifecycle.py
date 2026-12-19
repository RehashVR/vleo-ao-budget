"""Time-stepped mission lifecycle integrator.

Steps a :class:`~vleo_ao.config.SimConfig` through the VLEO environment,
erosion and drag-makeup models. Units match the sub-modules: days and years
for time, um for coating thickness, kg for propellant, m/s for delta-v.
"""

from __future__ import annotations

from dataclasses import dataclass, fields, is_dataclass
from typing import Any

from pydantic import BaseModel

from .atmosphere import (
    AtmosphereState,
    get_atmosphere,
    orbital_velocity_m_s,
    solar_flux_f107,
)
from .config import SimConfig
from .constants import MATERIALS
from .drag_makeup import DragMakeupStepState, compute_drag_makeup_step
from .erosion import ErosionStepState, compute_erosion_step

DAYS_PER_YEAR = 365.25


@dataclass(frozen=True)
class LifecycleStep:
    """One integrated time step of the mission.

    Attributes:
        step_index: Zero-based step number.
        time_days: Mission time at the end of the step [day].
        time_years: Mission time at the end of the step [yr].
        atmosphere: Atmosphere state at this time and altitude.
        erosion: AO erosion state for this step.
        drag_makeup: Drag and propulsion state for this step.
    """

    step_index: int
    time_days: float
    time_years: float
    atmosphere: AtmosphereState
    erosion: ErosionStepState
    drag_makeup: DragMakeupStepState


@dataclass(frozen=True)
class LifecycleResult:
    """Full lifecycle run, including the time series and its verdict.

    Attributes:
        config: Configuration that produced the run.
        steps: Integrated time steps.
        final_step: Last step (convenience alias).
        limiting_factor: First hard limit hit: coating, propellant, both,
            thrust, power or none.
        coating_exhausted_day: First day the coating was exhausted, if any.
        propellant_exhausted_day: First day propellant ran out, if any.
        is_mission_feasible: True iff no coating/propellant exhaustion and no
            step exceeded thrust or power limits.
    """

    config: SimConfig
    steps: tuple[LifecycleStep, ...]
    final_step: LifecycleStep
    limiting_factor: str
    coating_exhausted_day: float | None
    propellant_exhausted_day: float | None
    is_mission_feasible: bool

    def to_dict(self) -> dict[str, Any]:
        """Convert the result to a JSON-serializable dict."""
        return _to_jsonable(self)


def _to_jsonable(value: Any) -> Any:
    """Recursively convert dataclasses, Pydantic models and containers."""
    if isinstance(value, BaseModel):
        return value.model_dump()
    if is_dataclass(value) and not isinstance(value, type):
        return {
            field.name: _to_jsonable(getattr(value, field.name))
            for field in fields(value)
        }
    if isinstance(value, dict):
        return {key: _to_jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_to_jsonable(item) for item in value]
    return value


def _limiting_factor(
    coating_day: float | None,
    propellant_day: float | None,
    thrust_day: float | None,
    power_day: float | None,
) -> str:
    """Pick the first hard limit, breaking ties by severity order."""
    if (
        coating_day is not None
        and propellant_day is not None
        and coating_day == propellant_day
    ):
        return "both"

    events: list[tuple[float, int, str]] = []
    if coating_day is not None:
        events.append((coating_day, 0, "coating"))
    if propellant_day is not None:
        events.append((propellant_day, 1, "propellant"))
    if thrust_day is not None:
        events.append((thrust_day, 2, "thrust"))
    if power_day is not None:
        events.append((power_day, 3, "power"))

    if not events:
        return "none"
    return min(events)[2]


def run_lifecycle(
    cfg: SimConfig, incidence_angle_deg: float = 0.0
) -> LifecycleResult:
    """Integrate the mission over its full duration.

    Args:
        cfg: Mission configuration.
        incidence_angle_deg: AO incidence angle from normal ram [deg].

    Returns:
        The step series plus exhaustion days and a feasibility verdict.
    """
    total_days = cfg.orbit.mission_duration_years * DAYS_PER_YEAR
    material = MATERIALS[cfg.spacecraft.coating_material]

    steps: list[LifecycleStep] = []
    time_days = 0.0
    fluence_cm2 = 0.0
    erosion_um = 0.0
    propellant_used_kg = 0.0
    delta_v_m_s = 0.0
    coating_exhausted_day: float | None = None
    propellant_exhausted_day: float | None = None
    thrust_limited_day: float | None = None
    power_limited_day: float | None = None

    while time_days < total_days:
        dt_days = min(cfg.orbit.time_step_days, total_days - time_days)
        if dt_days <= 0.0:  # guard against floating-point underflow
            break
        time_days += dt_days

        f107_sfu = solar_flux_f107(time_days, cfg.orbit)
        atmosphere = get_atmosphere(cfg.orbit.altitude_km, f107_sfu)
        velocity_m_s = orbital_velocity_m_s(cfg.orbit.altitude_km)

        erosion = compute_erosion_step(
            atmosphere,
            velocity_m_s,
            material,
            cfg.spacecraft.coating_thickness_um,
            dt_days,
            prev_fluence_cm2=fluence_cm2,
            prev_erosion_um=erosion_um,
            incidence_angle_deg=incidence_angle_deg,
        )
        drag = compute_drag_makeup_step(
            atmosphere,
            velocity_m_s,
            cfg.spacecraft,
            cfg.propulsion,
            dt_days,
            prev_propellant_used_kg=propellant_used_kg,
            prev_delta_v_m_s=delta_v_m_s,
        )

        fluence_cm2 = erosion.cumulative_fluence_cm2
        erosion_um = erosion.cumulative_erosion_um
        propellant_used_kg = drag.cumulative_propellant_used_kg
        delta_v_m_s = drag.cumulative_delta_v_m_s

        steps.append(
            LifecycleStep(
                step_index=len(steps),
                time_days=time_days,
                time_years=time_days / DAYS_PER_YEAR,
                atmosphere=atmosphere,
                erosion=erosion,
                drag_makeup=drag,
            )
        )

        if coating_exhausted_day is None and erosion.is_coating_exhausted:
            coating_exhausted_day = time_days
        if propellant_exhausted_day is None and drag.is_propellant_exhausted:
            propellant_exhausted_day = time_days
        if thrust_limited_day is None and drag.is_thrust_limited:
            thrust_limited_day = time_days
        if power_limited_day is None and drag.is_power_limited:
            power_limited_day = time_days

    return LifecycleResult(
        config=cfg,
        steps=tuple(steps),
        final_step=steps[-1],
        limiting_factor=_limiting_factor(
            coating_exhausted_day,
            propellant_exhausted_day,
            thrust_limited_day,
            power_limited_day,
        ),
        coating_exhausted_day=coating_exhausted_day,
        propellant_exhausted_day=propellant_exhausted_day,
        is_mission_feasible=(
            coating_exhausted_day is None
            and propellant_exhausted_day is None
            and thrust_limited_day is None
            and power_limited_day is None
        ),
    )
