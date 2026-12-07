"""Prüft, dass die Webseite (Lotwise) genau so rechnet wie die Python-Engine.

Der Test nimmt den Rechenkern direkt aus der veröffentlichten Lotwise-Seite (engine.js),
führt ihn mit Node.js aus und vergleicht 600 Zufallsfälle (Long und Short,
Gebühren, Slippage, Funding, Mengenschritt, Mindestmenge, Mindestwert, Hebel)
mit der Python-Engine. Dazu kommen feste Grenzfälle.

Die Lotwise-Seite wird hier gesucht (erste vorhandene Datei gewinnt):
  1. Umgebungsvariable LOTWISE_HTML
  2. ../denizyaman752-commits.github.io/index.html (Ordner neben diesem Projekt)
Fehlt Node.js oder die Seite, wird der Test übersprungen (mit Hinweis).
"""
import json
import os
import random
import re
import shutil
import subprocess
import unittest
from decimal import Decimal
from pathlib import Path

from engine import (
    CalculationError,
    CostAssumptions,
    Instrument,
    calculate_break_even,
    calculate_position_size,
    calculate_risk_reward,
    calculate_trade_pnl,
)

ROOT = Path(__file__).resolve().parent.parent
KANDIDATEN = [
    os.environ.get("LOTWISE_HTML", ""),
    str(ROOT.parent / "denizyaman752-commits.github.io" / "index.html"),
]
SEITE = next((Path(p) for p in KANDIDATEN if p and Path(p).is_file()), None)
NODE = shutil.which("node")

NODE_RUNNER = r"""
const fs = require("fs");
const code = fs.readFileSync(process.argv[2], "utf8");
const m = {};
new Function("module", code)(m);
const E = m.exports;
const cases = JSON.parse(fs.readFileSync(0, "utf8"));
const s = d => (d === null || d === undefined ? null : d.toPlain());
const run = f => { try { return f(); } catch (e) { return { error: e.code || "JS_ERROR", detail: e.message }; } };
const out = cases.map(c => {
  const costs = { entryFee: c.fe, exitFee: c.fx, slippageBps: c.slip, funding: c.fund };
  return {
    ps: run(() => { const r = E.positionSize({ side: c.side, equity: c.eq, riskPercent: c.rp, entry: c.E, stop: c.S,
            multiplier: c.mult, qtyStep: c.step, leverage: c.lev, minQty: c.minq, minNotional: c.minn, costs });
            return { quantity: s(r.quantity), notional: s(r.notional), gross: s(r.grossLoss), fees: s(r.fees),
                     slippage: s(r.slippage), funding: s(r.funding), net: s(r.netRisk), margin: s(r.margin) }; }),
    rr: run(() => { const r = E.riskReward({ side: c.side, entry: c.E, stop: c.S, takeProfit: c.T, multiplier: c.mult, costs });
            return { gross: s(r.grossRR), net: s(r.netRR) }; }),
    pnl: run(() => { const r = E.tradePnl({ side: c.side, quantity: c.q, entry: c.E, exit: c.T, multiplier: c.mult,
            entryFee: c.fe, exitFee: c.fx, funding: c.pfund, initialRisk: c.irisk });
            return { gross: s(r.gross), fees: s(r.fees), net: s(r.net), r: s(r.r) }; }),
    be: run(() => { const r = E.breakEven({ side: c.side, entry: c.E, multiplier: c.mult, entryFee: c.fe, exitFee: c.fx });
            return { price: s(r.price), move: s(r.movePercent) }; }),
  };
});
process.stdout.write(JSON.stringify(out));
"""


def rechenkern_aus_seite(seite: Path) -> str:
    """Der Rechenkern liegt als engine.js neben der Seite (ältere Versionen: im ersten <script>)."""
    datei = seite.parent / "engine.js"
    if datei.is_file():
        return datei.read_text(encoding="utf-8")
    skript = re.search(r"<script>([\s\S]*?)</script>", seite.read_text(encoding="utf-8")).group(1)
    ende = skript.index("module.exports")
    ende = skript.index("\n", ende)
    return skript[:ende]


def zufallsfaelle(anzahl: int, seed: int = 7):
    rnd = random.Random(seed)

    def zahl(a, b, stellen):
        return f"{rnd.uniform(a, b):.{stellen}f}"

    faelle = []
    for _ in range(anzahl):
        side = rnd.choice(["LONG", "SHORT"])
        e = float(zahl(0.5, 70000, 2))
        dist = e * rnd.uniform(0.002, 0.08)
        S = f"{e - dist:.2f}" if side == "LONG" else f"{e + dist:.2f}"
        reward = dist * rnd.uniform(0.5, 4)
        T = f"{e + reward:.2f}" if side == "LONG" else f"{max(e - reward, e * 0.05):.2f}"
        faelle.append(dict(
            side=side, E=f"{e:.2f}", S=S, T=T,
            fe=rnd.choice([None, "0.0002", "0.0005"]), fx=rnd.choice([None, "0.0005", "0.0002"]),
            slip=rnd.choice([None, "0", "5", "12"]), fund=rnd.choice([None, "0", "0.0003", "-0.0001"]),
            step=rnd.choice([None, "0.001", "0.01", "1"]), lev=rnd.choice([None, "5", "10", "20"]),
            mult=rnd.choice(["1", "0.01", "10"]), eq=zahl(100, 50000, 2), rp=rnd.choice(["0.5", "1", "2", "7"]),
            minq=rnd.choice([None, None, "0.001", "1", "50"]), minn=rnd.choice([None, None, "5", "100", "5000"]),
            q=zahl(0.001, 10, 3), pfund=rnd.choice(["0", "1.5", "-0.7"]), irisk=rnd.choice([None, "20"]),
        ))
    return faelle


def python_ergebnis(c):
    s = lambda d: None if d is None else str(d)

    def run(f):
        try:
            return f()
        except CalculationError as e:
            return {"error": e.code}

    costs = CostAssumptions(c["fe"], c["fx"], c["slip"], c["fund"])

    def ps():
        inst = Instrument("X", contract_multiplier=c["mult"], quantity_step=c["step"],
                          min_quantity=c["minq"], min_notional=c["minn"])
        r = calculate_position_size(c["side"], c["eq"], c["rp"], c["E"], c["S"], inst, costs, leverage=c["lev"])
        return {"quantity": s(r.quantity), "notional": s(r.notional), "gross": s(r.gross_loss_at_stop),
                "fees": s(r.estimated_fees), "slippage": s(r.estimated_slippage), "funding": s(r.estimated_funding),
                "net": s(r.estimated_net_risk), "margin": s(r.estimated_initial_margin)}

    def rr():
        r = calculate_risk_reward(c["side"], c["E"], c["S"], c["T"], Instrument("X", contract_multiplier=c["mult"]), costs)
        return {"gross": s(r.gross_rr), "net": s(r.net_rr)}

    def pnl():
        r = calculate_trade_pnl(c["side"], c["q"], c["E"], c["T"], Instrument("X", contract_multiplier=c["mult"]),
                                c["fe"], c["fx"], funding=c["pfund"], initial_risk=c["irisk"])
        return {"gross": s(r.gross_pnl), "fees": s(r.fees), "net": s(r.net_pnl), "r": s(r.r_multiple)}

    def be():
        r = calculate_break_even(c["side"], c["E"], Instrument("X", contract_multiplier=c["mult"]), c["fe"], c["fx"])
        return {"price": s(r.break_even_price), "move": s(r.move_percent)}

    return {"ps": run(ps), "rr": run(rr), "pnl": run(pnl), "be": run(be)}


@unittest.skipIf(NODE is None, "Node.js nicht installiert – Web-Vergleich übersprungen")
@unittest.skipIf(SEITE is None, "Lotwise-Seite nicht gefunden – Ordner denizyaman752-commits.github.io neben dieses Projekt legen")
class TestWebGleichPython(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kern = ROOT / "tests" / ".lotwise_kern.js"
        cls.kern.write_text(rechenkern_aus_seite(SEITE), encoding="utf-8")
        cls.runner = ROOT / "tests" / ".lotwise_runner.js"
        cls.runner.write_text(NODE_RUNNER, encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        for f in (cls.kern, cls.runner):
            f.unlink(missing_ok=True)

    def web(self, faelle):
        res = subprocess.run([NODE, str(self.runner), str(self.kern)], input=json.dumps(faelle),
                             capture_output=True, text=True, timeout=120, check=True)
        return json.loads(res.stdout)

    def gleich(self, a, b, wo):
        if a is None or b is None:
            self.assertEqual(a, b, wo)
            return
        x, y = Decimal(a), Decimal(b)
        toleranz = abs(y) * Decimal("1e-18") + Decimal("1e-18")   # Rundungsrauschen der 28/30 Nachkommastellen
        self.assertLessEqual(abs(x - y), toleranz, f"{wo}: Web {a} ≠ Python {b}")

    def vergleiche(self, faelle):
        web = self.web(faelle)
        for i, (c, w) in enumerate(zip(faelle, web)):
            py = python_ergebnis(c)
            for teil in ("ps", "rr", "pnl", "be"):
                p, j = py[teil], w[teil]
                wo = f"Fall {i} {teil} {c}"
                if "error" in p or "error" in j:
                    self.assertEqual(p.get("error"), j.get("error"), wo)
                    continue
                for k in p:
                    self.gleich(j[k], p[k], f"{wo} [{k}]")

    def test_600_zufallsfaelle(self):
        self.vergleiche(zufallsfaelle(600))

    def test_grenzfaelle(self):
        basis = dict(side="LONG", E="100", S="95", T="110", fe="0.0005", fx="0.0005", slip="5", fund=None,
                     step="0.001", lev="10", mult="1", eq="1000", rp="1", minq=None, minn=None,
                     q="1", pfund="0", irisk="10")
        faelle = [
            basis,
            {**basis, "side": "SHORT", "S": "105", "T": "90"},
            {**basis, "minq": "5"},                      # unter Mindestmenge
            {**basis, "minn": "1000"},                   # unter Mindestwert
            {**basis, "step": "10"},                     # wird auf 0 abgerundet
            {**basis, "rp": "100"},                      # erlaubte Obergrenze
            {**basis, "S": "100"},                       # Stop = Entry
            {**basis, "side": "SHORT"},                  # Stop auf falscher Seite
            {**basis, "fund": "0.002"},                  # Funding als Kosten
            {**basis, "fund": "-0.001"},                 # Funding als Gutschrift
            {**basis, "fe": None, "fx": None, "slip": None},
            {**basis, "mult": "0.01", "step": "1"},      # Kontrakte statt Coins
        ]
        self.vergleiche(faelle)


if __name__ == "__main__":
    unittest.main()
