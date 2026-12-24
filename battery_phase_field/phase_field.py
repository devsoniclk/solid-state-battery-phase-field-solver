"""Phase-field core calculations: double-well potential, interface kinetics, and Laplacian.

Author: Lakshitha Dananjaya (devsoniclk)
Co-authored-by: OpenBot <335604065+openbotgit[bot]@users.noreply.github.com>
"""

from __future__ import annotations

import numpy as np

from battery_phase_field.constants import DOUBLE_WELL_HEIGHT_W, GRADIENT_COEFF_KAPPA
from battery_phase_field.models import MeshGrid


class PhaseFieldCore:
    """Core diffuse interface operations for lithium dendrite electrodeposition."""

    def __init__(
        self,
        mesh: MeshGrid,
        w_barrier: float = DOUBLE_WELL_HEIGHT_W,
        kappa: float = GRADIENT_COEFF_KAPPA,
    ) -> None:
        self.mesh = mesh
        self.w_barrier = w_barrier
        self.kappa = kappa
        self.dx = mesh.dx
        self.dy = mesh.dy

    @staticmethod
    def interpolation_h(eta: np.ndarray) -> np.ndarray:
        """Smooth interpolation polynomial h(eta) = eta^3 * (6*eta^2 - 15*eta + 10)."""
        c = np.clip(eta, 0.0, 1.0)
        return c**3 * (6.0 * c**2 - 15.0 * c + 10.0)

    @staticmethod
    def d_interpolation_h(eta: np.ndarray) -> np.ndarray:
        """Derivative of interpolation polynomial h'(eta) = 30 * eta^2 * (1 - eta)^2."""
        c = np.clip(eta, 0.0, 1.0)
        return 30.0 * (c**2) * ((1.0 - c) ** 2)

    @staticmethod
    def reaction_localization_g(eta: np.ndarray) -> np.ndarray:
        """Localizes interfacial electrochemical reactions: g(eta) = 4 * eta * (1 - eta)."""
        c = np.clip(eta, 0.0, 1.0)
        return 4.0 * c * (1.0 - c)

    def double_well_energy(self, eta: np.ndarray) -> np.ndarray:
        """Double-well potential density: f_0(eta) = W * eta^2 * (1 - eta)^2."""
        return self.w_barrier * (eta**2) * ((1.0 - eta) ** 2)

    def d_double_well(self, eta: np.ndarray) -> np.ndarray:
        """Derivative of double-well potential: df_0/deta = 2 * W * eta * (1 - eta) * (1 - 2*eta)."""
        return 2.0 * self.w_barrier * eta * (1.0 - eta) * (1.0 - 2.0 * eta)

    def laplacian(self, field_arr: np.ndarray) -> np.ndarray:
        """Computes 2D Laplacian using 5-point finite difference with Neumann boundary conditions.

        Zero flux is imposed with mirror ghost nodes (f[-1] = f[1]), so the stencil also
        holds on the boundary rows and columns and the operator conserves the field.
        """
        padded = np.pad(field_arr, 1, mode="reflect")
        centre = padded[1:-1, 1:-1]
        return (padded[1:-1, 2:] - 2.0 * centre + padded[1:-1, :-2]) / self.dx**2 + (
            padded[2:, 1:-1] - 2.0 * centre + padded[:-2, 1:-1]
        ) / self.dy**2

    def variational_chemical_derivative(self, eta: np.ndarray) -> np.ndarray:
        """Computes delta F_chem / delta eta = df_0/deta - kappa * laplacian(eta)."""
        return self.d_double_well(eta) - self.kappa * self.laplacian(eta)

    def total_chemical_free_energy(self, eta: np.ndarray) -> float:
        """Calculates integrated chemical free energy over the spatial domain."""
        f_local = self.double_well_energy(eta)

        grad_x = np.zeros_like(eta)
        grad_y = np.zeros_like(eta)
        grad_x[:, 1:-1] = (eta[:, 2:] - eta[:, :-2]) / (2.0 * self.dx)
        grad_y[1:-1, :] = (eta[2:, :] - eta[:-2, :]) / (2.0 * self.dy)

        f_grad = 0.5 * self.kappa * (grad_x**2 + grad_y**2)
        return float(np.sum(f_local + f_grad) * self.dx * self.dy)
