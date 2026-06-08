"""
bot/client.py
=============
Binance USDT-M Futures Testnet — API / client layer.

Responsibilities
----------------
- Load credentials securely from .env via python-dotenv
- Initialise the python-binance UMFutures client pointed at Testnet
- Expose clean methods for placing MARKET and LIMIT orders
- Log every action and error to both a rotating file and the root logger
- Raise all Binance exceptions after logging so the CLI layer can handle UX
"""

import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Literal, Optional

from dotenv import load_dotenv
from binance.um_futures import UMFutures
from binance.error import ClientError, ServerError

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

TESTNET_BASE_URL = "https://testnet.binancefuture.com"
LOG_PATH = Path(__file__).parent / "bot.log"
LOG_MAX_BYTES = 5 * 1024 * 1024   # 5 MB per file
LOG_BACKUP_COUNT = 3               # keep bot.log, bot.log.1, bot.log.2, bot.log.3

# Strict literals for type safety
OrderSide = Literal["BUY", "SELL"]
OrderType = Literal["MARKET", "LIMIT"]
TimeInForce = Literal["GTC", "IOC", "FOK"]

# ---------------------------------------------------------------------------
# Module-level logger (inherits handlers set up by setup_logging())
# ---------------------------------------------------------------------------

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Logging helper (called once from cli.py before anything else)
# ---------------------------------------------------------------------------

def setup_logging(verbose: bool = False) -> None:
    """
    Configure root logger with:
      - A rotating file handler (always DEBUG) → bot.log
      - A stream handler (INFO or DEBUG when verbose=True) → stdout/stderr

    Call this exactly once at program start.
    """
    root = logging.getLogger()
    root.setLevel(logging.DEBUG)

    fmt = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(funcName)s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )

    # Rotating file handler — captures everything
    fh = RotatingFileHandler(
        LOG_PATH,
        maxBytes=LOG_MAX_BYTES,
        backupCount=LOG_BACKUP_COUNT,
        encoding="utf-8",
    )
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(fmt)

    # Console handler — respects verbosity flag
    ch = logging.StreamHandler()
    ch.setLevel(logging.DEBUG if verbose else logging.INFO)
    ch.setFormatter(fmt)

    root.addHandler(fh)
    root.addHandler(ch)


# ---------------------------------------------------------------------------
# Client
# ---------------------------------------------------------------------------

class BinanceFuturesClient:
    """
    Thin, well-logged wrapper around python-binance's UMFutures client
    targeting the Binance Futures Testnet (USDT-M).

    Credentials are read from the .env file (or environment) automatically
    when the class is instantiated.

    Environment variables expected
    ------------------------------
    BINANCE_TESTNET_API_KEY
    BINANCE_TESTNET_API_SECRET
    """

    def __init__(self, env_file: str = ".env") -> None:
        self._load_credentials(env_file)
        self._client = UMFutures(
            key=self._api_key,
            secret=self._api_secret,
            base_url=TESTNET_BASE_URL,
        )
        logger.info(
            "BinanceFuturesClient ready | base_url=%s", TESTNET_BASE_URL
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _load_credentials(self, env_file: str) -> None:
        """Load API credentials from .env file and validate they are present."""
        env_path = Path(env_file)
        if env_path.exists():
            load_dotenv(dotenv_path=env_path)
            logger.debug("Loaded credentials from %s", env_path.resolve())
        else:
            # Fall back to already-set environment variables
            logger.warning(
                ".env file not found at %s — falling back to environment variables",
                env_path.resolve(),
            )

        api_key = os.getenv("BINANCE_TESTNET_API_KEY", "").strip()
        api_secret = os.getenv("BINANCE_TESTNET_API_SECRET", "").strip()

        if not api_key:
            raise EnvironmentError(
                "BINANCE_TESTNET_API_KEY is missing. "
                "Add it to your .env file or set it as an environment variable."
            )
        if not api_secret:
            raise EnvironmentError(
                "BINANCE_TESTNET_API_SECRET is missing. "
                "Add it to your .env file or set it as an environment variable."
            )

        self._api_key = api_key
        self._api_secret = api_secret
        logger.debug("Credentials loaded successfully (key length=%d)", len(api_key))

    def _log_client_error(self, action: str, exc: ClientError) -> None:
        logger.error(
            "%s failed — ClientError | HTTP %s | code=%s | msg=%s",
            action,
            exc.status_code,
            exc.error_code,
            exc.error_message,
        )

    def _log_server_error(self, action: str, exc: ServerError) -> None:
        logger.error("%s failed — ServerError | %s", action, exc)

    # ------------------------------------------------------------------
    # Connectivity
    # ------------------------------------------------------------------

    def ping(self) -> bool:
        """Return True if the Testnet REST endpoint is reachable."""
        logger.info("Pinging Testnet endpoint")
        try:
            self._client.ping()
            logger.info("Ping OK")
            return True
        except (ClientError, ServerError) as exc:
            logger.error("Ping failed: %s", exc)
            return False

    # ------------------------------------------------------------------
    # Account information
    # ------------------------------------------------------------------

    def get_account_balance(self) -> list[dict]:
        """Return all USDT-M Futures account asset balances."""
        logger.info("Fetching account balance")
        try:
            result = self._client.balance(recvWindow=6000)
            logger.info("Balance fetch OK — %d asset(s) returned", len(result))
            return result
        except ClientError as exc:
            self._log_client_error("get_account_balance", exc)
            raise
        except ServerError as exc:
            self._log_server_error("get_account_balance", exc)
            raise

    def get_position_info(self, symbol: str) -> list[dict]:
        """Return current position risk data for *symbol*."""
        logger.info("Fetching position info | symbol=%s", symbol)
        try:
            result = self._client.get_position_risk(
                symbol=symbol, recvWindow=6000
            )
            logger.info(
                "Position fetch OK | symbol=%s records=%d", symbol, len(result)
            )
            return result
        except ClientError as exc:
            self._log_client_error(f"get_position_info({symbol})", exc)
            raise
        except ServerError as exc:
            self._log_server_error(f"get_position_info({symbol})", exc)
            raise

    # ------------------------------------------------------------------
    # Order placement
    # ------------------------------------------------------------------

    def place_market_order(
        self,
        symbol: str,
        side: OrderSide,
        quantity: float,
    ) -> dict:
        """
        Place a MARKET order on USDT-M Futures Testnet.

        Parameters
        ----------
        symbol   : Trading pair, e.g. "BTCUSDT"
        side     : "BUY" or "SELL"
        quantity : Contract quantity in base asset (e.g. 0.001 BTC)

        Returns
        -------
        dict
            Raw Binance API response.

        Raises
        ------
        ClientError
            For 4xx responses (bad params, insufficient balance, etc.)
        ServerError
            For 5xx responses (Binance outage, etc.)
        """
        logger.info(
            "Placing MARKET order | symbol=%s side=%s qty=%s",
            symbol, side, quantity,
        )
        params = {
            "symbol": symbol,
            "side": side,
            "type": "MARKET",
            "quantity": quantity,
            "recvWindow": 6000,
        }
        try:
            response = self._client.new_order(**params)
            logger.info(
                "MARKET order placed OK | orderId=%s status=%s avgPrice=%s",
                response.get("orderId"),
                response.get("status"),
                response.get("avgPrice"),
            )
            return response
        except ClientError as exc:
            self._log_client_error(
                f"place_market_order(symbol={symbol}, side={side}, qty={quantity})",
                exc,
            )
            raise
        except ServerError as exc:
            self._log_server_error(
                f"place_market_order(symbol={symbol}, side={side}, qty={quantity})",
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
        Place a LIMIT order on USDT-M Futures Testnet.

        Parameters
        ----------
        symbol        : Trading pair, e.g. "BTCUSDT"
        side          : "BUY" or "SELL"
        quantity      : Contract quantity in base asset
        price         : Limit price in USDT
        time_in_force : "GTC" (default), "IOC", or "FOK"

        Returns
        -------
        dict
            Raw Binance API response.

        Raises
        ------
        ClientError
            For 4xx responses.
        ServerError
            For 5xx responses.
        """
        logger.info(
            "Placing LIMIT order | symbol=%s side=%s qty=%s price=%s tif=%s",
            symbol, side, quantity, price, time_in_force,
        )
        params = {
            "symbol": symbol,
            "side": side,
            "type": "LIMIT",
            "quantity": quantity,
            "price": price,
            "timeInForce": time_in_force,
            "recvWindow": 6000,
        }
        try:
            response = self._client.new_order(**params)
            logger.info(
                "LIMIT order placed OK | orderId=%s status=%s price=%s",
                response.get("orderId"),
                response.get("status"),
                response.get("price"),
            )
            return response
        except ClientError as exc:
            self._log_client_error(
                f"place_limit_order(symbol={symbol}, side={side}, "
                f"qty={quantity}, price={price})",
                exc,
            )
            raise
        except ServerError as exc:
            self._log_server_error(
                f"place_limit_order(symbol={symbol}, side={side}, "
                f"qty={quantity}, price={price})",
                exc,
            )
            raise

    # ------------------------------------------------------------------
    # Order management
    # ------------------------------------------------------------------

    def cancel_order(self, symbol: str, order_id: int) -> dict:
        """Cancel an open order by its Binance order ID."""
        logger.info("Cancelling order | symbol=%s orderId=%d", symbol, order_id)
        try:
            response = self._client.cancel_order(
                symbol=symbol, orderId=order_id, recvWindow=6000
            )
            logger.info(
                "Order cancelled OK | orderId=%s status=%s",
                response.get("orderId"),
                response.get("status"),
            )
            return response
        except ClientError as exc:
            self._log_client_error(
                f"cancel_order(symbol={symbol}, orderId={order_id})", exc
            )
            raise
        except ServerError as exc:
            self._log_server_error(
                f"cancel_order(symbol={symbol}, orderId={order_id})", exc
            )
            raise

    def get_open_orders(self, symbol: Optional[str] = None) -> list[dict]:
        """
        Return all open orders, optionally filtered to *symbol*.

        Parameters
        ----------
        symbol : Optional trading pair filter, e.g. "BTCUSDT"
        """
        logger.info("Fetching open orders | symbol=%s", symbol or "ALL")
        kwargs: dict = {"recvWindow": 6000}
        if symbol:
            kwargs["symbol"] = symbol
        try:
            result = self._client.get_orders(**kwargs)
            logger.info("Open orders fetched | count=%d", len(result))
            return result
        except ClientError as exc:
            self._log_client_error("get_open_orders", exc)
            raise
        except ServerError as exc:
            self._log_server_error("get_open_orders", exc)
            raise
