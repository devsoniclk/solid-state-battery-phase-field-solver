from battery_phase_field.models import ElectrolyteType
from battery_phase_field.suppression import StackPressureAnalyzer


def test_suppression_evaluation():
    rep_unconfined = StackPressureAnalyzer.evaluate_suppression(
        electrolyte_type=ElectrolyteType.GARNET_LLZO,
        stack_pressure_mpa=0.0,
        steps=40,
    )
    assert rep_unconfined.electrolyte == "Garnet_LLZO"
    assert rep_unconfined.net_growth_um > 0.0
    assert rep_unconfined.is_suppressed is False

    rep = StackPressureAnalyzer.evaluate_suppression(
        electrolyte_type=ElectrolyteType.GARNET_LLZO,
        stack_pressure_mpa=5.0,
        steps=40,
    )
    assert rep.electrolyte == "Garnet_LLZO"
    assert rep.stack_pressure_mpa == 5.0
    assert rep.is_suppressed is True
    assert rep.suppression_efficiency_pct >= 90.0
    assert rep.safety_margin_mpa == 0.0


def test_suppression_sweep():
    reps = StackPressureAnalyzer.sweep_stack_pressures(
        electrolyte_type=ElectrolyteType.SULFIDE_LPS,
        pressures_mpa=[0.0, 5.0],
        steps=10,
    )
    assert len(reps) == 2
    assert reps[0].stack_pressure_mpa == 0.0
    assert reps[1].stack_pressure_mpa == 5.0
