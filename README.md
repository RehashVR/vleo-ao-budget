# vleo-ao-budget

![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)
![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)
[![CI](https://github.com/RehashVR/vleo-ao-budget/actions/workflows/ci.yml/badge.svg)](https://github.com/RehashVR/vleo-ao-budget/actions)

An open-source Python mission-lifecycle simulator coupling **VLEO residual atmosphere & solar cycle ($F_{10.7}$)**, **atomic oxygen (AO) fluence & surface erosion**, and **electric drag-makeup propulsion budgets** across 150–400 km.

## What It Models

Every time step feeds the next from a single YAML configuration:

1. **VLEO Atmosphere & Solar Cycle (`atmosphere.py`)** — Log-linear surrogate table across 150–400 km with sinusoidal $F_{10.7}$ modulation (65 sfu solar-minimum floor).
2. **AO Fluence & Erosion (`erosion.py`)** — Ram-facing atomic oxygen flux with $\cos\theta$ incidence projection, cumulative fluence, erosion yield ($E_y$ in cm³/atom), and coating recession vs. thickness limit.
3. **Drag-Makeup Propulsion (`drag_makeup.py`)** — Aerodynamic drag, required $\Delta v$, Tsiolkovsky propellant burn, thruster duty cycle, and peak input power flags.
4. **Lifecycle Integrator & CLI (`lifecycle.py`, `cli.py`)** — Time-stepped mission simulation from launch to EOL flagging whether coating erosion, propellant, thrust, or power limits the mission first (`PASS` / `FAIL`).

## Core Equations

* **Circular orbital velocity:** $v_{\text{orb}} = \sqrt{\dfrac{\mu_E}{R_E + h}}$
* **Projected AO ram flux:** $\Phi_O = n_O \, v_{\text{orb}} \cos\theta$
* **Surface recession:** $\Delta t_{\text{recession}} = \Phi_O \, \Delta t \, E_y$
* **Aerodynamic drag:** $F_d = \tfrac{1}{2} \rho v_{\text{orb}}^2 C_d A$
* **Step propellant burn (Tsiolkovsky):** $\Delta m = m_{\text{curr}} \left(1 - e^{-\Delta v / (I_{sp} g_0)}\right)$

## Quickstart

```bash
git clone [https://github.com/RehashVR/vleo-ao-budget.git](https://github.com/RehashVR/vleo-ao-budget.git)
cd vleo-ao-budget
uv sync --dev

# Run the default 250 km, 3-year VLEO baseline simulation
uv run vleo-ao --config configs/default_vleo_mission.yaml

# Export full results to JSON and time-series CSV
uv run vleo-ao --config configs/default_vleo_mission.yaml --json-out result.json --csv-out timeline.csv

# Generate parameter sweep figures (saved to outputs/)
uv run python examples/mission_sweep.py

# Run tests and linter
uv run pytest
uv run ruff check .