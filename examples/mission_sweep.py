"""Generate mission trade-study figures for vleo-ao-budget.

Run from the repository root::

    uv run python examples/mission_sweep.py

Writes three PNGs to ``outputs/``: altitude trade-off, material lifetime and
the solar-cycle timeline for the baseline mission.
"""

from pathlib import Path

import matplotlib
import numpy as np

from vleo_ao.config import SimConfig
from vleo_ao.constants import MATERIALS
from vleo_ao.lifecycle import run_lifecycle

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "configs" / "default_vleo_mission.yaml"
OUTPUT_DIR = ROOT / "outputs"

DAYS_PER_YEAR = 365.25
MATERIAL_ORDER = ["kapton_h", "teflon_fep", "cnt_polymer_shield", "sio2_coated_kapton"]


def _with_altitude(cfg: SimConfig, altitude_km: float) -> SimConfig:
    orbit = cfg.orbit.model_copy(update={"altitude_km": altitude_km})
    return cfg.model_copy(update={"orbit": orbit})


def _with_coating(cfg: SimConfig, material_key: str) -> SimConfig:
    material = MATERIALS[material_key]
    spacecraft = cfg.spacecraft.model_copy(
        update={
            "coating_material": material_key,
            "coating_thickness_um": material.default_thickness_um,
        }
    )
    return cfg.model_copy(update={"spacecraft": spacecraft})


def plot_altitude_tradeoff(base: SimConfig) -> None:
    """3-year erosion and drag-makeup cost from 180 to 350 km."""
    altitudes = np.linspace(180.0, 350.0, 18)
    erosion_um: list[float] = []
    delta_v: list[float] = []
    propellant_kg: list[float] = []
    for altitude in altitudes:
        result = run_lifecycle(_with_altitude(base, float(altitude)))
        final = result.final_step
        erosion_um.append(final.erosion.cumulative_erosion_um)
        delta_v.append(final.drag_makeup.cumulative_delta_v_m_s)
        propellant_kg.append(final.drag_makeup.cumulative_propellant_used_kg)

    fig, (ax_erosion, ax_delta_v) = plt.subplots(1, 2, figsize=(10.0, 4.2))

    ax_erosion.semilogy(
        altitudes, erosion_um, color="#b2182b", marker="o", ms=3, label="AO erosion"
    )
    ax_erosion.set_xlabel("Altitude (km)")
    ax_erosion.set_ylabel("3-year AO erosion (μm)")
    ax_erosion.set_title("Coating erosion vs. altitude")
    ax_erosion.grid(True, which="both", alpha=0.25)

    ax_delta_v.plot(
        altitudes, delta_v, color="#2166ac", label="Drag-makeup Δv"
    )
    ax_delta_v.set_xlabel("Altitude (km)")
    ax_delta_v.set_ylabel("3-year Δv (m/s)", color="#2166ac")
    ax_delta_v.tick_params(axis="y", colors="#2166ac")
    ax_delta_v.set_title("Drag-makeup cost vs. altitude")
    ax_delta_v.grid(True, alpha=0.25)

    ax_propellant = ax_delta_v.twinx()
    ax_propellant.plot(
        altitudes, propellant_kg, color="#1b7837", ls="--", label="Propellant"
    )
    ax_propellant.set_ylabel("Propellant used (kg)", color="#1b7837")
    ax_propellant.tick_params(axis="y", colors="#1b7837")

    handles = ax_delta_v.get_lines() + ax_propellant.get_lines()
    ax_delta_v.legend(handles, [line.get_label() for line in handles], fontsize=8)

    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "altitude_tradeoff.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def plot_material_lifetime(base: SimConfig) -> None:
    """Coating lifetime per material at 250 km, capped at the mission."""
    mission_days = base.orbit.mission_duration_years * DAYS_PER_YEAR
    labels: list[str] = []
    lifetimes: list[float] = []
    survived: list[bool] = []

    for key in MATERIAL_ORDER:
        result = run_lifecycle(_with_coating(base, key))
        exhausted_day = result.coating_exhausted_day
        survived.append(exhausted_day is None)
        lifetimes.append(
            mission_days if exhausted_day is None else min(exhausted_day, mission_days)
        )
        labels.append(MATERIALS[key].name)

    fig, ax = plt.subplots(figsize=(8.0, 4.0))
    colors = ["#4393c3" if ok else "#b2182b" for ok in survived]
    ax.barh(labels, lifetimes, color=colors)
    ax.axvline(
        mission_days, color="black", ls="--", lw=1, label="3-year mission target"
    )
    ax.set_xscale("log")
    ax.set_xlabel("Coating lifetime (days, capped at mission duration)")
    ax.set_title("Material lifetime at 250 km")
    ax.grid(True, axis="x", which="both", alpha=0.25)
    ax.legend(fontsize=8)
    for index, (lifetime, ok) in enumerate(zip(lifetimes, survived)):
        note = " survived" if ok else f" {lifetime:.0f} d"
        ax.text(lifetime, index, note, va="center", fontsize=8)

    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "material_lifetime.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def plot_solar_cycle_timeline(base: SimConfig) -> None:
    """Solar flux, AO flux, drag and propellant over the baseline mission."""
    result = run_lifecycle(base)
    years = np.array([step.time_years for step in result.steps])
    f107 = np.array([step.atmosphere.f107_sfu for step in result.steps])
    ao_flux = np.array([step.erosion.flux_ram_atoms_cm2_s for step in result.steps])
    drag_mn = np.array(
        [step.drag_makeup.drag_force_n * 1e3 for step in result.steps]
    )
    propellant = np.array(
        [step.drag_makeup.cumulative_propellant_used_kg for step in result.steps]
    )

    fig, (ax_top, ax_bottom) = plt.subplots(
        2, 1, figsize=(10.0, 6.0), sharex=True
    )

    ax_top.plot(years, f107, color="#d95f02", label="F10.7")
    ax_top.set_ylabel("F10.7 (sfu)", color="#d95f02")
    ax_top.tick_params(axis="y", colors="#d95f02")
    ax_top.grid(True, alpha=0.25)
    ax_top.set_title("250 km baseline: solar cycle, AO flux, drag and propellant")

    ax_flux = ax_top.twinx()
    ax_flux.plot(years, ao_flux, color="#7570b3", lw=1, label="Ram AO flux")
    ax_flux.set_ylabel("Ram AO flux (atoms/(cm²·s))", color="#7570b3")
    ax_flux.tick_params(axis="y", colors="#7570b3")
    top_lines = ax_top.get_lines() + ax_flux.get_lines()
    ax_top.legend(
        top_lines, [line.get_label() for line in top_lines], loc="upper right",
        fontsize=8,
    )

    ax_bottom.plot(years, drag_mn, color="#1b7837", label="Drag force")
    ax_bottom.set_xlabel("Mission time (years)")
    ax_bottom.set_ylabel("Drag force (mN)", color="#1b7837")
    ax_bottom.tick_params(axis="y", colors="#1b7837")
    ax_bottom.grid(True, alpha=0.25)

    ax_propellant = ax_bottom.twinx()
    ax_propellant.plot(
        years, propellant, color="#762a83", label="Propellant used"
    )
    ax_propellant.axhline(
        base.spacecraft.propellant_mass_kg,
        color="#762a83",
        ls="--",
        lw=1,
        label="Tank limit",
    )
    ax_propellant.set_ylabel("Cumulative propellant (kg)", color="#762a83")
    ax_propellant.tick_params(axis="y", colors="#762a83")
    bottom_lines = ax_bottom.get_lines() + ax_propellant.get_lines()
    ax_bottom.legend(
        bottom_lines,
        [line.get_label() for line in bottom_lines],
        loc="upper left",
        fontsize=8,
    )

    fig.tight_layout()
    fig.savefig(
        OUTPUT_DIR / "solar_cycle_timeline.png", dpi=180, bbox_inches="tight"
    )
    plt.close(fig)


def main() -> None:
    """Render all three figures."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    base = SimConfig.from_yaml(CONFIG_PATH)

    plot_altitude_tradeoff(base)
    plot_material_lifetime(base)
    plot_solar_cycle_timeline(base)

    print(
        f"Wrote 3 figures to {OUTPUT_DIR}: altitude_tradeoff.png, "
        "material_lifetime.png, solar_cycle_timeline.png"
    )


if __name__ == "__main__":
    main()
