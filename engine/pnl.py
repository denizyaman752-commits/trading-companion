"""Gewinn/Verlust (PnL) für lineare Futures.

    LONG : PnL = Menge * Multiplier * (Exit - Entry)
    SHORT: PnL = Menge * Multiplier * (Entry - Exit)
    Netto = Brutto - Gebühren - Funding - sonstige Kosten

Vorzeichen bei Kosten: positiv = Kosten, negativ = Gutschrift
(z. B. erhaltenes Funding).

Mehrere Fills: Average-Cost-Methode (gewichteter Durchschnittspreis).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, List, Optional, Sequence

from .models import (
    FORMULA_VERSION,
    CalculationError,
    D,
    Instrument,
    Side,
    non_negative,
    parse_side,
    positive,
)


def gross_pnl(side: Any, quantity: Any, entry: Any, exit_price: Any, multiplier: Any = "1") -> Decimal:
    side = parse_side(side)
    q = positive(quantity, "quantity")
    E = positive(entry, "entry")
    X = positive(exit_price, "exit")
    M = positive(multiplier, "multiplier")
    if side is Side.LONG:
        return q * M * (X - E)
    return q * M * (E - X)


def trading_fee(quantity: Any, price: Any, fee_rate: Any, multiplier: Any = "1") -> Decimal:
    """Gebühr = Positionswert * Gebührenrate (0,05 % = '0.0005')."""
    return positive(quantity, "quantity") * positive(price, "price") * positive(multiplier, "multiplier") * non_negative(fee_rate, "fee_rate")


def r_multiple(net_pnl: Any, initial_risk: Any) -> Optional[Decimal]:
    """Ergebnis in R. Ohne gültiges Anfangsrisiko gibt es kein R (keine Division durch 0)."""
    if initial_risk is None:
        return None
    risk = D(initial_risk, "initial_risk")
    if risk <= 0:
        return None
    return D(net_pnl, "net_pnl") / risk


@dataclass(frozen=True)
class TradePnlResult:
    side: Side
    quantity: Decimal
    entry_price: Decimal
    exit_price: Decimal
    gross_pnl: Decimal
    fees: Optional[Decimal]        # None = Gebühren unbekannt
    funding: Decimal
    other_costs: Decimal
    net_pnl: Decimal
    r_multiple: Optional[Decimal]
    fees_complete: bool
    warnings: List[str] = field(default_factory=list)
    formula_version: str = FORMULA_VERSION


def calculate_trade_pnl(
    side: Any,
    quantity: Any,
    entry: Any,
    exit_price: Any,
    instrument: Instrument,
    entry_fee_rate: Any = None,
    exit_fee_rate: Any = None,
    funding: Any = "0",
    other_costs: Any = "0",
    initial_risk: Any = None,
) -> TradePnlResult:
    """Einfacher Trade: ein Entry, ein Exit, Gebühren als Rate."""
    side = parse_side(side)
    q = positive(quantity, "quantity")
    E = positive(entry, "entry")
    X = positive(exit_price, "exit")
    M = instrument.contract_multiplier
    gross = gross_pnl(side, q, E, X, M)
    fund = D(funding, "funding")
    other = D(other_costs, "other_costs")
    warnings: List[str] = []

    if entry_fee_rate is None or exit_fee_rate is None:
        fees: Optional[Decimal] = None
        fees_complete = False
        known = Decimal(0)
        if entry_fee_rate is not None:
            known += trading_fee(q, E, entry_fee_rate, M)
        if exit_fee_rate is not None:
            known += trading_fee(q, X, exit_fee_rate, M)
        if known:
            fees = known
        warnings.append("FEES_INCOMPLETE: Gebühren unvollständig – Netto-PnL ohne fehlende Gebühren")
    else:
        fees = trading_fee(q, E, entry_fee_rate, M) + trading_fee(q, X, exit_fee_rate, M)
        fees_complete = True

    net = gross - (fees or Decimal(0)) - fund - other
    return TradePnlResult(
        side=side,
        quantity=q,
        entry_price=E,
        exit_price=X,
        gross_pnl=gross,
        fees=fees,
        funding=fund,
        other_costs=other,
        net_pnl=net,
        r_multiple=r_multiple(net, initial_risk),
        fees_complete=fees_complete,
        warnings=warnings,
    )


# ---------------------------------------------------------------- Mehrere Fills

@dataclass(frozen=True)
class Fill:
    """Eine Ausführung. fee = tatsächlich bezahlte Gebühr (None = unbekannt)."""

    quantity: Any
    price: Any
    fee: Any = None

    def __post_init__(self):
        object.__setattr__(self, "quantity", positive(self.quantity, "fill.quantity"))
        object.__setattr__(self, "price", positive(self.price, "fill.price"))
        if self.fee is not None:
            object.__setattr__(self, "fee", D(self.fee, "fill.fee"))


def average_price(fills: Sequence[Fill]) -> Decimal:
    total_qty = sum((f.quantity for f in fills), Decimal(0))
    if total_qty <= 0:
        raise CalculationError("VALIDATION_ERROR", "Keine Menge in den Fills")
    return sum((f.quantity * f.price for f in fills), Decimal(0)) / total_qty


def calculate_fills_pnl(
    side: Any,
    entries: Sequence[Fill],
    exits: Sequence[Fill],
    instrument: Instrument,
    funding: Any = "0",
    other_costs: Any = "0",
    initial_risk: Any = None,
) -> TradePnlResult:
    """Realisierter PnL mit Teil-Entries/-Exits (Average-Cost).

    Wenn weniger verkauft als gekauft wurde, ist der Rest noch offen;
    realisiert wird nur die geschlossene Menge.
    """
    side = parse_side(side)
    if not entries or not exits:
        raise CalculationError("VALIDATION_ERROR", "Mindestens ein Entry und ein Exit nötig")
    entry_qty = sum((f.quantity for f in entries), Decimal(0))
    exit_qty = sum((f.quantity for f in exits), Decimal(0))
    if exit_qty > entry_qty:
        raise CalculationError(
            "VALIDATION_ERROR",
            "Exit-Menge ist größer als Entry-Menge",
            {"entry_qty": str(entry_qty), "exit_qty": str(exit_qty)},
        )
    avg_entry = average_price(entries)
    avg_exit = average_price(exits)
    M = instrument.contract_multiplier
    gross = gross_pnl(side, exit_qty, avg_entry, avg_exit, M)

    warnings: List[str] = []
    all_fills = list(entries) + list(exits)
    fees_complete = all(f.fee is not None for f in all_fills)
    known_fees = sum((f.fee for f in all_fills if f.fee is not None), Decimal(0))
    if not fees_complete:
        warnings.append("FEES_INCOMPLETE: Für mindestens einen Fill fehlt die Gebühr")
    if exit_qty < entry_qty:
        warnings.append(
            f"PARTIALLY_OPEN: {entry_qty - exit_qty} noch offen – nur geschlossene Menge realisiert"
        )
        # Entry-Gebühren nur anteilig für den geschlossenen Teil
        entry_fees = sum((f.fee for f in entries if f.fee is not None), Decimal(0))
        known_fees = known_fees - entry_fees + entry_fees * exit_qty / entry_qty

    fund = D(funding, "funding")
    other = D(other_costs, "other_costs")
    net = gross - known_fees - fund - other
    return TradePnlResult(
        side=side,
        quantity=exit_qty,
        entry_price=avg_entry,
        exit_price=avg_exit,
        gross_pnl=gross,
        fees=known_fees if (fees_complete or known_fees) else None,
        funding=fund,
        other_costs=other,
        net_pnl=net,
        r_multiple=r_multiple(net, initial_risk),
        fees_complete=fees_complete,
        warnings=warnings,
    )
