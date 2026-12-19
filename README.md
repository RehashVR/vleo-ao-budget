# vleo-ao-budget

Mass, power and propellant budget for satellites in very low Earth orbit
(VLEO), where residual atomic oxygen (AO) erodes exposed coatings and adds
drag. The model combines AO erosion (using material erosion yields in the
conventional `cm³/atom`) with the electric propulsion needed to make up drag,
so a mission's coating life and propellant life can be compared against its
mission duration.

## Quickstart

Requires [uv](https://docs.astral.sh/uv/) and Python 3.11+.

```bash
uv sync
uv run pytest
uv run ruff check .
```

The baseline mission lives in `configs/default_vleo_mission.yaml` (250 km,
3 years, Kapton H coating, electric drag-makeup) and is loaded with
`SimConfig.from_yaml(...)` from `vleo_ao.config`.

## Layout

- `src/vleo_ao/constants.py` - SI constants and `MATERIALS` erosion-yield data
- `src/vleo_ao/config.py` - Pydantic v2 config models
- `configs/` - mission YAML inputs
- `tests/` - pytest suite

## License

MIT License.
