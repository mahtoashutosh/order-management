from bisect import bisect_left, insort
from dataclasses import dataclass
from enum import Enum
from threading import RLock


class Side(str, Enum):
    BUY = "Buy"
    SELL = "Sell"


@dataclass(frozen=True)
class Order:
    order_id: int
    symbol: str
    side: Side
    amount: int
    price: int


class DuplicateOrderError(Exception):
    pass


class OrderNotFoundError(Exception):
    pass


class InsufficientLiquidityError(Exception):
    def __init__(self, requested: int, available: int) -> None:
        self.requested = requested
        self.available = available
        super().__init__(
            f"Requested amount {requested} exceeds available amount {available}"
        )


class OrderManager:
    """Thread-safe in-memory order store with price levels sorted for lookups."""

    def __init__(self) -> None:
        self._orders: dict[int, Order] = {}
        self._price_levels: dict[tuple[str, Side], list[int]] = {}
        self._amounts_by_price: dict[tuple[str, Side], dict[int, int]] = {}
        self._next_order_id = 1
        self._lock = RLock()

    def create_order(self, symbol: str, side: Side, amount: int, price: int) -> int:
        with self._lock:
            order_id = self._next_order_id
            self.add_order(order_id, symbol, side, amount, price)
            return order_id

    def add_order(
        self, order_id: int, symbol: str, side: Side, amount: int, price: int
    ) -> None:
        order = Order(order_id, symbol, side, amount, price)
        key = (symbol, side)

        with self._lock:
            if order_id in self._orders:
                raise DuplicateOrderError(f"Order {order_id} already exists")

            levels = self._price_levels.setdefault(key, [])
            amounts = self._amounts_by_price.setdefault(key, {})
            if price not in amounts:
                insort(levels, price)
                amounts[price] = amount
            else:
                amounts[price] += amount
            self._orders[order_id] = order
            self._next_order_id = max(self._next_order_id, order_id + 1)

    def remove_order(self, order_id: int) -> None:
        with self._lock:
            order = self._orders.get(order_id)
            if order is None:
                raise OrderNotFoundError(f"Order {order_id} does not exist")

            key = (order.symbol, order.side)
            amounts = self._amounts_by_price[key]
            remaining = amounts[order.price] - order.amount
            if remaining:
                amounts[order.price] = remaining
            else:
                del amounts[order.price]
                levels = self._price_levels[key]
                levels.pop(bisect_left(levels, order.price))
                if not levels:
                    del self._price_levels[key]
                    del self._amounts_by_price[key]

            del self._orders[order_id]

    def get_orders(self, symbol: str) -> list[Order]:
        with self._lock:
            return sorted(
                (order for order in self._orders.values() if order.symbol == symbol),
                key=lambda order: order.order_id,
            )

    def calculate_price(self, symbol: str, side: Side, amount: int) -> int:
        key = (symbol, side)
        with self._lock:
            levels = self._price_levels.get(key)
            if not levels:
                raise InsufficientLiquidityError(amount, 0)

            ordered_prices = levels if side is Side.BUY else reversed(levels)
            remaining = amount
            total = 0
            available = 0
            for price in ordered_prices:
                level_amount = self._amounts_by_price[key][price]
                available += level_amount
                taken = min(remaining, level_amount)
                total += taken * price
                remaining -= taken
                if remaining == 0:
                    return total

            raise InsufficientLiquidityError(amount, available)
