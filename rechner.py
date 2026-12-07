"""Trading Companion – Rechner fürs Terminal.

Start:  python3 rechner.py
Alle Berechnungen kommen aus der getesteten Engine (Ordner engine/).
"""
from decimal import Decimal

from engine import (
    CalculationError,
    CostAssumptions,
    Instrument,
    calculate_break_even,
    calculate_position_size,
    calculate_risk_reward,
    calculate_trade_pnl,
)

LINIE = "─" * 46


# ---------------------------------------------------------------- Eingabe-Helfer

def frage(text, pflicht=True):
    while True:
        wert = input(f"  {text}: ").strip()
        if wert or not pflicht:
            return wert or None
        print("  ⚠ Bitte einen Wert eingeben.")


def frage_richtung():
    while True:
        wert = input("  Richtung (L = Long, S = Short): ").strip().upper()
        if wert in ("L", "LONG"):
            return "LONG"
        if wert in ("S", "SHORT"):
            return "SHORT"
        print("  ⚠ Bitte L oder S eingeben.")


def prozent_zu_rate(text):
    """'0,05' (Prozent) -> '0.0005' (Dezimalrate)."""
    if text is None:
        return None
    return str(Decimal(text.replace(",", ".")) / 100)


def frage_kosten(mit_slippage=True):
    print("  Gebühren in % (z. B. 0.05 = 0,05 %). Leer lassen = ohne.")
    fe = frage("Gebühr Entry %", pflicht=False)
    fx = frage("Gebühr Exit  %", pflicht=False)
    slip = None
    if mit_slippage:
        slip = frage("Slippage in Basispunkten (z. B. 5) – leer = ohne", pflicht=False)
    return prozent_zu_rate(fe), prozent_zu_rate(fx), slip


def frage_instrument():
    symbol = frage("Symbol (z. B. BTC-USDT)", pflicht=False) or "MANUELL"
    step = frage("Mengenschritt der Börse (z. B. 0.001) – leer = ungerundet", pflicht=False)
    mult = frage("Contract Multiplier – leer = 1", pflicht=False) or "1"
    return Instrument(symbol, contract_multiplier=mult, quantity_step=step)


# ---------------------------------------------------------------- Anzeige-Helfer

def z(wert, stellen=4):
    if wert is None:
        return "–"
    return f"{wert:,.{stellen}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def menge(wert):
    text = format(wert.normalize(), "f")
    return text.replace(".", ",")


def zeige_warnungen(warnungen):
    if warnungen:
        print("\n  Hinweise:")
        for w in warnungen:
            code, _, text = w.partition(": ")
            print(f"   • {text or code}")


# ---------------------------------------------------------------- Menüpunkte

def positionsgroesse():
    print(f"\n{LINIE}\n  POSITIONSGRÖSSE + RISK/REWARD\n{LINIE}")
    seite = frage_richtung()
    kapital = frage("Kapital (USDT)")
    risiko = frage("Risiko pro Trade in %")
    entry = frage("Entry-Preis")
    stop = frage("Stop-Loss-Preis")
    tp = frage("Take-Profit-Preis – leer = ohne", pflicht=False)
    hebel = frage("Hebel (z. B. 7) – leer = ohne", pflicht=False)
    inst = frage_instrument()
    fe, fx, slip = frage_kosten()
    kosten = CostAssumptions(entry_fee_rate=fe, exit_fee_rate=fx, slippage_bps=slip)

    r = calculate_position_size(seite, kapital, risiko, entry, stop, inst, kosten, leverage=hebel)
    print(f"\n{LINIE}")
    print(f"  {r.side.value}  {inst.symbol}")
    print(LINIE)
    print(f"  Risikobudget           {z(r.risk_budget)} USDT")
    print(f"  Menge                  {menge(r.quantity)}")
    print(f"  Positionswert          {z(r.notional, 2)} USDT")
    if r.estimated_initial_margin is not None:
        print(f"  Margin (geschätzt)     {z(r.estimated_initial_margin, 2)} USDT")
    print(f"  Stop-Abstand           {z(r.stop_distance)} ({z(r.stop_distance_percent, 2)} %)")
    print(f"  Verlust am Stop brutto {z(r.gross_loss_at_stop)} USDT")
    print(f"  + Gebühren (geschätzt) {z(r.estimated_fees)} USDT")
    print(f"  + Slippage (geschätzt) {z(r.estimated_slippage)} USDT")
    print(f"  = Verlust am Stop netto {z(r.estimated_net_risk)} USDT"
          f"  ({z(r.risk_budget_used_percent, 1)} % vom Budget)")

    if tp:
        rr = calculate_risk_reward(seite, entry, stop, tp, inst, kosten)
        gewinn_netto = rr.net_reward_per_unit * r.quantity
        print(LINIE)
        print(f"  Gewinn am TP netto     {z(gewinn_netto)} USDT")
        print(f"  R:R brutto             1 : {z(rr.gross_rr, 2)}")
        netto = "kein Gewinn nach Kosten" if rr.net_rr is None else f"1 : {z(rr.net_rr, 2)}"
        print(f"  R:R netto              {netto}")
    print(LINIE)
    zeige_warnungen(r.warnings)


def trade_pnl():
    print(f"\n{LINIE}\n  GEWINN / VERLUST EINES TRADES\n{LINIE}")
    seite = frage_richtung()
    q = frage("Menge")
    entry = frage("Entry-Preis")
    exit_ = frage("Exit-Preis")
    mult = frage("Contract Multiplier – leer = 1", pflicht=False) or "1"
    fe, fx, _ = frage_kosten(mit_slippage=False)
    funding = frage("Funding in USDT (+ = bezahlt, − = erhalten) – leer = 0", pflicht=False) or "0"
    risiko = frage("Ursprüngliches Risiko in USDT (für R) – leer = ohne", pflicht=False)

    r = calculate_trade_pnl(seite, q, entry, exit_, Instrument("MANUELL", contract_multiplier=mult),
                            fe, fx, funding=funding, initial_risk=risiko)
    print(f"\n{LINIE}")
    print(f"  Brutto-PnL   {z(r.gross_pnl)} USDT")
    print(f"  Gebühren     {z(r.fees)} USDT")
    print(f"  Funding      {z(r.funding)} USDT")
    print(f"  Netto-PnL    {z(r.net_pnl)} USDT")
    if r.r_multiple is not None:
        print(f"  Ergebnis     {z(r.r_multiple, 2)} R")
    print(LINIE)
    zeige_warnungen(r.warnings)


def break_even():
    print(f"\n{LINIE}\n  BREAK-EVEN-PREIS\n{LINIE}")
    seite = frage_richtung()
    entry = frage("Entry-Preis")
    fe, fx, _ = frage_kosten(mit_slippage=False)
    r = calculate_break_even(seite, entry, Instrument("MANUELL"), fe, fx)
    print(f"\n{LINIE}")
    print(f"  Break-even   {z(r.break_even_price, 6)}")
    print(f"  Nötige Bewegung  {z(r.move_percent, 3)} %")
    print(LINIE)
    zeige_warnungen(r.warnings)


# ---------------------------------------------------------------- Hauptmenü

def main():
    menue = {"1": positionsgroesse, "2": trade_pnl, "3": break_even}
    print(f"\n{LINIE}\n  TRADING COMPANION – Rechner (lineare USDT-Futures)\n{LINIE}")
    print("  Nur Berechnung. Keine Signale, keine Anlageberatung.")
    while True:
        print("\n  1  Positionsgröße + Risk/Reward")
        print("  2  Gewinn/Verlust eines Trades")
        print("  3  Break-even-Preis")
        print("  0  Beenden")
        wahl = input("\n  Auswahl: ").strip()
        if wahl == "0":
            print("  Bis dann, Bruder. 👋")
            return
        funktion = menue.get(wahl)
        if not funktion:
            print("  ⚠ Bitte 1, 2, 3 oder 0 eingeben.")
            continue
        try:
            funktion()
        except CalculationError as e:
            print(f"\n  ❌ {e.message}")
        except Exception as e:  # z. B. ungültige Prozentangabe
            print(f"\n  ❌ Eingabe nicht verstanden: {e}")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\n  Beendet.")
