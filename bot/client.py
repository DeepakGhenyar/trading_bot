"""
client.py – Low-level Binance Futures REST API client.
Handles authentication (HMAC-SHA256), request signing, and error parsing.
"""

import os
import time
import hmac
import hashlib
import logging
import requests
from typing import Any, Dict, Optional
from pathlib import Path

# Auto-load .env file from the project root (trading_bot/)
try:
    from dotenv import load_dotenv
    _env_path = Path(__file__).resolve().parent.parent / ".env"
    load_dotenv(dotenv_path=_env_path)
except ImportError:
    pass

logger = logging.getLogger("trading_bot.client")

BASE_URL = "https://testnet.binancefuture.com"


class BinanceAPIError(Exception):
    """Raised when the Binance API returns an error response."""
    def __init__(self, code: int, msg: str):
        self.code = code
        self.msg = msg
        super().__init__(f"Binance API Error [{code}]: {msg}")


class BinanceFuturesClient:
    """
    Thin wrapper around Binance Futures Testnet REST API.
    Supports signed (private) and unsigned (public) endpoints.
    """

    def __init__(self, api_key: Optional[str] = None, api_secret: Optional[str] = None):
        self.api_key    = api_key    or os.getenv("BINANCE_API_KEY", "")
        self.api_secret = api_secret or os.getenv("BINANCE_API_SECRET", "")

        self.session = requests.Session()
        self.session.headers.update({
            "X-MBX-APIKEY": self.api_key,
        })

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _sign(self, query_string: str) -> str:
        return hmac.new(
            self.api_secret.encode("utf-8"),
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

    def _request(
        self,
        method: str,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None,
        signed: bool = False,
    ) -> Any:
        params = {k: v for k, v in (params or {}).items() if v is not None}

        if signed:
            if not self.api_key or not self.api_secret:
                raise ValueError("BINANCE_API_KEY and BINANCE_API_SECRET must be set for signed requests.")
            params["timestamp"] = int(time.time() * 1000)
            query_string = "&".join(f"{k}={v}" for k, v in params.items())
            params["signature"] = self._sign(query_string)

        url = f"{BASE_URL}{endpoint}"

        logger.debug("→ %s %s | params: %s", method, endpoint, params)

        try:
            resp = self.session.request(method, url, params=params, timeout=15)
        except requests.exceptions.ConnectionError as exc:
            logger.error("Network error: %s", exc)
            raise ConnectionError(f"Could not connect to Binance Testnet: {exc}") from exc
        except requests.exceptions.Timeout:
            logger.error("Request timed out: %s %s", method, url)
            raise TimeoutError("Binance API request timed out after 15 seconds.")

        # Try parsing JSON regardless of status code
        try:
            data = resp.json()
        except ValueError:
            resp.raise_for_status()
            return resp.text

        if not resp.ok:
            code = data.get("code", resp.status_code)
            msg  = data.get("msg", "Unknown API error")
            logger.error("← API error [%s]: %s", code, msg)
            raise BinanceAPIError(code=code, msg=msg)

        logger.debug("← %s %s | response: %s", resp.status_code, endpoint, data)
        return data

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def ping(self) -> dict:
        """Check API connectivity."""
        return self._request("GET", "/fapi/v1/ping")

    def get_server_time(self) -> dict:
        return self._request("GET", "/fapi/v1/time")

    def get_exchange_info(self) -> dict:
        return self._request("GET", "/fapi/v1/exchangeInfo")

    def get_account(self) -> dict:
        return self._request("GET", "/fapi/v2/account", signed=True)

    def place_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: float,
        price: Optional[float] = None,
        stop_price: Optional[float] = None,
        time_in_force: str = "GTC",
    ) -> dict:
        params: Dict[str, Any] = {
            "symbol":   symbol,
            "side":     side,
            "type":     order_type,
            "quantity": quantity,
        }

        if order_type == "LIMIT":
            params["price"]         = price
            params["timeInForce"]   = time_in_force

        if order_type in ("STOP_MARKET", "TAKE_PROFIT_MARKET"):
            params["stopPrice"] = stop_price

        if order_type == "STOP":
            if not price:
                raise ValueError("Price is required for STOP (stop-limit) orders")
            if not stop_price:
                raise ValueError("Stop price is required for STOP (stop-limit) orders")
            params["price"]       = price
            params["stopPrice"]   = stop_price
            params["timeInForce"] = time_in_force

        return self._request("POST", "/fapi/v1/order", params=params, signed=True)
