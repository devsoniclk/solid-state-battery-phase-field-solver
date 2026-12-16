"""Solid-State Battery Dendrite Phase-Field Solver.

Coupled electro-chemo-mechanical phase-field engine for simulating lithium metal
electrodeposition and dendrite suppression in solid electrolytes.

Author: Lakshitha Dananjaya (devsoniclk)
Co-authored-by: OpenBot <335604065+openbotgit[bot]@users.noreply.github.com>
"""

from battery_phase_field.constants import (
    CRITICAL_STACK_PRESSURE_MPA,
    DOUBLE_WELL_HEIGHT_W,
    EXCHANGE_CURRENT_J0,
    FARADAY_CONSTANT,
    GRADIENT_COEFF_KAPPA,
    MOLAR_VOLUME_LI,
    YOUNGS_MODULUS_LLZO_GPA,
    YOUNGS_MODULUS_SULFIDE_GPA,
)
from battery_phase_field.electrostatics import ElectrostaticsCore
from battery_phase_field.mechanics import MechanicsCore
from battery_phase_field.models import (
    DendriteState,
    ElectrolyteProperties,
    ElectrolyteType,
    MeshGrid,
    SimulationConfig,
    SolverTelemetry,
    StressTensor,
    SuppressionReport,
)
from battery_phase_field.phase_field import PhaseFieldCore
from battery_phase_field.simulator import DendritePhaseFieldSimulator
from battery_phase_field.suppression import StackPressureAnalyzer

__version__ = "0.1.0"
__all__ = [
    "CRITICAL_STACK_PRESSURE_MPA",
    "DOUBLE_WELL_HEIGHT_W",
    "EXCHANGE_CURRENT_J0",
    "FARADAY_CONSTANT",
    "GRADIENT_COEFF_KAPPA",
    "MOLAR_VOLUME_LI",
    "YOUNGS_MODULUS_LLZO_GPA",
    "YOUNGS_MODULUS_SULFIDE_GPA",
    "DendritePhaseFieldSimulator",
    "DendriteState",
    "ElectrolyteProperties",
    "ElectrolyteType",
    "ElectrostaticsCore",
    "MechanicsCore",
    "MeshGrid",
    "PhaseFieldCore",
    "SimulationConfig",
    "SolverTelemetry",
    "StackPressureAnalyzer",
    "StressTensor",
    "SuppressionReport",
]
