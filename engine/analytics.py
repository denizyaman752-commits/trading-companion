"""Performance-Kennzahlen aus geschlossenen Trades.

Definitionen (wie in der Spezifikation, Abschnitt 7):
- Winrate      = Gewinner / alle geschlossenen Trades * 100 (0-PnL = Break-even)
- Profit Factor = Summe Gewinne / |Summe Verluste|  (None, wenn keine Verluste)
- Expectancy    = Durchschnitt der R-Multiples (nur Trades mit gültigem R)
- Max Drawdown  = größter Rückgang der Equity vom bisherigen Höchststand
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, List, Optional, Sequence

from .models import D, Side, parse_side, positive


@dataclass(frozen=True)
class ClosedTrade:
    net_pnl: Any
    r_multiple: Any = None
    side: Any = None

    def __post_init__(self):
        object.__setattr__(self, "net_pnl", D(self.net_pnl, "net_pnl"))
        if self.r_multiple is not None:
            object.__setattr__(self, "r_multiple", D(self.r_multiple, "r_multiple"))
        if self.side is not None:
            object.__setattr__(self, "side", parse_side(self.side))


@dataclass(frozen=True)
class PerformanceStats:
    closed_trades: int
    wins: int
    losses: int
    break_evens: int
    win_rate: Optional[Decimal]
    net_pnl: Decimal
    gross_profit: Decimal
    gross_loss: Decimal
    profit_factor: Optional[Decimal]
    profit_factor_note: str
    average_win: Optional[Decimal]
    average_loss: Optional[Decimal]
    largest_win: Optional[Decimal]
    largest_loss: Optional[Decimal]
    expectancy_r: Optional[Decimal]
    expectancy_cash: Optional[Decimal]
    trades_with_r: int
    max_drawdown: Decimal
    max_drawdown_percent: Optional[Decimal]
    equity_curve: List[Decimal] = field(default_factory=list)
    long_net_pnl: Decimal = Decimal(0)
    short_net_pnl: Decimal = Decimal(0)
    drawdown_method: str = "Equity nach geschlossenen Trades (ohne Intratrade-Drawdown)"


def summarize(trades: Sequence[ClosedTrade], starting_equity: Any) -> PerformanceStats:
    """trades in zeitlicher Reihenfolge übergeben (ältester zuerst)."""
    start = positive(starting_equity, "starting_equity")
    n = len(trades)
    pnls = [t.net_pnl for t in trades]
    winners = [p for p in pnls if p > 0]
    losers = [p for p in pnls if p < 0]
    gross_profit = sum(winners, Decimal(0))
    gross_loss = sum(losers, Decimal(0))

    if losers:
        pf: Optional[Decimal] = gross_profit / abs(gross_loss)
        pf_note = ""
    else:
        pf = None
        pf_note = "Keine Verlusttrades – Profit Factor nicht definiert" if winners else "Keine Daten"

    rs = [t.r_multiple for t in trades if t.r_multiple is not None]

    # Equity-Kurve und Drawdown
    equity = start
    peak = start
    curve = [start]
    max_dd = Decimal(0)
    max_dd_pct: Optional[Decimal] = Decimal(0) if n else None
    for p in pnls:
        equity += p
        curve.append(equity)
        if equity > peak:
            peak = equity
        dd = peak - equity
        if dd > max_dd:
            max_dd = dd
        if peak > 0 and max_dd_pct is not None:
            pct = dd / peak * 100
            if pct > max_dd_pct:
                max_dd_pct = pct

    return PerformanceStats(
        closed_trades=n,
        wins=len(winners),
        losses=len(losers),
        break_evens=n - len(winners) - len(losers),
        win_rate=(Decimal(len(winners)) / n * 100) if n else None,
        net_pnl=sum(pnls, Decimal(0)),
        gross_profit=gross_profit,
        gross_loss=gross_loss,
        profit_factor=pf,
        profit_factor_note=pf_note,
        average_win=(gross_profit / len(winners)) if winners else None,
        average_loss=(gross_loss / len(losers)) if losers else None,
        largest_win=max(winners) if winners else None,
        largest_loss=min(losers) if losers else None,
        expectancy_r=(sum(rs, Decimal(0)) / len(rs)) if rs else None,
        expectancy_cash=(sum(pnls, Decimal(0)) / n) if n else None,
        trades_with_r=len(rs),
        max_drawdown=max_dd,
        max_drawdown_percent=max_dd_pct,
        equity_curve=curve,
        long_net_pnl=sum((t.net_pnl for t in trades if t.side is Side.LONG), Decimal(0)),
        short_net_pnl=sum((t.net_pnl for t in trades if t.side is Side.SHORT), Decimal(0)),
    )
