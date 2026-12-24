# Solid-State Battery Phase-Field Solver

**Coupled electro-chemo-mechanical phase-field solver for lithium metal dendrite propagation and stack-pressure suppression in solid-state electrolytes.**

[![CI](https://github.com/devsoniclk/solid-state-battery-phase-field-solver/actions/workflows/ci.yml/badge.svg)](https://github.com/devsoniclk/solid-state-battery-phase-field-solver/actions/workflows/ci.yml)
[![Security Audit](https://github.com/devsoniclk/solid-state-battery-phase-field-solver/actions/workflows/security.yml/badge.svg)](https://github.com/devsoniclk/solid-state-battery-phase-field-solver/actions/workflows/security.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)

---

## 1. Problem Statement

All-solid-state lithium-metal batteries (ASSLBs) promise step-change energy density and thermal safety over liquid-electrolyte lithium-ion cells, yet rapid **lithium filament (dendrite) penetration** through ceramic (`LLZO`), glass-ceramic (`LPS`), and polymer (`PEO`) solid electrolytes causes internal short circuits at practical charging rates.

Designing dendrite-resistant cells requires modeling the coupled interplay between:

- **Interface thermodynamics & curvature:** Ginzburg-Landau chemical free energy and capillary smoothing.
- **Interfacial electrostatics:** Current focusing around protruding lithium tips through heterogeneous conductivity $\sigma(\eta)$.
- **Chemo-mechanical stress coupling:** Monro-Newman hydrostatic stress modulation of Butler-Volmer plating kinetics under external uniaxial stack pressure $p_{\text{stack}}$.

---

## 2. Why Existing Solutions Are Insufficient

| Capability | Academic FEM / COMSOL Decks | Heavy C++ Frameworks (MOOSE / FiPy) | `solid-state-battery-phase-field-solver` |
| --- | --- | --- | --- |
| Coupled Allen-Cahn + Butler-Volmer + Plane-Strain Mechanics | Partial (manual PDE coupling) | Yes (high setup overhead) | ✓ Native coupled solver |
| Lightweight Pure-NumPy Vectorized Execution | — (proprietary license) | — (C++ / MPI build chain) | ✓ `numpy` + `rich` only |
| Parametric Stack-Pressure Suppression Sweeps | Manual scripting | Manual scripting | ✓ `StackPressureAnalyzer` & CLI |
| Built-in CFL Stability & Energy Dissipation Telemetry | — | Manual post-processing | ✓ Automatic per-step telemetry |
| Native AI Agent / MCP JSON-RPC 2.0 Tooling | — | — | ✓ `BatteryPhaseFieldMCPServer` |
| Built-in Static Integrity & Secret Audit Gate | — | — | ✓ `battery-sim audit` |

---

## 3. Product Overview

`solid-state-battery-phase-field-solver` provides a modular, typed Python simulation engine (`battery_phase_field`) that solves the coupled 2D electro-chemo-mechanical phase-field equations on Cartesian grids with CFL-bounded adaptive time-stepping, compares unconfined vs. stack-pressurized dendrite growth across solid electrolyte chemistries, and exposes both a Rich CLI (`battery-sim`) and a zero-dependency JSON-RPC 2.0 stdio server for autonomous research agents.

---

## 4. Architecture

```mermaid
flowchart TD
    CFG[SimulationConfig & ElectrolyteProperties] --> SIM[DendritePhaseFieldSimulator]
    SIM --> PF[PhaseFieldCore<br/>Double-well f0, Laplacian, variational derivative]
    SIM --> ES[ElectrostaticsCore<br/>SOR Poisson solver & Butler-Volmer kinetics]
    SIM --> MECH[MechanicsCore<br/>Plane-strain stress, Li yield & elastic energy]
    MECH -->|Hydrostatic stress sigma_h| ES
    ES -->|Interfacial flux R_BV| SIM
    PF -->|Chemical driving force| SIM
    SIM --> SUP[StackPressureAnalyzer<br/>Unconfined vs. pressurized sweeps]
    SUP --> CLI[battery-sim CLI]
    SUP --> MCP[BatteryPhaseFieldMCPServer<br/>JSON-RPC 2.0 stdio]
    SUP --> STRAT[strategy.py<br/>Capacity directive mapper]
    AUDIT[audit.py<br/>AST, license & secret gate] --> CLI
    AUDIT --> MCP
```

---

## 5. Mathematical Formulation

### Allen-Cahn Interface Evolution

The continuous order parameter $\eta(\mathbf{r}, t) \in [0, 1]$ represents metallic lithium ($\eta = 1$) and solid electrolyte ($\eta = 0$). Evolution combines structural relaxation and Faradaic electrodeposition:

$$\frac{\partial \eta}{\partial t} = -L_\eta \left( 2 W \eta (1 - \eta)(1 - 2\eta) - \kappa_\eta \nabla^2 \eta \right) + L_R R_{BV}(\eta, \eta_{\text{act}}^{\text{eff}})$$

### Electrostatic Potential & Stress-Coupled Butler-Volmer Kinetics

Current conservation $\nabla \cdot (\sigma(\eta) \nabla \phi) = 0$ is solved with $C^1$-smooth conductivity interpolation $h(\eta) = \eta^3(6\eta^2 - 15\eta + 10)$ and interfacial localization $g(\eta) = 4\eta(1-\eta)$:

$$R_{BV} = j_0 \, g(\eta) \left[ \exp\left(-\frac{\alpha F \eta_{\text{act}}^{\text{eff}}}{RT}\right) - \exp\left(\frac{(1-\alpha) F \eta_{\text{act}}^{\text{eff}}}{RT}\right) \right], \quad \eta_{\text{act}}^{\text{eff}} = -\phi - \frac{\Omega_{\text{Li}} \sigma_h \omega_{\text{stress}}}{F}$$

### Plane-Strain Mechanics & CFL Bound

Under transformation eigenstrain $\epsilon^* = \beta_v \eta$ and uniaxial compressive stack pressure $p_{\text{stack}}$ with lateral Poisson confinement ($\sigma_{xx}$ shifted by $-\nu(\eta) p_{\text{stack}}$, $\sigma_{yy}$ shifted by $-p_{\text{stack}}$), compressive hydrostatic stress $\sigma_h = \frac{1}{2}(\sigma_{xx} + \sigma_{yy}) < 0$ raises the plating overpotential barrier. Explicit integration enforces the parabolic CFL bound:

$$\Delta t = \min\left( \frac{c_{\text{CFL}}}{2 L_\eta \kappa_\eta \left(\Delta x^{-2} + \Delta y^{-2}\right)}, \; 5.0 \times 10^{-5}\text{ s} \right)$$

On square cells ($\Delta x = \Delta y$) the first term is $c_{\text{CFL}} \Delta x^2 / (4 L_\eta \kappa_\eta)$. The safety factor must satisfy $0 < c_{\text{CFL}} \le 1$; larger values are rejected because they step past the stability limit.

See [docs/mathematical_formulation.md](docs/mathematical_formulation.md) and [docs/architecture.md](docs/architecture.md) for full details.

---

## 6. Key Features

- **Multi-Electrolyte Presets:** Built-in physical parameters for `Garnet_LLZO` ($150\text{ GPa}$, $\nu = 0.25$), `Sulfide_LPS` ($25\text{ GPa}$, $\nu = 0.30$), and `Polymer_PEO` ($0.5\text{ GPa}$, $\nu = 0.45$).
- **Coupled Multi-Physics Cores:** Cleanly separated `PhaseFieldCore`, `ElectrostaticsCore`, and `MechanicsCore` modules.
- **Stack-Pressure Suppression Analyzer:** Automated unconfined baseline comparison, suppression efficiency percentage, and mechanical safety margin ($\text{MPa}$) relative to the $5.0\text{ MPa}$ critical threshold.
- **Thermodynamic Telemetry:** Tracks tip height ($\mu\text{m}$), growth velocity ($\mu\text{m/s}$), total free energy ($\text{J}$), dissipation rate, and peak reaction flux per step.
- **Rich CLI (`battery-sim`):** Subcommands for `simulate`, `suppress`, `audit`, and `serve`.
- **Zero-Dependency MCP Server:** JSON-RPC 2.0 stdio server exposing `simulate_dendrite_growth`, `evaluate_stack_pressure_suppression`, `get_electrolyte_properties`, and `audit_solver_integrity`.

---

## 7. Installation

```bash
git clone https://github.com/devsoniclk/solid-state-battery-phase-field-solver.git
cd solid-state-battery-phase-field-solver
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Verify the installation:

```bash
pytest
battery-sim audit
```

---

## 8. Quick-Start Tutorial

### CLI Usage

Run a single dendrite simulation under $5.0\text{ MPa}$ stack pressure:

```bash
battery-sim simulate --electrolyte Garnet_LLZO --stack-pressure 5.0 --voltage 50.0 --steps 40
```

Run a parametric stack-pressure suppression sweep:

```bash
battery-sim suppress --electrolyte Garnet_LLZO --steps 40
```

Launch the MCP stdio server:

```bash
battery-sim serve
```

It answers the MCP handshake (`initialize`, `ping`), `tools/list` (with an input schema per tool) and `tools/call`, one JSON-RPC 2.0 message per line. An MCP client config can start it with the command `battery-sim serve`. Calling a tool by its own name as the method still works. The `steps` argument of the simulation tools must be between 1 and 10,000, so one request cannot keep the server busy indefinitely.

### Python API Usage

```python
from battery_phase_field import (
    DendritePhaseFieldSimulator,
    ElectrolyteType,
    SimulationConfig,
    StackPressureAnalyzer,
)

cfg = SimulationConfig(
    electrolyte_type=ElectrolyteType.GARNET_LLZO,
    stack_pressure_mpa=0.0,
    applied_voltage_v=0.050,
    total_steps=40,
)
sim = DendritePhaseFieldSimulator(cfg)
trajectory = sim.run()
print(f"Final tip height: {trajectory[-1].tip_height_um:.4f} µm")

report = StackPressureAnalyzer.evaluate_suppression(
    electrolyte_type=ElectrolyteType.GARNET_LLZO,
    stack_pressure_mpa=5.0,
    steps=40,
)
print(f"Suppressed: {report.is_suppressed} | Efficiency: {report.suppression_efficiency_pct:.1f}%")
```

---

## 9. Real Working Examples

Run the included end-to-end simulation demo ([examples/dendrite_simulation_demo.py](examples/dendrite_simulation_demo.py)):

```bash
python examples/dendrite_simulation_demo.py
```

Run the benchmark suite ([benchmarks/run_benchmarks.py](benchmarks/run_benchmarks.py)):

```bash
python benchmarks/run_benchmarks.py
```

---

## 10. API Reference

| Symbol | Module | Purpose |
| --- | --- | --- |
| `ElectrolyteType` | `battery_phase_field.models` | Enum: `GARNET_LLZO`, `SULFIDE_LPS`, `POLYMER_PEO` |
| `ElectrolyteProperties` | `battery_phase_field.models` | Elastic modulus, Poisson's ratio, and ionic conductivity |
| `SimulationConfig` | `battery_phase_field.models` | Mesh dimensions, voltage, stack pressure, CFL factor, steps |
| `DendritePhaseFieldSimulator` | `battery_phase_field.simulator` | Coupled stepper (`step()`, `run()`, `get_tip_height_um()`) |
| `PhaseFieldCore` | `battery_phase_field.phase_field` | $h(\eta)$, $g(\eta)$, double-well $f_0$, 5-point Neumann Laplacian |
| `ElectrostaticsCore` | `battery_phase_field.electrostatics` | SOR Poisson solver and Monro-Newman Butler-Volmer kinetics |
| `MechanicsCore` | `battery_phase_field.mechanics` | Plane-strain stress tensor, Li yield clipping, elastic energy |
| `StackPressureAnalyzer` | `battery_phase_field.suppression` | `evaluate_suppression()` and `sweep_stack_pressures()` |
| `BatteryPhaseFieldMCPServer` | `battery_phase_field.server` | `dispatch()` and `run_stdio()` JSON-RPC 2.0 server |
| `audit_repository` | `battery_phase_field.audit` | Static AST syntax, secret regex, and MIT license verification |

---

## 11. Benchmarks

Measured on a $64 \times 64$ grid ($2.0 \times 2.0\ \mu\text{m}$, $V_{\text{applied}} = 50\text{ mV}$, $\Delta t = 5.0 \times 10^{-5}\text{ s}$, 30 steps in `benchmarks/run_benchmarks.py`):

| Electrolyte | Stack Pressure ($\text{MPa}$) | Net Growth ($\mu\text{m}$) | Suppression Efficiency | Status | Wall Time |
| --- | --- | --- | --- | --- | --- |
| `Garnet_LLZO` | `0.0` | `0.0317` | `0.0%` | `PROPAGATING` | `0.22 s` |
| `Garnet_LLZO` | `5.0` | `0.0000` | `100.0%` | `SUPPRESSED` | `0.22 s` |
| `Sulfide_LPS` | `0.0` | `0.0317` | `0.0%` | `PROPAGATING` | `0.22 s` |
| `Sulfide_LPS` | `5.0` | `0.0000` | `100.0%` | `SUPPRESSED` | `0.22 s` |

---

## 12. Roadmap

- [ ] Adaptive mesh refinement (AMR) around high-gradient dendrite tips
- [ ] Anisotropic surface-energy crystal orientation ($\kappa(\theta)$) for faceted lithium plating
- [ ] Fracture-coupled electrolyte cracking phase field ($d(\mathbf{r}, t)$) for brittle LLZO grain boundaries
- [ ] Implicit Crank-Nicolson / semi-implicit FFT solver option for millisecond-to-second cycle times
- [ ] Native VTK / ParaView field export (`eta`, `phi`, `sigma_h`, `von_mises`)

---

## 13. Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for development setup, Ruff linting/formatting, `pytest` coverage checks, and security guidelines.

---

## 14. License

MIT License — Copyright (c) 2026 Lakshitha Dananjaya. See [LICENSE](LICENSE) for details.
