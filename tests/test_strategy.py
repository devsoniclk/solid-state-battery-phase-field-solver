from battery_phase_field.models import SuppressionReport
from battery_phase_field.strategy import (
    SIGNAL_PATTERN,
    generate_vault_clean_tech_directive,
)


def test_vault_directive_generation():
    rep_suppressed = SuppressionReport(
        electrolyte="Garnet_LLZO",
        stack_pressure_mpa=5.0,
        initial_tip_um=0.3,
        final_tip_um=0.31,
        net_growth_um=0.01,
        mean_velocity_um_per_s=0.01,
        is_suppressed=True,
        suppression_efficiency_pct=95.0,
        safety_margin_mpa=0.0,
    )
    d_long = generate_vault_clean_tech_directive(rep_suppressed)
    assert d_long.action == "LONG"
    assert d_long.rr == "2.0:1"
    str_long = d_long.to_directive_string()
    assert SIGNAL_PATTERN.match(str_long) is not None

    rep_unconfined = SuppressionReport(
        electrolyte="Sulfide_LPS",
        stack_pressure_mpa=0.0,
        initial_tip_um=0.3,
        final_tip_um=0.8,
        net_growth_um=0.5,
        mean_velocity_um_per_s=0.15,
        is_suppressed=False,
        suppression_efficiency_pct=0.0,
        safety_margin_mpa=-5.0,
    )
    d_short = generate_vault_clean_tech_directive(rep_unconfined)
    assert d_short.action == "SHORT"
    str_short = d_short.to_directive_string()
    assert SIGNAL_PATTERN.match(str_short) is not None
