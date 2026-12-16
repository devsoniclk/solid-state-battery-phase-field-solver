import numpy as np

from battery_phase_field.electrostatics import ElectrostaticsCore
from battery_phase_field.models import ElectrolyteProperties, ElectrolyteType, MeshGrid


def test_conductivity_interpolation():
    grid = MeshGrid(nx=16, ny=16, dx=0.1, dy=0.1, lx=1.5, ly=1.5)
    el = ElectrolyteProperties.from_type(ElectrolyteType.GARNET_LLZO)
    ec = ElectrostaticsCore(grid, el)

    eta_metal = np.ones((16, 16))
    eta_se = np.zeros((16, 16))

    sig_metal = ec.compute_conductivity(eta_metal)
    sig_se = ec.compute_conductivity(eta_se)

    assert np.all(sig_metal > sig_se)
    assert np.allclose(sig_metal, 100.0)


def test_potential_solver_boundary_conditions():
    grid = MeshGrid(nx=16, ny=16, dx=0.1, dy=0.1, lx=1.5, ly=1.5)
    el = ElectrolyteProperties.from_type(ElectrolyteType.GARNET_LLZO)
    ec = ElectrostaticsCore(grid, el)

    eta = np.zeros((16, 16))
    eta[:3, :] = 1.0

    v_app = 0.050
    phi = ec.solve_potential(eta, v_applied=v_app, max_iter=200)

    assert np.allclose(phi[0, :], 0.0)
    assert np.allclose(phi[-1, :], v_app)
    assert np.all(phi >= -1e-6)
    assert np.all(phi <= v_app + 1e-6)


def test_butler_volmer_reaction():
    grid = MeshGrid(nx=16, ny=16, dx=0.1, dy=0.1, lx=1.5, ly=1.5)
    el = ElectrolyteProperties.from_type(ElectrolyteType.GARNET_LLZO)
    ec = ElectrostaticsCore(grid, el)

    eta = np.full((16, 16), 0.5)
    phi = np.full((16, 16), 0.05)
    sigma_h = np.zeros((16, 16))

    j_rxn, _eta_eff = ec.compute_butler_volmer_reaction(eta, phi, sigma_h)
    assert np.all(j_rxn > 0.0)

    sigma_h_compressive = np.full((16, 16), -100.0)
    j_rxn_stress, _ = ec.compute_butler_volmer_reaction(eta, phi, sigma_h_compressive)
    assert np.mean(j_rxn_stress) < np.mean(j_rxn)


def test_potential_solver_negative_voltage():
    grid = MeshGrid(nx=16, ny=16, dx=0.1, dy=0.1, lx=1.5, ly=1.5)
    el = ElectrolyteProperties.from_type(ElectrolyteType.GARNET_LLZO)
    ec = ElectrostaticsCore(grid, el)

    eta = np.zeros((16, 16))
    eta[:3, :] = 1.0

    v_app = -0.050
    phi = ec.solve_potential(eta, v_applied=v_app, max_iter=200)

    assert np.allclose(phi[0, :], 0.0)
    assert np.allclose(phi[-1, :], v_app)
    assert np.all(phi <= 1e-6)
    assert np.all(phi >= v_app - 1e-6)
    # The interior is a gradient between the plates, not pinned to v_app.
    middle = phi[8, 8]
    assert v_app < middle < 0.0
