"""Positionsgröße – Referenzfälle von Hand nachgerechnet (nicht aus der Funktion erzeugt)."""
import random
import unittest
from decimal import Decimal as Dec

from engine import CalculationError, CostAssumptions, Instrument, calculate_position_size


class ReferenceCases(unittest.TestCase):
    def test_long_ohne_kosten(self):
        # Kapital 1000, Risiko 1 % = 10 USDT. Stop-Abstand 100-95 = 5. Menge = 10/5 = 2
        inst = Instrument("BTC-USDT-PERP", quantity_step="0.001")
        r = calculate_position_size("LONG", "1000", "1", "100", "95", inst, leverage="10")
        self.assertEqual(r.risk_budget, Dec("10"))
        self.assertEqual(r.quantity, Dec("2"))
        self.assertEqual(r.notional, Dec("200"))            # 2 * 100
        self.assertEqual(r.estimated_initial_margin, Dec("20"))  # 200 / 10
        self.assertEqual(r.estimated_net_risk, Dec("10"))

    def test_short_ohne_kosten(self):
        # 2 % von 1000 = 20. Stop-Abstand 52-50 = 2. Menge = 10
        inst = Instrument("ETH-USDT-PERP", quantity_step="0.01")
        r = calculate_position_size("SHORT", "1000", "2", "50", "52", inst)
        self.assertEqual(r.quantity, Dec("10"))
        self.assertEqual(r.gross_loss_at_stop, Dec("20"))

    def test_king_beispiel(self):
        # Dein Beispiel: 46 USDT, 2 % = 0,92 USDT, 230 Einheiten, 46 USDT Positionswert, 7x
        inst = Instrument("XYZ-USDT-PERP", quantity_step="1")
        r = calculate_position_size("LONG", "46", "2", "0.2", "0.196", inst, leverage="7")
        self.assertEqual(r.risk_budget, Dec("0.92"))
        self.assertEqual(r.quantity, Dec("230"))
        self.assertEqual(r.notional, Dec("46.0"))
        self.assertEqual(r.estimated_initial_margin.quantize(Dec("0.01")), Dec("6.57"))

    def test_long_mit_gebuehren(self):
        # Gebühr pro Einheit = 100*0.0005 + 95*0.0005 = 0.0975
        # Risiko pro Einheit = 5 + 0.0975 = 5.0975
        # Menge roh = 10 / 5.0975 = 1.96174...  -> abgerundet 1.961
        # Netto-Risiko = 1.961 * 5.0975 = 9.9961975
        inst = Instrument("BTC-USDT-PERP", quantity_step="0.001")
        costs = CostAssumptions(entry_fee_rate="0.0005", exit_fee_rate="0.0005")
        r = calculate_position_size("LONG", "1000", "1", "100", "95", inst, costs)
        self.assertEqual(r.risk_per_unit, Dec("5.0975"))
        self.assertEqual(r.quantity, Dec("1.961"))
        self.assertEqual(r.estimated_net_risk, Dec("9.9961975"))
        self.assertEqual(r.estimated_fees, Dec("0.1911975"))  # 1.961 * 0.0975
        self.assertTrue(r.rounding_applied)

    def test_short_mit_gebuehren(self):
        # Gebühr pro Einheit = 50*0.0005 + 52*0.0005 = 0.051; Risiko/Einheit = 2.051
        # Menge roh = 20 / 2.051 = 9.7513... -> 9.75; Netto-Risiko = 19.99725
        inst = Instrument("ETH-USDT-PERP", quantity_step="0.01")
        costs = CostAssumptions(entry_fee_rate="0.0005", exit_fee_rate="0.0005")
        r = calculate_position_size("SHORT", "1000", "2", "50", "52", inst, costs)
        self.assertEqual(r.quantity, Dec("9.75"))
        self.assertEqual(r.estimated_net_risk, Dec("19.99725"))

    def test_long_mit_slippage(self):
        # 10 bps: Entry 100*1.001 = 100.1; Stop-Exit 95*0.999 = 94.905; Verlust/Einheit 5.195
        # Menge = 10/5.195 = 1.9249... -> 1.924; Netto-Risiko = 9.99518; Slippage-Anteil 0.37518
        inst = Instrument("BTC-USDT-PERP", quantity_step="0.001")
        costs = CostAssumptions(slippage_bps="10")
        r = calculate_position_size("LONG", "1000", "1", "100", "95", inst, costs)
        self.assertEqual(r.quantity, Dec("1.924"))
        self.assertEqual(r.estimated_net_risk, Dec("9.99518"))
        self.assertEqual(r.gross_loss_at_stop, Dec("9.620"))
        self.assertEqual(r.estimated_slippage, Dec("0.37518"))

    def test_short_slippage_wirkt_gegen_trader(self):
        # Short: Entry 50*0.999 = 49.95, Stop-Exit 52*1.001 = 52.052 -> 2.102 pro Einheit
        inst = Instrument("ETH-USDT-PERP")
        costs = CostAssumptions(slippage_bps="10")
        r = calculate_position_size("SHORT", "1000", "2", "50", "52", inst, costs)
        self.assertEqual(r.risk_per_unit, Dec("2.102"))

    def test_contract_multiplier(self):
        # 1 Kontrakt = 10 Coins. Risiko/Kontrakt = 5 * 10 = 50 -> 10 / 50 = 0.2
        inst = Instrument("X-USDT-PERP", contract_multiplier="10", quantity_step="0.1")
        r = calculate_position_size("LONG", "1000", "1", "100", "95", inst)
        self.assertEqual(r.quantity, Dec("0.2"))
        self.assertEqual(r.notional, Dec("200.0"))


class Validation(unittest.TestCase):
    inst = Instrument("BTC-USDT-PERP", quantity_step="0.001")

    def assertCode(self, code, fn, *args, **kwargs):
        with self.assertRaises(CalculationError) as ctx:
            fn(*args, **kwargs)
        self.assertEqual(ctx.exception.code, code)

    def test_long_stop_ueber_entry(self):
        self.assertCode("INVALID_STOP_DIRECTION", calculate_position_size,
                        "LONG", "1000", "1", "100", "105", self.inst)

    def test_short_stop_unter_entry(self):
        self.assertCode("INVALID_STOP_DIRECTION", calculate_position_size,
                        "SHORT", "1000", "1", "100", "95", self.inst)

    def test_entry_gleich_stop(self):
        self.assertCode("INVALID_STOP_DIRECTION", calculate_position_size,
                        "LONG", "1000", "1", "100", "100", self.inst)

    def test_risiko_null_oder_negativ(self):
        self.assertCode("VALIDATION_ERROR", calculate_position_size,
                        "LONG", "1000", "0", "100", "95", self.inst)
        self.assertCode("VALIDATION_ERROR", calculate_position_size,
                        "LONG", "1000", "-1", "100", "95", self.inst)

    def test_risiko_ueber_100(self):
        self.assertCode("VALIDATION_ERROR", calculate_position_size,
                        "LONG", "1000", "101", "100", "95", self.inst)

    def test_float_wird_abgelehnt(self):
        self.assertCode("INVALID_DECIMAL", calculate_position_size,
                        "LONG", 1000.0, "1", "100", "95", self.inst)

    def test_nan_wird_abgelehnt(self):
        self.assertCode("INVALID_DECIMAL", calculate_position_size,
                        "LONG", "NaN", "1", "100", "95", self.inst)

    def test_mindestmenge(self):
        inst = Instrument("X", quantity_step="1", min_quantity="300")
        self.assertCode("ORDER_BELOW_MINIMUM", calculate_position_size,
                        "LONG", "46", "2", "0.2", "0.196", inst)

    def test_mindest_positionswert(self):
        inst = Instrument("X", quantity_step="1", min_notional="100")
        self.assertCode("ORDER_BELOW_MINIMUM", calculate_position_size,
                        "LONG", "46", "2", "0.2", "0.196", inst)

    def test_menge_rundet_auf_null(self):
        inst = Instrument("X", quantity_step="10")
        self.assertCode("ORDER_BELOW_MINIMUM", calculate_position_size,
                        "LONG", "1000", "1", "100", "95", inst)

    def test_inverse_nicht_unterstuetzt(self):
        with self.assertRaises(CalculationError) as ctx:
            Instrument("BTC-USD-INV", instrument_type="inverse_perpetual")
        self.assertEqual(ctx.exception.code, "UNSUPPORTED_CONTRACT_TYPE")

    def test_gebuehr_in_prozent_statt_dezimal(self):
        # 0.05 (gemeint 0,05 %) ist plausibel; 5 ist sicher falsch eingegeben
        with self.assertRaises(CalculationError):
            CostAssumptions(entry_fee_rate="5")

    def test_warnungen_ohne_kosten(self):
        r = calculate_position_size("LONG", "1000", "1", "100", "95", self.inst)
        joined = " ".join(r.warnings)
        self.assertIn("FEES_NOT_INCLUDED", joined)
        self.assertIn("SLIPPAGE_NOT_INCLUDED", joined)

    def test_hohe_margin_warnung(self):
        # Mini-Stop -> riesige Position; bei 1x Hebel Margin > Kapital
        r = calculate_position_size("LONG", "100", "1", "100", "99.99", self.inst, leverage="1")
        self.assertTrue(any("MARGIN_EXCEEDS_EQUITY" in w for w in r.warnings))

    def test_komma_als_dezimaltrenner(self):
        r = calculate_position_size("LONG", "1000", "1", "100", "95", self.inst,
                                    CostAssumptions(entry_fee_rate="0,0005", exit_fee_rate="0,0005"))
        self.assertEqual(r.quantity, Dec("1.961"))


class Invariants(unittest.TestCase):
    """Eigenschaften, die für JEDE gültige Eingabe gelten müssen (500 Zufallsfälle)."""

    def test_risiko_nie_ueber_budget_und_hebel_egal(self):
        rnd = random.Random(42)
        steps = ["1", "0.1", "0.01", "0.001", "0.0001"]
        for _ in range(500):
            side = rnd.choice(["LONG", "SHORT"])
            entry = Dec(rnd.randint(100, 10_000_000)) / 1000
            dist = entry * Dec(rnd.randint(1, 200)) / 1000
            stop = entry - dist if side == "LONG" else entry + dist
            if stop <= 0:
                continue
            equity = str(rnd.randint(50, 100_000))
            risk = str(Dec(rnd.randint(1, 500)) / 100)
            inst = Instrument("X", quantity_step=rnd.choice(steps))
            costs = CostAssumptions(
                entry_fee_rate=str(Dec(rnd.randint(0, 10)) / 10000),
                exit_fee_rate=str(Dec(rnd.randint(0, 10)) / 10000),
                slippage_bps=str(rnd.randint(0, 20)),
            )
            try:
                r1 = calculate_position_size(side, equity, risk, entry, stop, inst, costs, leverage="2")
                r2 = calculate_position_size(side, equity, risk, entry, stop, inst, costs, leverage="50")
            except CalculationError as e:
                self.assertEqual(e.code, "ORDER_BELOW_MINIMUM")
                continue
            self.assertLessEqual(r1.estimated_net_risk, r1.risk_budget)
            self.assertLessEqual(r1.quantity, r1.quantity_raw)
            # Hebel ändert Menge und Risiko nicht – nur die Margin
            self.assertEqual(r1.quantity, r2.quantity)
            self.assertEqual(r1.estimated_net_risk, r2.estimated_net_risk)
            self.assertGreater(r1.estimated_initial_margin, r2.estimated_initial_margin)

    def test_hoehere_gebuehren_kleinere_position(self):
        inst = Instrument("X", quantity_step="0.0001")
        low = calculate_position_size("LONG", "1000", "1", "100", "95", inst,
                                      CostAssumptions(entry_fee_rate="0.0002", exit_fee_rate="0.0002"))
        high = calculate_position_size("LONG", "1000", "1", "100", "95", inst,
                                       CostAssumptions(entry_fee_rate="0.001", exit_fee_rate="0.001"))
        self.assertLess(high.quantity, low.quantity)


if __name__ == "__main__":
    unittest.main()


class TestRoundingNoise(unittest.TestCase):
    """Regression: ohne Mengenschritt darf Rundungsrauschen keinen Fehler auslösen."""

    def test_no_step_many_values(self):
        import random
        random.seed(1)
        for _ in range(300):
            side = random.choice(["LONG", "SHORT"])
            e = random.uniform(1, 70000)
            dist = e * random.uniform(0.002, 0.08)
            entry = f"{e:.2f}"
            stop = f"{e - dist:.2f}" if side == "LONG" else f"{e + dist:.2f}"
            kosten = CostAssumptions(random.choice([None, "0.0005"]), random.choice([None, "0.0005"]),
                                     random.choice([None, "5"]))
            r = calculate_position_size(side, f"{random.uniform(100, 50000):.2f}", "1", entry, stop,
                                        Instrument("X"), kosten)
            self.assertLessEqual(r.estimated_net_risk - r.risk_budget, r.risk_budget * Dec("1e-20"))

