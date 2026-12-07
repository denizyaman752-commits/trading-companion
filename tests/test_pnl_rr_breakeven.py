"""PnL, Risk/Reward und Break-even – Referenzfälle von Hand nachgerechnet."""
import random
import unittest
from decimal import Decimal as Dec

from engine import (
    CalculationError,
    CostAssumptions,
    Fill,
    Instrument,
    calculate_break_even,
    calculate_fills_pnl,
    calculate_position_size,
    calculate_risk_reward,
    calculate_trade_pnl,
    gross_pnl,
    r_multiple,
    trading_fee,
)

INST = Instrument("BTC-USDT-PERP")


class Pnl(unittest.TestCase):
    def test_long_gewinn_und_verlust(self):
        self.assertEqual(gross_pnl("LONG", "2", "100", "110"), Dec("20"))
        self.assertEqual(gross_pnl("LONG", "2", "100", "90"), Dec("-20"))

    def test_short_gewinn_und_verlust(self):
        self.assertEqual(gross_pnl("SHORT", "10", "50", "48"), Dec("20"))
        self.assertEqual(gross_pnl("SHORT", "10", "50", "52"), Dec("-20"))

    def test_exit_gleich_entry(self):
        self.assertEqual(gross_pnl("LONG", "3", "100", "100"), Dec("0"))

    def test_multiplier(self):
        # 3 Kontrakte * 10 * (1.5 - 1) = 15
        self.assertEqual(gross_pnl("LONG", "3", "1", "1.5", "10"), Dec("15.0"))

    def test_gebuehren_und_funding(self):
        # Brutto 2*(110-100)=20; Gebühren 200*0.0005 + 220*0.0005 = 0.1+0.11 = 0.21
        # Funding-Kosten 0.05 -> Netto 19.74
        r = calculate_trade_pnl("LONG", "2", "100", "110", INST, "0.0005", "0.0005", funding="0.05")
        self.assertEqual(r.gross_pnl, Dec("20"))
        self.assertEqual(r.fees, Dec("0.2100"))
        self.assertEqual(r.net_pnl, Dec("19.74"))
        self.assertTrue(r.fees_complete)

    def test_funding_gutschrift(self):
        # negatives Funding = Gutschrift -> Netto 20 - 0.21 + 0.05 = 19.84
        r = calculate_trade_pnl("LONG", "2", "100", "110", INST, "0.0005", "0.0005", funding="-0.05")
        self.assertEqual(r.net_pnl, Dec("19.84"))

    def test_fehlende_gebuehren_nicht_als_null(self):
        r = calculate_trade_pnl("LONG", "2", "100", "110", INST)
        self.assertIsNone(r.fees)
        self.assertFalse(r.fees_complete)
        self.assertTrue(any("FEES_INCOMPLETE" in w for w in r.warnings))

    def test_r_multiple(self):
        self.assertEqual(r_multiple("20", "10"), Dec("2"))
        self.assertEqual(r_multiple("-10", "10"), Dec("-1"))
        self.assertEqual(r_multiple("0", "10"), Dec("0"))
        self.assertIsNone(r_multiple("5", "0"))     # keine Division durch 0
        self.assertIsNone(r_multiple("5", None))

    def test_mehrere_fills_average_cost(self):
        # Entries: 1@100 (Fee 0.05), 1@110 (Fee 0.055) -> Ø 105
        # Exit: 2@120 (Fee 0.12) -> Brutto 2*(120-105) = 30, Gebühren 0.225 -> Netto 29.775
        r = calculate_fills_pnl(
            "LONG",
            [Fill("1", "100", "0.05"), Fill("1", "110", "0.055")],
            [Fill("2", "120", "0.12")],
            INST,
            initial_risk="10",
        )
        self.assertEqual(r.entry_price, Dec("105"))
        self.assertEqual(r.gross_pnl, Dec("30"))
        self.assertEqual(r.net_pnl, Dec("29.775"))
        self.assertEqual(r.r_multiple, Dec("2.9775"))

    def test_teil_exit(self):
        # Nur 1 von 2 geschlossen: Brutto 1*(120-105) = 15
        # Entry-Gebühren anteilig 0.105/2 = 0.0525, Exit-Gebühr 0.06 -> Netto 14.8875
        r = calculate_fills_pnl(
            "LONG",
            [Fill("1", "100", "0.05"), Fill("1", "110", "0.055")],
            [Fill("1", "120", "0.06")],
            INST,
        )
        self.assertEqual(r.gross_pnl, Dec("15"))
        self.assertEqual(r.net_pnl, Dec("14.8875"))
        self.assertTrue(any("PARTIALLY_OPEN" in w for w in r.warnings))

    def test_exit_groesser_als_entry(self):
        with self.assertRaises(CalculationError):
            calculate_fills_pnl("LONG", [Fill("1", "100")], [Fill("2", "110")], INST)

    def test_invarianten(self):
        rnd = random.Random(7)
        for _ in range(300):
            q = Dec(rnd.randint(1, 100000)) / 1000
            e = Dec(rnd.randint(1000, 1000000)) / 100
            move = Dec(rnd.randint(1, 5000)) / 100
            up = e + move
            down = e - move if e - move > 0 else e / 2
            # symmetrisch: Long und Short haben gleichen Betrag, entgegengesetztes Vorzeichen
            self.assertEqual(gross_pnl("LONG", q, e, up), -gross_pnl("SHORT", q, e, up))
            # höhere Gebühren verbessern den Netto-PnL nie
            a = calculate_trade_pnl("LONG", q, e, up, INST, "0.0002", "0.0002")
            b = calculate_trade_pnl("LONG", q, e, up, INST, "0.0008", "0.0008")
            self.assertLessEqual(b.net_pnl, a.net_pnl)
            # Netto = Brutto - Gebühren - Funding (exakt reproduzierbar)
            self.assertEqual(a.net_pnl, a.gross_pnl - a.fees - a.funding - a.other_costs)
            self.assertLess(gross_pnl("LONG", q, e, down), 0)


class RiskReward(unittest.TestCase):
    def test_long_brutto(self):
        r = calculate_risk_reward("LONG", "100", "95", "110", INST)
        self.assertEqual(r.gross_rr, Dec("2"))
        self.assertEqual(r.net_rr, Dec("2"))  # ohne Kosten identisch

    def test_short_brutto(self):
        r = calculate_risk_reward("SHORT", "50", "52", "44", INST)
        self.assertEqual(r.gross_rr, Dec("3"))

    def test_long_netto_mit_gebuehren(self):
        # Entry-Fee 0.05, Stop-Fee 0.0475, TP-Fee 0.055
        # Netto-Reward 10 - 0.05 - 0.055 = 9.895; Netto-Risiko 5 + 0.05 + 0.0475 = 5.0975
        # Netto-R:R = 9.895 / 5.0975 = 1.941148 (gerundet)
        c = CostAssumptions(entry_fee_rate="0.0005", exit_fee_rate="0.0005")
        r = calculate_risk_reward("LONG", "100", "95", "110", INST, c)
        self.assertEqual(r.net_reward_per_unit, Dec("9.8950"))
        self.assertEqual(r.net_risk_per_unit, Dec("5.0975"))
        self.assertEqual(r.net_rr.quantize(Dec("0.000001")), Dec("1.941148"))
        self.assertLess(r.net_rr, r.gross_rr)

    def test_netto_risiko_passt_zur_positionsgroesse(self):
        # Beide Module müssen dasselbe Risiko pro Einheit rechnen
        c = CostAssumptions(entry_fee_rate="0.0005", exit_fee_rate="0.0006", slippage_bps="5")
        rr = calculate_risk_reward("SHORT", "50", "52", "44", INST, c)
        ps = calculate_position_size("SHORT", "1000", "1", "50", "52", INST, c)
        self.assertEqual(rr.net_risk_per_unit, ps.risk_per_unit)

    def test_kosten_fressen_gewinn(self):
        # Winziges Ziel, hohe Gebühren -> kein positives Netto-R:R
        c = CostAssumptions(entry_fee_rate="0.001", exit_fee_rate="0.001")
        r = calculate_risk_reward("LONG", "100", "95", "100.1", INST, c)
        self.assertIsNone(r.net_rr)
        self.assertTrue(any("NO_POSITIVE_NET_RR" in w for w in r.warnings))

    def test_falsche_tp_richtung(self):
        for side, tp in (("LONG", "90"), ("SHORT", "55")):
            with self.assertRaises(CalculationError) as ctx:
                calculate_risk_reward(side, "50" if side == "SHORT" else "100",
                                      "52" if side == "SHORT" else "95", tp, INST)
            self.assertEqual(ctx.exception.code, "INVALID_TAKE_PROFIT_DIRECTION")


class BreakEven(unittest.TestCase):
    def test_long(self):
        # X = 100 * 1.0005 / 0.9995 = 100.10005002501...
        r = calculate_break_even("LONG", "100", INST, "0.0005", "0.0005")
        self.assertEqual(r.break_even_price.quantize(Dec("0.00000001")), Dec("100.10005003"))

    def test_short(self):
        # X = 100 * 0.9995 / 1.0005 = 99.90004997501...
        r = calculate_break_even("SHORT", "100", INST, "0.0005", "0.0005")
        self.assertEqual(r.break_even_price.quantize(Dec("0.00000001")), Dec("99.90004998"))

    def test_netto_pnl_am_break_even_ist_null(self):
        for side in ("LONG", "SHORT"):
            r = calculate_break_even(side, "100", INST, "0.0004", "0.0006")
            t = calculate_trade_pnl(side, "1", "100", r.break_even_price, INST, "0.0004", "0.0006")
            self.assertLess(abs(t.net_pnl), Dec("1e-20"))

    def test_ohne_gebuehren_gleich_entry(self):
        r = calculate_break_even("LONG", "100", INST)
        self.assertEqual(r.break_even_price, Dec("100"))
        self.assertTrue(any("FEES_NOT_INCLUDED" in w for w in r.warnings))

    def test_tick_rundung_konservativ(self):
        inst = Instrument("BTC-USDT-PERP", price_tick="0.1")
        long_r = calculate_break_even("LONG", "100", inst, "0.0005", "0.0005")
        short_r = calculate_break_even("SHORT", "100", inst, "0.0005", "0.0005")
        self.assertEqual(long_r.break_even_price_rounded, Dec("100.2"))   # aufgerundet
        self.assertEqual(short_r.break_even_price_rounded, Dec("99.9"))   # abgerundet


if __name__ == "__main__":
    unittest.main()
