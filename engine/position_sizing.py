"""Positionsgröße aus Risikobudget und Stop – inklusive Gebühren, Slippage, Funding.

Grundidee:
    Risiko pro Einheit = Preisverlust bis Stop + Gebühren + Funding (+ Slippage)
    Menge             = Risikobudget / Risiko pro Einheit
Danach wird die Menge auf den Mengenschritt der Börse ABGERUNDET,
damit das Risikobudget nie überschritten wird.

Wichtig: Der Hebel ändert NICHT das Risiko, nur die benötigte Margin.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Dict, List, Optional

from .models import (
    FORMULA_VERSION,
    CalculationError,
    CostAssumptions,
    Instrument,
    Side,
    adverse_entry,
    adverse_exit,
    floor_to_step,
    optional,
    parse_side,
    positive,
)
from .validation import validate_stop

HIGH_RISK_PERCENT = Decimal("5")


@dataclass(frozen=True)
class PositionSizeResult:
    side: Side
    risk_budget: Decimal                 # erlaubter Verlust in USDT/USDC
    quantity: Decimal                    # gerundete Menge (Base-Einheiten)
    quantity_raw: Decimal                # ungerundete Menge
    notional: Decimal                    # Positionswert = Menge * Entry * Multiplier
    estimated_initial_margin: Optional[Decimal]  # Positionswert / Hebel (nur Schätzung!)
    stop_distance: Decimal               # |Entry - Stop|
    stop_distance_percent: Decimal
    gross_loss_at_stop: Decimal          # Verlust ohne Kosten
    estimated_slippage: Decimal
    estimated_fees: Decimal
    estimated_funding: Decimal
    estimated_net_risk: Decimal          # Verlust bei Stop inkl. aller Kosten
    risk_per_unit: Decimal
    risk_budget_used_percent: Decimal
    rounding_applied: bool
    warnings: List[str] = field(default_factory=list)
    assumptions: Dict[str, Any] = field(default_factory=dict)
    formula_version: str = FORMULA_VERSION


def calculate_position_size(
    side: Any,
    account_equity: Any,
    risk_percent: Any,
    entry: Any,
    stop: Any,
    instrument: Instrument,
    costs: Optional[CostAssumptions] = None,
    leverage: Any = None,
) -> PositionSizeResult:
    side = parse_side(side)
    equity = positive(account_equity, "account_equity")
    risk_pct = positive(risk_percent, "risk_percent")
    if risk_pct > 100:
        raise CalculationError("VALIDATION_ERROR", "risk_percent darf höchstens 100 sein")
    E = positive(entry, "entry")
    S = positive(stop, "stop")
    L = optional(leverage, "leverage", positive)
    costs = costs or CostAssumptions()
    M = instrument.contract_multiplier

    validate_stop(side, E, S)

    warnings: List[str] = []
    risk_cash = equity * risk_pct / 100

    # Preise nach Slippage (wirken immer gegen den Trader)
    ae = adverse_entry(side, E, costs.slip)
    a_stop = adverse_exit(side, S, costs.slip)

    if side is Side.LONG:
        price_loss_pu = (ae - a_stop) * M
    else:
        price_loss_pu = (a_stop - ae) * M
    fee_pu = ae * M * costs.fe + a_stop * M * costs.fx
    funding_pu = ae * M * costs.funding
    risk_pu = price_loss_pu + fee_pu + funding_pu

    if risk_pu <= 0:
        raise CalculationError(
            "VALIDATION_ERROR",
            "Risiko pro Einheit ist nicht positiv – Kostenannahmen prüfen",
            {"risk_per_unit": str(risk_pu)},
        )

    q_raw = risk_cash / risk_pu
    step = instrument.quantity_step
    if step is not None:
        q = floor_to_step(q_raw, step)
        rounding_applied = q != q_raw
    else:
        q = q_raw
        rounding_applied = False
        warnings.append("NO_QUANTITY_STEP: Kein Mengenschritt angegeben – Menge ungerundet")

    notional = q * E * M
    if q <= 0 or (instrument.min_quantity is not None and q < instrument.min_quantity):
        raise CalculationError(
            "ORDER_BELOW_MINIMUM",
            "Die berechnete Menge liegt unter der Mindestmenge der Börse",
            {"quantity": str(q), "min_quantity": str(instrument.min_quantity)},
        )
    if instrument.min_notional is not None and notional < instrument.min_notional:
        raise CalculationError(
            "ORDER_BELOW_MINIMUM",
            "Der Positionswert liegt unter dem Mindestwert der Börse",
            {"notional": str(notional), "min_notional": str(instrument.min_notional)},
        )

    stop_distance = abs(E - S)
    gross_loss = q * stop_distance * M
    est_slippage = q * price_loss_pu - gross_loss
    est_fees = q * fee_pu
    est_funding = q * funding_pu
    net_risk = q * risk_pu

    # Sicherheitsnetz: nach dem Abrunden darf das Budget nie überschritten sein.
    # Ohne Mengenschritt kann Decimal (28 Stellen) beim Zurückrechnen um ~1e-25
    # über dem Budget landen – das ist Rundungsrauschen, kein echter Fehler.
    tolerance = risk_cash * Decimal("1e-20")
    if net_risk - risk_cash > tolerance:
        raise CalculationError("RISK_BUDGET_EXCEEDED", "Interner Fehler: Risiko über Budget")

    margin = None
    if L is not None:
        margin = notional / L
        if margin > equity:
            warnings.append("MARGIN_EXCEEDS_EQUITY: Geschätzte Margin ist größer als das Kapital")
    if risk_pct > HIGH_RISK_PERCENT:
        warnings.append(f"HIGH_RISK_PERCENT: Risiko über {HIGH_RISK_PERCENT} % pro Trade")

    warnings += costs.warnings()
    warnings.append("ESTIMATE: Margin ist geschätzt; bei Kurslücken kann der Verlust größer sein")

    return PositionSizeResult(
        side=side,
        risk_budget=risk_cash,
        quantity=q,
        quantity_raw=q_raw,
        notional=notional,
        estimated_initial_margin=margin,
        stop_distance=stop_distance,
        stop_distance_percent=stop_distance / E * 100,
        gross_loss_at_stop=gross_loss,
        estimated_slippage=est_slippage,
        estimated_fees=est_fees,
        estimated_funding=est_funding,
        estimated_net_risk=net_risk,
        risk_per_unit=risk_pu,
        risk_budget_used_percent=net_risk / risk_cash * 100,
        rounding_applied=rounding_applied,
        warnings=warnings,
        assumptions={
            **costs.as_dict(),
            "contract_multiplier": str(M),
            "quantity_step": None if step is None else str(step),
            "leverage": None if L is None else str(L),
            "equity_basis": "vom Nutzer eingegebenes Kapital",
        },
    )
