"""Tests for constants and data models."""

import pytest

from battery_phase_field.constants import (
    CRITICAL_STACK_PRESSURE_MPA,
    FARADAY_CONSTANT,
    GAS_CONSTANT,
    YOUNGS_MODULUS_LLZO_GPA,
    YOUNGS_MODULUS_SULFIDE_GPA,
)
from battery_phase_field.models import (
    ElectrolyteProperties,
    ElectrolyteType,
    MeshGrid,
    SimulationConfig,
)


def test_fundamental_constants():
    assert abs(FARADAY_CONSTANT - 96485.33) < 1.0
    assert abs(GAS_CONSTANT - 8.314) < 0.01
    assert YOUNGS_MODULUS_LLZO_GPA > YOUNGS_MODULUS_SULFIDE_GPA
    assert CRITICAL_STACK_PRESSURE_MPA == 5.0


def test_electrolyte_properties():
    llzo = ElectrolyteProperties.from_type(ElectrolyteType.GARNET_LLZO)
    assert llzo.youngs_modulus_gpa == 150.0
    assert llzo.poisson_ratio == 0.25

    lps = ElectrolyteProperties.from_type(ElectrolyteType.SULFIDE_LPS)
    assert lps.youngs_modulus_gpa == 25.0
    assert lps.poisson_ratio == 0.30

    peo = ElectrolyteProperties.from_type(ElectrolyteType.POLYMER_PEO)
    assert peo.youngs_modulus_gpa == 0.5


def test_mesh_grid_initialization():
    grid = MeshGrid(nx=16, ny=16, dx=0.1, dy=0.1, lx=1.5, ly=1.5)
    assert grid.X.shape == (16, 16)
    assert grid.Y.shape == (16, 16)
    assert grid.x[0] == 0.0
    assert grid.x[-1] == 1.5


def test_simulation_config_defaults():
    cfg = SimulationConfig()
    assert cfg.nx == 64
    assert cfg.ny == 64
    assert cfg.applied_voltage_v == 0.050
    assert cfg.electrolyte_type == ElectrolyteType.GARNET_LLZO


@pytest.mark.parametrize(
    "kwargs",
    [
        {"nx": 1},
        {"nx": 2},
        {"ny": 5},
        {"lx_um": 0.0},
        {"ly_um": -1.0},
        {"lx_um": float("nan")},
        {"temperature_k": 0.0},
        {"temperature_k": float("inf")},
        {"lx_um": float("inf")},
        {"applied_voltage_v": float("nan")},
        {"applied_voltage_v": float("inf")},
        {"stack_pressure_mpa": float("nan")},
        {"stack_pressure_mpa": -5.0},
        {"cfl_safety_factor": 0.0},
        {"cfl_safety_factor": 1.5},
        {"cfl_safety_factor": float("nan")},
        {"total_steps": -1},
        {"save_interval": 0},
    ],
)
def test_simulation_config_rejects_bad_values(kwargs):
    with pytest.raises(ValueError):
        SimulationConfig(**kwargs)


def test_smallest_allowed_grid_runs():
    from battery_phase_field.simulator import DendritePhaseFieldSimulator

    sim = DendritePhaseFieldSimulator(SimulationConfig(nx=3, ny=6, total_steps=2))
    assert len(sim.run()) >= 1


@pytest.mark.parametrize("name", ["Sulfide_LPZ", "LLZO", ""])
def test_unknown_electrolyte_names_are_rejected(name):
    # A misspelt name used to fall through to the Polymer PEO preset, so the
    # run silently simulated another material.
    with pytest.raises(ValueError, match="ElectrolyteType"):
        ElectrolyteProperties.from_type(name)
    with pytest.raises(ValueError, match="ElectrolyteType"):
        SimulationConfig(electrolyte_type=name)


def test_simulation_config_accepts_an_electrolyte_name():
    cfg = SimulationConfig(electrolyte_type="Sulfide_LPS")
    assert cfg.electrolyte_type is ElectrolyteType.SULFIDE_LPS
    assert ElectrolyteProperties.from_type("Sulfide_LPS").youngs_modulus_gpa == 25.0
