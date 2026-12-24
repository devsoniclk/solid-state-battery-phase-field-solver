# Mathematical Formulation

## 1. Allen-Cahn Phase-Field Evolution

The anode/electrolyte interface is represented by a continuous order parameter $\eta(\mathbf{r}, t) \in [0, 1]$, where $\eta = 1$ denotes metallic lithium and $\eta = 0$ denotes the solid electrolyte.

The Ginzburg-Landau chemical free energy density is:

$$f_{chem}(\eta, \nabla\eta) = W \eta^2 (1 - \eta)^2 + \frac{1}{2} \kappa_\eta |\nabla \eta|^2$$

The phase-field evolution couples variational structural relaxation and Faradaic electrodeposition:

$$\frac{\partial \eta}{\partial t} = -L_\eta \left( 2 W \eta (1 - \eta)(1 - 2\eta) - \kappa_\eta \nabla^2 \eta \right) + L_R R_{BV}(\eta, \eta_{act}^{eff})$$

## 2. Electrostatic Potential & Conductivity Interpolation

Current conservation $\nabla \cdot (\sigma(\eta) \nabla \phi) = 0$ is solved on a 2D Cartesian grid with $\phi(x, 0) = 0$, $\phi(x, L_y) = V_{applied}$, and zero-flux lateral Neumann boundaries ($\partial \phi / \partial x = 0$). Effective conductivity uses the $C^1$-smooth interpolation polynomial $h(\eta) = \eta^3(6\eta^2 - 15\eta + 10)$:

$$\sigma(\eta) = \sigma_{Li}^{eff} h(\eta) + \sigma_{SE}^{eff} (1 - h(\eta))$$

## 3. Stress-Coupled Butler-Volmer Kinetics

Electrochemical deposition is localized to the diffuse interface via $g(\eta) = 4\eta(1 - \eta)$:

$$R_{BV} = j_0 \, g(\eta) \left[ \exp\left(-\frac{\alpha F \eta_{act}^{eff}}{RT}\right) - \exp\left(\frac{(1-\alpha) F \eta_{act}^{eff}}{RT}\right) \right]$$

Monro-Newman chemo-mechanical coupling shifts the effective activation overpotential according to local hydrostatic stress $\sigma_h = \frac{1}{2}(\sigma_{xx} + \sigma_{yy})$:

$$\eta_{act}^{eff} = -\phi - \frac{\Omega_{Li} \sigma_h \omega_{stress}}{F}$$

## 4. Plane-Strain Mechanics & Stack Pressure

Under transformation eigenstrain $\epsilon^* = \beta_v \eta$ and uniaxial compressive stack pressure $p_{stack}$ with lateral Poisson confinement:

$$\sigma_{xx} = -\frac{E(\eta)}{1 - \nu(\eta)^2} \epsilon^* (1 + \nu(\eta)) - \nu(\eta) p_{stack}$$
$$\sigma_{yy} = -\frac{E(\eta)}{1 - \nu(\eta)^2} \epsilon^* (1 + \nu(\eta)) - p_{stack}$$

Compressive hydrostatic stress ($\sigma_h < 0$) increases the chemical potential barrier against lithium plating at protrusion tips, attenuating $R_{BV}$ when $p_{stack} \ge p_{crit}$ ($5.0\text{ MPa}$).

## 5. Numerical Stability

Explicit integration enforces the parabolic Courant-Friedrichs-Lewy bound:

$$\Delta t = \min\left( \frac{c_{CFL}}{2 L_\eta \kappa_\eta \left(\Delta x^{-2} + \Delta y^{-2}\right)}, \; 5.0 \times 10^{-5}\text{ s} \right)$$

On square cells ($\Delta x = \Delta y$) the first term is $c_{CFL} \Delta x^2 / (4 L_\eta \kappa_\eta)$, the classic bound for the explicit 5-point scheme. `SimulationConfig` requires $0 < c_{CFL} \le 1$, since a larger factor steps past that bound.
