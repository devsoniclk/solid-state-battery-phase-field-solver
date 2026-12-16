import argparse
import io
import json

import pytest

from battery_phase_field.cli import cmd_audit, cmd_simulate, cmd_suppress
from battery_phase_field.server import BatteryPhaseFieldMCPServer


def test_mcp_server_tools():
    srv = BatteryPhaseFieldMCPServer()

    res_props = srv.get_electrolyte_properties("Garnet_LLZO")
    assert res_props["youngs_modulus_gpa"] == 150.0

    res_sim = srv.simulate_dendrite_growth(
        "Garnet_LLZO", applied_voltage_mv=50.0, stack_pressure_mpa=5.0, steps=10
    )
    assert res_sim["status"] == "success"
    assert res_sim["steps_computed"] == 10

    res_sup = srv.evaluate_stack_pressure_suppression(
        "Garnet_LLZO", stack_pressure_mpa=5.0, steps=10
    )
    assert res_sup["status"] == "success"
    assert res_sup["is_suppressed"] is True


def test_cli_commands():
    sim_args = argparse.Namespace(
        electrolyte="Garnet_LLZO",
        stack_pressure=5.0,
        voltage=50.0,
        steps=10,
    )
    assert cmd_simulate(sim_args) == 0

    sup_args = argparse.Namespace(
        electrolyte="Garnet_LLZO",
        steps=10,
    )
    assert cmd_suppress(sup_args) == 0

    import os

    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    assert cmd_audit(argparse.Namespace(path=repo_root)) == 0


def test_mcp_server_dispatch(tmp_path, monkeypatch):
    import io
    import json
    import os

    srv = BatteryPhaseFieldMCPServer()
    res = srv.dispatch("get_electrolyte_properties", {"electrolyte_type": "Sulfide_LPS"})
    assert res["youngs_modulus_gpa"] == 25.0

    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    audit_res = srv.dispatch("audit_solver_integrity", {"target_path": repo_root})
    assert audit_res["passed"] is True

    # Test stdio JSON-RPC loop with valid and invalid requests
    reqs = (
        json.dumps(
            {"jsonrpc": "2.0", "method": "get_electrolyte_properties", "params": {}, "id": 1}
        )
        + "\n"
        + json.dumps({"jsonrpc": "2.0", "method": "nonexistent_tool", "params": {}, "id": 2})
        + "\n"
    )
    stdin_buf = io.StringIO(reqs)
    stdout_buf = io.StringIO()
    monkeypatch.setattr("sys.stdin", stdin_buf)
    monkeypatch.setattr("sys.stdout", stdout_buf)
    srv.run_stdio()

    lines = [json.loads(line) for line in stdout_buf.getvalue().strip().splitlines()]
    assert len(lines) == 2
    assert lines[0]["id"] == 1
    assert lines[0]["result"]["name"] == "Garnet LLZO"
    assert lines[1]["id"] == 2
    assert "error" in lines[1]

    # Verify audit failure path on empty directory without LICENSE
    assert cmd_audit(argparse.Namespace(path=str(tmp_path))) == 1


def test_mcp_server_rejects_unknown_electrolyte():
    srv = BatteryPhaseFieldMCPServer()
    for call in (
        lambda: srv.get_electrolyte_properties("LLZO"),
        lambda: srv.simulate_dendrite_growth("LLZO", steps=1),
        lambda: srv.evaluate_stack_pressure_suppression("LLZO", steps=1),
    ):
        with pytest.raises(ValueError, match="Unknown electrolyte_type"):
            call()


def test_mcp_server_rejects_zero_steps():
    srv = BatteryPhaseFieldMCPServer()
    with pytest.raises(ValueError, match="steps must be at least 1"):
        srv.simulate_dendrite_growth("Garnet_LLZO", steps=0)
    with pytest.raises(ValueError, match="steps must be at least 1"):
        srv.evaluate_stack_pressure_suppression("Garnet_LLZO", steps=0)


def test_mcp_server_keeps_running_after_a_bad_request(monkeypatch):
    srv = BatteryPhaseFieldMCPServer()

    def boom(**_params):
        raise ZeroDivisionError("division by zero")

    monkeypatch.setattr(srv, "get_electrolyte_properties", boom)
    lines = [
        json.dumps({"jsonrpc": "2.0", "method": "get_electrolyte_properties", "id": 1}),
        json.dumps({"jsonrpc": "2.0", "method": "nope", "id": 2}),
    ]
    out = io.StringIO()
    monkeypatch.setattr("sys.stdin", io.StringIO("\n".join(lines) + "\n"))
    monkeypatch.setattr("sys.stdout", out)
    srv.run_stdio()
    responses = [json.loads(line) for line in out.getvalue().splitlines()]
    assert [r["id"] for r in responses] == [1, 2]
    assert all("error" in r for r in responses)


@pytest.mark.parametrize("subcommand", ["simulate", "suppress"])
@pytest.mark.parametrize("steps", ["0", "-3", "abc"])
def test_cli_rejects_bad_steps(monkeypatch, capsys, subcommand, steps):
    from battery_phase_field.cli import main

    monkeypatch.setattr("sys.argv", ["battery-sim", subcommand, "--steps", steps])
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2
    assert "--steps" in capsys.readouterr().err
