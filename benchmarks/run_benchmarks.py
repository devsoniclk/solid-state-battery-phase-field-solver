"""Benchmark suite comparing LLZO and Sulfide dendrite suppression dynamics."""

import time

from battery_phase_field.models import ElectrolyteType
from battery_phase_field.suppression import StackPressureAnalyzer


def run_benchmark():
    print("=" * 60)
    print("Solid-State Battery Phase-Field Solver: Benchmark Suite")
    print("=" * 60)

    for el_type in [ElectrolyteType.GARNET_LLZO, ElectrolyteType.SULFIDE_LPS]:
        print(f"\nBenchmarking {el_type.value}...")
        for p in [0.0, 5.0]:
            t0 = time.perf_counter()
            rep = StackPressureAnalyzer.evaluate_suppression(
                electrolyte_type=el_type,
                stack_pressure_mpa=p,
                steps=30,
            )
            elapsed = time.perf_counter() - t0
            status = "SUPPRESSED" if rep.is_suppressed else "PROPAGATING"
            print(
                f"  p_stack={p:.1f} MPa | Net growth: {rep.net_growth_um:.4f} µm | "
                f"Efficiency: {rep.suppression_efficiency_pct:.1f}% | {status} ({elapsed:.2f}s)"
            )


if __name__ == "__main__":
    run_benchmark()
