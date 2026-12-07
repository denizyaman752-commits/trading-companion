# Lotwise – calculation engine (Trading Companion)

Position size, risk/reward, PnL and break-even calculator for **linear crypto futures** (USDT/USDC), Long and Short.

**▶ Live:** https://denizyaman752-commits.github.io/ (Lotwise calculator) · https://denizyaman752-commits.github.io/trade/ (practice: live charts, paper trading, replay) · English, Deutsch, Türkçe · no login, no real orders

This repository holds the tested Python engine and the tests. The web page itself lives in the repository [`denizyaman752-commits.github.io`](https://github.com/denizyaman752-commits/denizyaman752-commits.github.io) – that is the **only** published version. The old address `/trading-companion/` forwards there.

![Lotwise](screenshot.png)

## What it calculates

| Calculator | Result |
|---|---|
| Position size + R:R | Quantity (rounded down to the exchange's lot step, checked against minimum quantity and minimum order value), position value, estimated margin, loss at stop gross/net incl. fees, slippage and optional funding, R:R gross/net |
| Trade PnL | Gross PnL, fees, funding, net PnL, result in R |
| Break-even | Exit price at which you are at 0 after fees |

## Why it is accurate

- **Exact decimal math.** Python uses `Decimal`, the web version uses big-integer fixed-point with 30 decimal places (native BigInt, or an exact fallback on old phones). No floating-point errors such as `0.1 + 0.2 = 0.30000000000000004`.
- **Costs included.** Fees, slippage and funding are part of the risk, so the stop really costs what you planned.
- **Never above budget.** The quantity is always rounded **down** to the lot step.
- **Wrong inputs are rejected, never silently fixed.** Long: stop below entry. Short: stop above entry.
- **Leverage only changes margin, not risk.**
- **59 tests.** 56 unit tests with hand-calculated reference cases; `tests/test_web_engine.py` runs the calculation code of the published page (`engine.js`) with Node.js and compares it with the Python engine on 600 random cases and 12 edge cases; `tests/test_paper_engine.py` runs 76 hand-calculated checks of the paper-trading engine (`paper.js`): gaps, stop and target in one candle, limit fills, liquidation, funding, replay without future candles.

## Run the Python version

No extra packages needed.

```bash
python3 -m unittest -v     # run all tests
# web vs. Python: put the folder denizyaman752-commits.github.io next to this folder
# (or set LOTWISE_HTML=/path/to/index.html); needs Node.js, otherwise skipped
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
index.html            forwards to the live page (Lotwise)
rechner.py            terminal calculator
engine/               calculation logic
  position_sizing.py  position size incl. fees, slippage, funding
  risk_reward.py      R:R gross and net
  pnl.py              PnL, fees, R-multiple, multiple fills (average cost)
  break_even.py       break-even price
  analytics.py        win rate, profit factor, expectancy, drawdown
  validation.py       stop/TP on the correct side
tests/                56 engine tests, web-vs-Python comparison, paper-trading tests
```

## License

MIT – see [LICENSE](LICENSE). Changes: [CHANGELOG.md](CHANGELOG.md). Found a bug? [Open an issue](https://github.com/denizyaman752-commits/trading-companion/issues).

## Disclaimer

Calculation only. No signals, no auto-trading, no investment advice. Margin and costs are estimates; on price gaps the loss can be larger. Liquidation price is not included because it depends on each exchange's rules.

---

Built by **Deniz Yaman**, Python automation developer. Need a custom trading or data tool? Contact me via my Fiverr or Upwork profile.

German version of this README: [README.de.md](README.de.md)
