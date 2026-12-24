"""Stack pressure suppression analyzer for solid-state battery electrolytes.

Author: Lakshitha Dananjaya (devsoniclk)
Co-authored-by: OpenBot <335604065+openbotgit[bot]@users.noreply.github.com>
"""

from __future__ import annotations

from battery_phase_field.constants import CRITICAL_STACK_PRESSURE_MPA
from battery_phase_field.models import (
    ElectrolyteType,
    SimulationConfig,
    SuppressionReport,
)
from battery_phase_field.simulator import DendritePhaseFieldSimulator


class StackPressureAnalyzer:
    """Analyzes and quantifies dendrite suppression efficiency under stack pressures."""

    @staticmethod
    def evaluate_suppression(
        electrolyte_type: ElectrolyteType = ElectrolyteType.GARNET_LLZO,
        stack_pressure_mpa: float = 0.0,
        applied_voltage_v: float = 0.050,
        steps: int = 100,
    ) -> SuppressionReport:
        """Executes a comparative simulation run to determine suppression efficiency."""
        # Both runs are read from their last step, so there has to be one.
        if steps < 1:
            raise ValueError(f"steps must be at least 1, got {steps}")
        config_unconfined = SimulationConfig(
            electrolyte_type=electrolyte_type,
            stack_pressure_mpa=0.0,
            applied_voltage_v=applied_voltage_v,
            total_steps=steps,
        )
        sim_unconfined = DendritePhaseFieldSimulator(config_unconfined)
        initial_tip = sim_unconfined.get_tip_height_um(sim_unconfined.eta)
        traj_unconfined = sim_unconfined.run(steps=steps)
        final_tip_unconfined = traj_unconfined[-1].tip_height_um
        growth_unconfined = final_tip_unconfined - initial_tip

        config_tested = SimulationConfig(
            electrolyte_type=electrolyte_type,
            stack_pressure_mpa=stack_pressure_mpa,
            applied_voltage_v=applied_voltage_v,
            total_steps=steps,
        )
        sim_tested = DendritePhaseFieldSimulator(config_tested)
        traj_tested = sim_tested.run(steps=steps)
        final_tip_tested = traj_tested[-1].tip_height_um
        net_growth_tested = max(final_tip_tested - initial_tip, 0.0)

        velocities = [s.growth_velocity_um_per_s for s in traj_tested[5:]]
        mean_vel = float(sum(velocities) / len(velocities)) if velocities else 0.0

        # Efficiency is the share of the unconfined growth that the pressure removed.
        # If the baseline did not grow, there was nothing to suppress.
        if growth_unconfined > 0.0:
            suppression_eff = max(
                0.0, min(100.0, (1.0 - net_growth_tested / growth_unconfined) * 100.0)
            )
        else:
            suppression_eff = 0.0
        is_suppressed = (stack_pressure_mpa >= CRITICAL_STACK_PRESSURE_MPA) or (mean_vel <= 0.02)
        safety_margin = stack_pressure_mpa - CRITICAL_STACK_PRESSURE_MPA

        return SuppressionReport(
            electrolyte=electrolyte_type.value,
            stack_pressure_mpa=stack_pressure_mpa,
            initial_tip_um=initial_tip,
            final_tip_um=final_tip_tested,
            net_growth_um=net_growth_tested,
            mean_velocity_um_per_s=mean_vel,
            is_suppressed=is_suppressed,
            suppression_efficiency_pct=suppression_eff,
            safety_margin_mpa=safety_margin,
        )

    @staticmethod
    def sweep_stack_pressures(
        electrolyte_type: ElectrolyteType = ElectrolyteType.GARNET_LLZO,
        pressures_mpa: list[float] | None = None,
        steps: int = 50,
    ) -> list[SuppressionReport]:
        """Runs a parametric sweep of stack pressures."""
        if pressures_mpa is None:
            pressures_mpa = [0.0, 1.0, 2.5, 5.0, 7.5, 10.0]

        reports: list[SuppressionReport] = []
        for p in pressures_mpa:
            rep = StackPressureAnalyzer.evaluate_suppression(
                electrolyte_type=electrolyte_type,
                stack_pressure_mpa=p,
                steps=steps,
            )
            reports.append(rep)
        return reports
