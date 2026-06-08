#!/usr/bin/env python3
"""
bot/cli.py
==========
Command-line interface for the Binance Futures Testnet trading bot.

All user-supplied arguments are validated before any API call is made.
Errors are printed in a clean human-readable format; full detail always
goes to bot.log.

Usage
-----
  python bot/cli.py ping
  python bot/cli.py balance
  python bot/cli.py position --symbol BTCUSDT
  python bot/cli.py order --symbol BTCUSDT --side BUY  --type MARKET --qty 0.001
  python bot/cli.py order --symbol BTCUSDT --side SELL --type LIMIT  --qty 0.001 --price 99000
  python bot/cli.py order --symbol ETHUSDT --side BUY  --type LIMIT  --qty 0.01  --price 2000 --tif IOC
  python bot/cli.py orders [--symbol BTCUSDT]
  python bot/cli.py cancel --symbol BTCUSDT --order-id 123456789

Flags
-----
  -v / --verbose   Show DEBUG messages on the console (always in bot.log)
  --env PATH       Path to .env file (default: .env)
"""

import argparse
import json
import logging
import sys
from pathlib import Path

from client import BinanceFuturesClient, setup_logging
from binance.error import ClientError, ServerError

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------

# Minimum order quantities per symbol (illustrative — real values vary)
MIN_QTY: dict[str, float] = {
    "BTCUSDT": 0.001,
    "ETHUSDT": 0.001,
    "BNBUSDT": 0.01,
    "SOLUSDT": 0.1,
}
DEFAULT_MIN_QTY = 0.0001


class ValidationError(Exception):
    """Raised when user-supplied arguments fail validation."""


def validate_symbol(symbol: str) -> str:
    """
    Validate trading symbol.
    - Must be non-empty
    - Must be uppercase letters only, e.g. BTCUSDT
    """
    symbol = symbol.strip().upper()
    if not symbol:
        raise ValidationError("--symbol cannot be empty.")
    if not symbol.isalpha():
        raise ValidationError(
            f"--symbol '{symbol}' looks invalid. Expected uppercase letters only, e.g. BTCUSDT."
        )
    return symbol


def validate_side(side: str) -> str:
    """Validate order side is BUY or SELL."""
    side = side.strip().upper()
    if side not in ("BUY", "SELL"):
        raise ValidationError(
            f"--side must be 'BUY' or 'SELL', got '{side}'."
        )
    return side


def validate_order_type(order_type: str) -> str:
    """Validate order type is MARKET or LIMIT."""
    order_type = order_type.strip().upper()
    if order_type not in ("MARKET", "LIMIT"):
        raise ValidationError(
            f"--type must be 'MARKET' or 'LIMIT', got '{order_type}'."
        )
    return order_type


def validate_quantity(qty: float, symbol: str) -> float:
    """
    Validate quantity:
    - Must be a positive number
    - Must meet the symbol's minimum
    """
    if qty <= 0:
        raise ValidationError(
            f"--qty must be a positive number, got {qty}."
        )
    min_qty = MIN_QTY.get(symbol, DEFAULT_MIN_QTY)
    if qty < min_qty:
        raise ValidationError(
            f"--qty {qty} is below the minimum of {min_qty} for {symbol}."
        )
    return qty


def validate_price(price: float | None, order_type: str) -> float | None:
    """
    Validate price:
    - Required and positive for LIMIT orders
    - Must be None / not provided for MARKET orders
    """
    if order_type == "LIMIT":
        if price is None:
            raise ValidationError("--price is required for LIMIT orders.")
        if price <= 0:
            raise ValidationError(
                f"--price must be a positive number, got {price}."
            )
    if order_type == "MARKET" and price is not None:
        raise ValidationError(
            "--price must not be supplied for MARKET orders."
        )
    return price


def validate_tif(tif: str) -> str:
    """Validate time-in-force value."""
    tif = tif.strip().upper()
    if tif not in ("GTC", "IOC", "FOK"):
        raise ValidationError(
            f"--tif must be GTC, IOC, or FOK, got '{tif}'."
        )
    return tif


def validate_order_args(args: argparse.Namespace) -> argparse.Namespace:
    """
    Run all validation checks for the 'order' sub-command.
    Mutates args in place (normalised/upper-cased values) and returns it.
    Raises ValidationError on the first problem found.
    """
    args.symbol = validate_symbol(args.symbol)
    args.side = validate_side(args.side)
    args.type = validate_order_type(args.type)
    args.qty = validate_quantity(args.qty, args.symbol)
    args.price = validate_price(args.price, args.type)
    if args.tif:
        args.tif = validate_tif(args.tif)
    return args


# ---------------------------------------------------------------------------
# Output / error helpers
# ---------------------------------------------------------------------------

def print_json(data: object) -> None:
    print(json.dumps(data, indent=2))


def abort(message: str, exit_code: int = 1) -> None:
    """Print a clean error to stderr and exit."""
    print(f"\n[ERROR] {message}\n", file=sys.stderr)
    sys.exit(exit_code)


def handle_api_error(exc: Exception, context: str) -> None:
    """Log and print a human-readable API error then exit."""
    if isinstance(exc, ClientError):
        logger.error(
            "%s — ClientError | HTTP %s | Binance code=%s | msg=%s",
            context,
            exc.status_code,
            exc.error_code,
            exc.error_message,
        )
        abort(
            f"{context} failed.\n"
            f"  Binance error code : {exc.error_code}\n"
            f"  Message            : {exc.error_message}\n"
            f"  HTTP status        : {exc.status_code}\n"
            f"  (Full detail in bot.log)"
        )
    elif isinstance(exc, ServerError):
        logger.error("%s — ServerError | %s", context, exc)
        abort(
            f"{context} failed — Binance server error.\n"
            f"  Detail: {exc}\n"
            f"  (Full detail in bot.log)"
        )
    else:
        logger.exception("%s — unexpected error", context)
        abort(
            f"{context} failed unexpectedly: {exc}\n"
            f"(Full detail in bot.log)"
        )


# ---------------------------------------------------------------------------
# Sub-command handlers
# ---------------------------------------------------------------------------

def cmd_ping(client: BinanceFuturesClient, _args: argparse.Namespace) -> None:
    logger.info("Command: ping")
    alive = client.ping()
    if alive:
        print("Testnet is reachable.")
    else:
        abort("Testnet is NOT reachable. Check your internet connection.")


def cmd_balance(
    client: BinanceFuturesClient, _args: argparse.Namespace
) -> None:
    logger.info("Command: balance")
    try:
        data = client.get_account_balance()
        print_json(data)
    except (ClientError, ServerError) as exc:
        handle_api_error(exc, "balance")


def cmd_position(
    client: BinanceFuturesClient, args: argparse.Namespace
) -> None:
    try:
        symbol = validate_symbol(args.symbol)
    except ValidationError as exc:
        abort(str(exc))
    logger.info("Command: position | symbol=%s", symbol)
    try:
        data = client.get_position_info(symbol)
        print_json(data)
    except (ClientError, ServerError) as exc:
        handle_api_error(exc, "position")


def cmd_order(
    client: BinanceFuturesClient, args: argparse.Namespace
) -> None:
    # Validate all order arguments before touching the API
    try:
        validate_order_args(args)
    except ValidationError as exc:
        abort(str(exc))

    logger.info(
        "Command: order | symbol=%s side=%s type=%s qty=%s price=%s tif=%s",
        args.symbol, args.side, args.type, args.qty, args.price, args.tif,
    )

    try:
        if args.type == "MARKET":
            response = client.place_market_order(
                symbol=args.symbol,
                side=args.side,
                quantity=args.qty,
            )
        else:  # LIMIT
            tif = args.tif or "GTC"
            response = client.place_limit_order(
                symbol=args.symbol,
                side=args.side,
                quantity=args.qty,
                price=args.price,
                time_in_force=tif,
            )
        print_json(response)
    except (ClientError, ServerError) as exc:
        handle_api_error(exc, f"{args.type} order")


def cmd_orders(
    client: BinanceFuturesClient, args: argparse.Namespace
) -> None:
    symbol = None
    if args.symbol:
        try:
            symbol = validate_symbol(args.symbol)
        except ValidationError as exc:
            abort(str(exc))
    logger.info("Command: orders | symbol=%s", symbol or "ALL")
    try:
        data = client.get_open_orders(symbol=symbol)
        print_json(data)
    except (ClientError, ServerError) as exc:
        handle_api_error(exc, "orders")


def cmd_cancel(
    client: BinanceFuturesClient, args: argparse.Namespace
) -> None:
    try:
        symbol = validate_symbol(args.symbol)
    except ValidationError as exc:
        abort(str(exc))
    if args.order_id <= 0:
        abort("--order-id must be a positive integer.")
    logger.info(
        "Command: cancel | symbol=%s orderId=%d", symbol, args.order_id
    )
    try:
        data = client.cancel_order(symbol=symbol, order_id=args.order_id)
        print_json(data)
    except (ClientError, ServerError) as exc:
        handle_api_error(exc, "cancel")


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bot",
        description=(
            "Binance USDT-M Futures Testnet trading bot.\n\n"
            "Credentials are read from .env (BINANCE_TESTNET_API_KEY,\n"
            "BINANCE_TESTNET_API_SECRET). All activity is logged to bot.log."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python bot/cli.py order --symbol BTCUSDT --side BUY --type MARKET --qty 0.001\n"
            "  python bot/cli.py order --symbol BTCUSDT --side SELL --type LIMIT "
            "--qty 0.001 --price 99000\n"
            "  python bot/cli.py cancel --symbol BTCUSDT --order-id 123456789\n"
        ),
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Show DEBUG-level messages on the console (always in bot.log).",
    )
    parser.add_argument(
        "--env",
        default=".env",
        metavar="PATH",
        help="Path to .env credentials file (default: .env).",
    )

    sub = parser.add_subparsers(dest="command", metavar="COMMAND")
    sub.required = True

    # ping -------------------------------------------------------------------
    sub.add_parser("ping", help="Test connectivity to the Testnet endpoint.")

    # balance ----------------------------------------------------------------
    sub.add_parser("balance", help="Show all USDT-M Futures account balances.")

    # position ---------------------------------------------------------------
    pos_p = sub.add_parser("position", help="Show position risk for a symbol.")
    pos_p.add_argument("--symbol", required=True, metavar="SYM",
                       help="Trading pair, e.g. BTCUSDT.")

    # order ------------------------------------------------------------------
    ord_p = sub.add_parser(
        "order",
        help="Place a MARKET or LIMIT order.",
        description=(
            "Place a MARKET or LIMIT order.\n\n"
            "  --price is required for LIMIT orders and must be omitted for MARKET orders.\n"
            "  --tif   (time-in-force) applies to LIMIT orders only (default: GTC)."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ord_p.add_argument("--symbol", required=True, metavar="SYM",
                       help="Trading pair, e.g. BTCUSDT.")
    ord_p.add_argument("--side", required=True, metavar="SIDE",
                       help="BUY or SELL.")
    ord_p.add_argument("--type", required=True, metavar="TYPE",
                       help="MARKET or LIMIT.")
    ord_p.add_argument("--qty", required=True, type=float, metavar="QTY",
                       help="Quantity in base asset, e.g. 0.001.")
    ord_p.add_argument("--price", type=float, default=None, metavar="PRICE",
                       help="Limit price in USDT (required for LIMIT orders).")
    ord_p.add_argument("--tif", default=None, metavar="TIF",
                       help="Time-in-force for LIMIT orders: GTC (default), IOC, FOK.")

    # orders -----------------------------------------------------------------
    ords_p = sub.add_parser("orders", help="List open orders (optionally by symbol).")
    ords_p.add_argument("--symbol", default=None, metavar="SYM",
                        help="Filter by trading pair (optional).")

    # cancel -----------------------------------------------------------------
    can_p = sub.add_parser("cancel", help="Cancel an open order by ID.")
    can_p.add_argument("--symbol", required=True, metavar="SYM",
                       help="Trading pair, e.g. BTCUSDT.")
    can_p.add_argument("--order-id", required=True, type=int, dest="order_id",
                       metavar="ID", help="Binance order ID to cancel.")

    return parser


# ---------------------------------------------------------------------------
# Dispatch table
# ---------------------------------------------------------------------------

COMMANDS = {
    "ping":     cmd_ping,
    "balance":  cmd_balance,
    "position": cmd_position,
    "order":    cmd_order,
    "orders":   cmd_orders,
    "cancel":   cmd_cancel,
}


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    # Set up logging before anything else so every message is captured
    setup_logging(verbose=args.verbose)
    logger.info("=== Bot started | command=%s ===", args.command)

    # Initialise the API client (loads .env credentials)
    try:
        client = BinanceFuturesClient(env_file=args.env)
    except EnvironmentError as exc:
        # Print a plain message — logging may not be fully ready if this
        # path is hit before setup_logging completes (it won't be, but be safe)
        print(f"\n[ERROR] Credential error: {exc}\n", file=sys.stderr)
        sys.exit(1)

    # Dispatch to the appropriate handler
    handler = COMMANDS.get(args.command)
    if handler is None:
        parser.error(f"Unknown command: {args.command}")

    handler(client, args)
    logger.info("=== Bot finished | command=%s ===", args.command)


if __name__ == "__main__":
    main()
