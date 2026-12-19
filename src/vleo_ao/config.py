"""Pydantic v2 configuration models for the VLEO AO budget.

Field names carry their units: km, years, days, kg, m**2, um, s, N, W.
Every section forbids unknown keys so YAML typos fail loudly.
"""

from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .constants import MATERIALS


class OrbitConfig(BaseModel):
    """Orbit and solar-environment inputs."""

    model_config = ConfigDict(extra="forbid")

    altitude_km: float = Field(ge=150, le=400, description="Circular altitude [km]")
    solar_flux_f107_mean: float = Field(ge=50, le=300, description="Mean F10.7 [sfu]")
    solar_flux_f107_amp: float = Field(ge=0, description="F10.7 cycle amplitude [sfu]")
    solar_cycle_period_years: float = Field(gt=0, description="Solar cycle period [yr]")
    mission_duration_years: float = Field(gt=0, description="Mission duration [yr]")
    time_step_days: float = Field(gt=0, description="Integration step [day]")


class SpacecraftConfig(BaseModel):
    """Spacecraft geometry, mass and coating inputs."""

    model_config = ConfigDict(extra="forbid")

    dry_mass_kg: float = Field(gt=0, description="Dry mass [kg]")
    propellant_mass_kg: float = Field(gt=0, description="Usable propellant [kg]")
    drag_coefficient: float = Field(gt=0, description="Drag coefficient [-]")
    frontal_area_m2: float = Field(gt=0, description="Frontal area [m**2]")
    coating_material: str = Field(description="Key into constants.MATERIALS")
    coating_thickness_um: float = Field(gt=0, description="Coating thickness [um]")

    @field_validator("coating_material")
    @classmethod
    def _known_material(cls, value: str) -> str:
        if value not in MATERIALS:
            raise ValueError(
                f"unknown coating material {value!r}; known: {sorted(MATERIALS)}"
            )
        return value


class PropulsionConfig(BaseModel):
    """Electric drag-makeup propulsion inputs."""

    model_config = ConfigDict(extra="forbid")

    specific_impulse_s: float = Field(gt=0, description="Specific impulse [s]")
    thrust_n: float = Field(gt=0, description="Rated thrust [N]")
    thruster_efficiency: float = Field(gt=0, le=1, description="Total efficiency [-]")
    max_power_w: float = Field(gt=0, description="Max electric power [W]")


class SimConfig(BaseModel):
    """Top-level simulation configuration."""

    model_config = ConfigDict(extra="forbid")

    orbit: OrbitConfig
    spacecraft: SpacecraftConfig
    propulsion: PropulsionConfig

    @classmethod
    def from_yaml(cls, path: str | Path) -> "SimConfig":
        """Load and validate a YAML configuration file."""
        with Path(path).open("r", encoding="utf-8") as handle:
            return cls.model_validate(yaml.safe_load(handle))
