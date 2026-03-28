"""
orders.py – High-level order placement logic.
Wraps BinanceFuturesClient with logging and structured error handling.
"""

import logging
from typing import Any, Dict, Optional
from .client import BinanceFuturesClient, BinanceAPIError

logger = logging.getLogger("trading_bot.orders")


class OrderManager:
    """Orchestrates order creation by type, with full logging."""

    def __init__(self, client: Optional[BinanceFuturesClient] = None):
        self.client = client or BinanceFuturesClient()

    # ------------------------------------------------------------------
    # Internal helper
    # ------------------------------------------------------------------

    def _place(self, **kwargs) -> Dict[str, Any]:
        order_type = kwargs.get("order_type", "UNKNOWN")
        side       = kwargs.get("side", "UNKNOWN")
        symbol     = kwargs.get("symbol", "UNKNOWN")
        qty        = kwargs.get("quantity")
        price      = kwargs.get("price")
        stop_price = kwargs.get("stop_price")

        logger.info(
            "Placing %s %s order | symbol=%s qty=%s price=%s stop_price=%s",
            order_type, side, symbol, qty, price, stop_price,
        )

        try:
            resp = self.client.place_order(**kwargs)
            logger.info(
                "Order placed successfully | orderId=%s status=%s executedQty=%s avgPrice=%s",
                resp.get("orderId"), resp.get("status"),
                resp.get("executedQty"), resp.get("avgPrice"),
            )
            return resp
        except BinanceAPIError as exc:
            logger.error("Order rejected by API | code=%s msg=%s", exc.code, exc.msg)
            raise
        except Exception as exc:
            logger.error("Unexpected error placing order: %s", exc)
            raise

    # ------------------------------------------------------------------
    # Public order methods
    # ------------------------------------------------------------------

    def market_order(self, symbol: str, side: str, quantity: float) -> Dict[str, Any]:
        return self._place(
            symbol=symbol, side=side, order_type="MARKET", quantity=quantity
        )

    def limit_order(self, symbol: str, side: str, quantity: float, price: float) -> Dict[str, Any]:
        return self._place(
            symbol=symbol, side=side, order_type="LIMIT", quantity=quantity, price=price
        )

    def stop_market_order(self, symbol: str, side: str, quantity: float, stop_price: float) -> Dict[str, Any]:
        return self._place(
            symbol=symbol, side=side, order_type="STOP_MARKET",
            quantity=quantity, stop_price=stop_price
        )

    def stop_limit_order(self, symbol: str, side: str, quantity: float, price: float, stop_price: float) -> Dict[str, Any]:
        """Stop-Limit order: triggers at stop_price, then places LIMIT order at price."""
        return self._place(
            symbol=symbol, side=side, order_type="STOP",
            quantity=quantity, price=price, stop_price=stop_price
        )
