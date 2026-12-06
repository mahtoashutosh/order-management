from fastapi import FastAPI, HTTPException, Response, status
from pydantic import BaseModel

from order_management import (
    DuplicateOrderError,
    InsufficientLiquidityError,
    OrderManager,
    OrderNotFoundError,
    Side,
)


class OrderRequest(BaseModel):
    symbol: str
    side: Side
    amount: int
    price: int


class OrderCreated(BaseModel):
    order_id: int


class OrderDetails(BaseModel):
    order_id: int
    symbol: str
    side: Side
    amount: int
    price: int


class PriceCalculation(BaseModel):
    symbol: str
    side: Side
    amount: int
    price: int


def create_app(order_manager: OrderManager | None = None) -> FastAPI:
    manager = order_manager if order_manager is not None else OrderManager()
    app = FastAPI(title="Order Management API", version="1.0.0")

    @app.post(
        "/orders",
        response_model=OrderCreated,
        status_code=status.HTTP_201_CREATED,
    )
    def add_order(order: OrderRequest) -> OrderCreated:
        try:
            order_id = manager.create_order(
                order.symbol, order.side, order.amount, order.price
            )
        except DuplicateOrderError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail=str(exc)
            ) from exc
        return OrderCreated(order_id=order_id)

    @app.delete("/orders/{order_id}", status_code=status.HTTP_204_NO_CONTENT)
    def remove_order(order_id: int) -> Response:
        try:
            manager.remove_order(order_id)
        except OrderNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
            ) from exc
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @app.get("/orders", response_model=list[OrderDetails])
    def get_orders(symbol: str) -> list[OrderDetails]:
        return [
            OrderDetails(
                order_id=order.order_id,
                symbol=order.symbol,
                side=order.side,
                amount=order.amount,
                price=order.price,
            )
            for order in manager.get_orders(symbol)
        ]

    @app.get("/price", response_model=PriceCalculation)
    def calculate_price(symbol: str, side: Side, amount: int) -> PriceCalculation:
        try:
            price = manager.calculate_price(symbol, side, amount)
        except InsufficientLiquidityError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={
                    "message": str(exc),
                    "requested": exc.requested,
                    "available": exc.available,
                },
            ) from exc
        return PriceCalculation(
            symbol=symbol, side=side, amount=amount, price=price
        )

    return app


app = create_app()
