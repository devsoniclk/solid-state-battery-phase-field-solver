"""Demonstration script showing unconfined vs. stack-pressure-suppressed dendrite evolution."""

from battery_phase_field.models import ElectrolyteType, SimulationConfig
from battery_phase_field.simulator import DendritePhaseFieldSimulator


def main() -> None:
    print("Running solid-state battery dendrite simulation demo...")
    for pressure_mpa in (0.0, 5.0):
        cfg = SimulationConfig(
            electrolyte_type=ElectrolyteType.GARNET_LLZO,
            stack_pressure_mpa=pressure_mpa,
            applied_voltage_v=0.050,
            total_steps=40,
        )
        sim = DendritePhaseFieldSimulator(cfg)
        print(
            f"\nScenario: {cfg.electrolyte_type.value} | p_stack={pressure_mpa:.1f} MPa | "
            f"Mesh: {cfg.nx}x{cfg.ny}, dt={sim.dt:.2e}s"
        )

        for step in range(1, 41):
            state = sim.step()
            if step % 10 == 0:
                print(
                    f"  Step {step:02d} | Tip: {state.tip_height_um:.4f} µm | "
                    f"Vel: {state.growth_velocity_um_per_s:+.2f} µm/s | "
                    f"Suppressed: {state.is_suppressed}"
                )


if __name__ == "__main__":
    main()
