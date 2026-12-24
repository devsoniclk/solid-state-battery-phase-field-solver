"""MCP (Model Context Protocol) stdio server for the solid-state battery solver.

Speaks the MCP handshake (initialize, notifications/initialized, ping) plus
tools/list and tools/call over newline-delimited JSON-RPC 2.0. For backward
compatibility, a tool can also be called directly by using its name as the
method.

Author: Lakshitha Dananjaya (devsoniclk)
Co-authored-by: OpenBot <335604065+openbotgit[bot]@users.noreply.github.com>
"""

from __future__ import annotations

import inspect
import json
import sys
import typing
from typing import Any

from battery_phase_field import __version__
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


# One step takes about a millisecond on the default grid and the server answers
# one request at a time, so an unbounded count would stall it for hours or days.
MAX_TOOL_STEPS = 10_000


def _check_steps(steps: int) -> None:
    if steps < 1:
        raise ValueError(f"steps must be at least 1, got {steps}")
    if steps > MAX_TOOL_STEPS:
        raise ValueError(f"steps must be at most {MAX_TOOL_STEPS}, got {steps}")


PROTOCOL_VERSION = "2025-06-18"
SUPPORTED_PROTOCOL_VERSIONS = ("2024-11-05", "2025-03-26", "2025-06-18")
SERVER_INFO = {"name": "solid-state-battery-phase-field-solver", "version": __version__}
TOOL_NAMES = (
    "simulate_dendrite_growth",
    "evaluate_stack_pressure_suppression",
    "get_electrolyte_properties",
    "audit_solver_integrity",
)

_JSON_TYPES = {int: "integer", float: "number", str: "string", bool: "boolean"}
# Extra JSON Schema keywords for arguments that every tool checks the same way.
_ARGUMENT_LIMITS: dict[str, dict[str, Any]] = {
    "steps": {"minimum": 1, "maximum": MAX_TOOL_STEPS},
}


def _check_arguments(func: Any, params: dict[str, Any]) -> dict[str, Any]:
    """Check each argument against the tool's annotated type, as its schema declares.

    JSON has no separate integer type, so a whole float such as 2.0 counts as an
    integer. ``True`` and ``False`` are not numbers here, even though Python treats
    them as ints. Unknown names are left to the call itself to reject.
    """
    hints = typing.get_type_hints(func)
    checked = dict(params)
    for name, value in params.items():
        expected = hints.get(name)
        if expected not in _JSON_TYPES:
            continue
        if expected is int and isinstance(value, float) and value.is_integer():
            checked[name] = int(value)
            continue
        if expected is bool:
            ok = isinstance(value, bool)
        elif expected is float:
            ok = isinstance(value, (int, float)) and not isinstance(value, bool)
        elif expected is int:
            ok = isinstance(value, int) and not isinstance(value, bool)
        else:
            ok = isinstance(value, expected)
        if not ok:
            kind = _JSON_TYPES[expected]
            article = "an" if kind[0] in "aeiou" else "a"
            raise ValueError(f"{name} must be {article} {kind}, got {value!r}")
    return checked


def _input_schema(func: Any) -> dict[str, Any]:
    """JSON Schema for a tool's keyword arguments, built from its signature."""
    hints = typing.get_type_hints(func)
    properties: dict[str, Any] = {}
    required: list[str] = []
    for name, param in inspect.signature(func).parameters.items():
        prop: dict[str, Any] = {}
        if hints.get(name) in _JSON_TYPES:
            prop["type"] = _JSON_TYPES[hints[name]]
        prop.update(_ARGUMENT_LIMITS.get(name, {}))
        if param.default is inspect.Parameter.empty:
            required.append(name)
        else:
            prop["default"] = param.default
        properties[name] = prop
    schema: dict[str, Any] = {
        "type": "object",
        "properties": properties,
        "additionalProperties": False,
    }
    if required:
        schema["required"] = required
    return schema


class _RpcError(Exception):
    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code


def _error(req_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "error": {"code": code, "message": message}, "id": req_id}


class BatteryPhaseFieldMCPServer:
    """MCP server exposing solid-state battery dendrite phase-field simulation tools."""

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
        """Call the tool named ``method`` with ``params`` as keyword arguments."""
        if method not in TOOL_NAMES:
            raise ValueError(f"Unknown method: {method}")
        func = getattr(self, method)
        result = func(**_check_arguments(func, params))
        # NaN and Infinity are not JSON, and a client's parser would reject the
        # whole reply, so a result holding one is reported as a tool error.
        try:
            json.dumps(result, allow_nan=False)
        except ValueError:
            raise ValueError(
                f"{method} produced a non finite value (NaN or infinity); "
                "the inputs are outside the range the solver can represent"
            ) from None
        return result

    def list_tools(self) -> list[dict[str, Any]]:
        """MCP tool descriptors, with an input schema built from each signature."""
        tools = []
        for name in TOOL_NAMES:
            func = getattr(self, name)
            tools.append(
                {
                    "name": name,
                    "description": (func.__doc__ or "").strip(),
                    "inputSchema": _input_schema(func),
                }
            )
        return tools

    def _call_tool(self, params: dict[str, Any]) -> dict[str, Any]:
        """Run a tools/call request; tool failures come back as isError results."""
        try:
            output = self.dispatch(params["name"], params.get("arguments") or {})
        except Exception as err:  # noqa: BLE001 - reported to the client, not raised
            return {"content": [{"type": "text", "text": f"Error: {err}"}], "isError": True}
        return {
            "content": [{"type": "text", "text": json.dumps(output)}],
            "structuredContent": output,
            "isError": False,
        }

    def handle_request(self, req: Any) -> dict[str, Any] | None:
        """Answer one JSON-RPC message. Returns None for notifications."""
        if not isinstance(req, dict):
            return _error(None, -32600, "Invalid Request")
        req_id = req.get("id")
        is_notification = "id" not in req
        method = req.get("method")
        params = req.get("params")
        if params is None:
            params = {}
        if not isinstance(method, str) or not isinstance(params, dict):
            return None if is_notification else _error(req_id, -32600, "Invalid Request")

        try:
            if method == "initialize":
                requested = params.get("protocolVersion")
                version = (
                    requested if requested in SUPPORTED_PROTOCOL_VERSIONS else PROTOCOL_VERSION
                )
                result: Any = {
                    "protocolVersion": version,
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": SERVER_INFO,
                }
            elif method.startswith("notifications/"):
                return None
            elif method == "ping":
                result = {}
            elif method == "tools/list":
                result = {"tools": self.list_tools()}
            elif method == "tools/call":
                name = params.get("name")
                if name not in TOOL_NAMES:
                    raise _RpcError(-32602, f"Unknown tool: {name}")
                # Only a missing or null value means "no arguments"; an empty list,
                # 0, false or "" is a malformed request, not a call with defaults.
                arguments = params.get("arguments")
                if arguments is not None and not isinstance(arguments, dict):
                    raise _RpcError(-32602, "arguments must be an object")
                result = self._call_tool(params)
            elif method in TOOL_NAMES:
                result = self.dispatch(method, params)
            else:
                raise _RpcError(-32601, f"Method {method} not found")
        except _RpcError as err:
            return None if is_notification else _error(req_id, err.code, str(err))
        except Exception as err:  # noqa: BLE001 - one bad request must not stop the server
            return None if is_notification else _error(req_id, -32603, str(err))

        if is_notification:
            return None
        return {"jsonrpc": "2.0", "result": result, "id": req_id}

    def run_stdio(self) -> None:
        """Run the MCP stdio server: one JSON-RPC message per line."""
        # MCP messages are UTF-8. Reading bytes and decoding each line here means
        # an undecodable line is answered like any other bad line, instead of
        # ending the loop from inside a text mode stdin under a strict locale.
        stream = getattr(sys.stdin, "buffer", sys.stdin)
        for line in stream:
            if not line.strip():
                continue
            try:
                text = line.decode("utf-8") if isinstance(line, bytes) else line
                req = json.loads(text)
            except (ValueError, RecursionError):
                # Covers invalid JSON or UTF-8, integers longer than Python will
                # convert, and nesting too deep to parse. Only this line is lost.
                resp: dict[str, Any] | None = _error(None, -32700, "Parse error")
            else:
                resp = self.handle_request(req)
            if resp is not None:
                sys.stdout.write(json.dumps(resp) + "\n")
                sys.stdout.flush()


def main() -> None:
    server = BatteryPhaseFieldMCPServer()
    server.run_stdio()


if __name__ == "__main__":
    main()
