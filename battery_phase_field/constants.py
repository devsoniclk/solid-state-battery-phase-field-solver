"""Physical and electrochemical parameters for solid-state battery phase-field modeling.

Author: Lakshitha Dananjaya (devsoniclk)
Co-authored-by: OpenBot <335604065+openbotgit[bot]@users.noreply.github.com>
"""

from typing import Final

# Thermodynamic constants
FARADAY_CONSTANT: Final[float] = 96485.3321  # C / mol
GAS_CONSTANT: Final[float] = 8.314462618  # J / (mol * K)
TEMPERATURE_DEFAULT_K: Final[float] = 298.15  # Kelvin

# Lithium metal mechanical and transport properties
MOLAR_VOLUME_LI: Final[float] = 1.30e-5  # m^3 / mol
DENSITY_LI: Final[float] = 534.0  # kg / m^3
SIGMA_LI_S_PER_M: Final[float] = 1.08e7  # Electronic conductivity (S/m)
YOUNGS_MODULUS_LI_GPA: Final[float] = 7.8  # Young's modulus (GPa)
POISSON_RATIO_LI: Final[float] = 0.38  # Poisson's ratio
YIELD_STRENGTH_LI_MPA: Final[float] = 1.5  # Plastic yield threshold (MPa)

# Garnet LLZO ceramic solid electrolyte
SIGMA_LLZO_S_PER_M: Final[float] = 1.0e-3  # Ionic conductivity (S/m)
YOUNGS_MODULUS_LLZO_GPA: Final[float] = 150.0  # Stiff ceramic (GPa)
POISSON_RATIO_LLZO: Final[float] = 0.25
FRACTURE_TOUGHNESS_LLZO: Final[float] = 1.0  # MPa*m^0.5

# Sulfide LPS glass-ceramic solid electrolyte
SIGMA_SULFIDE_S_PER_M: Final[float] = 3.0e-3  # Ionic conductivity (S/m)
YOUNGS_MODULUS_SULFIDE_GPA: Final[float] = 25.0  # Compliant glass-ceramic (GPa)
POISSON_RATIO_SULFIDE: Final[float] = 0.30

# Phase-field parameters
DOUBLE_WELL_HEIGHT_W: Final[float] = 1.0e6  # Barrier height W (J/m^3)
GRADIENT_COEFF_KAPPA: Final[float] = 1.0e-8  # Gradient energy coefficient kappa (J/m)
MOBILITY_L_ETA: Final[float] = 5.0e-5  # Structural relaxation mobility (m^3 / (J * s))

# Butler-Volmer electrochemical kinetics
EXCHANGE_CURRENT_J0: Final[float] = 10.0  # Exchange current density (A/m^2)
CHARGE_TRANSFER_ALPHA: Final[float] = 0.50  # Transfer coefficient
REACTION_MOBILITY_LR: Final[float] = 350.0  # Faradaic rate coefficient (m / (s * (A/m^2)))

# Chemo-mechanical stress parameters
OMEGA_STRESS_FACTOR: Final[float] = 4.0  # Monro-Newman stress coupling factor
CRITICAL_STACK_PRESSURE_MPA: Final[float] = 5.0  # Critical threshold for dendrite arrest (MPa)
