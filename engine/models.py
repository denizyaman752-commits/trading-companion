"""Grundbausteine der Engine: Richtung, Fehler, Instrument, Kostenannahmen.

Alle Geld-, Preis- und Mengenwerte sind Decimal. Floats werden abgelehnt,
weil 0.1 + 0.2 als Float nicht exakt 0.3 ergibt.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_FLOOR, ROUND_CEILING
from enum import Enum
from typing import Any, Dict, Optional

# Wird in jedem Ergebnis mitgeliefert, damit man später weiß,
# mit welcher Formel-Version ein Wert berechnet wurde.
FORMULA_VERSION = "1.0.0"

SUPPORTED_INSTRUMENT_TYPES = ("linear_perpetual", "linear_delivery")
SUPPORTED_SETTLEMENT = ("USDT", "USDC")


class Side(str, Enum):
    LONG = "LONG"
    SHORT = "SHORT"


class CalculationError(ValueError):
    """Fachlicher Fehler mit festem Code (wie im API-Fehlerformat der Spezifikation)."""

    def __init__(self, code: str, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.details = details or {}


# ---------------------------------------------------------------- Decimal-Helfer

def D(value: Any, name: str = "Wert") -> Decimal:
    """Wandelt Eingaben sicher in Decimal um. Erlaubt: str, int, Decimal.

    Komma wird als Dezimaltrenner akzeptiert ("0,05" -> 0.05).
    """
    if isinstance(value, bool):
        raise CalculationError("INVALID_DECIMAL", f"{name}: True/False ist keine Zahl")
    if isinstance(value, float):
        raise CalculationError(
            "INVALID_DECIMAL",
            f"{name}: Float nicht erlaubt – bitte als Text übergeben, z. B. '0.1'",
        )
    if isinstance(value, Decimal):
        result = value
    elif isinstance(value, int):
        result = Decimal(value)
    elif isinstance(value, str):
        text = value.strip().replace(",", ".")
        if not text:
            raise CalculationError("INVALID_DECIMAL", f"{name}: leer")
        try:
            result = Decimal(text)
        except InvalidOperation:
            raise CalculationError("INVALID_DECIMAL", f"{name}: '{value}' ist keine gültige Zahl")
    else:
        raise CalculationError("INVALID_DECIMAL", f"{name}: Typ {type(value).__name__} nicht erlaubt")
    if not result.is_finite():
        raise CalculationError("INVALID_DECIMAL", f"{name}: NaN/Unendlich nicht erlaubt")
    return result


def positive(value: Any, name: str) -> Decimal:
    d = D(value, name)
    if d <= 0:
        raise CalculationError("VALIDATION_ERROR", f"{name} muss größer als 0 sein", {"field": name})
    return d


def non_negative(value: Any, name: str) -> Decimal:
    d = D(value, name)
    if d < 0:
        raise CalculationError("VALIDATION_ERROR", f"{name} darf nicht negativ sein", {"field": name})
    return d


def optional(value: Any, name: str, check=non_negative) -> Optional[Decimal]:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    return check(value, name)


def floor_to_step(value: Decimal, step: Decimal) -> Decimal:
    """Abrunden auf ein Vielfaches von step (niemals aufrunden)."""
    return (value / step).to_integral_value(rounding=ROUND_FLOOR) * step


def ceil_to_step(value: Decimal, step: Decimal) -> Decimal:
    return (value / step).to_integral_value(rounding=ROUND_CEILING) * step


def parse_side(value: Any) -> Side:
    if isinstance(value, Side):
        return value
    text = str(value).strip().upper()
    if text in ("LONG", "L"):
        return Side.LONG
    if text in ("SHORT", "S"):
        return Side.SHORT
    raise CalculationError("VALIDATION_ERROR", f"Richtung '{value}' unbekannt – LONG oder SHORT")


# ---------------------------------------------------------------- Instrument

@dataclass(frozen=True)
class Instrument:
    """Börsenunabhängiges Instrument (MVP: nur lineare USDT/USDC-Futures).

    quantity_step / price_tick / min_* kommen von der Börse. Fehlen sie,
    wird nicht gerundet und das Ergebnis bekommt eine Warnung.
    """

    symbol: str
    contract_multiplier: Any = "1"
    quantity_step: Any = None
    price_tick: Any = None
    min_quantity: Any = None
    min_notional: Any = None
    settlement_asset: str = "USDT"
    instrument_type: str = "linear_perpetual"

    def __post_init__(self):
        if self.instrument_type not in SUPPORTED_INSTRUMENT_TYPES:
            raise CalculationError(
                "UNSUPPORTED_CONTRACT_TYPE",
                f"'{self.instrument_type}' wird im MVP nicht unterstützt (nur lineare Futures)",
            )
        if self.settlement_asset.upper() not in SUPPORTED_SETTLEMENT:
            raise CalculationError(
                "UNSUPPORTED_CONTRACT_TYPE",
                f"Abrechnung in '{self.settlement_asset}' nicht unterstützt (nur USDT/USDC)",
            )
        object.__setattr__(self, "settlement_asset", self.settlement_asset.upper())
        object.__setattr__(self, "contract_multiplier", positive(self.contract_multiplier, "contract_multiplier"))
        object.__setattr__(self, "quantity_step", optional(self.quantity_step, "quantity_step", positive))
        object.__setattr__(self, "price_tick", optional(self.price_tick, "price_tick", positive))
        object.__setattr__(self, "min_quantity", optional(self.min_quantity, "min_quantity"))
        object.__setattr__(self, "min_notional", optional(self.min_notional, "min_notional"))


# ---------------------------------------------------------------- Kostenannahmen

@dataclass(frozen=True)
class CostAssumptions:
    """Annahmen für geplante Trades. Alle Raten als Dezimalzahl: 0,05 % = "0.0005".

    None bedeutet "nicht angegeben" – nicht "null". Das Ergebnis zeigt dann
    eine Warnung, dass ohne diesen Kostenpunkt gerechnet wurde.

    funding_rate_estimate: geschätzte Funding-Kosten über die geplante Haltedauer
    als Anteil vom Positionswert (positiv = Kosten, negativ = Gutschrift).
    """

    entry_fee_rate: Any = None
    exit_fee_rate: Any = None
    slippage_bps: Any = None
    funding_rate_estimate: Any = None

    def __post_init__(self):
        object.__setattr__(self, "entry_fee_rate", optional(self.entry_fee_rate, "entry_fee_rate"))
        object.__setattr__(self, "exit_fee_rate", optional(self.exit_fee_rate, "exit_fee_rate"))
        object.__setattr__(self, "slippage_bps", optional(self.slippage_bps, "slippage_bps"))
        fr = self.funding_rate_estimate
        object.__setattr__(self, "funding_rate_estimate", None if fr is None else D(fr, "funding_rate_estimate"))
        for rate_name in ("entry_fee_rate", "exit_fee_rate"):
            rate = getattr(self, rate_name)
            if rate is not None and rate >= 1:
                raise CalculationError(
                    "VALIDATION_ERROR",
                    f"{rate_name}={rate} ist zu hoch – Raten als Dezimalzahl angeben (0,05 % = 0.0005)",
                )

    # Werte für die Rechnung: fehlend = 0, aber mit Warnung
    @property
    def fe(self) -> Decimal:
        return self.entry_fee_rate if self.entry_fee_rate is not None else Decimal(0)

    @property
    def fx(self) -> Decimal:
        return self.exit_fee_rate if self.exit_fee_rate is not None else Decimal(0)

    @property
    def slip(self) -> Decimal:
        """Slippage als Faktor: 10 bps = 0.001."""
        return (self.slippage_bps / Decimal(10000)) if self.slippage_bps is not None else Decimal(0)

    @property
    def funding(self) -> Decimal:
        return self.funding_rate_estimate if self.funding_rate_estimate is not None else Decimal(0)

    def warnings(self) -> list:
        w = []
        if self.entry_fee_rate is None or self.exit_fee_rate is None:
            w.append("FEES_NOT_INCLUDED: Ohne (vollständige) Gebühren gerechnet")
        if self.slippage_bps is None:
            w.append("SLIPPAGE_NOT_INCLUDED: Ohne Slippage gerechnet")
        if self.funding_rate_estimate is None:
            w.append("FUNDING_NOT_INCLUDED: Ohne Funding gerechnet")
        else:
            w.append("FUNDING_ESTIMATED: Funding ist eine Schätzung")
        return w

    def as_dict(self) -> Dict[str, Optional[str]]:
        return {
            "entry_fee_rate": _s(self.entry_fee_rate),
            "exit_fee_rate": _s(self.exit_fee_rate),
            "slippage_bps": _s(self.slippage_bps),
            "funding_rate_estimate": _s(self.funding_rate_estimate),
        }


def _s(value: Optional[Decimal]) -> Optional[str]:
    return None if value is None else str(value)


# ---------------------------------------------------------------- Slippage-Helfer

def adverse_entry(side: Side, price: Decimal, slip: Decimal) -> Decimal:
    """Entry wird durch Slippage schlechter: Long teurer, Short billiger."""
    return price * (1 + slip) if side is Side.LONG else price * (1 - slip)


def adverse_exit(side: Side, price: Decimal, slip: Decimal) -> Decimal:
    """Exit wird durch Slippage schlechter: Long billiger verkaufen, Short teurer zurückkaufen."""
    return price * (1 - slip) if side is Side.LONG else price * (1 + slip)
