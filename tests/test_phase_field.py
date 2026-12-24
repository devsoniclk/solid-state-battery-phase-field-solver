import numpy as np

from battery_phase_field.models import MeshGrid
from battery_phase_field.phase_field import PhaseFieldCore


def test_interpolation_properties():
    eta_zeros = np.zeros((5, 5))
    eta_ones = np.ones((5, 5))
    eta_mid = np.full((5, 5), 0.5)

    assert np.allclose(PhaseFieldCore.interpolation_h(eta_zeros), 0.0)
    assert np.allclose(PhaseFieldCore.interpolation_h(eta_ones), 1.0)
    assert np.allclose(PhaseFieldCore.interpolation_h(eta_mid), 0.5)

    assert np.allclose(PhaseFieldCore.d_interpolation_h(eta_zeros), 0.0)
    assert np.allclose(PhaseFieldCore.d_interpolation_h(eta_ones), 0.0)
    assert np.all(PhaseFieldCore.d_interpolation_h(eta_mid) > 0.0)

    assert np.allclose(PhaseFieldCore.reaction_localization_g(eta_zeros), 0.0)
    assert np.allclose(PhaseFieldCore.reaction_localization_g(eta_ones), 0.0)
    assert np.allclose(PhaseFieldCore.reaction_localization_g(eta_mid), 1.0)


def test_double_well_potential():
    grid = MeshGrid(nx=10, ny=10, dx=0.1, dy=0.1, lx=1.0, ly=1.0)
    pf = PhaseFieldCore(grid, w_barrier=1e6)

    assert np.allclose(pf.double_well_energy(np.zeros((10, 10))), 0.0)
    assert np.allclose(pf.double_well_energy(np.ones((10, 10))), 0.0)
    e_mid = pf.double_well_energy(np.full((10, 10), 0.5))
    assert np.allclose(e_mid, 1e6 * 0.0625)

    assert np.allclose(pf.d_double_well(np.zeros((10, 10))), 0.0)
    assert np.allclose(pf.d_double_well(np.ones((10, 10))), 0.0)
    assert np.allclose(pf.d_double_well(np.full((10, 10), 0.5)), 0.0)


def test_laplacian_accuracy():
    grid = MeshGrid(nx=21, ny=21, dx=0.05, dy=0.05, lx=1.0, ly=1.0)
    pf = PhaseFieldCore(grid)

    f = grid.X**2 + grid.Y**2
    lap = pf.laplacian(f)
    assert np.allclose(lap[3:-3, 3:-3], 4.0, atol=1e-3)


def test_laplacian_neumann_boundary_conserves_field():
    # With zero flux on every side, the trapezoid-weighted sum of the Laplacian
    # must vanish, so pure diffusion neither creates nor destroys the field.
    grid = MeshGrid(nx=12, ny=9, dx=0.1, dy=0.2, lx=1.1, ly=1.6)
    pf = PhaseFieldCore(grid)
    rng = np.random.default_rng(0)
    f = rng.random((9, 12))

    wx = np.ones(12)
    wx[[0, -1]] = 0.5
    wy = np.ones(9)
    wy[[0, -1]] = 0.5
    total = np.sum(np.outer(wy, wx) * pf.laplacian(f))
    assert abs(total) < 1e-9


def test_laplacian_relaxes_a_ramp_at_the_walls():
    # A linear ramp has a nonzero flux through the side walls, so a zero-flux
    # Laplacian must not treat it as a steady state.
    grid = MeshGrid(nx=11, ny=5, dx=0.1, dy=0.1, lx=1.0, ly=0.4)
    pf = PhaseFieldCore(grid)
    ramp = np.tile(np.arange(11, dtype=float), (5, 1))
    lap = pf.laplacian(ramp)
    assert np.allclose(lap[:, 1:-1], 0.0)
    assert np.all(lap[:, 0] > 0.0)
    assert np.all(lap[:, -1] < 0.0)
