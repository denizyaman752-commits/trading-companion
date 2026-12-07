"""Long/Short-Prüfung. Es wird nie automatisch umgedreht oder still korrigiert."""
from __future__ import annotations

from decimal import Decimal
from typing import Optional

from .models import CalculationError, Side


def validate_stop(side: Side, entry: Decimal, stop: Decimal) -> None:
    if side is Side.LONG and not stop < entry:
        raise CalculationError(
            "INVALID_STOP_DIRECTION",
            "Bei LONG muss der Stop-Loss UNTER dem Entry liegen",
            {"side": "LONG", "entry": str(entry), "stop": str(stop)},
        )
    if side is Side.SHORT and not stop > entry:
        raise CalculationError(
            "INVALID_STOP_DIRECTION",
            "Bei SHORT muss der Stop-Loss ÜBER dem Entry liegen",
            {"side": "SHORT", "entry": str(entry), "stop": str(stop)},
        )


def validate_take_profit(side: Side, entry: Decimal, take_profit: Optional[Decimal]) -> None:
    if take_profit is None:
        return
    if side is Side.LONG and not take_profit > entry:
        raise CalculationError(
            "INVALID_TAKE_PROFIT_DIRECTION",
            "Bei LONG muss der Take-Profit ÜBER dem Entry liegen",
            {"side": "LONG", "entry": str(entry), "take_profit": str(take_profit)},
        )
    if side is Side.SHORT and not take_profit < entry:
        raise CalculationError(
            "INVALID_TAKE_PROFIT_DIRECTION",
            "Bei SHORT muss der Take-Profit UNTER dem Entry liegen",
            {"side": "SHORT", "entry": str(entry), "take_profit": str(take_profit)},
        )
