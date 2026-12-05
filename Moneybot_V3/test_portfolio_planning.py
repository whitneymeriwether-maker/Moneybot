import unittest
from decimal import Decimal
try:
    from .portfolio_planning import universe, fractional_buy, rank_momentum
except ImportError:
    from portfolio_planning import universe, fractional_buy, rank_momentum

class PortfolioPlanningTests(unittest.TestCase):
    def test_universe(self):
        self.assertEqual(universe("spy, QQQ,SPY"), ("SPY", "QQQ"))
        self.assertEqual(len(universe()), 10)
        for invalid in ("", "SPY,,QQQ", "bad symbol", ",".join("A"+str(i) for i in range(501))):
            with self.assertRaises(ValueError):
                universe(invalid)

    def test_fractional_allocation(self):
        qty, amount, fee = fractional_buy("1000", "740", "100")
        self.assertGreater(qty, 0)
        self.assertLess(qty, 1)
        self.assertLessEqual(amount + fee, Decimal("100"))
        self.assertEqual(amount, qty * Decimal("740"))
        self.assertGreaterEqual(fee, amount * Decimal("0.0005"))

    def test_exact_fractional_notional(self):
        for price in ("123.45", "740.1234", "0.123456"):
            qty, amount, fee = fractional_buy("1000", price, "100")
            self.assertEqual(amount, qty * Decimal(price))
            self.assertEqual(qty, qty.quantize(Decimal("0.000001")))
            self.assertLessEqual(amount + fee, Decimal("100"))

    def test_cash_limit(self):
        for cash in ("0", "0.01", "1", "99.99", "1000"):
            qty, amount, fee = fractional_buy(cash, "123.45", "100")
            self.assertLessEqual(amount + fee, min(Decimal(cash), Decimal("100")))
            self.assertGreaterEqual(qty, 0)

    def test_invalid_inputs(self):
        for price in ("0", "-1", "NaN", "Infinity"):
            with self.assertRaises(ValueError):
                fractional_buy("100", price, "50")

    def test_rank(self):
        ranked = rank_momentum({"SPY":"100","QQQ":"100"}, {"SPY":"101","QQQ":"103","IWM":"200"})
        self.assertEqual([s for s, _ in ranked], ["QQQ","SPY"])
        with self.assertRaises(ValueError):
            rank_momentum({"SPY":"0"}, {"SPY":"100"})

if __name__ == "__main__":
    unittest.main()
