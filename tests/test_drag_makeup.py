"""Tests for aerodynamic drag and drag-makeup propulsion."""

import pytest

from vleo_ao.atmosphere import get_atmosphere, orbital_velocity_m_s
from vleo_ao.config import PropulsionConfig, SpacecraftConfig
from vleo_ao.drag_makeup import aerodynamic_drag_n, compute_drag_makeup_step

ALTITUDE_KM = 250.0
VELOCITY_M_S = orbital_velocity_m_s(ALTITUDE_KM)
ATMO = get_atmosphere(ALTITUDE_KM, f107_sfu=150.0)


def make_spacecraft(**overrides: object) -> SpacecraftConfig:
    values: dict[str, object] = {
        "dry_mass_kg": 12.0,
        "propellant_mass_kg": 4.0,
        "drag_coefficient": 2.2,
        "frontal_area_m2": 0.1,
        "coating_material": "kapton_h",
        "coating_thickness_um": 25.4,
    }
    values.update(overrides)
    return SpacecraftConfig(**values)


def make_propulsion(**overrides: object) -> PropulsionConfig:
    values: dict[str, object] = {
        "specific_impulse_s": 1500.0,
        "thrust_n": 0.002,
        "thruster_efficiency": 0.35,
        "max_power_w": 150.0,
    }
    values.update(overrides)
    return PropulsionConfig(**values)


def test_drag_is_positive_and_scales_linearly() -> None:
    base = aerodynamic_drag_n(ATMO, VELOCITY_M_S, make_spacecraft())
    double_area = aerodynamic_drag_n(
        ATMO, VELOCITY_M_S, make_spacecraft(frontal_area_m2=0.2)
    )
    double_cd = aerodynamic_drag_n(
        ATMO, VELOCITY_M_S, make_spacecraft(drag_coefficient=4.4)
    )

    assert base > 0.0
    assert double_area == pytest.approx(2.0 * base)
    assert double_cd == pytest.approx(2.0 * base)


def test_zero_duration_produces_no_delta_v_or_burn() -> None:
    state = compute_drag_makeup_step(
        ATMO,
        VELOCITY_M_S,
        make_spacecraft(),
        make_propulsion(),
        dt_days=0.0,
    )

    assert state.delta_v_step_m_s == 0.0
    assert state.propellant_used_step_kg == 0.0


def test_propellant_is_conserved_and_clamped_at_zero() -> None:
    spacecraft = make_spacecraft()
    state = compute_drag_makeup_step(
        ATMO,
        VELOCITY_M_S,
        spacecraft,
        make_propulsion(),
        dt_days=1.0e6,
    )

    assert state.is_propellant_exhausted
    assert state.propellant_remaining_kg == 0.0
    assert state.cumulative_propellant_used_kg == pytest.approx(
        spacecraft.propellant_mass_kg
    )


def test_thrust_limited_flag_and_duty_cycle() -> None:
    state = compute_drag_makeup_step(
        ATMO,
        VELOCITY_M_S,
        make_spacecraft(),
        make_propulsion(thrust_n=1.0e-6),
        dt_days=1.0,
    )

    assert state.is_thrust_limited
    assert state.required_duty_cycle > 1.0


def test_power_limited_flag() -> None:
    state = compute_drag_makeup_step(
        ATMO,
        VELOCITY_M_S,
        make_spacecraft(),
        make_propulsion(max_power_w=1.0),
        dt_days=1.0,
    )

    assert state.input_power_w > 1.0
    assert state.is_power_limited


@pytest.mark.parametrize(
    ("dt_days", "prev_propellant_used_kg", "prev_delta_v_m_s"),
    [
        (-1.0, 0.0, 0.0),
        (1.0, -1.0, 0.0),
        (1.0, 0.0, -1.0),
    ],
)
def test_invalid_inputs_raise(
    dt_days: float, prev_propellant_used_kg: float, prev_delta_v_m_s: float
) -> None:
    with pytest.raises(ValueError):
        compute_drag_makeup_step(
            ATMO,
            VELOCITY_M_S,
            make_spacecraft(),
            make_propulsion(),
            dt_days=dt_days,
            prev_propellant_used_kg=prev_propellant_used_kg,
            prev_delta_v_m_s=prev_delta_v_m_s,
        )
