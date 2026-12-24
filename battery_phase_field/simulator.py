"""Coupled multi-physics simulation engine for solid-state battery dendrite growth.

Author: Lakshitha Dananjaya (devsoniclk)
Co-authored-by: OpenBot <335604065+openbotgit[bot]@users.noreply.github.com>
"""

from __future__ import annotations

import numpy as np

from battery_phase_field.constants import (
    DOUBLE_WELL_HEIGHT_W,
    GRADIENT_COEFF_KAPPA,
    MOBILITY_L_ETA,
    REACTION_MOBILITY_LR,
)
from battery_phase_field.electrostatics import ElectrostaticsCore
from battery_phase_field.mechanics import MechanicsCore
from battery_phase_field.models import (
    DendriteState,
    ElectrolyteProperties,
    MeshGrid,
    SimulationConfig,
    SolverTelemetry,
    StressTensor,
)
from battery_phase_field.phase_field import PhaseFieldCore


class DendritePhaseFieldSimulator:
    """Coupled non-linear electrochemical phase-field and chemo-mechanical simulator."""

    def __init__(self, config: SimulationConfig) -> None:
        self.config = config
        self.mesh = MeshGrid(
            nx=config.nx,
            ny=config.ny,
            dx=(config.lx_um * 1e-6) / (config.nx - 1),
            dy=(config.ly_um * 1e-6) / (config.ny - 1),
            lx=config.lx_um * 1e-6,
            ly=config.ly_um * 1e-6,
        )
        self.electrolyte = ElectrolyteProperties.from_type(config.electrolyte_type)
        self.pf_core = PhaseFieldCore(
            self.mesh, w_barrier=DOUBLE_WELL_HEIGHT_W, kappa=GRADIENT_COEFF_KAPPA
        )
        self.es_core = ElectrostaticsCore(
            self.mesh, self.electrolyte, temperature_k=config.temperature_k
        )
        self.mech_core = MechanicsCore(self.mesh, self.electrolyte)

        # Forward Euler on the 5-point Laplacian is stable for
        # dt <= 1 / (2 L kappa (1/dx^2 + 1/dy^2)), which is dx^2 / (4 L kappa) on square cells.
        inv_h2 = 1.0 / self.mesh.dx**2 + 1.0 / self.mesh.dy**2
        dt_cfl = 1.0 / (2.0 * MOBILITY_L_ETA * GRADIENT_COEFF_KAPPA * inv_h2)
        self.dt = min(dt_cfl * config.cfl_safety_factor, 5.0e-5)

        self.time_s = 0.0
        self.step_idx = 0
        self.eta = self._initialize_seed()
        self.phi = np.zeros((config.ny, config.nx))
        self.stress = self.mech_core.solve_stress_field(self.eta, config.stack_pressure_mpa)
        self.telemetry_history: list[SolverTelemetry] = []
        self.prev_free_energy = self.compute_total_free_energy(self.eta, self.stress)

    def _initialize_seed(self) -> np.ndarray:
        """Initializes planar lithium electrode with a semi-elliptical nucleation protrusion."""
        ny, nx = self.config.ny, self.config.nx
        eta = np.zeros((ny, nx))

        base_layers = max(int(0.10 * ny), 2)
        eta[:base_layers, :] = 1.0

        center_x = nx // 2
        radius_x = max(int(0.08 * nx), 2)
        height_y = max(int(0.15 * ny), 4)

        for j in range(base_layers, base_layers + height_y):
            for i in range(nx):
                dist_sq = ((i - center_x) / radius_x) ** 2 + ((j - base_layers) / height_y) ** 2
                if dist_sq <= 1.0:
                    val = 0.5 * (1.0 + np.cos(np.pi * np.sqrt(dist_sq)))
                    eta[j, i] = max(eta[j, i], val)

        return np.clip(eta, 0.0, 1.0)

    def compute_total_free_energy(self, eta: np.ndarray, stress: StressTensor) -> float:
        """Computes total system free energy: F_chem + F_elastic."""
        f_chem = self.pf_core.total_chemical_free_energy(eta)
        f_el_density = self.mech_core.compute_elastic_energy_density(stress, eta)
        f_elastic = float(np.sum(f_el_density) * self.mesh.dx * self.mesh.dy)
        return f_chem + f_elastic

    def get_tip_height_um(self, eta: np.ndarray) -> float:
        """Returns the vertical position of dendrite tip (y coordinate where eta >= 0.5)."""
        tip_mask = eta >= 0.5
        y_indices = np.where(tip_mask)[0]
        if len(y_indices) == 0:
            return 0.0
        max_j = int(np.max(y_indices))
        return float(self.mesh.y[max_j] * 1e6)

    def step(self) -> DendriteState:
        """Advances the coupled non-linear system by one adaptive time step dt."""
        self.stress = self.mech_core.solve_stress_field(
            self.eta, stack_pressure_mpa=self.config.stack_pressure_mpa
        )

        self.phi = self.es_core.solve_potential(
            self.eta, v_applied=self.config.applied_voltage_v, phi_init=self.phi
        )

        r_bv, _ = self.es_core.compute_butler_volmer_reaction(
            self.eta, self.phi, self.stress.sigma_h
        )

        df_chem_deta = self.pf_core.variational_chemical_derivative(self.eta)
        d_eta_dt = -MOBILITY_L_ETA * df_chem_deta + REACTION_MOBILITY_LR * r_bv

        eta_new = self.eta + self.dt * d_eta_dt

        base_layers = max(int(0.10 * self.config.ny), 2)
        eta_new[:base_layers, :] = 1.0
        self.eta = np.clip(eta_new, 0.0, 1.0)

        self.time_s += self.dt
        self.step_idx += 1

        tip_height = self.get_tip_height_um(self.eta)
        current_free_energy = self.compute_total_free_energy(self.eta, self.stress)

        if self.telemetry_history:
            prev_tip = self.telemetry_history[-1].tip_height_um
            growth_vel = (tip_height - prev_tip) / self.dt
            df_dt = (current_free_energy - self.prev_free_energy) / self.dt
        else:
            growth_vel = 0.0
            df_dt = 0.0

        self.prev_free_energy = current_free_energy

        telem = SolverTelemetry(
            step=self.step_idx,
            time_s=self.time_s,
            tip_height_um=tip_height,
            growth_velocity_um_per_s=growth_vel,
            free_energy_j=current_free_energy,
            energy_dissipation_rate=df_dt,
            max_reaction_flux=float(np.max(np.abs(r_bv))),
        )
        self.telemetry_history.append(telem)

        is_suppressed = growth_vel <= 0.05
        is_short_circuit = tip_height >= (self.config.ly_um * 0.95)

        return DendriteState(
            step=self.step_idx,
            time_s=self.time_s,
            tip_height_um=tip_height,
            growth_velocity_um_per_s=growth_vel,
            max_current_density_a_per_m2=float(np.max(np.abs(r_bv))),
            min_hydrostatic_stress_mpa=float(np.min(self.stress.sigma_h)),
            total_free_energy_j=current_free_energy,
            is_suppressed=is_suppressed,
            is_short_circuit=is_short_circuit,
        )

    def run(self, steps: int | None = None) -> list[DendriteState]:
        """Runs the simulation for a prescribed number of steps."""
        total = steps if steps is not None else self.config.total_steps
        trajectory: list[DendriteState] = []
        for _ in range(total):
            state = self.step()
            trajectory.append(state)
            if state.is_short_circuit:
                break
        return trajectory
