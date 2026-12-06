import unittest

from order_management import (
    DuplicateOrderError,
    InsufficientLiquidityError,
    OrderManager,
    OrderNotFoundError,
    Side,
)


class OrderManagerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.manager = OrderManager()

    def test_buy_price_uses_lowest_prices_and_partial_levels(self) -> None:
        self.manager.add_order(1, "JPM", Side.BUY, 20, 20)
        self.manager.add_order(4, "JPM", Side.BUY, 10, 21)

        self.assertEqual(self.manager.calculate_price("JPM", Side.BUY, 10), 200)
        self.assertEqual(self.manager.calculate_price("JPM", Side.BUY, 20), 400)
        self.assertEqual(self.manager.calculate_price("JPM", Side.BUY, 22), 442)

    def test_sell_price_uses_highest_prices_first(self) -> None:
        self.manager.add_order(1, "GOOG", Side.SELL, 12, 25)
        self.manager.add_order(2, "GOOG", Side.SELL, 5, 23)

        self.assertEqual(self.manager.calculate_price("GOOG", Side.SELL, 10), 250)
        self.assertEqual(self.manager.calculate_price("GOOG", Side.SELL, 15), 369)

    def test_orders_at_same_price_share_a_price_level(self) -> None:
        self.manager.add_order(1, "JPM", Side.BUY, 4, 20)
        self.manager.add_order(2, "JPM", Side.BUY, 6, 20)

        self.assertEqual(self.manager.calculate_price("JPM", Side.BUY, 10), 200)

    def test_remove_order_updates_or_removes_its_price_level(self) -> None:
        self.manager.add_order(1, "JPM", Side.BUY, 5, 20)
        self.manager.add_order(2, "JPM", Side.BUY, 5, 20)
        self.manager.add_order(3, "JPM", Side.BUY, 3, 21)

        self.manager.remove_order(1)
        self.assertEqual(self.manager.calculate_price("JPM", Side.BUY, 5), 100)

        self.manager.remove_order(2)
        self.assertEqual(self.manager.calculate_price("JPM", Side.BUY, 3), 63)

    def test_duplicate_order_id_is_rejected(self) -> None:
        self.manager.add_order(1, "JPM", Side.BUY, 5, 20)

        with self.assertRaises(DuplicateOrderError):
            self.manager.add_order(1, "GOOG", Side.SELL, 5, 25)

    def test_create_order_generates_unique_ids(self) -> None:
        first_id = self.manager.create_order("JPM", Side.BUY, 5, 20)
        self.manager.add_order(10, "GOOG", Side.SELL, 5, 25)
        next_id = self.manager.create_order("AMZN", Side.SELL, 3, 10)

        self.assertEqual(first_id, 1)
        self.assertEqual(next_id, 11)

    def test_get_orders_returns_only_matching_symbol_in_id_order(self) -> None:
        self.manager.add_order(3, "JPM", Side.SELL, 4, 22)
        self.manager.add_order(1, "GOOG", Side.BUY, 2, 10)
        self.manager.add_order(2, "JPM", Side.BUY, 5, 20)

        orders = self.manager.get_orders("JPM")

        self.assertEqual([order.order_id for order in orders], [2, 3])
        self.assertTrue(all(order.symbol == "JPM" for order in orders))
        self.assertEqual(self.manager.get_orders("MSFT"), [])

    def test_unknown_order_cannot_be_removed(self) -> None:
        with self.assertRaises(OrderNotFoundError):
            self.manager.remove_order(99)

    def test_insufficient_liquidity_reports_available_amount(self) -> None:
        self.manager.add_order(1, "JPM", Side.BUY, 5, 20)

        with self.assertRaises(InsufficientLiquidityError) as context:
            self.manager.calculate_price("JPM", Side.BUY, 6)

        self.assertEqual(context.exception.requested, 6)
        self.assertEqual(context.exception.available, 5)


if __name__ == "__main__":
    unittest.main()
