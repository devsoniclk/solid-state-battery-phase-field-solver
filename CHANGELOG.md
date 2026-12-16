# Changelog

All notable changes to this project will be documented in this file.

## [0.1.0] - 2026-12-16

### Added
- Coupled 2D Allen-Cahn phase-field solver (`PhaseFieldCore`) with double-well potential, $C^1$ interpolation polynomial $h(\eta)$, and interface localization $g(\eta)$.
- Electrostatic potential solver (`ElectrostaticsCore`) with variable conductivity $\sigma(\eta)$ and Monro-Newman stress-coupled Butler-Volmer kinetics.
- Plane-strain chemo-mechanical stress solver (`MechanicsCore`) supporting uniaxial stack pressure, transformation eigenstrain, lithium plastic yield clipping, and elastic strain energy density.
- Coupled time-stepping simulator (`DendritePhaseFieldSimulator`) with CFL-bounded time step selection, tip tracking, and thermodynamic energy telemetry.
- Parametric stack pressure suppression analyzer (`StackPressureAnalyzer`) across `Garnet_LLZO`, `Sulfide_LPS`, and `Polymer_PEO`.
- Clean-tech capacity trade directive mapper (`strategy.py`), static QA/secret audit (`audit.py`), Rich CLI (`battery-sim`), and zero-dependency JSON-RPC 2.0 stdio MCP server (`BatteryPhaseFieldMCPServer`).
- Full automated unit/integration test suite, benchmark suite, examples, CI/CD workflows, and mathematical documentation.
