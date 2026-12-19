"""Tests for the VLEO atmosphere surrogate and solar-cycle model."""

from itertools import pairwise

import numpy as np
import pytest

from vleo_ao.atmosphere import (
    F107_FLOOR_SFU,
    get_atmosphere,
    orbital_velocity_m_s,
    solar_flux_f107,
)
from vleo_ao.config import OrbitConfig


def make_orbit(
    mean: float = 150.0, amp: float = 50.0, period_years: float = 11.0
) -> OrbitConfig:
    """A valid orbit config with the solar parameters under test."""
    return OrbitConfig(
        altitude_km=250.0,
        solar_flux_f107_mean=mean,
        solar_flux_f107_amp=amp,
        solar_cycle_period_years=period_years,
        mission_duration_years=3.0,
        time_step_days=1.0,
    )


def test_orbital_velocity_at_250_km() -> None:
    velocity_km_s = orbital_velocity_m_s(250.0) / 1000.0

    assert 7.4 < velocity_km_s < 8.0


def test_density_and_oxygen_decrease_with_altitude() -> None:
    states = [get_atmosphere(alt, f107_sfu=150.0) for alt in np.linspace(150, 400, 26)]

    total = [state.total_density_kg_m3 for state in states]
    n_o = [state.n_o_m3 for state in states]
    n_o_cm3 = [state.n_o_cm3 for state in states]

    assert all(later < earlier for earlier, later in pairwise(total))
    assert all(later < earlier for earlier, later in pairwise(n_o))
    assert all(later < earlier for earlier, later in pairwise(n_o_cm3))


def test_higher_solar_flux_increases_density_at_250_km() -> None:
    quiet = get_atmosphere(250.0, f107_sfu=80.0)
    active = get_atmosphere(250.0, f107_sfu=200.0)

    assert active.total_density_kg_m3 > quiet.total_density_kg_m3
    assert active.n_o_m3 > quiet.n_o_m3


def test_n_o_cm3_matches_n_o_m3_conversion() -> None:
    state = get_atmosphere(275.0, f107_sfu=130.0)

    assert state.n_o_cm3 == pytest.approx(state.n_o_m3 * 1e-6, rel=1e-12)


def test_solar_flux_returns_mean_at_t_zero() -> None:
    assert solar_flux_f107(0.0, make_orbit()) == pytest.approx(150.0)


def test_solar_flux_oscillates_over_cycle() -> None:
    orbit = make_orbit(mean=150.0, amp=50.0, period_years=11.0)
    quarter_period_days = 11.0 * 365.25 / 4.0

    assert solar_flux_f107(quarter_period_days, orbit) == pytest.approx(200.0)
    assert solar_flux_f107(2.0 * quarter_period_days, orbit) == pytest.approx(150.0)
    assert solar_flux_f107(3.0 * quarter_period_days, orbit) == pytest.approx(100.0)


def test_solar_flux_respects_floor() -> None:
    orbit = make_orbit(mean=150.0, amp=200.0, period_years=11.0)
    trough_days = 3.0 * 11.0 * 365.25 / 4.0

    assert solar_flux_f107(trough_days, orbit) == pytest.approx(F107_FLOOR_SFU)


@pytest.mark.parametrize("altitude_km", [100.0, 149.9, 400.1, 500.0])
def test_out_of_range_altitude_raises(altitude_km: float) -> None:
    with pytest.raises(ValueError):
        get_atmosphere(altitude_km)
