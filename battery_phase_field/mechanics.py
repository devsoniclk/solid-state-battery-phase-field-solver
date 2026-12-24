"""Chemo-mechanical stress analysis: solid electrolyte mechanics and stack pressure.

Author: Lakshitha Dananjaya (devsoniclk)
Co-authored-by: OpenBot <335604065+openbotgit[bot]@users.noreply.github.com>
"""

from __future__ import annotations

import numpy as np

from battery_phase_field.constants import (
    POISSON_RATIO_LI,
    YIELD_STRENGTH_LI_MPA,
    YOUNGS_MODULUS_LI_GPA,
)
from battery_phase_field.models import ElectrolyteProperties, MeshGrid, StressTensor
from battery_phase_field.phase_field import PhaseFieldCore


class MechanicsCore:
    """Chemo-mechanical stress solver for solid-state battery electrolytes."""

    def __init__(self, mesh: MeshGrid, electrolyte: ElectrolyteProperties) -> None:
        self.mesh = mesh
        self.electrolyte = electrolyte
        self.dx = mesh.dx
        self.dy = mesh.dy

    def compute_elastic_properties(self, eta: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Interpolates Young's modulus E(eta) and Poisson's ratio nu(eta)."""
        h_eta = PhaseFieldCore.interpolation_h(eta)
        e_gpa = YOUNGS_MODULUS_LI_GPA * h_eta + self.electrolyte.youngs_modulus_gpa * (1.0 - h_eta)
        nu = POISSON_RATIO_LI * h_eta + self.electrolyte.poisson_ratio * (1.0 - h_eta)
        return e_gpa, nu

    def solve_stress_field(
        self,
        eta: np.ndarray,
        stack_pressure_mpa: float = 0.0,
    ) -> StressTensor:
        """Solves 2D plane-strain stress field under transformation eigenstrain and stack pressure."""
        e_gpa, nu = self.compute_elastic_properties(eta)

        beta_v = 1.0e-7
        eps_star = beta_v * eta

        grad_eta_x = np.zeros_like(eta)
        grad_eta_y = np.zeros_like(eta)

        grad_eta_x[:, 1:-1] = (eta[:, 2:] - eta[:, :-2]) / (2.0 * self.dx)
        grad_eta_x[:, 0] = (eta[:, 1] - eta[:, 0]) / self.dx
        grad_eta_x[:, -1] = (eta[:, -1] - eta[:, -2]) / self.dx

        grad_eta_y[1:-1, :] = (eta[2:, :] - eta[:-2, :]) / (2.0 * self.dy)
        grad_eta_y[0, :] = (eta[1, :] - eta[0, :]) / self.dy
        grad_eta_y[-1, :] = (eta[-1, :] - eta[-2, :]) / self.dy

        plane_strain_modulus_mpa = (e_gpa * 1000.0) / (1.0 - nu**2)

        sigma_xx = -plane_strain_modulus_mpa * eps_star * (1.0 + nu) - nu * stack_pressure_mpa
        sigma_yy = -plane_strain_modulus_mpa * eps_star * (1.0 + nu) - stack_pressure_mpa
        sigma_xy = 0.5 * plane_strain_modulus_mpa * (self.dx * np.abs(grad_eta_x * grad_eta_y))

        li_mask = eta > 0.8
        sigma_xx[li_mask] = np.clip(
            sigma_xx[li_mask],
            -YIELD_STRENGTH_LI_MPA * 5.0 - nu[li_mask] * stack_pressure_mpa,
            YIELD_STRENGTH_LI_MPA * 5.0,
        )
        sigma_yy[li_mask] = np.clip(
            sigma_yy[li_mask],
            -YIELD_STRENGTH_LI_MPA * 5.0 - stack_pressure_mpa,
            YIELD_STRENGTH_LI_MPA * 5.0,
        )

        sigma_h = 0.5 * (sigma_xx + sigma_yy)
        von_mises = np.sqrt(sigma_xx**2 - sigma_xx * sigma_yy + sigma_yy**2 + 3.0 * (sigma_xy**2))

        return StressTensor(
            sigma_xx=sigma_xx,
            sigma_yy=sigma_yy,
            sigma_xy=sigma_xy,
            sigma_h=sigma_h,
            von_mises=von_mises,
        )

    def compute_elastic_energy_density(self, stress: StressTensor, eta: np.ndarray) -> np.ndarray:
        """Computes elastic strain energy density in J/m^3.

        Plane strain (sigma_zz = nu (sigma_xx + sigma_yy)) gives
        w = (1 + nu) / (2 E) * (s_xx^2 + s_yy^2 + 2 s_xy^2 - nu (s_xx + s_yy)^2).
        """
        e_gpa, nu = self.compute_elastic_properties(eta)
        e_pa = e_gpa * 1e9

        s_xx = stress.sigma_xx * 1e6
        s_yy = stress.sigma_yy * 1e6
        s_xy = stress.sigma_xy * 1e6

        energy_density = (
            (1.0 + nu)
            / (2.0 * e_pa)
            * (s_xx**2 + s_yy**2 + 2.0 * (s_xy**2) - nu * (s_xx + s_yy) ** 2)
        )
        return np.maximum(energy_density, 0.0)
