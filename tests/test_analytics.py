"""Statistik – Referenzfall von Hand nachgerechnet."""
import unittest
from decimal import Decimal as Dec

from engine import ClosedTrade, summarize


class Analytics(unittest.TestCase):
    def setUp(self):
        # Start 100 | PnL: +10, -5, 0, +20, -15
        # Equity:  110, 105, 105, 125, 110
        # Drawdowns: 110->105 = 5 (4,55 %), 125->110 = 15 (12 %)
        self.trades = [
            ClosedTrade("10", "1", "LONG"),
            ClosedTrade("-5", "-0.5", "SHORT"),
            ClosedTrade("0", "0", "LONG"),
            ClosedTrade("20", "2", "LONG"),
            ClosedTrade("-15", "-1.5", "SHORT"),
        ]
        self.s = summarize(self.trades, "100")

    def test_zaehlung_und_winrate(self):
        self.assertEqual((self.s.wins, self.s.losses, self.s.break_evens), (2, 2, 1))
        self.assertEqual(self.s.win_rate, Dec("40"))

    def test_profit_factor(self):
        self.assertEqual(self.s.profit_factor, Dec("1.5"))   # 30 / 20

    def test_expectancy(self):
        self.assertEqual(self.s.expectancy_r, Dec("0.2"))     # (1-0.5+0+2-1.5)/5
        self.assertEqual(self.s.expectancy_cash, Dec("2"))    # 10/5

    def test_drawdown(self):
        self.assertEqual(self.s.max_drawdown, Dec("15"))
        self.assertEqual(self.s.max_drawdown_percent, Dec("12"))
        self.assertEqual(self.s.equity_curve[-1], Dec("110"))

    def test_long_short_split(self):
        self.assertEqual(self.s.long_net_pnl, Dec("30"))
        self.assertEqual(self.s.short_net_pnl, Dec("-20"))

    def test_keine_verlierer(self):
        s = summarize([ClosedTrade("5"), ClosedTrade("3")], "100")
        self.assertIsNone(s.profit_factor)   # nicht 0 und nicht "unendlich" als Zahl
        self.assertIn("Keine Verlusttrades", s.profit_factor_note)

    def test_leer(self):
        s = summarize([], "100")
        self.assertEqual(s.closed_trades, 0)
        self.assertIsNone(s.win_rate)
        self.assertIsNone(s.expectancy_r)


if __name__ == "__main__":
    unittest.main()
