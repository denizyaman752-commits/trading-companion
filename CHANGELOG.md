# Changelog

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
