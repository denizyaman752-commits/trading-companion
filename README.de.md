# Trading Companion – Berechnungsengine

**Web-Version (Lotwise):** https://denizyaman752-commits.github.io/ – die einzige veröffentlichte Version. Die alte Adresse `/trading-companion/` leitet dorthin weiter.

Rechner für **lineare Krypto-Futures** (USDT/USDC) mit Long und Short.
Reines Python, **keine Zusatzpakete** nötig. Alle Werte werden mit `Decimal` gerechnet, nicht mit Float.

Nur Berechnung. Keine Signale, kein Auto-Trading, keine Anlageberatung.

## Starten (MacBook, Terminal)

```bash
cd trading-companion                  # Ordner dieses Projekts
python3 -m unittest -v                # alle Tests laufen lassen
python3 rechner.py                    # Rechner starten
```

Wenn am Ende der Tests `OK` steht, stimmen alle Formeln mit den von Hand nachgerechneten Beispielen überein.

## Was der Rechner kann

| Menüpunkt | Ergebnis |
|---|---|
| 1 Positionsgröße + R:R | Menge, Positionswert, geschätzte Margin, Verlust am Stop (brutto/netto), R:R brutto/netto |
| 2 Gewinn/Verlust | Brutto-PnL, Gebühren, Funding, Netto-PnL, Ergebnis in R |
| 3 Break-even | Exit-Preis, bei dem du nach Gebühren bei 0 bist |

Gebühren gibst du im Rechner in **Prozent** ein (0.05 = 0,05 %). Komma oder Punkt sind beide erlaubt.

## Ordner

```
trading_companion/
├── rechner.py                 Terminal-Rechner (nur Ein-/Ausgabe)
├── engine/                    die eigentliche Rechenlogik
│   ├── models.py              Decimal-Helfer, Long/Short, Instrument, Kostenannahmen
│   ├── validation.py          Stop/TP auf der richtigen Seite?
│   ├── position_sizing.py     Positionsgröße inkl. Gebühren, Slippage, Funding
│   ├── risk_reward.py         R:R brutto und netto
│   ├── pnl.py                 PnL, Gebühren, R-Multiple, mehrere Fills (Average-Cost)
│   ├── break_even.py          Break-even-Preis
│   └── analytics.py           Winrate, Profit Factor, Expectancy, Drawdown
└── tests/                     56 Tests mit nachgerechneten Referenzfällen + Vergleich Webseite gegen Python
```

## Die wichtigsten Regeln

- **Long:** Stop unter Entry, TP über Entry. **Short:** umgekehrt. Falsche Eingaben werden abgelehnt, nie still korrigiert.
- **Positionsgröße:** `Menge = Risikobudget / Risiko pro Einheit`. Risiko pro Einheit = Stop-Abstand + Gebühren + Slippage (+ Funding). Danach wird auf den Mengenschritt der Börse **abgerundet**, damit das Budget nie überschritten wird.
- **Hebel** ändert nur die Margin, **nicht** das Risiko.
- **PnL:** Long `Menge × (Exit − Entry)`, Short `Menge × (Entry − Exit)`. Netto = Brutto − Gebühren − Funding.
- **Fehlende Gebühren** werden nicht als 0 behandelt, sondern als Hinweis angezeigt.
- **Liquidationspreis:** bewusst nicht enthalten. Der hängt von den Regeln der jeweiligen Börse ab.
- Jedes Ergebnis enthält `formula_version`, damit alte Berechnungen nachvollziehbar bleiben.

## Engine im eigenen Code nutzen

```python
from engine import Instrument, CostAssumptions, calculate_position_size

inst = Instrument("BTC-USDT-PERP", quantity_step="0.001")
kosten = CostAssumptions(entry_fee_rate="0.0005", exit_fee_rate="0.0005", slippage_bps="5")
r = calculate_position_size("LONG", "1000", "1", "100", "95", inst, kosten, leverage="10")
print(r.quantity, r.estimated_net_risk, r.warnings)
```

Werte immer als **Text** übergeben (`"0.1"`, nicht `0.1`), sonst kommt ein Fehler. Das ist Absicht.

## Nächste Schritte

1. Rechner selbst bei echten Trades benutzen und Ergebnisse mit OKX vergleichen.
2. Einfache Oberfläche ohne Benutzerkonten, zum Testen mit anderen Tradern.
3. Erst bei echtem Interesse: Journal, Datenbank und Web-App laut P0-Spezifikation.
