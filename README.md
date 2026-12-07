# Trading Companion

Position size, risk/reward, PnL and break-even calculator for **linear crypto futures** (USDT/USDC), Long and Short.

**▶ Live demo:** https://denizyaman752-commits.github.io/trading-companion/ · English, Deutsch, Türkçe · no login, nothing is sent anywhere

![Trading Companion](screenshot.png)

## What it calculates

| Calculator | Result |
|---|---|
| Position size + R:R | Quantity (rounded down to the exchange's lot step), position value, estimated margin, loss at stop gross/net, R:R gross/net |
| Trade PnL | Gross PnL, fees, funding, net PnL, result in R |
| Break-even | Exit price at which you are at 0 after fees |

## Why it is accurate

- **Exact decimal math.** Python uses `Decimal`, the web version uses BigInt fixed-point. No floating-point errors such as `0.1 + 0.2 = 0.30000000000000004`.
- **Costs included.** Fees, slippage and funding are part of the risk, so the stop really costs what you planned.
- **Never above budget.** The quantity is always rounded **down** to the lot step.
- **Wrong inputs are rejected, never silently fixed.** Long: stop below entry. Short: stop above entry.
- **Leverage only changes margin, not risk.**
- **56 unit tests** with hand-calculated reference cases. The browser version was checked against the Python engine on 5,000+ random cases with 0 differences.

## Run the Python version

No extra packages needed.

```bash
python3 -m unittest -v     # run all tests
python3 rechner.py         # terminal calculator (German UI)
```

Use the engine in your own code:

```python
from engine import Instrument, CostAssumptions, calculate_position_size

inst = Instrument("BTC-USDT-PERP", quantity_step="0.001")
costs = CostAssumptions(entry_fee_rate="0.0005", exit_fee_rate="0.0005", slippage_bps="5")
r = calculate_position_size("LONG", "1000", "1", "100", "95", inst, costs, leverage="10")
print(r.quantity, r.estimated_net_risk, r.warnings)
```

Pass values as **text** (`"0.1"`, not `0.1`). Floats are rejected on purpose.

## Project structure

```
index.html            web version (single file, runs offline)
rechner.py            terminal calculator
engine/               calculation logic
  position_sizing.py  position size incl. fees, slippage, funding
  risk_reward.py      R:R gross and net
  pnl.py              PnL, fees, R-multiple, multiple fills (average cost)
  break_even.py       break-even price
  analytics.py        win rate, profit factor, expectancy, drawdown
  validation.py       stop/TP on the correct side
tests/                56 tests
```

## Disclaimer

Calculation only. No signals, no auto-trading, no investment advice. Margin and costs are estimates; on price gaps the loss can be larger. Liquidation price is not included because it depends on each exchange's rules.

---

Built by **Deniz Yaman**, Python automation developer. Need a custom trading or data tool? Contact me via my Fiverr or Upwork profile.

German version of this README: [README.de.md](README.de.md)
