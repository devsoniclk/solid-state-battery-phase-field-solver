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


@pytest.mark.parametrize(
    "flag,value",
    [
        ("--stack-pressure", "-5"),
        ("--stack-pressure", "nan"),
        ("--voltage", "nan"),
        ("--voltage", "inf"),
    ],
)
def test_cli_simulate_rejects_nonphysical_inputs(monkeypatch, capsys, flag, value):
    from battery_phase_field.cli import main

    monkeypatch.setattr("sys.argv", ["battery-sim", "simulate", flag, value, "--steps", "1"])
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2
    assert flag in capsys.readouterr().err


def test_mcp_tool_call_rejects_nan_stack_pressure():
    # Python's json module reads NaN, so the server must refuse it rather than
    # run the solver and answer with a NaN free energy.
    srv = BatteryPhaseFieldMCPServer()
    line = (
        '{"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": '
        '"simulate_dendrite_growth", "arguments": {"stack_pressure_mpa": NaN, "steps": 1}}}'
    )
    resp = srv.handle_request(json.loads(line))
    assert resp["result"]["isError"] is True
    assert "stack_pressure_mpa" in resp["result"]["content"][0]["text"]


def _run_lines(monkeypatch, messages):
    srv = BatteryPhaseFieldMCPServer()
    out = io.StringIO()
    text = "".join((m if isinstance(m, str) else json.dumps(m)) + "\n" for m in messages)
    monkeypatch.setattr("sys.stdin", io.StringIO(text))
    monkeypatch.setattr("sys.stdout", out)
    srv.run_stdio()
    return [json.loads(line) for line in out.getvalue().splitlines()]


def test_mcp_handshake_and_tools_list(monkeypatch):
    responses = _run_lines(
        monkeypatch,
        [
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {"protocolVersion": "2025-03-26", "capabilities": {}},
            },
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "ping"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/list"},
        ],
    )
    # The notification gets no reply.
    assert [r["id"] for r in responses] == [1, 2, 3]
    init = responses[0]["result"]
    assert init["protocolVersion"] == "2025-03-26"
    assert "tools" in init["capabilities"]
    assert responses[1]["result"] == {}
    tools = {t["name"]: t for t in responses[2]["result"]["tools"]}
    assert set(tools) == {
        "simulate_dendrite_growth",
        "evaluate_stack_pressure_suppression",
        "get_electrolyte_properties",
        "audit_solver_integrity",
    }
    schema = tools["simulate_dendrite_growth"]["inputSchema"]
    assert schema["type"] == "object"
    assert schema["properties"]["steps"] == {
        "type": "integer",
        "minimum": 1,
        "maximum": 10_000,
        "default": 60,
    }
    assert schema["properties"]["applied_voltage_mv"]["type"] == "number"


def test_mcp_initialize_falls_back_to_latest_version(monkeypatch):
    (resp,) = _run_lines(
        monkeypatch,
        [
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {"protocolVersion": "1999"},
            }
        ],
    )
    assert resp["result"]["protocolVersion"] == "2025-06-18"


def test_mcp_tools_call(monkeypatch):
    ok, failed, unknown, bad_args = _run_lines(
        monkeypatch,
        [
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {
                    "name": "get_electrolyte_properties",
                    "arguments": {"electrolyte_type": "Sulfide_LPS"},
                },
            },
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {
                    "name": "get_electrolyte_properties",
                    "arguments": {"electrolyte_type": "LLZO"},
                },
            },
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "nope"}},
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {"name": "get_electrolyte_properties", "arguments": [1]},
            },
        ],
    )
    assert ok["result"]["isError"] is False
    assert ok["result"]["structuredContent"]["youngs_modulus_gpa"] == 25.0
    assert json.loads(ok["result"]["content"][0]["text"]) == ok["result"]["structuredContent"]
    # A tool failure is a result the model can read, not a protocol error.
    assert failed["result"]["isError"] is True
    assert "Unknown electrolyte_type" in failed["result"]["content"][0]["text"]
    assert unknown["error"]["code"] == -32602
    assert bad_args["error"]["code"] == -32602


def test_mcp_protocol_errors(monkeypatch):
    parse, invalid, missing = _run_lines(
        monkeypatch,
        [
            "{not json",
            [1, 2],
            {"jsonrpc": "2.0", "id": 9, "method": "resources/list"},
        ],
    )
    assert parse["error"]["code"] == -32700
    assert invalid["error"]["code"] == -32600
    assert missing["id"] == 9
    assert missing["error"]["code"] == -32601


def _tool_call(srv, name, arguments):
    resp = srv.handle_request(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        }
    )
    return resp["result"]


@pytest.mark.parametrize(
    "name,arguments,field",
    [
        ("simulate_dendrite_growth", {"steps": True}, "steps"),
        ("simulate_dendrite_growth", {"steps": 2.5}, "steps"),
        ("simulate_dendrite_growth", {"steps": "3"}, "steps"),
        ("simulate_dendrite_growth", {"stack_pressure_mpa": "5", "steps": 1}, "stack_pressure_mpa"),
        (
            "simulate_dendrite_growth",
            {"applied_voltage_mv": True, "steps": 1},
            "applied_voltage_mv",
        ),
        ("evaluate_stack_pressure_suppression", {"steps": False}, "steps"),
        ("get_electrolyte_properties", {"electrolyte_type": 5}, "electrolyte_type"),
        ("audit_solver_integrity", {"target_path": 5}, "target_path"),
    ],
)
def test_mcp_tool_call_rejects_arguments_of_the_wrong_type(name, arguments, field):
    result = _tool_call(BatteryPhaseFieldMCPServer(), name, arguments)
    assert result["isError"] is True
    assert f"Error: {field} must be" in result["content"][0]["text"]


def test_mcp_tool_call_accepts_whole_number_floats_for_integers():
    # JSON does not tell 2 from 2.0, and JSON Schema counts both as integers.
    result = _tool_call(BatteryPhaseFieldMCPServer(), "simulate_dendrite_growth", {"steps": 2.0})
    assert result["isError"] is False
    assert result["structuredContent"]["steps_computed"] == 2


@pytest.mark.parametrize(
    "name", ["simulate_dendrite_growth", "evaluate_stack_pressure_suppression"]
)
def test_mcp_tool_call_rejects_more_steps_than_the_limit(monkeypatch, name):
    # A huge count would keep the single threaded server busy for days, so the
    # check has to come before any solver work starts.
    def solver_must_not_run(*_args, **_kwargs):
        raise AssertionError("solver started")

    monkeypatch.setattr(
        "battery_phase_field.server.DendritePhaseFieldSimulator", solver_must_not_run
    )
    monkeypatch.setattr(
        "battery_phase_field.server.StackPressureAnalyzer.evaluate_suppression",
        solver_must_not_run,
    )
    result = _tool_call(BatteryPhaseFieldMCPServer(), name, {"steps": 10**9})
    assert result["isError"] is True
    assert "steps must be at most 10000" in result["content"][0]["text"]


@pytest.mark.filterwarnings("ignore:overflow:RuntimeWarning", "ignore:invalid:RuntimeWarning")
def test_mcp_reply_stays_valid_json_when_the_solver_overflows(monkeypatch):
    # A finite but absurd stack pressure overflows the elastic energy to NaN.
    # The reply must still be strict JSON, with the failure reported as a tool error.
    arguments = {"stack_pressure_mpa": 1e200, "steps": 1}
    tools_call, direct = _run_lines(
        monkeypatch,
        [
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": "simulate_dendrite_growth", "arguments": arguments},
            },
            {"jsonrpc": "2.0", "id": 2, "method": "simulate_dendrite_growth", "params": arguments},
        ],
    )
    for reply in (tools_call, direct):
        json.dumps(reply, allow_nan=False)
    assert tools_call["result"]["isError"] is True
    assert "non finite value" in tools_call["result"]["content"][0]["text"]
    assert "non finite value" in direct["error"]["message"]


def test_cli_audit_names_a_missing_path(tmp_path, capsys):
    missing = tmp_path / "no_such_repo"
    assert cmd_audit(argparse.Namespace(path=str(missing))) == 1
    out = capsys.readouterr().out
    assert "does not exist" in out
    assert "LICENSE" not in out


def test_mcp_initialize_reports_the_package_version(monkeypatch):
    # Reload the server with a different package version to show that the
    # handshake follows __version__ instead of a copy of it.
    import importlib

    import battery_phase_field
    import battery_phase_field.server as server_module

    monkeypatch.setattr(battery_phase_field, "__version__", "9.8.7")
    try:
        reloaded = importlib.reload(server_module)
        reply = reloaded.BatteryPhaseFieldMCPServer().handle_request(
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}
        )
        assert reply["result"]["serverInfo"]["version"] == "9.8.7"
    finally:
        monkeypatch.undo()
        importlib.reload(server_module)
    assert server_module.SERVER_INFO["version"] == battery_phase_field.__version__


@pytest.mark.parametrize(
    "bad_line",
    [
        b"\xff\xfe not utf-8",
        b"[" * 100_000,
        b'{"jsonrpc": "2.0", "method": "ping", "id": ' + b"1" * 5000 + b"}",
    ],
    ids=["invalid-utf-8", "deeply-nested", "huge-integer"],
)
def test_mcp_stdio_survives_a_line_it_cannot_parse(monkeypatch, bad_line):
    # A strict UTF-8 text stdin, as under a typical UTF-8 locale, so an invalid
    # byte would raise while reading the line rather than while parsing it.
    stdin = io.TextIOWrapper(
        io.BytesIO(bad_line + b'\n{"jsonrpc": "2.0", "method": "ping", "id": 2}\n'),
        encoding="utf-8",
        errors="strict",
    )
    out = io.StringIO()
    monkeypatch.setattr("sys.stdin", stdin)
    monkeypatch.setattr("sys.stdout", out)
    BatteryPhaseFieldMCPServer().run_stdio()
    responses = [json.loads(line) for line in out.getvalue().splitlines()]
    assert responses == [
        {"jsonrpc": "2.0", "error": {"code": -32700, "message": "Parse error"}, "id": None},
        {"jsonrpc": "2.0", "result": {}, "id": 2},
    ]


@pytest.mark.parametrize("arguments", [[], 0, False, ""])
def test_mcp_tool_call_rejects_empty_non_object_arguments(arguments):
    # These used to count as "no arguments" and ran the tool with its defaults.
    resp = BatteryPhaseFieldMCPServer().handle_request(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "get_electrolyte_properties", "arguments": arguments},
        }
    )
    assert resp["error"] == {"code": -32602, "message": "arguments must be an object"}


@pytest.mark.parametrize("params", [{}, {"arguments": None}])
def test_mcp_tool_call_without_arguments_uses_the_defaults(params):
    resp = BatteryPhaseFieldMCPServer().handle_request(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "get_electrolyte_properties", **params},
        }
    )
    assert resp["result"]["isError"] is False
    assert resp["result"]["structuredContent"]["name"] == "Garnet LLZO"
