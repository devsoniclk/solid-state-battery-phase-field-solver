"""Electrostatic potential field solver and Butler-Volmer electrochemical kinetics.

Author: Lakshitha Dananjaya (devsoniclk)
Co-authored-by: OpenBot <335604065+openbotgit[bot]@users.noreply.github.com>
"""

from __future__ import annotations

import numpy as np

from battery_phase_field.constants import (
    CHARGE_TRANSFER_ALPHA,
    EXCHANGE_CURRENT_J0,
    FARADAY_CONSTANT,
    GAS_CONSTANT,
    MOLAR_VOLUME_LI,
    OMEGA_STRESS_FACTOR,
)
from battery_phase_field.models import ElectrolyteProperties, MeshGrid
from battery_phase_field.phase_field import PhaseFieldCore


class ElectrostaticsCore:
    """Solves current conservation and interfacial Faradaic reaction rates."""

    def __init__(
        self,
        mesh: MeshGrid,
        electrolyte: ElectrolyteProperties,
        j0: float = EXCHANGE_CURRENT_J0,
        alpha: float = CHARGE_TRANSFER_ALPHA,
        temperature_k: float = 298.15,
    ) -> None:
        self.mesh = mesh
        self.electrolyte = electrolyte
        self.j0 = j0
        self.alpha = alpha
        self.temperature_k = temperature_k
        self.rt_over_f = (GAS_CONSTANT * temperature_k) / FARADAY_CONSTANT

    def compute_conductivity(self, eta: np.ndarray) -> np.ndarray:
        """Computes effective electrical and ionic conductivity field sigma(eta)."""
        h_eta = PhaseFieldCore.interpolation_h(eta)
        sigma_li = 100.0
        sigma_se = min(
            max(25.0 * (self.electrolyte.ionic_conductivity_s_per_m / 1.0e-3), 15.0), 50.0
        )
        return sigma_li * h_eta + sigma_se * (1.0 - h_eta)

    def solve_potential(
        self,
        eta: np.ndarray,
        v_applied: float,
        phi_init: np.ndarray | None = None,
        max_iter: int = 500,
        tol: float = 1e-5,
    ) -> np.ndarray:
        """Solves Poisson equation div(sigma * grad(phi)) = 0 using Successive Over-Relaxation."""
        nx, ny = self.mesh.nx, self.mesh.ny
        dx, dy = self.mesh.dx, self.mesh.dy
        dx2 = dx**2
        dy2 = dy**2

        sigma = self.compute_conductivity(eta)

        if phi_init is not None:
            phi = phi_init.copy()
        else:
            phi = np.linspace(0.0, v_applied, ny)[:, np.newaxis] * np.ones((ny, nx))

        phi[0, :] = 0.0
        phi[-1, :] = v_applied

        omega = 1.0
        # The solution stays between the two boundary values, whichever sign v_applied has.
        phi_lo, phi_hi = min(0.0, v_applied), max(0.0, v_applied)

        for _ in range(max_iter):
            phi_old = phi.copy()

            sig_e = 0.5 * (sigma[1:-1, 2:] + sigma[1:-1, 1:-1])
            sig_w = 0.5 * (sigma[1:-1, 1:-1] + sigma[1:-1, :-2])
            sig_n = 0.5 * (sigma[2:, 1:-1] + sigma[1:-1, 1:-1])
            sig_s = 0.5 * (sigma[1:-1, 1:-1] + sigma[:-2, 1:-1])

            denom = (sig_e + sig_w) / dx2 + (sig_n + sig_s) / dy2
            num = (sig_e * phi[1:-1, 2:] + sig_w * phi[1:-1, :-2]) / dx2 + (
                sig_n * phi[2:, 1:-1] + sig_s * phi[:-2, 1:-1]
            ) / dy2

            phi_new = num / denom
            phi[1:-1, 1:-1] = np.clip(
                (1.0 - omega) * phi[1:-1, 1:-1] + omega * phi_new, phi_lo, phi_hi
            )

            phi[:, 0] = phi[:, 1]
            phi[:, -1] = phi[:, -2]

            diff = np.max(np.abs(phi - phi_old))
            if diff < tol:
                break

        return phi

    def compute_butler_volmer_reaction(
        self,
        eta: np.ndarray,
        phi: np.ndarray,
        sigma_h_mpa: np.ndarray,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Calculates Butler-Volmer reaction rate with Monro-Newman stress overpotential coupling."""
        g_eta = PhaseFieldCore.reaction_localization_g(eta)

        eta_act = -phi
        stress_pa = sigma_h_mpa * 1e6
        delta_mu_stress = (MOLAR_VOLUME_LI * stress_pa * OMEGA_STRESS_FACTOR) / FARADAY_CONSTANT
        eta_eff = eta_act - delta_mu_stress

        theta = np.clip(eta_eff / self.rt_over_f, -25.0, 25.0)

        cathodic = np.exp(-self.alpha * theta)
        anodic = np.exp((1.0 - self.alpha) * theta)
        reaction_flux = self.j0 * g_eta * (cathodic - anodic)

        return reaction_flux, eta_eff
