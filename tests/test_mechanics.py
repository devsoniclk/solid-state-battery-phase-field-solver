import numpy as np

from battery_phase_field.mechanics import MechanicsCore
from battery_phase_field.models import ElectrolyteProperties, ElectrolyteType, MeshGrid


def test_elastic_property_interpolation():
    grid = MeshGrid(nx=16, ny=16, dx=0.1, dy=0.1, lx=1.5, ly=1.5)
    el = ElectrolyteProperties.from_type(ElectrolyteType.GARNET_LLZO)
    mc = MechanicsCore(grid, el)

    eta_0 = np.zeros((16, 16))
    eta_1 = np.ones((16, 16))

    e_0, nu_0 = mc.compute_elastic_properties(eta_0)
    e_1, nu_1 = mc.compute_elastic_properties(eta_1)

    assert np.allclose(e_0, 150.0)
    assert np.allclose(e_1, 7.8)
    assert np.allclose(nu_0, 0.25)
    assert np.allclose(nu_1, 0.38)


def test_stress_tensor_under_stack_pressure():
    grid = MeshGrid(nx=16, ny=16, dx=0.1, dy=0.1, lx=1.5, ly=1.5)
    el = ElectrolyteProperties.from_type(ElectrolyteType.GARNET_LLZO)
    mc = MechanicsCore(grid, el)

    eta = np.zeros((16, 16))
    eta[:4, :] = 1.0

    stress_0 = mc.solve_stress_field(eta, stack_pressure_mpa=0.0)
    stress_5 = mc.solve_stress_field(eta, stack_pressure_mpa=5.0)

    assert np.all(stress_5.sigma_yy <= stress_0.sigma_yy)
    assert np.all(stress_5.sigma_h <= stress_0.sigma_h)
    assert np.all(stress_0.von_mises >= 0.0)
