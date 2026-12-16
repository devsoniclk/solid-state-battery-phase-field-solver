import argparse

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
