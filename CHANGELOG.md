# Changelog

## 1.2 – 2026-12-07
**New: Practice page** (https://denizyaman752-commits.github.io/trade/)
- Live candlestick charts from Binance and OKX public market data (no API key, no account, no real orders possible).
- Paper trading with a virtual account (10,000 USDT): Long/Short, market and limit orders, stop-loss and take-profit, leverage with isolated margin and estimated liquidation, fees, slippage and funding.
- Chart replay: pick a start time, step candle by candle, play/pause, step back (account restored exactly). Future candles are loaded in the background but never shown.
- Honest fill rules: gaps fill at the open, stop-loss and take-profit in the same candle count as stop-loss and are marked "uncertain".
- Journal with notes and statistics (win rate, profit factor, average result, average R, max drawdown). Export/import of the accounts as a file.
- The calculation core is now one shared file (`engine.js`) for the calculator and the practice page.

**Tests**
- `tests/paper_engine_test.js` (76 checks, every number calculated by hand) and `tests/test_paper_engine.py` to run it with the other tests.


## 1.1 – 2026-12-07
**Calculation**
- Web page now checks the exchange's minimum quantity and minimum order value, like the Python engine.
- Optional expected funding (in % of position value) in the position size calculator; it is part of the loss at stop.
- Clear warning box when the risk per trade is above 5 %.
- Works on old iPhones (iOS 11+): exact big-integer fallback when the browser has no BigInt, verified against BigInt on 220,000 operations.

**Tests**
- New `tests/test_web_engine.py`: runs the calculation code of the published page with Node.js and compares it with the Python engine (600 random cases + 12 edge cases).

**For beginners**
- Help button (?) at every input, 4-step guide above the calculator, exchange settings folded away.
- Result sentence: "If the stop is hit you lose about … USDT (… % of your account)".
- "Units" explained (coins, or contracts with a multiplier).
- Lessons made more precise: example before costs, slippage is not a fee, a stop is not guaranteed on price gaps, R:R condition spelled out.
- Reset and "Copy result" buttons.

**Trust**
- One published version only: the old `/trading-companion/` page forwards to Lotwise.
- No Google Fonts any more – the page loads nothing from third parties; inputs never leave the browser.
- MIT license, version number and bug report link in the footer.
- Tabs usable with the keyboard (arrow keys) and labelled for screen readers.

## 1.0 – 2026-12-07
- First public version: position size + R:R, trade PnL, break-even; English, Deutsch, Türkçe.
