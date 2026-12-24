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


def test_time_step_respects_the_finer_grid_spacing():
    # dy is about eight times finer than dx here; the explicit diffusion limit is set by
    # both spacings, not by dx alone.
    from battery_phase_field.constants import GRADIENT_COEFF_KAPPA, MOBILITY_L_ETA

    cfg = SimulationConfig(nx=64, ny=256, lx_um=2.0, ly_um=1.0, cfl_safety_factor=0.25)
    sim = DendritePhaseFieldSimulator(cfg)
    dx, dy = sim.mesh.dx, sim.mesh.dy
    limit = 1.0 / (2.0 * MOBILITY_L_ETA * GRADIENT_COEFF_KAPPA * (1.0 / dx**2 + 1.0 / dy**2))
    assert sim.dt <= 0.25 * limit * (1.0 + 1e-12)


def test_unforced_run_on_a_stretched_grid_stays_smooth():
    # Above the stability limit the explicit update grows a checkerboard; within it
    # the field stays smooth.
    cfg = SimulationConfig(nx=64, ny=256, lx_um=2.0, ly_um=1.0, applied_voltage_v=0.0)
    sim = DendritePhaseFieldSimulator(cfg)
    for _ in range(30):
        sim.step()
    second_diff_y = sim.eta[2:] - 2.0 * sim.eta[1:-1] + sim.eta[:-2]
    assert np.max(np.abs(second_diff_y)) < 1.0


def test_largest_allowed_safety_factor_stays_stable():
    # A safety factor of 1 puts dt right at the explicit limit on this grid
    # (below the 5e-5 s cap), and the unforced field must stay smooth.
    cfg = SimulationConfig(
        nx=128, ny=128, lx_um=1.0, ly_um=1.0, applied_voltage_v=0.0, cfl_safety_factor=1.0
    )
    sim = DendritePhaseFieldSimulator(cfg)
    assert sim.dt < 5.0e-5
    for _ in range(40):
        sim.step()
    second_diff_x = sim.eta[:, 2:] - 2.0 * sim.eta[:, 1:-1] + sim.eta[:, :-2]
    assert np.max(np.abs(second_diff_x)) < 1.0
