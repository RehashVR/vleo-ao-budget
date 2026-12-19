"""Tests for AO flux, fluence and surface erosion."""

import pytest

from vleo_ao.atmosphere import get_atmosphere, orbital_velocity_m_s
from vleo_ao.constants import MATERIALS
from vleo_ao.erosion import ao_ram_flux, compute_erosion_step

ALTITUDE_KM = 250.0
VELOCITY_M_S = orbital_velocity_m_s(ALTITUDE_KM)
ATMO = get_atmosphere(ALTITUDE_KM, f107_sfu=150.0)


def test_ao_ram_flux_unit_consistency() -> None:
    flux_cm2_s, flux_m2_s = ao_ram_flux(ATMO, VELOCITY_M_S)

    assert flux_m2_s > 0.0
    assert flux_cm2_s > 0.0
    assert flux_cm2_s == pytest.approx(flux_m2_s * 1e-4, rel=1e-12)


def test_zero_duration_produces_no_erosion() -> None:
    state = compute_erosion_step(
        ATMO, VELOCITY_M_S, MATERIALS["kapton_h"], 25.4, dt_days=0.0
    )

    assert state.fluence_step_cm2 == 0.0
    assert state.erosion_step_um == 0.0
    assert state.cumulative_erosion_um == 0.0


def test_grazing_incidence_has_zero_flux_and_erosion() -> None:
    state = compute_erosion_step(
        ATMO,
        VELOCITY_M_S,
        MATERIALS["kapton_h"],
        25.4,
        dt_days=1.0,
        incidence_angle_deg=90.0,
    )

    assert state.flux_ram_atoms_cm2_s == 0.0
    assert state.flux_ram_atoms_m2_s == 0.0
    assert state.erosion_step_um == 0.0


def test_sixty_degrees_is_half_of_normal_incidence() -> None:
    normal = compute_erosion_step(
        ATMO, VELOCITY_M_S, MATERIALS["kapton_h"], 25.4, dt_days=1.0
    )
    oblique = compute_erosion_step(
        ATMO,
        VELOCITY_M_S,
        MATERIALS["kapton_h"],
        25.4,
        dt_days=1.0,
        incidence_angle_deg=60.0,
    )

    assert oblique.erosion_step_um == pytest.approx(normal.erosion_step_um / 2.0)
    assert oblique.flux_ram_atoms_cm2_s == pytest.approx(
        normal.flux_ram_atoms_cm2_s / 2.0
    )


def test_kapton_erodes_faster_than_other_materials() -> None:
    def erosion_um(material_key: str) -> float:
        return compute_erosion_step(
            ATMO, VELOCITY_M_S, MATERIALS[material_key], 25.4, dt_days=1.0
        ).erosion_step_um

    kapton = erosion_um("kapton_h")

    assert kapton > erosion_um("teflon_fep")
    assert kapton > erosion_um("sio2_coated_kapton")


def test_coating_exhaustion_clamps_remaining_thickness() -> None:
    state = compute_erosion_step(
        ATMO, VELOCITY_M_S, MATERIALS["kapton_h"], 25.4, dt_days=365.0
    )

    assert state.is_coating_exhausted
    assert state.remaining_thickness_um == 0.0


@pytest.mark.parametrize(
    ("dt_days", "thickness_um", "angle_deg"),
    [
        (-1.0, 25.4, 0.0),
        (1.0, 0.0, 0.0),
        (1.0, -5.0, 0.0),
        (1.0, 25.4, 120.0),
        (1.0, 25.4, -10.0),
    ],
)
def test_invalid_inputs_raise(
    dt_days: float, thickness_um: float, angle_deg: float
) -> None:
    with pytest.raises(ValueError):
        compute_erosion_step(
            ATMO,
            VELOCITY_M_S,
            MATERIALS["kapton_h"],
            thickness_um,
            dt_days=dt_days,
            incidence_angle_deg=angle_deg,
        )
