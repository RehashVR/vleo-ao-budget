"""Command-line interface for the VLEO AO and drag-makeup budget."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from .config import SimConfig
from .lifecycle import LifecycleResult, run_lifecycle

DEFAULT_CONFIG = "configs/default_vleo_mission.yaml"

_CSV_FIELDS = [
    "time_days",
    "time_years",
    "f107_sfu",
    "density",
    "n_o_cm3",
    "flux",
    "cumulative_fluence_cm2",
    "cumulative_erosion_um",
    "remaining_thickness_um",
    "drag_force_n",
    "cumulative_delta_v_m_s",
    "propellant_remaining_kg",
    "required_duty_cycle",
]


def build_parser() -> argparse.ArgumentParser:
    """Build the ``vleo-ao`` argument parser."""
    parser = argparse.ArgumentParser(
        prog="vleo-ao",
        description="VLEO atomic-oxygen erosion and drag-makeup budget.",
    )
    parser.add_argument(
        "-c",
        "--config",
        default=DEFAULT_CONFIG,
        help=f"YAML mission config (default: {DEFAULT_CONFIG})",
    )
    parser.add_argument(
        "--json-out", type=Path, default=None, help="Write the full result as JSON"
    )
    parser.add_argument(
        "--csv-out", type=Path, default=None, help="Write the step table as CSV"
    )
    return parser


def _write_csv(path: Path, result: LifecycleResult) -> None:
    """Write one row per lifecycle step."""
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(_CSV_FIELDS)
        for step in result.steps:
            writer.writerow(
                [
                    step.time_days,
                    step.time_years,
                    step.atmosphere.f107_sfu,
                    step.atmosphere.total_density_kg_m3,
                    step.atmosphere.n_o_cm3,
                    step.erosion.flux_ram_atoms_cm2_s,
                    step.erosion.cumulative_fluence_cm2,
                    step.erosion.cumulative_erosion_um,
                    step.erosion.remaining_thickness_um,
                    step.drag_makeup.drag_force_n,
                    step.drag_makeup.cumulative_delta_v_m_s,
                    step.drag_makeup.propellant_remaining_kg,
                    step.drag_makeup.required_duty_cycle,
                ]
            )


def _format_summary(result: LifecycleResult) -> str:
    """Render a concise engineering summary."""

    def exhaustion(day: float | None) -> str:
        return "none" if day is None else f"day {day:.1f}"

    cfg = result.config
    final = result.final_step
    peak_duty = max(step.drag_makeup.required_duty_cycle for step in result.steps)
    peak_power = max(step.drag_makeup.input_power_w for step in result.steps)

    return "\n".join(
        [
            "VLEO AO + drag-makeup budget",
            (
                f"Orbit: {cfg.orbit.altitude_km:.1f} km | "
                f"{cfg.orbit.mission_duration_years:.2f} yr | "
                f"dt {cfg.orbit.time_step_days:.2f} d | "
                f"F10.7 {cfg.orbit.solar_flux_f107_mean:.1f} "
                f"+/- {cfg.orbit.solar_flux_f107_amp:.1f} sfu"
            ),
            (
                f"Coating: {cfg.spacecraft.coating_material} | "
                f"{cfg.spacecraft.coating_thickness_um:.1f} -> "
                f"{final.erosion.remaining_thickness_um:.1f} um | "
                f"fluence {final.erosion.cumulative_fluence_cm2:.3e} atoms/cm2 | "
                f"erosion {final.erosion.cumulative_erosion_um:.1f} um | "
                f"exhausted: {exhaustion(result.coating_exhausted_day)}"
            ),
            (
                f"Propulsion: dv {final.drag_makeup.cumulative_delta_v_m_s:.1f} m/s | "
                f"propellant "
                f"{final.drag_makeup.cumulative_propellant_used_kg:.3f} used / "
                f"{final.drag_makeup.propellant_remaining_kg:.3f} kg left | "
                f"peak duty {peak_duty:.3f} | peak power {peak_power:.1f} W | "
                f"exhausted: {exhaustion(result.propellant_exhausted_day)}"
            ),
            f"Limiting factor: {result.limiting_factor}",
            f"Mission: {'PASS' if result.is_mission_feasible else 'FAIL'}",
        ]
    )


def main(argv: list[str] | None = None) -> int:
    """Run the CLI and return a process exit code."""
    args = build_parser().parse_args(argv)

    try:
        cfg = SimConfig.from_yaml(args.config)
        result = run_lifecycle(cfg)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.json_out is not None:
        args.json_out.write_text(
            json.dumps(result.to_dict(), indent=2) + "\n", encoding="utf-8"
        )
    if args.csv_out is not None:
        _write_csv(args.csv_out, result)

    print(_format_summary(result))
    return 0
