"""Break-even: Bei welchem Exit-Preis ist der Netto-PnL genau 0?

Herleitung pro Einheit (M = Multiplier, fe/fx = Gebührenraten, c = fixe Kosten pro Einheit):

LONG :  M*(X - E) - M*E*fe - M*X*fx - c = 0
        X = (E*(1 + fe) + c/M) / (1 - fx)

SHORT:  M*(E - X) - M*E*fe - M*X*fx - c = 0
        X = (E*(1 - fe) - c/M) / (1 + fx)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, List, Optional

from .models import (
    FORMULA_VERSION,
    CalculationError,
    D,
    Instrument,
    Side,
    ceil_to_step,
    floor_to_step,
    non_negative,
    parse_side,
    positive,
)


@dataclass(frozen=True)
class BreakEvenResult:
    side: Side
    entry: Decimal
    break_even_price: Decimal
    break_even_price_rounded: Optional[Decimal]  # konservativ auf Tick gerundet
    move_percent: Decimal                         # nötige Bewegung in %
    warnings: List[str] = field(default_factory=list)
    formula_version: str = FORMULA_VERSION


def calculate_break_even(
    side: Any,
    entry: Any,
    instrument: Instrument,
    entry_fee_rate: Any = None,
    exit_fee_rate: Any = None,
    extra_cost_per_unit: Any = "0",
) -> BreakEvenResult:
    side = parse_side(side)
    E = positive(entry, "entry")
    M = instrument.contract_multiplier
    warnings: List[str] = []
    if entry_fee_rate is None or exit_fee_rate is None:
        warnings.append("FEES_NOT_INCLUDED: Ohne (vollständige) Gebühren gerechnet")
    fe = non_negative(entry_fee_rate, "entry_fee_rate") if entry_fee_rate is not None else Decimal(0)
    fx = non_negative(exit_fee_rate, "exit_fee_rate") if exit_fee_rate is not None else Decimal(0)
    c = D(extra_cost_per_unit, "extra_cost_per_unit")
    if fx >= 1:
        raise CalculationError("VALIDATION_ERROR", "exit_fee_rate muss kleiner als 1 sein")

    if side is Side.LONG:
        price = (E * (1 + fe) + c / M) / (1 - fx)
    else:
        price = (E * (1 - fe) - c / M) / (1 + fx)
    if price <= 0:
        raise CalculationError("VALIDATION_ERROR", "Kein gültiger Break-even-Preis (Kosten zu hoch)")

    rounded = None
    tick = instrument.price_tick
    if tick is not None:
        # konservativ: Long aufrunden, Short abrunden -> sicher kein Verlust durch Rundung
        rounded = ceil_to_step(price, tick) if side is Side.LONG else floor_to_step(price, tick)

    warnings.append("ESTIMATE: Tatsächliche Gebühren/Funding können abweichen")
    return BreakEvenResult(
        side=side,
        entry=E,
        break_even_price=price,
        break_even_price_rounded=rounded,
        move_percent=abs(price - E) / E * 100,
        warnings=warnings,
    )
