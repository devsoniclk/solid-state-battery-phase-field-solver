"""Data models and type definitions for solid-state battery phase-field solver.

Author: Lakshitha Dananjaya (devsoniclk)
Co-authored-by: OpenBot <335604065+openbotgit[bot]@users.noreply.github.com>
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum

import numpy as np

from battery_phase_field.constants import (
    POISSON_RATIO_LLZO,
    POISSON_RATIO_SULFIDE,
    SIGMA_LLZO_S_PER_M,
    SIGMA_SULFIDE_S_PER_M,
    YOUNGS_MODULUS_LLZO_GPA,
    YOUNGS_MODULUS_SULFIDE_GPA,
)


class ElectrolyteType(str, Enum):
    GARNET_LLZO = "Garnet_LLZO"
    SULFIDE_LPS = "Sulfide_LPS"
    POLYMER_PEO = "Polymer_PEO"


@dataclass
class ElectrolyteProperties:
    name: str
    youngs_modulus_gpa: float
    poisson_ratio: float
    ionic_conductivity_s_per_m: float

    @classmethod
    def from_type(cls, el_type: ElectrolyteType) -> ElectrolyteProperties:
        # Look the name up first, so a value that is no electrolyte raises here
        # instead of falling through to the PEO preset below.
        el_type = ElectrolyteType(el_type)
        if el_type == ElectrolyteType.GARNET_LLZO:
            return cls(
                name="Garnet LLZO",
                youngs_modulus_gpa=YOUNGS_MODULUS_LLZO_GPA,
                poisson_ratio=POISSON_RATIO_LLZO,
                ionic_conductivity_s_per_m=SIGMA_LLZO_S_PER_M,
            )
        if el_type == ElectrolyteType.SULFIDE_LPS:
            return cls(
                name="Sulfide LPS",
                youngs_modulus_gpa=YOUNGS_MODULUS_SULFIDE_GPA,
                poisson_ratio=POISSON_RATIO_SULFIDE,
                ionic_conductivity_s_per_m=SIGMA_SULFIDE_S_PER_M,
            )
        return cls(
            name="Polymer PEO",
            youngs_modulus_gpa=0.5,
            poisson_ratio=0.45,
            ionic_conductivity_s_per_m=1e-4,
        )


@dataclass
class MeshGrid:
    nx: int
    ny: int
    dx: float
    dy: float
    lx: float
    ly: float
    x: np.ndarray = field(init=False)
    y: np.ndarray = field(init=False)
    X: np.ndarray = field(init=False)
    Y: np.ndarray = field(init=False)

    def __post_init__(self) -> None:
        self.x = np.linspace(0.0, self.lx, self.nx)
        self.y = np.linspace(0.0, self.ly, self.ny)
        self.X, self.Y = np.meshgrid(self.x, self.y)


@dataclass
class SimulationConfig:
    nx: int = 64
    ny: int = 64
    lx_um: float = 2.0
    ly_um: float = 2.0
    applied_voltage_v: float = 0.050
    stack_pressure_mpa: float = 0.0
    temperature_k: float = 298.15
    electrolyte_type: ElectrolyteType = ElectrolyteType.GARNET_LLZO
    cfl_safety_factor: float = 0.25
    total_steps: int = 150
    save_interval: int = 15

    def __post_init__(self) -> None:
        # Accept the plain name too, but reject a misspelt one up front.
        self.electrolyte_type = ElectrolyteType(self.electrolyte_type)
        # The seed needs at least 2 base rows plus a 4-row protrusion, and the
        # grid spacing divides by (n - 1).
        if self.nx < 3:
            raise ValueError(f"nx must be at least 3, got {self.nx}")
        if self.ny < 6:
            raise ValueError(f"ny must be at least 6, got {self.ny}")
        for name in ("lx_um", "ly_um", "applied_voltage_v", "stack_pressure_mpa", "temperature_k"):
            value = getattr(self, name)
            if not math.isfinite(value):
                raise ValueError(f"{name} must be a finite number, got {value}")
        if not self.lx_um > 0 or not self.ly_um > 0:
            raise ValueError("lx_um and ly_um must be greater than 0")
        if not self.temperature_k > 0:
            raise ValueError(f"temperature_k must be greater than 0, got {self.temperature_k}")
        # Stack pressure is the compressive load on the cell; a negative value
        # would pull the stack apart, which the model does not describe.
        if self.stack_pressure_mpa < 0:
            raise ValueError(
                f"stack_pressure_mpa must not be negative, got {self.stack_pressure_mpa}"
            )
        # The factor scales the explicit stability limit, so anything above 1
        # gives a time step the scheme cannot integrate.
        if not 0 < self.cfl_safety_factor <= 1:
            raise ValueError(
                f"cfl_safety_factor must be greater than 0 and at most 1, "
                f"got {self.cfl_safety_factor}"
            )
        if self.total_steps < 0:
            raise ValueError(f"total_steps must not be negative, got {self.total_steps}")
        if self.save_interval < 1:
            raise ValueError(f"save_interval must be at least 1, got {self.save_interval}")


@dataclass
class StressTensor:
    sigma_xx: np.ndarray
    sigma_yy: np.ndarray
    sigma_xy: np.ndarray
    sigma_h: np.ndarray
    von_mises: np.ndarray


@dataclass
class DendriteState:
    step: int
    time_s: float
    tip_height_um: float
    growth_velocity_um_per_s: float
    max_current_density_a_per_m2: float
    min_hydrostatic_stress_mpa: float
    total_free_energy_j: float
    is_suppressed: bool
    is_short_circuit: bool


@dataclass
class SolverTelemetry:
    step: int
    time_s: float
    tip_height_um: float
    growth_velocity_um_per_s: float
    free_energy_j: float
    energy_dissipation_rate: float
    max_reaction_flux: float


@dataclass
class SuppressionReport:
    electrolyte: str
    stack_pressure_mpa: float
    initial_tip_um: float
    final_tip_um: float
    net_growth_um: float
    mean_velocity_um_per_s: float
    is_suppressed: bool
    suppression_efficiency_pct: float
    safety_margin_mpa: float
