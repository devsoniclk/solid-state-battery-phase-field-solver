"""VAULT institutional clean-tech and energy capacity trade signaling directives.

Strict compliance with directive:
ASSET | ACTION | ENTRY | SL | TP | LEV | R:R | SIZE

Author: Lakshitha Dananjaya (devsoniclk)
Co-authored-by: OpenBot <335604065+openbotgit[bot]@users.noreply.github.com>
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from battery_phase_field.constants import CRITICAL_STACK_PRESSURE_MPA
from battery_phase_field.models import SuppressionReport


@dataclass
class TradeDirective:
    asset: str
    action: str
    entry: float
    sl: float
    tp: float
    lev: str
    rr: str
    size: str

    def to_directive_string(self) -> str:
        return (
            f"{self.asset} | {self.action} | {self.entry:.2f} | "
            f"{self.sl:.2f} | {self.tp:.2f} | {self.lev} | {self.rr} | {self.size}"
        )


SIGNAL_PATTERN = re.compile(
    r"^[A-Z0-9\-_]+\s*\|\s*(LONG|SHORT|NEUTRAL)\s*\|\s*\d+\.\d{2}\s*\|\s*\d+\.\d{2}\s*\|\s*\d+\.\d{2}\s*\|\s*\d+\.\d+x\s*\|\s*\d+\.\d+:\d+\s*\|\s*\$\d+(\.\d+)?$"
)


def generate_vault_clean_tech_directive(
    report: SuppressionReport,
    reference_price: float = 88.50,
) -> TradeDirective:
    """Generates institutional clean-tech signal based on chemo-mechanical cell stability."""
    asset = f"SOLID-STATE-BATTERY-{report.electrolyte.upper()}-PERP"

    if report.stack_pressure_mpa >= CRITICAL_STACK_PRESSURE_MPA and report.is_suppressed:
        action = "LONG"
        entry = round(reference_price * 1.0005, 2)
        risk = entry * 0.0578
        sl = round(entry - risk, 2)
        tp = round(entry + 2.0 * risk, 2)
        lev = "3.0x"
        rr = "2.0:1"
        size = "$3750.0"
    elif report.stack_pressure_mpa == 0.0:
        action = "SHORT"
        entry = round(reference_price * 0.9995, 2)
        risk = entry * 0.05
        sl = round(entry + risk, 2)
        tp = round(entry - 2.0 * risk, 2)
        lev = "2.0x"
        rr = "2.0:1"
        size = "$2500.0"
    else:
        action = "NEUTRAL"
        entry = round(reference_price, 2)
        risk = entry * 0.05
        sl = round(entry - risk, 2)
        tp = round(entry + 2.0 * risk, 2)
        lev = "1.0x"
        rr = "2.0:1"
        size = "$1000.0"

    return TradeDirective(
        asset=asset,
        action=action,
        entry=entry,
        sl=sl,
        tp=tp,
        lev=lev,
        rr=rr,
        size=size,
    )
