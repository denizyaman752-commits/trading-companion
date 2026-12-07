"""Risk/Reward – brutto (nur Preise) und netto (mit Gebühren, Slippage, Funding).

Alles wird pro Einheit gerechnet; das Verhältnis ist bei linearen Kontrakten
unabhängig von der Menge.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, List, Optional

from .models import (
    FORMULA_VERSION,
    CostAssumptions,
    Instrument,
    Side,
    adverse_entry,
    adverse_exit,
    parse_side,
    positive,
)
from .validation import validate_stop, validate_take_profit


@dataclass(frozen=True)
class RiskRewardResult:
    side: Side
    gross_risk_per_unit: Decimal
    gross_reward_per_unit: Decimal
    gross_rr: Decimal
    net_risk_per_unit: Decimal
    net_reward_per_unit: Decimal
    net_rr: Optional[Decimal]    # None, wenn Kosten den Gewinn auffressen
    warnings: List[str] = field(default_factory=list)
    formula_version: str = FORMULA_VERSION


def calculate_risk_reward(
    side: Any,
    entry: Any,
    stop: Any,
    take_profit: Any,
    instrument: Instrument,
    costs: Optional[CostAssumptions] = None,
) -> RiskRewardResult:
    side = parse_side(side)
    E = positive(entry, "entry")
    S = positive(stop, "stop")
    T = positive(take_profit, "take_profit")
    costs = costs or CostAssumptions()
    M = instrument.contract_multiplier

    validate_stop(side, E, S)
    validate_take_profit(side, E, T)

    gross_risk = abs(E - S) * M
    gross_reward = abs(T - E) * M

    ae = adverse_entry(side, E, costs.slip)
    a_stop = adverse_exit(side, S, costs.slip)
    a_tp = adverse_exit(side, T, costs.slip)
    sign = 1 if side is Side.LONG else -1

    entry_fee = ae * M * costs.fe
    funding = ae * M * costs.funding

    net_risk = sign * (ae - a_stop) * M + entry_fee + a_stop * M * costs.fx + funding
    net_reward = sign * (a_tp - ae) * M - entry_fee - a_tp * M * costs.fx - funding

    warnings = costs.warnings()
    net_rr: Optional[Decimal]
    if net_risk <= 0 or net_reward <= 0:
        net_rr = None
        warnings.append("NO_POSITIVE_NET_RR: Nach Kosten bleibt kein Gewinn am Take-Profit")
    else:
        net_rr = net_reward / net_risk

    return RiskRewardResult(
        side=side,
        gross_risk_per_unit=gross_risk,
        gross_reward_per_unit=gross_reward,
        gross_rr=gross_reward / gross_risk,
        net_risk_per_unit=net_risk,
        net_reward_per_unit=net_reward,
        net_rr=net_rr,
        warnings=warnings,
    )
