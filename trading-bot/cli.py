#!/usr/bin/env python3
"""
cli.py — Command-line interface for the Binance Futures Testnet trading bot.

Usage examples
--------------
  # Ping the Testnet endpoint
  python cli.py ping

  # Show account balances
  python cli.py balance

  # Show positions for a symbol
  python cli.py position --symbol BTCUSDT

  # Place a MARKET BUY order
  python cli.py order market --symbol BTCUSDT --side BUY --qty 0.001

  # Place a MARKET SELL order
  python cli.py order market --symbol BTCUSDT --side SELL --qty 0.001

  # Place a LIMIT BUY order at a specific price
  python cli.py order limit --symbol BTCUSDT --side BUY --qty 0.001 --price 20000 --tif GTC

  # Place a LIMIT SELL order
  python cli.py order limit --symbol ETHUSDT --side SELL --qty 0.01 --price 3500

  # List open orders (all or filtered)
  python cli.py orders
  python cli.py orders --symbol BTCUSDT

  # Cancel an order
  python cli.py cancel --symbol BTCUSDT --order-id 123456789

Credentials are read from environment variables:
  BINANCE_TESTNET_API_KEY
  BINANCE_TESTNET_API_SECRET

Logs are written to bot.log (and mirrored to stdout).
"""

import argparse
import json
import logging
import sys
from pathlib import Path

from client import BinanceFuturesClient, client_from_env
from binance.error import ClientError, ServerError

# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------

LOG_FILE = Path(__file__).parent / "bot.log"

_LOG_FORMAT = (
    "%(asctime)s | %(levelname)-8s | %(name)s | %(funcName)s | %(message)s"
)


def _setup_logging(verbose: bool = False) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    root = logging.getLogger()
    root.setLevel(level)

    # File handler — always DEBUG so nothing is lost
    fh = logging.FileHandler(LOG_FILE, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(logging.Formatter(_LOG_FORMAT))

    # Console handler — respects --verbose flag
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(level)
    ch.setFormatter(logging.Formatter(_LOG_FORMAT))

    root.addHandler(fh)
    root.addHandler(ch)


logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Output helpers
# ---------------------------------------------------------------------------


def _print_json(data: object) -> None:
    print(json.dumps(data, indent=2))


def _handle_api_error(exc: Exception, context: str) -> None:
    if isinstance(exc, ClientError):
        logger.error(
            "%s failed — ClientError: HTTP %s | code=%s | msg=%s",
            context,
            exc.status_code,
            exc.error_code,
            exc.error_message,
        )
        print(
            f"[ERROR] {context}: Binance API error {exc.error_code} — "
            f"{exc.error_message}",
            file=sys.stderr,
        )
    elif isinstance(exc, ServerError):
        logger.error("%s failed — ServerError: %s", context, exc)
        print(f"[ERROR] {context}: Binance server error — {exc}", file=sys.stderr)
    else:
        logger.exception("%s failed with unexpected error", context)
        print(f"[ERROR] {context}: {exc}", file=sys.stderr)


# ---------------------------------------------------------------------------
# Sub-command handlers
# ---------------------------------------------------------------------------


def cmd_ping(client: BinanceFuturesClient, _args: argparse.Namespace) -> int:
    logger.info("Running: ping")
    alive = client.ping()
    if alive:
        print("Testnet is reachable.")
        return 0
    print("[ERROR] Testnet is NOT reachable.", file=sys.stderr)
    return 1


def cmd_balance(
    client: BinanceFuturesClient, _args: argparse.Namespace
) -> int:
    logger.info("Running: balance")
    try:
        balances = client.get_account_balance()
        _print_json(balances)
        return 0
    except (ClientError, ServerError) as exc:
        _handle_api_error(exc, "balance")
        return 1


def cmd_position(
    client: BinanceFuturesClient, args: argparse.Namespace
) -> int:
    logger.info("Running: position | symbol=%s", args.symbol)
    try:
        positions = client.get_position_info(args.symbol)
        _print_json(positions)
        return 0
    except (ClientError, ServerError) as exc:
        _handle_api_error(exc, "position")
        return 1


def cmd_order_market(
    client: BinanceFuturesClient, args: argparse.Namespace
) -> int:
    logger.info(
        "Running: order market | symbol=%s side=%s qty=%s",
        args.symbol,
        args.side,
        args.qty,
    )
    try:
        response = client.place_market_order(
            symbol=args.symbol,
            side=args.side,
            quantity=args.qty,
        )
        _print_json(response)
        return 0
    except (ClientError, ServerError) as exc:
        _handle_api_error(exc, "order market")
        return 1


def cmd_order_limit(
    client: BinanceFuturesClient, args: argparse.Namespace
) -> int:
    logger.info(
        "Running: order limit | symbol=%s side=%s qty=%s price=%s tif=%s",
        args.symbol,
        args.side,
        args.qty,
        args.price,
        args.tif,
    )
    try:
        response = client.place_limit_order(
            symbol=args.symbol,
            side=args.side,
            quantity=args.qty,
            price=args.price,
            time_in_force=args.tif,
        )
        _print_json(response)
        return 0
    except (ClientError, ServerError) as exc:
        _handle_api_error(exc, "order limit")
        return 1


def cmd_orders(
    client: BinanceFuturesClient, args: argparse.Namespace
) -> int:
    symbol = getattr(args, "symbol", None)
    logger.info("Running: orders | symbol=%s", symbol)
    try:
        orders = client.get_open_orders(symbol=symbol)
        _print_json(orders)
        return 0
    except (ClientError, ServerError) as exc:
        _handle_api_error(exc, "orders")
        return 1


def cmd_cancel(
    client: BinanceFuturesClient, args: argparse.Namespace
) -> int:
    logger.info(
        "Running: cancel | symbol=%s orderId=%d", args.symbol, args.order_id
    )
    try:
        response = client.cancel_order(
            symbol=args.symbol, order_id=args.order_id
        )
        _print_json(response)
        return 0
    except (ClientError, ServerError) as exc:
        _handle_api_error(exc, "cancel")
        return 1


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading-bot",
        description=(
            "Binance Futures Testnet (USDT-M) trading bot.\n\n"
            "Credentials are read from environment variables:\n"
            "  BINANCE_TESTNET_API_KEY\n"
            "  BINANCE_TESTNET_API_SECRET"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable DEBUG-level console output (always written to bot.log).",
    )

    sub = parser.add_subparsers(dest="command", metavar="COMMAND")
    sub.required = True

    # -- ping ----------------------------------------------------------------
    sub.add_parser("ping", help="Test connectivity to the Testnet endpoint.")

    # -- balance -------------------------------------------------------------
    sub.add_parser("balance", help="Show all USDT-M account asset balances.")

    # -- position ------------------------------------------------------------
    pos_p = sub.add_parser("position", help="Show open position for a symbol.")
    pos_p.add_argument(
        "--symbol",
        required=True,
        metavar="SYMBOL",
        help="Trading pair (e.g. BTCUSDT).",
    )

    # -- order ---------------------------------------------------------------
    order_p = sub.add_parser("order", help="Place an order.")
    order_sub = order_p.add_subparsers(
        dest="order_type", metavar="TYPE"
    )
    order_sub.required = True

    # order market
    mkt = order_sub.add_parser("market", help="Place a MARKET order.")
    mkt.add_argument(
        "--symbol",
        required=True,
        metavar="SYMBOL",
        help="Trading pair (e.g. BTCUSDT).",
    )
    mkt.add_argument(
        "--side",
        required=True,
        choices=["BUY", "SELL"],
        help="Order side: BUY or SELL.",
    )
    mkt.add_argument(
        "--qty",
        required=True,
        type=float,
        metavar="QTY",
        help="Quantity in base asset (e.g. 0.001 for BTCUSDT).",
    )

    # order limit
    lmt = order_sub.add_parser("limit", help="Place a LIMIT order.")
    lmt.add_argument(
        "--symbol",
        required=True,
        metavar="SYMBOL",
        help="Trading pair (e.g. BTCUSDT).",
    )
    lmt.add_argument(
        "--side",
        required=True,
        choices=["BUY", "SELL"],
        help="Order side: BUY or SELL.",
    )
    lmt.add_argument(
        "--qty",
        required=True,
        type=float,
        metavar="QTY",
        help="Quantity in base asset.",
    )
    lmt.add_argument(
        "--price",
        required=True,
        type=float,
        metavar="PRICE",
        help="Limit price in USDT.",
    )
    lmt.add_argument(
        "--tif",
        default="GTC",
        choices=["GTC", "IOC", "FOK"],
        metavar="TIF",
        help="Time-in-force: GTC (default), IOC, or FOK.",
    )

    # -- orders --------------------------------------------------------------
    orders_p = sub.add_parser("orders", help="List open orders.")
    orders_p.add_argument(
        "--symbol",
        default=None,
        metavar="SYMBOL",
        help="Filter by trading pair (optional).",
    )

    # -- cancel --------------------------------------------------------------
    cancel_p = sub.add_parser("cancel", help="Cancel an open order by ID.")
    cancel_p.add_argument(
        "--symbol",
        required=True,
        metavar="SYMBOL",
        help="Trading pair (e.g. BTCUSDT).",
    )
    cancel_p.add_argument(
        "--order-id",
        required=True,
        type=int,
        dest="order_id",
        metavar="ORDER_ID",
        help="Binance order ID to cancel.",
    )

    return parser


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

COMMAND_MAP = {
    "ping": cmd_ping,
    "balance": cmd_balance,
    "position": cmd_position,
    "orders": cmd_orders,
    "cancel": cmd_cancel,
}

ORDER_COMMAND_MAP = {
    "market": cmd_order_market,
    "limit": cmd_order_limit,
}


def main() -> None:
    parser = _build_parser()
    args = parser.parse_args()

    _setup_logging(verbose=args.verbose)
    logger.info("=== Trading bot started | command=%s ===", args.command)

    try:
        client = client_from_env()
    except EnvironmentError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        logger.critical("Startup aborted: %s", exc)
        sys.exit(1)

    if args.command == "order":
        handler = ORDER_COMMAND_MAP.get(args.order_type)
        if handler is None:
            parser.error(f"Unknown order type: {args.order_type}")
        exit_code = handler(client, args)
    else:
        handler = COMMAND_MAP.get(args.command)
        if handler is None:
            parser.error(f"Unknown command: {args.command}")
        exit_code = handler(client, args)

    logger.info("=== Command finished | exit_code=%d ===", exit_code)
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
