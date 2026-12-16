import numpy as np

from battery_phase_field.models import ElectrolyteType, SimulationConfig
from battery_phase_field.simulator import DendritePhaseFieldSimulator


def test_simulator_initialization():
    cfg = SimulationConfig(nx=32, ny=32, lx_um=1.0, ly_um=1.0)
    sim = DendritePhaseFieldSimulator(cfg)

    assert sim.eta.shape == (32, 32)
    assert np.all(sim.eta >= 0.0)
    assert np.all(sim.eta <= 1.0)
    assert sim.dt > 0.0

    tip_initial = sim.get_tip_height_um(sim.eta)
    assert tip_initial > 0.0


def test_simulation_step_advancement():
    cfg = SimulationConfig(nx=32, ny=32, total_steps=5, cfl_safety_factor=0.2)
    sim = DendritePhaseFieldSimulator(cfg)

    s1 = sim.step()
    assert s1.step == 1
    assert s1.time_s > 0.0
    assert len(sim.telemetry_history) == 1

    traj = sim.run(steps=4)
    assert len(traj) == 4
    assert sim.step_idx == 5


def test_energy_dissipation_unforced():
    cfg = SimulationConfig(nx=24, ny=24, applied_voltage_v=0.0, stack_pressure_mpa=0.0)
    sim = DendritePhaseFieldSimulator(cfg)
    e0 = sim.prev_free_energy

    for _ in range(5):
        sim.step()
    e_final = sim.telemetry_history[-1].free_energy_j
    assert e_final <= e0 + 1e-4


def test_multiple_electrolytes():
    for el_type in [
        ElectrolyteType.GARNET_LLZO,
        ElectrolyteType.SULFIDE_LPS,
        ElectrolyteType.POLYMER_PEO,
    ]:
        cfg = SimulationConfig(nx=24, ny=24, electrolyte_type=el_type, total_steps=3)
        sim = DendritePhaseFieldSimulator(cfg)
        traj = sim.run()
        assert len(traj) == 3
        assert traj[-1].tip_height_um > 0.0
