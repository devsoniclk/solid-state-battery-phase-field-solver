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
