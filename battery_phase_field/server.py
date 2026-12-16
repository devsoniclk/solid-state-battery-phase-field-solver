"""JSON-RPC 2.0 stdio FastMCP Server for Solid-State Battery Phase-Field Solver.

Author: Lakshitha Dananjaya (devsoniclk)
Co-authored-by: OpenBot <335604065+openbotgit[bot]@users.noreply.github.com>
"""

from __future__ import annotations

import json
import sys
from typing import Any

from battery_phase_field.audit import audit_repository
from battery_phase_field.constants import CRITICAL_STACK_PRESSURE_MPA
from battery_phase_field.models import ElectrolyteProperties, ElectrolyteType, SimulationConfig
from battery_phase_field.simulator import DendritePhaseFieldSimulator
from battery_phase_field.suppression import StackPressureAnalyzer


def _electrolyte(name: str) -> ElectrolyteType:
    """Map an electrolyte name to its type, rejecting names it doesn't know."""
    try:
        return ElectrolyteType(name)
    except ValueError:
        valid = ", ".join(e.value for e in ElectrolyteType)
        raise ValueError(f"Unknown electrolyte_type {name!r}; use one of: {valid}") from None


def _check_steps(steps: int) -> None:
    if steps < 1:
        raise ValueError(f"steps must be at least 1, got {steps}")


class BatteryPhaseFieldMCPServer:
    """FastMCP Server exposing solid-state battery dendrite phase-field simulation tools."""

    def simulate_dendrite_growth(
        self,
        electrolyte_type: str = "Garnet_LLZO",
        applied_voltage_mv: float = 50.0,
        stack_pressure_mpa: float = 0.0,
        steps: int = 60,
    ) -> dict[str, Any]:
        """Simulate lithium dendrite electrodeposition dynamics."""
        el_type = _electrolyte(electrolyte_type)
        _check_steps(steps)

        config = SimulationConfig(
            electrolyte_type=el_type,
            applied_voltage_v=applied_voltage_mv * 1e-3,
            stack_pressure_mpa=stack_pressure_mpa,
            total_steps=steps,
        )
        sim = DendritePhaseFieldSimulator(config)
        trajectory = sim.run(steps=steps)
        final_state = trajectory[-1]

        return {
            "status": "success",
            "electrolyte": el_type.value,
            "steps_computed": len(trajectory),
            "final_tip_height_um": round(final_state.tip_height_um, 4),
            "final_growth_velocity_um_per_s": round(final_state.growth_velocity_um_per_s, 4),
            "is_suppressed": final_state.is_suppressed,
            "is_short_circuit": final_state.is_short_circuit,
            "total_free_energy_j": round(final_state.total_free_energy_j, 6),
        }

    def evaluate_stack_pressure_suppression(
        self,
        electrolyte_type: str = "Garnet_LLZO",
        stack_pressure_mpa: float = 5.0,
        steps: int = 60,
    ) -> dict[str, Any]:
        """Evaluate mechanical dendrite suppression under external stack pressure."""
        el_type = _electrolyte(electrolyte_type)
        _check_steps(steps)

        rep = StackPressureAnalyzer.evaluate_suppression(
            electrolyte_type=el_type,
            stack_pressure_mpa=stack_pressure_mpa,
            steps=steps,
        )
        return {
            "status": "success",
            "electrolyte": rep.electrolyte,
            "stack_pressure_mpa": rep.stack_pressure_mpa,
            "net_growth_um": round(rep.net_growth_um, 4),
            "suppression_efficiency_pct": round(rep.suppression_efficiency_pct, 2),
            "is_suppressed": rep.is_suppressed,
            "safety_margin_mpa": round(rep.safety_margin_mpa, 2),
        }

    def get_electrolyte_properties(self, electrolyte_type: str = "Garnet_LLZO") -> dict[str, Any]:
        """Retrieve physical and chemo-mechanical properties of target solid electrolyte."""
        el_type = _electrolyte(electrolyte_type)

        props = ElectrolyteProperties.from_type(el_type)
        return {
            "name": props.name,
            "youngs_modulus_gpa": props.youngs_modulus_gpa,
            "poisson_ratio": props.poisson_ratio,
            "ionic_conductivity_s_per_m": props.ionic_conductivity_s_per_m,
            "critical_stack_pressure_threshold_mpa": CRITICAL_STACK_PRESSURE_MPA,
        }

    def audit_solver_integrity(self, target_path: str = ".") -> dict[str, Any]:
        """Execute static code analysis and security audit."""
        rep = audit_repository(target_path)
        return {
            "passed": rep.passed,
            "scanned_files": rep.scanned_files,
            "license_found": rep.license_found,
            "author_verified": rep.author_verified,
            "issues": rep.issues,
        }

    def dispatch(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        """Route JSON-RPC request to internal tool method."""
        if method == "simulate_dendrite_growth":
            return self.simulate_dendrite_growth(**params)
        if method == "evaluate_stack_pressure_suppression":
            return self.evaluate_stack_pressure_suppression(**params)
        if method == "get_electrolyte_properties":
            return self.get_electrolyte_properties(**params)
        if method == "audit_solver_integrity":
            return self.audit_solver_integrity(**params)
        raise ValueError(f"Unknown method: {method}")

    def run_stdio(self) -> None:
        """Run JSON-RPC 2.0 loop reading from stdin and writing to stdout."""
        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            try:
                req = json.loads(line)
                method = req.get("method", "")
                params = req.get("params", {})
                req_id = req.get("id")

                result = self.dispatch(method, params)
                resp = {"jsonrpc": "2.0", "result": result, "id": req_id}
            except Exception as e:  # noqa: BLE001 - one bad request must not stop the server
                resp = {
                    "jsonrpc": "2.0",
                    "error": {"code": -32603, "message": str(e)},
                    "id": req.get("id") if "req" in locals() and isinstance(req, dict) else None,
                }
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


def main() -> None:
    server = BatteryPhaseFieldMCPServer()
    server.run_stdio()


if __name__ == "__main__":
    main()
