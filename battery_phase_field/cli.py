"""Command-line interface (CLI) for Solid-State Battery Phase-Field Solver.

Author: Lakshitha Dananjaya (devsoniclk)
Co-authored-by: OpenBot <335604065+openbotgit[bot]@users.noreply.github.com>
"""

from __future__ import annotations

import argparse
import math
import sys

from rich.console import Console
from rich.table import Table

from battery_phase_field.audit import audit_repository
from battery_phase_field.models import ElectrolyteType, SimulationConfig
from battery_phase_field.server import BatteryPhaseFieldMCPServer
from battery_phase_field.simulator import DendritePhaseFieldSimulator
from battery_phase_field.suppression import StackPressureAnalyzer

console = Console()


def _positive_int(value: str) -> int:
    """argparse type for a whole number of at least 1."""
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected a whole number, got {value!r}") from None
    if number < 1:
        raise argparse.ArgumentTypeError(f"must be at least 1, got {number}")
    return number


def _finite_float(value: str) -> float:
    """argparse type for a finite number (no nan or inf)."""
    try:
        number = float(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected a number, got {value!r}") from None
    if not math.isfinite(number):
        raise argparse.ArgumentTypeError(f"must be a finite number, got {value!r}")
    return number


def _non_negative_float(value: str) -> float:
    """argparse type for a finite number of at least 0."""
    number = _finite_float(value)
    if number < 0:
        raise argparse.ArgumentTypeError(f"must not be negative, got {number}")
    return number


def cmd_simulate(args: argparse.Namespace) -> int:
    """Execute dendrite phase-field simulation."""
    el_name = getattr(args, "electrolyte", "Garnet_LLZO")
    try:
        el_type = ElectrolyteType(el_name)
    except ValueError:
        el_type = ElectrolyteType.GARNET_LLZO

    p_stack = getattr(args, "stack_pressure", 0.0)
    v_mv = getattr(args, "voltage", 50.0)
    steps = getattr(args, "steps", 60)

    config = SimulationConfig(
        electrolyte_type=el_type,
        stack_pressure_mpa=p_stack,
        applied_voltage_v=v_mv * 1e-3,
        total_steps=steps,
    )
    sim = DendritePhaseFieldSimulator(config)
    console.print(
        f"[bold cyan]Simulating {el_type.value} under {p_stack} MPa stack pressure...[/bold cyan]"
    )
    traj = sim.run(steps=steps)
    final = traj[-1]

    console.print(f"[bold green]Simulation Completed ({len(traj)} steps):[/bold green]")
    console.print(f"  Tip Height: [yellow]{final.tip_height_um:.4f} µm[/yellow]")
    console.print(f"  Growth Velocity: [yellow]{final.growth_velocity_um_per_s:.4f} µm/s[/yellow]")
    console.print(
        f"  Suppressed: [{'green' if final.is_suppressed else 'red'}]{final.is_suppressed}[/]"
    )
    console.print(
        f"  Short Circuit: [{'red' if final.is_short_circuit else 'green'}]{final.is_short_circuit}[/]"
    )
    return 0


def cmd_suppress(args: argparse.Namespace) -> int:
    """Evaluate mechanical suppression across stack pressures."""
    el_name = getattr(args, "electrolyte", "Garnet_LLZO")
    try:
        el_type = ElectrolyteType(el_name)
    except ValueError:
        el_type = ElectrolyteType.GARNET_LLZO

    steps = getattr(args, "steps", 50)
    reports = StackPressureAnalyzer.sweep_stack_pressures(
        electrolyte_type=el_type,
        pressures_mpa=[0.0, 2.5, 5.0, 7.5, 10.0],
        steps=steps,
    )

    table = Table(title=f"Stack Pressure Suppression Sweep: {el_type.value}")
    table.add_column("Stack Pressure (MPa)", justify="right")
    table.add_column("Final Tip (µm)", justify="right")
    table.add_column("Net Growth (µm)", justify="right")
    table.add_column("Efficiency (%)", justify="right")
    table.add_column("Suppressed", justify="center")

    for r in reports:
        table.add_row(
            f"{r.stack_pressure_mpa:.1f}",
            f"{r.final_tip_um:.4f}",
            f"{r.net_growth_um:.4f}",
            f"{r.suppression_efficiency_pct:.1f}%",
            "[green]YES[/green]" if r.is_suppressed else "[red]NO[/red]",
        )

    console.print(table)
    return 0


def cmd_audit(args: argparse.Namespace) -> int:
    """Run codebase security and provenance audit."""
    target = getattr(args, "path", ".")
    rep = audit_repository(target)
    if rep.passed:
        console.print(
            f"[bold green]Audit Passed: {rep.scanned_files} files scanned, 0 issues.[/bold green]"
        )
        return 0
    console.print(f"[bold red]Audit Failed: {len(rep.issues)} issues detected.[/bold red]")
    for issue in rep.issues:
        console.print(f"  [red]•[/red] {issue}")
    return 1


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="battery-sim",
        description="Solid-State Battery Dendrite Phase-Field Solver CLI",
    )
    sub = parser.add_subparsers(dest="subcommand", help="Available subcommands")

    sim_p = sub.add_parser("simulate", help="Run dendrite growth simulation")
    sim_p.add_argument(
        "--electrolyte",
        default="Garnet_LLZO",
        choices=["Garnet_LLZO", "Sulfide_LPS", "Polymer_PEO"],
    )
    sim_p.add_argument(
        "--stack-pressure", type=_non_negative_float, default=0.0, help="Stack pressure in MPa"
    )
    sim_p.add_argument("--voltage", type=_finite_float, default=50.0, help="Applied voltage in mV")
    sim_p.add_argument("--steps", type=_positive_int, default=60, help="Number of simulation steps")

    sup_p = sub.add_parser("suppress", help="Evaluate stack pressure suppression sweep")
    sup_p.add_argument(
        "--electrolyte",
        default="Garnet_LLZO",
        choices=["Garnet_LLZO", "Sulfide_LPS", "Polymer_PEO"],
    )
    sup_p.add_argument("--steps", type=_positive_int, default=50, help="Simulation steps per level")

    aud_p = sub.add_parser("audit", help="Run static security and integrity audit")
    aud_p.add_argument("--path", default=".", help="Target directory to audit")

    sub.add_parser("serve", help="Launch the MCP stdio server")

    args = parser.parse_args()

    if args.subcommand == "simulate":
        sys.exit(cmd_simulate(args))
    elif args.subcommand == "suppress":
        sys.exit(cmd_suppress(args))
    elif args.subcommand == "audit":
        sys.exit(cmd_audit(args))
    elif args.subcommand == "serve":
        server = BatteryPhaseFieldMCPServer()
        server.run_stdio()
    else:
        parser.print_help()
        sys.exit(0)


if __name__ == "__main__":
    main()
