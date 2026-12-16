# Contributing to `solid-state-battery-phase-field-solver`

Contributions, bug reports, physical model extensions, and benchmark improvements are welcome.

## Development Setup

```bash
git clone https://github.com/devsoniclk/solid-state-battery-phase-field-solver.git
cd solid-state-battery-phase-field-solver
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Quality Checks

Before opening a pull request, ensure all checks pass:

```bash
ruff check .
ruff format --check .
pytest --cov=battery_phase_field --cov-report=term-missing
python -m battery_phase_field.cli audit
```

## Guidelines

- Keep physics modules modular and type-annotated.
- Add unit tests for every new constitutive equation, boundary condition, or solver feature.
- Preserve thermodynamic energy dissipation and CFL stability invariants.
- Never include credentials, tokens, or proprietary datasets in commits.
