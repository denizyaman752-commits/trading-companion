"""Trading Companion – Berechnungsengine (MVP: lineare USDT/USDC-Futures).

Reines Python, keine Zusatzpakete. Alle Werte als Decimal.
"""
from .models import (
    FORMULA_VERSION,
    CalculationError,
    CostAssumptions,
    Instrument,
    Side,
    D,
)
from .position_sizing import PositionSizeResult, calculate_position_size
from .risk_reward import RiskRewardResult, calculate_risk_reward
from .pnl import (
    Fill,
    TradePnlResult,
    average_price,
    calculate_fills_pnl,
    calculate_trade_pnl,
    gross_pnl,
    r_multiple,
    trading_fee,
)
from .break_even import BreakEvenResult, calculate_break_even
from .analytics import ClosedTrade, PerformanceStats, summarize

__all__ = [
    "FORMULA_VERSION", "CalculationError", "CostAssumptions", "Instrument", "Side", "D",
    "PositionSizeResult", "calculate_position_size",
    "RiskRewardResult", "calculate_risk_reward",
    "Fill", "TradePnlResult", "average_price", "calculate_fills_pnl",
    "calculate_trade_pnl", "gross_pnl", "r_multiple", "trading_fee",
    "BreakEvenResult", "calculate_break_even",
    "ClosedTrade", "PerformanceStats", "summarize",
]
