import pytest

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


def test_no_efficiency_is_claimed_when_the_baseline_does_not_grow():
    # Three steps are too few for the unconfined tip to move one grid row, so
    # there is no growth for the stack pressure to suppress.
    for pressure in (0.0, 5.0):
        rep = StackPressureAnalyzer.evaluate_suppression(
            electrolyte_type=ElectrolyteType.GARNET_LLZO,
            stack_pressure_mpa=pressure,
            steps=3,
        )
        assert rep.net_growth_um == 0.0
        assert rep.suppression_efficiency_pct == 0.0


def test_zero_stack_pressure_has_zero_efficiency():
    # At 0 MPa the tested run is the unconfined baseline itself.
    rep = StackPressureAnalyzer.evaluate_suppression(
        electrolyte_type=ElectrolyteType.SULFIDE_LPS,
        stack_pressure_mpa=0.0,
        steps=40,
    )
    assert rep.net_growth_um > 0.0
    assert rep.suppression_efficiency_pct == 0.0


@pytest.mark.parametrize("steps", [0, -1])
def test_suppression_rejects_fewer_than_one_step(steps):
    with pytest.raises(ValueError, match="steps must be at least 1"):
        StackPressureAnalyzer.evaluate_suppression(steps=steps)
    with pytest.raises(ValueError, match="steps must be at least 1"):
        StackPressureAnalyzer.sweep_stack_pressures(pressures_mpa=[0.0], steps=steps)
