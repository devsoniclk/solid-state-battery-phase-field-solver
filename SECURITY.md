# Security Policy

## Supported Versions

| Version | Supported |
| --- | --- |
| 0.1.x | Yes |

## Reporting a Vulnerability

Please do not disclose security vulnerabilities in public GitHub issues prior to review. Report issues privately via GitHub Security Advisories on `devsoniclk/solid-state-battery-phase-field-solver`.

## Automated Integrity Checks

This repository includes a built-in static audit command (`battery-sim audit` / `python -m battery_phase_field.cli audit`) that verifies:
- Python AST syntax validity across all modules and tests.
- Absence of hardcoded private keys, API tokens, or credentials.
- Presence and attribution of the MIT `LICENSE`.
