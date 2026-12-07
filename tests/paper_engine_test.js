/* Tests for the Lotwise paper-trading engine (paper.js). Run: node paper_engine_test.js <folder with engine.js and paper.js>
   Every expected number below is calculated by hand in the comment next to it. */
const path = require("path");
const dir = process.argv[2];
const P = require(path.join(dir, "paper.js"));
const ENG = require(path.join(dir, "engine.js"));
const D = ENG.D;

let failed = 0, passed = 0;
function eq(actual, expected, msg) {
  if (actual && typeof actual === "object" && actual.toPlain) actual = actual.toPlain();
  const ok = (actual === null || expected === null) ? actual === expected : D(String(actual)).sub(String(expected)).abs().le("1e-20");
  if (ok) passed++; else { failed++; console.log("FAIL " + msg + ": got " + actual + ", expected " + expected); }
}
function is(actual, expected, msg) { if (actual === expected) passed++; else { failed++; console.log("FAIL " + msg + ": got " + JSON.stringify(actual) + ", expected " + JSON.stringify(expected)); } }
function throwsCode(fn, code, msg) {
  try { fn(); failed++; console.log("FAIL " + msg + ": no error"); }
  catch (e) { if (e.message === code) passed++; else { failed++; console.log("FAIL " + msg + ": got " + e.message + ", expected " + code); } }
}
const acc = () => P.newAccount("10000");   // taker 0.05 %, maker 0.02 %, slippage 5 bp, maintenance 0.5 %

// 1 ── Market Long, stop-loss inside a candle
{ const st = acc();
  const p = P.marketOrder(st, { side: "LONG", qty: "1", lev: "10", sl: "95", tp: "110" }, "100", 0);
  eq(p.entry, "100.05", "long entry = 100 × 1.0005");
  eq(p.entryFee, "0.050025", "entry fee = 100.05 × 0.05 %");
  eq(p.margin, "10.005", "margin = 100.05 / 10");
  eq(p.liq, "90.54525", "liq = 100.05 × (1 − 0.1 + 0.005)");
  eq(st.cash, "9989.944975", "cash = 10000 − 10.005 − 0.050025");
  const ev = P.onCandle(st, { o: "99", h: "101", l: "94", c: "96" }, 60000);
  const t = ev[0].trade;
  is(t.reason, "SL", "stop hit");
  eq(t.exit, "94.9525", "exit = 95 × 0.9995");
  eq(t.gross, "-5.0975", "gross = (94.9525 − 100.05) × 1");
  eq(t.fees, "0.09750125", "fees = 0.050025 + 94.9525 × 0.05 %");
  eq(t.net, "-5.19500125", "net = gross − fees");
  eq(t.r, "-1", "planned stop → exactly −1 R");
  eq(st.cash, "9994.80499875", "cash = 10000 + net");
  is(t.uncertain, false, "not uncertain");
  // the same trade through the tested PnL formula gives the same net
  const ref = ENG.tradePnl({ side: "LONG", quantity: "1", entry: "100.05", exit: "94.9525", entryFee: "0.0005", exitFee: "0.0005", funding: "0" });
  eq(t.net, ref.net.toPlain(), "net equals engine tradePnl");
}
// 2 ── Gap through the stop: fills at the open, not at the stop
{ const st = acc();
  P.marketOrder(st, { side: "LONG", qty: "1", lev: "5", sl: "95" }, "100", 0);
  const t = P.onCandle(st, { o: "93", h: "94", l: "92", c: "93.5" }, 60000)[0].trade;
  is(t.reason, "SL", "gap stop");
  eq(t.exit, "92.9535", "exit = open 93 × 0.9995 (worse than the stop)");
}
// 3 ── Stop and target inside the same candle → stop, marked uncertain
{ const st = acc();
  P.marketOrder(st, { side: "LONG", qty: "2", lev: "10", sl: "95", tp: "110" }, "100", 0);
  const t = P.onCandle(st, { o: "100", h: "111", l: "94", c: "105" }, 60000)[0].trade;
  is(t.reason, "SL", "worse case taken");
  is(t.uncertain, true, "marked uncertain");
}
// 4 ── Take-profit: exact price, maker fee, no slippage
{ const st = acc();
  P.marketOrder(st, { side: "LONG", qty: "1", lev: "10", sl: "95", tp: "110" }, "100", 0);
  const t = P.onCandle(st, { o: "105", h: "112", l: "104", c: "111" }, 60000)[0].trade;
  is(t.reason, "TP", "target hit");
  eq(t.exit, "110", "exit exactly at TP");
  eq(t.fees, "0.072025", "fees = 0.050025 + 110 × 0.02 %");
  eq(t.net, "9.877975", "net = (110 − 100.05) − 0.072025");
}
// 5 ── Short mirror: stop above, slippage the other way
{ const st = acc();
  const p = P.marketOrder(st, { side: "SHORT", qty: "1", lev: "10", sl: "105", tp: "90" }, "100", 0);
  eq(p.entry, "99.95", "short entry = 100 × 0.9995");
  eq(p.liq, "109.44525", "liq = 99.95 × (1 + 0.1 − 0.005)");
  const t = P.onCandle(st, { o: "101", h: "106", l: "100", c: "104" }, 60000)[0].trade;
  eq(t.exit, "105.0525", "exit = 105 × 1.0005");
  eq(t.gross, "-5.1025", "gross = 99.95 − 105.0525");
}
// 6 ── Short target gap: opens below the TP → fills at the better open
{ const st = acc();
  P.marketOrder(st, { side: "SHORT", qty: "1", lev: "10", sl: "105", tp: "90" }, "100", 0);
  const t = P.onCandle(st, { o: "88", h: "89", l: "87", c: "88" }, 60000)[0].trade;
  is(t.reason, "TP", "short TP on gap");
  eq(t.exit, "88", "filled at the open 88");
}
// 7 ── Limit order: fills at the open when the open is better, margin reserved before
{ const st = acc();
  const o = P.limitOrder(st, { side: "LONG", qty: "1", lev: "10", price: "98", sl: "95" }, 0);
  eq(o.reserved, "9.8196", "reserved = 98/10 + 98 × 0.02 %");
  eq(st.cash, "9990.1804", "cash minus reserved");
  P.onCandle(st, { o: "99", h: "100", l: "98.5", c: "99" }, 60000);
  is(st.position, null, "not touched yet");
  const ev = P.onCandle(st, { o: "97", h: "97.5", l: "96", c: "97" }, 120000);
  is(ev[0].type, "FILL", "filled");
  eq(st.position.entry, "97", "filled at the better open 97");
  eq(st.position.entryFee, "0.0194", "maker fee 97 × 0.02 %");
}
// 8 ── Limit fills inside the candle and the same candle reaches the stop → stop, uncertain
{ const st = acc();
  P.limitOrder(st, { side: "LONG", qty: "1", lev: "10", price: "98", sl: "95", tp: "105" }, 0);
  const ev = P.onCandle(st, { o: "99", h: "106", l: "94", c: "100" }, 60000);
  is(ev[0].type, "FILL", "fill");
  is(ev[1].trade.reason, "SL", "stop in the same candle");
  is(ev[1].trade.uncertain, true, "uncertain");
}
// 9 ── Cancel returns the reserved money
{ const st = acc();
  const o = P.limitOrder(st, { side: "SHORT", qty: "1", lev: "5", price: "102" }, 0);
  P.cancelOrder(st, o.id);
  eq(st.cash, "10000", "all money back");
}
// 10 ── Liquidation without a stop: whole margin lost
{ const st = acc();
  P.marketOrder(st, { side: "LONG", qty: "1", lev: "20" }, "100", 0);   // entry 100.05, liq 100.05 × 0.955 = 95.54775
  const t = P.onCandle(st, { o: "99", h: "99", l: "95", c: "95.5" }, 60000)[0].trade;
  is(t.reason, "LIQ", "liquidated");
  eq(t.gross, "-5.0025", "loss = margin 100.05 / 20");
  eq(st.cash, "9994.947475", "10000 − 5.0025 − entry fee 0.050025");
}
// 11 ── Gap beyond the liquidation price: liquidation (isolated margin caps the loss)
{ const st = acc();
  P.marketOrder(st, { side: "LONG", qty: "1", lev: "20", sl: "97" }, "100", 0);
  const t = P.onCandle(st, { o: "90", h: "91", l: "89", c: "90" }, 60000)[0].trade;
  is(t.reason, "LIQ", "gap past liq");
}
// 12 ── Orders that cannot be placed
{ const st = acc();
  throwsCode(() => P.marketOrder(st, { side: "LONG", qty: "1", lev: "50", sl: "95" }, "100", 0), "SL_BEYOND_LIQ", "stop behind liquidation refused");
  throwsCode(() => P.marketOrder(st, { side: "LONG", qty: "1", lev: "10", sl: "101" }, "100", 0), "SL_LONG", "long stop above entry");
  throwsCode(() => P.marketOrder(st, { side: "SHORT", qty: "1", lev: "10", sl: "99" }, "100", 0), "SL_SHORT", "short stop below entry");
  throwsCode(() => P.marketOrder(st, { side: "LONG", qty: "1000", lev: "1" }, "100", 0), "CASH", "not enough money");
  throwsCode(() => P.marketOrder(st, { side: "LONG", qty: "0.0015", lev: "1", spec: { step: "0.001" } }, "100", 0), "STEP", "quantity not on the step");
  throwsCode(() => P.marketOrder(st, { side: "LONG", qty: "0.01", lev: "1", spec: { minNotional: "5" } }, "100", 0), "MIN_NOTIONAL", "below min order value");
  P.marketOrder(st, { side: "LONG", qty: "1", lev: "10" }, "100", 0);
  throwsCode(() => P.marketOrder(st, { side: "LONG", qty: "1", lev: "10" }, "100", 0), "POSITION_OPEN", "one position at a time");
}
// 13 ── Funding: Long pays a positive rate, Short receives it
{ const st = acc();
  P.marketOrder(st, { side: "LONG", qty: "2", lev: "10" }, "100", 0);
  const ev = P.onCandle(st, { o: "100", h: "101", l: "99", c: "100" }, 60000, { fundingRate: "0.0001" });
  eq(ev[ev.length - 1].amount, "0.02", "2 × 100 × 0.01 %");
  const t = P.closePosition(st, "100", 120000, "MANUAL");
  eq(t.funding, "0.02", "funding in the trade");
  const st2 = acc();
  P.marketOrder(st2, { side: "SHORT", qty: "2", lev: "10" }, "100", 0);
  const ev2 = P.onCandle(st2, { o: "100", h: "101", l: "99", c: "100" }, 60000, { fundingRate: "0.0001" });
  eq(ev2[ev2.length - 1].amount, "-0.02", "short receives");
}
// 14 ── Equity and unrealized PnL
{ const st = acc();
  P.marketOrder(st, { side: "LONG", qty: "1", lev: "10" }, "100", 0);
  eq(P.unrealized(st, "110"), "9.95", "110 − 100.05");
  eq(P.equity(st, "110"), "10009.899975", "cash + margin + unrealized");
}
// 15 ── Size by risk uses the tested engine: never more than the budget
{ const st = acc();
  const q = P.sizeByRisk(st, "LONG", "100", "95", "1", { step: "0.001" });
  const r = ENG.positionSize({ side: "LONG", equity: "10000", riskPercent: "1", entry: "100", stop: "95", qtyStep: "0.001",
    costs: { entryFee: "0.0005", exitFee: "0.0005", slippageBps: "5" } });
  eq(q, r.quantity.toPlain(), "same as calculator");
  P.marketOrder(st, { side: "LONG", qty: q, lev: "10", sl: "95" }, "100", 0);
  const t = P.onCandle(st, { o: "99", h: "99", l: "94", c: "95" }, 60000)[0].trade;
  is(D(t.net).neg().le("100"), true, "loss at stop ≤ 1 % of 10000");
}
// 16 ── Replay never hands out future candles, and "back" restores the account exactly
{ const candles = [];
  for (let i = 0; i < 10; i++) candles.push({ t: i * 60000, o: String(100 + i), h: String(101 + i), l: String(99 + i), c: String(100.5 + i) });
  const rp = new P.Replay(candles, 4);
  is(rp.visible().length, 5, "only candles up to the start");
  is(rp.visible()[4].t, 240000, "last visible = start candle");
  const st = acc();
  P.marketOrder(st, { side: "LONG", qty: "1", lev: "10", tp: "106" }, rp.current().c, rp.current().t + 60000);
  const before = JSON.stringify(st);
  rp.step(st, 60000); rp.step(st, 60000);
  is(rp.visible().length, 7, "two more candles visible");
  is(st.position, null, "TP hit in candle 6 (high 107)");
  let back = rp.back(); back = rp.back();
  is(JSON.stringify(back), before, "back twice = account before");
  is(rp.visible().length, 5, "back to the start candle");
}
// 17 ── Deterministic: same candles and orders → identical account
{ const run = () => { const st = acc(); P.limitOrder(st, { side: "SHORT", qty: "3", lev: "7", price: "101", sl: "104", tp: "95" }, 0);
    [["100", "102", "99", "101"], ["101", "103", "100", "102"], ["102", "102", "94", "95"]].forEach((c, i) =>
      P.onCandle(st, { o: c[0], h: c[1], l: c[2], c: c[3] }, (i + 1) * 60000, { fundingRate: i === 1 ? "0.0002" : null }));
    return JSON.stringify(st); };
  is(run(), run(), "identical");
}
// 18 ── Statistics
{ const st = acc();
  st.trades = [{ net: "20", r: "2" }, { net: "-10", r: "-1" }, { net: "-10", r: "-1" }, { net: "30", r: "3" }];
  const s = P.stats(st);
  eq(s.winRate, "50", "2 of 4");
  eq(s.profitFactor, "2.5", "50 / 20");
  eq(s.expectancy, "7.5", "30 / 4");
  eq(s.avgR, "0.75", "(2 − 1 − 1 + 3) / 4");
  eq(s.maxDrawdown, "0.199600798403193612774451097804", "from 10020 down to 10000: 20 / 10020 × 100");
}
// 19 ── Exchange data parsing
{ const B = P.EXCHANGES.binance, O = P.EXCHANGES.okx;
  const k = B.parseKlines([[1700000000000, "100.1", "101", "99", "100.5", "12.3", 1700000059999, "x", 1, "x", "x", "0"]]);
  is(k[0].t, 1700000000000, "binance time"); is(k[0].c, "100.5", "binance close");
  const w = B.parseWs({ e: "kline", k: { t: 1700000000000, o: "1", h: "2", l: "0.5", c: "1.5", v: "3", x: true } });
  is(w.closed, true, "binance ws closed");
  const ok = O.parseKlines({ code: "0", data: [["1700000060000", "2", "3", "1", "2.5", "10", "0.1", "25", "1"], ["1700000000000", "1", "2", "0.5", "2", "9", "0.09", "20", "1"]] });
  is(ok[0].t, 1700000000000, "okx sorted old → new"); is(ok[1].v, "0.1", "okx volume in coins");
  const sp = O.parseSpec({ data: [{ ctVal: "0.01", lotSz: "0.1", minSz: "0.1", tickSz: "0.1" }] });
  eq(sp.step, "0.001", "okx step in coins = 0.01 × 0.1");
  const bs = B.parseSpec({ symbols: [{ symbol: "BTCUSDT", filters: [{ filterType: "PRICE_FILTER", tickSize: "0.10" },
    { filterType: "LOT_SIZE", stepSize: "0.001", minQty: "0.001" }, { filterType: "MARKET_LOT_SIZE", stepSize: "0.001", minQty: "0.001" },
    { filterType: "MIN_NOTIONAL", notional: "100" }] }] }, "BTC");
  is(bs.minNotional, "100", "binance min notional");
  is(O.klinesUrl("BTC", "1h", { history: true, before: 123 }).indexOf("bar=1H") > 0, true, "okx bar name");
}

console.log(passed + " passed, " + failed + " failed");
process.exit(failed ? 1 : 0);
