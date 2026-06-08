"""
client.py — Binance Futures Testnet API layer.

Wraps python-binance's UMFutures client with typed helpers for
placing MARKET and LIMIT orders on USDT-M Futures Testnet.
"""

import logging
import os
from typing import Literal, Optional

from binance.um_futures import UMFutures
from binance.error import ClientError, ServerError

logger = logging.getLogger(__name__)

TESTNET_BASE_URL = "https://testnet.binancefuture.com"

OrderSide = Literal["BUY", "SELL"]
OrderType = Literal["MARKET", "LIMIT"]
TimeInForce = Literal["GTC", "IOC", "FOK"]


class BinanceFuturesClient:
    """
    Thin wrapper around python-binance UMFutures for Testnet.

    Parameters
    ----------
    api_key : str
        Binance Testnet API key.
    api_secret : str
        Binance Testnet API secret.
    """

    def __init__(self, api_key: str, api_secret: str) -> None:
        self._api_key = api_key
        self._api_secret = api_secret
        self._client = UMFutures(
            key=api_key,
            secret=api_secret,
            base_url=TESTNET_BASE_URL,
        )
        logger.info(
            "BinanceFuturesClient initialised (base_url=%s)", TESTNET_BASE_URL
        )

    # ------------------------------------------------------------------
    # Connectivity helpers
    # ------------------------------------------------------------------

    def ping(self) -> bool:
        """Return True if the Testnet REST endpoint is reachable."""
        try:
            self._client.ping()
            logger.info("Ping successful")
            return True
        except (ClientError, ServerError) as exc:
            logger.error("Ping failed: %s", exc)
            return False

    def get_account_balance(self) -> list[dict]:
        """Return a list of all USDT-M Futures account asset balances."""
        try:
            balances = self._client.balance(recvWindow=6000)
            logger.info("Fetched %d asset balance(s)", len(balances))
            return balances
        except (ClientError, ServerError) as exc:
            logger.error("Failed to fetch account balance: %s", exc)
            raise

    def get_position_info(self, symbol: str) -> list[dict]:
        """Return current position information for *symbol*."""
        try:
            positions = self._client.get_position_risk(
                symbol=symbol, recvWindow=6000
            )
            logger.info(
                "Fetched position info for %s: %d record(s)",
                symbol,
                len(positions),
            )
            return positions
        except (ClientError, ServerError) as exc:
            logger.error(
                "Failed to fetch position info for %s: %s", symbol, exc
            )
            raise

    # ------------------------------------------------------------------
    # Order helpers
    # ------------------------------------------------------------------

    def place_market_order(
        self,
        symbol: str,
        side: OrderSide,
        quantity: float,
    ) -> dict:
        """
        Place a MARKET order.

        Parameters
        ----------
        symbol   : e.g. "BTCUSDT"
        side     : "BUY" or "SELL"
        quantity : contract quantity
        """
        params: dict = {
            "symbol": symbol,
            "side": side,
            "type": "MARKET",
            "quantity": quantity,
            "recvWindow": 6000,
        }
        logger.info(
            "Placing MARKET %s order | symbol=%s qty=%s",
            side,
            symbol,
            quantity,
        )
        try:
            response = self._client.new_order(**params)
            logger.info(
                "MARKET order accepted | orderId=%s status=%s",
                response.get("orderId"),
                response.get("status"),
            )
            return response
        except ClientError as exc:
            logger.error(
                "ClientError placing MARKET %s order for %s: "
                "status=%s code=%s msg=%s",
                side,
                symbol,
                exc.status_code,
                exc.error_code,
                exc.error_message,
            )
            raise
        except ServerError as exc:
            logger.error(
                "ServerError placing MARKET %s order for %s: %s",
                side,
                symbol,
                exc,
            )
            raise

    def place_limit_order(
        self,
        symbol: str,
        side: OrderSide,
        quantity: float,
        price: float,
        time_in_force: TimeInForce = "GTC",
    ) -> dict:
        """
        Place a LIMIT order.

        Parameters
        ----------
        symbol        : e.g. "BTCUSDT"
        side          : "BUY" or "SELL"
        quantity      : contract quantity
        price         : limit price (USDT)
        time_in_force : GTC | IOC | FOK (default: GTC)
        """
        params: dict = {
            "symbol": symbol,
            "side": side,
            "type": "LIMIT",
            "quantity": quantity,
            "price": price,
            "timeInForce": time_in_force,
            "recvWindow": 6000,
        }
        logger.info(
            "Placing LIMIT %s order | symbol=%s qty=%s price=%s tif=%s",
            side,
            symbol,
            quantity,
            price,
            time_in_force,
        )
        try:
            response = self._client.new_order(**params)
            logger.info(
                "LIMIT order accepted | orderId=%s status=%s",
                response.get("orderId"),
                response.get("status"),
            )
            return response
        except ClientError as exc:
            logger.error(
                "ClientError placing LIMIT %s order for %s: "
                "status=%s code=%s msg=%s",
                side,
                symbol,
                exc.status_code,
                exc.error_code,
                exc.error_message,
            )
            raise
        except ServerError as exc:
            logger.error(
                "ServerError placing LIMIT %s order for %s: %s",
                side,
                symbol,
                exc,
            )
            raise

    def cancel_order(self, symbol: str, order_id: int) -> dict:
        """Cancel an open order by its ID."""
        logger.info(
            "Cancelling order | symbol=%s orderId=%d", symbol, order_id
        )
        try:
            response = self._client.cancel_order(
                symbol=symbol, orderId=order_id, recvWindow=6000
            )
            logger.info(
                "Order cancelled | orderId=%s status=%s",
                response.get("orderId"),
                response.get("status"),
            )
            return response
        except ClientError as exc:
            logger.error(
                "ClientError cancelling order %d for %s: "
                "status=%s code=%s msg=%s",
                order_id,
                symbol,
                exc.status_code,
                exc.error_code,
                exc.error_message,
            )
            raise
        except ServerError as exc:
            logger.error(
                "ServerError cancelling order %d for %s: %s",
                order_id,
                symbol,
                exc,
            )
            raise

    def get_open_orders(self, symbol: Optional[str] = None) -> list[dict]:
        """Return all open orders, optionally filtered by symbol."""
        kwargs: dict = {"recvWindow": 6000}
        if symbol:
            kwargs["symbol"] = symbol
        try:
            orders = self._client.get_orders(**kwargs)
            logger.info(
                "Fetched %d open order(s) (symbol=%s)", len(orders), symbol
            )
            return orders
        except (ClientError, ServerError) as exc:
            logger.error("Failed to fetch open orders: %s", exc)
            raise


def client_from_env() -> BinanceFuturesClient:
    """
    Convenience factory that reads credentials from environment variables.

    Environment variables
    ---------------------
    BINANCE_TESTNET_API_KEY
    BINANCE_TESTNET_API_SECRET
    """
    api_key = os.environ.get("BINANCE_TESTNET_API_KEY", "")
    api_secret = os.environ.get("BINANCE_TESTNET_API_SECRET", "")
    if not api_key or not api_secret:
        raise EnvironmentError(
            "Set BINANCE_TESTNET_API_KEY and BINANCE_TESTNET_API_SECRET "
            "before running the bot."
        )
    return BinanceFuturesClient(api_key=api_key, api_secret=api_secret)
