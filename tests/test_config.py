"""Tests for the Pydantic config models and material constants."""

from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from vleo_ao.config import SimConfig
from vleo_ao.constants import MATERIALS

CONFIG_PATH = (
    Path(__file__).resolve().parents[1] / "configs" / "default_vleo_mission.yaml"
)


@pytest.fixture()
def raw_config() -> dict:
    """The default mission YAML as a mutable dict."""
    return yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))


def test_default_mission_config_loads() -> None:
    config = SimConfig.from_yaml(CONFIG_PATH)

    assert config.orbit.altitude_km == pytest.approx(250.0)
    assert config.orbit.mission_duration_years == pytest.approx(3.0)
    assert config.spacecraft.coating_material in MATERIALS


@pytest.mark.parametrize(
    ("section", "field", "value"),
    [
        ("orbit", "altitude_km", -10.0),
        ("orbit", "altitude_km", 100.0),  # below 150 km bound
        ("orbit", "altitude_km", 500.0),  # above 400 km bound
        ("orbit", "solar_flux_f107_mean", 400.0),
        ("orbit", "time_step_days", 0.0),
        ("orbit", "mission_duration_years", -1.0),
        ("spacecraft", "dry_mass_kg", 0.0),
        ("spacecraft", "dry_mass_kg", -5.0),
        ("spacecraft", "frontal_area_m2", 0.0),
        ("spacecraft", "coating_material", "unobtainium"),
        ("propulsion", "specific_impulse_s", 0.0),
        ("propulsion", "thruster_efficiency", 1.5),  # above 1
        ("propulsion", "max_power_w", -10.0),
    ],
)
def test_invalid_values_rejected(
    raw_config: dict, section: str, field: str, value: object
) -> None:
    raw_config[section][field] = value

    with pytest.raises(ValidationError):
        SimConfig.model_validate(raw_config)


def test_unknown_nested_key_rejected(raw_config: dict) -> None:
    raw_config["orbit"]["warp_factor"] = 9.0

    with pytest.raises(ValidationError):
        SimConfig.model_validate(raw_config)


def test_unknown_top_level_key_rejected(raw_config: dict) -> None:
    raw_config["turbo_mode"] = True

    with pytest.raises(ValidationError):
        SimConfig.model_validate(raw_config)


def test_materials_have_positive_properties() -> None:
    assert MATERIALS

    for key, material in MATERIALS.items():
        assert material.erosion_yield_cm3_atom > 0, key
        assert material.density_kg_m3 > 0, key
