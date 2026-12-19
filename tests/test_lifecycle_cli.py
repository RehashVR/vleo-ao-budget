"""Tests for the lifecycle integrator and CLI."""

import csv
import json
from itertools import pairwise
from pathlib import Path

import pytest

from vleo_ao.cli import main
from vleo_ao.config import SimConfig
from vleo_ao.lifecycle import run_lifecycle

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "configs" / "default_vleo_mission.yaml"


def test_default_mission_runs_full_duration() -> None:
    cfg = SimConfig.from_yaml(CONFIG_PATH)
    result = run_lifecycle(cfg)
    total_days = cfg.orbit.mission_duration_years * 365.25

    assert len(result.steps) > 0
    assert result.final_step is result.steps[-1]
    assert result.final_step.time_days == pytest.approx(total_days)

    fluence = [step.erosion.cumulative_fluence_cm2 for step in result.steps]
    erosion = [step.erosion.cumulative_erosion_um for step in result.steps]
    delta_v = [step.drag_makeup.cumulative_delta_v_m_s for step in result.steps]
    for series in (fluence, erosion, delta_v):
        assert all(later >= earlier for earlier, later in pairwise(series))


def test_to_dict_is_json_serializable() -> None:
    result = run_lifecycle(SimConfig.from_yaml(CONFIG_PATH))

    payload = result.to_dict()
    text = json.dumps(payload)

    assert json.loads(text)["limiting_factor"] == result.limiting_factor
    assert len(payload["steps"]) == len(result.steps)


def test_thin_coating_exhausts_mission() -> None:
    cfg = SimConfig.from_yaml(CONFIG_PATH)
    thin = cfg.model_copy(
        update={
            "spacecraft": cfg.spacecraft.model_copy(
                update={"coating_thickness_um": 1.0}
            )
        }
    )

    result = run_lifecycle(thin)

    assert result.coating_exhausted_day is not None
    assert result.limiting_factor == "coating"
    assert not result.is_mission_feasible


def test_cli_writes_json_and_csv(tmp_path: Path, monkeypatch, capsys) -> None:
    monkeypatch.chdir(ROOT)
    json_path = tmp_path / "result.json"
    csv_path = tmp_path / "steps.csv"

    code = main(
        [
            "--config",
            "configs/default_vleo_mission.yaml",
            "--json-out",
            str(json_path),
            "--csv-out",
            str(csv_path),
        ]
    )

    assert code == 0
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload["config"]["orbit"]["altitude_km"] == pytest.approx(250.0)

    rows = list(csv.reader(csv_path.read_text(encoding="utf-8").splitlines()))
    assert rows[0][0] == "time_days"
    assert len(rows) > 2
    assert all(len(row) == len(rows[0]) for row in rows)

    stdout = capsys.readouterr().out
    assert "Mission:" in stdout


def test_cli_missing_config_is_nonzero(tmp_path: Path, capsys) -> None:
    code = main(["--config", str(tmp_path / "missing.yaml")])

    assert code != 0
    assert "error" in capsys.readouterr().err
