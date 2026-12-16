# Architecture Overview

`solid-state-battery-phase-field-solver` decouples electrochemistry, continuum mechanics, and phase-field interface evolution into independent, composable cores coordinated by `DendritePhaseFieldSimulator`.

## Module Map

| Module | Responsibility |
| --- | --- |
| `constants.py` | Physical constants ($F, R, T$), Li metal properties, LLZO/LPS electrolyte moduli, and kinetic parameters. |
| `models.py` | Dataclasses for `ElectrolyteType`, `ElectrolyteProperties`, `MeshGrid`, `SimulationConfig`, `StressTensor`, `DendriteState`, `SolverTelemetry`, and `SuppressionReport`. |
| `phase_field.py` | `PhaseFieldCore`: $h(\eta)$, $g(\eta)$, double-well $f_0(\eta)$, 5-point Neumann Laplacian, variational derivative $\delta\mathcal{F}_{chem}/\delta\eta$, and integrated chemical free energy. |
| `electrostatics.py` | `ElectrostaticsCore`: variable conductivity $\sigma(\eta)$, SOR Poisson solver for $\nabla\cdot(\sigma\nabla\phi)=0$, and stress-coupled Butler-Volmer reaction rate $R_{BV}$. |
| `mechanics.py` | `MechanicsCore`: plane-strain stress tensor $\sigma_{xx}, \sigma_{yy}, \sigma_{xy}, \sigma_h, \sigma_{vM}$, transformation eigenstrain, Li plastic yield capping, and elastic energy density. |
| `simulator.py` | `DendritePhaseFieldSimulator`: CFL-safe adaptive $\Delta t$, semi-elliptical seed initialization, coupled explicit stepping, tip tracking, and telemetry history. |
| `suppression.py` | `StackPressureAnalyzer`: compares pressurized vs. unconfined runs to compute suppression efficiency and mechanical safety margin. |
| `strategy.py` | `generate_vault_clean_tech_directive`: maps `SuppressionReport` stability outcomes into standardized risk-managed position directives. |
| `server.py` | `BatteryPhaseFieldMCPServer`: JSON-RPC 2.0 stdio server exposing 4 simulation and audit tools to autonomous AI agents. |
| `cli.py` | `battery-sim` CLI with `simulate`, `suppress`, `audit`, and `serve` subcommands. |
| `audit.py` | Static AST syntax, secret-pattern, and license attribution gate. |
