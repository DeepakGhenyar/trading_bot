#!/usr/bin/env python3
"""
cli.py – Command-line interface for the Binance Futures Trading Bot.

Usage examples:
  # Market BUY
  python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

  # Limit SELL
  python cli.py --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.01 --price 3000

  # Stop-Market BUY
  python cli.py --symbol BTCUSDT --side BUY --type STOP_MARKET --quantity 0.001 --stop-price 80000

  # Dry-run (no real API call)
  python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001 --dry-run
"""

import sys
import os
import json
import argparse
import logging
from datetime import datetime, timezone

# ── make sure we can import `bot` from this file's directory ─────────────────
sys.path.insert(0, os.path.dirname(__file__))

from bot.logging_config import setup_logging
from bot.validators    import validate_order_args, ValidationError
from bot.client        import BinanceFuturesClient, BinanceAPIError
from bot.orders        import OrderManager

# ── pretty colours (no external deps) ────────────────────────────────────────
RESET   = "\033[0m"
BOLD    = "\033[1m"
GREEN   = "\033[92m"
RED     = "\033[91m"
CYAN    = "\033[96m"
YELLOW  = "\033[93m"
MAGENTA = "\033[95m"
DIM     = "\033[2m"


def _hr(char="─", width=58):
    return char * width


def _banner():
    print(f"\n{CYAN}{BOLD}{'═'*58}{RESET}")
    print(f"{CYAN}{BOLD}  🤖  Binance Futures Testnet Trading Bot{RESET}")
    print(f"{CYAN}{BOLD}{'═'*58}{RESET}")


def _print_request_summary(args: dict):
    print(f"\n{BOLD}📋  Order Request Summary{RESET}")
    print(_hr())
    rows = [
        ("Symbol",     args["symbol"]),
        ("Side",       args["side"]),
        ("Order Type", args["order_type"]),
        ("Quantity",   args["quantity"]),
    ]
    if args.get("price"):
        rows.append(("Price (USDT)", args["price"]))
    if args.get("stop_price"):
        rows.append(("Stop Price (USDT)", args["stop_price"]))
    for label, value in rows:
        print(f"  {DIM}{label:<20}{RESET} {BOLD}{value}{RESET}")
    print(_hr())


def _print_response(resp: dict):
    print(f"\n{GREEN}{BOLD}✅  Order Placed Successfully!{RESET}")
    print(_hr())
    fields = [
        ("Order ID",      resp.get("orderId", "—")),
        ("Symbol",        resp.get("symbol", "—")),
        ("Status",        resp.get("status", "—")),
        ("Side",          resp.get("side", "—")),
        ("Type",          resp.get("type", "—")),
        ("Orig Qty",      resp.get("origQty", "—")),
        ("Executed Qty",  resp.get("executedQty", "—")),
        ("Avg Price",     resp.get("avgPrice", "—")),
        ("Price",         resp.get("price", "—")),
        ("Time in Force", resp.get("timeInForce", "—")),
        ("Timestamp",     datetime.fromtimestamp(
                             resp["updateTime"] / 1000, tz=timezone.utc
                          ).strftime("%Y-%m-%d %H:%M:%S UTC")
                          if resp.get("updateTime") else "—"),
    ]
    for label, value in fields:
        print(f"  {DIM}{label:<18}{RESET} {BOLD}{value}{RESET}")
    print(_hr())


def _print_dry_run(args: dict):
    print(f"\n{YELLOW}{BOLD}🔁  DRY-RUN MODE – No real order was placed.{RESET}")
    print(_hr())
    print(f"  {DIM}Payload that would be sent:{RESET}")
    print(f"  {json.dumps(args, indent=4)}")
    print(_hr())


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description="Place orders on Binance Futures Testnet (USDT-M)",
        formatter_class=argparse.RawTextHelpFormatter,
    )
    parser.add_argument("--symbol",     required=True,  help="Trading pair, e.g. BTCUSDT")
    parser.add_argument("--side",       required=True,  help="BUY or SELL")
    parser.add_argument("--type",       required=True,  dest="order_type",
                        help="MARKET | LIMIT | STOP_MARKET")
    parser.add_argument("--quantity",   required=True,  help="Order quantity (e.g. 0.001)")
    parser.add_argument("--price",      default=None,   help="Limit price (required for LIMIT)")
    parser.add_argument("--stop-price", default=None,   dest="stop_price",
                        help="Stop price (required for STOP_MARKET)")
    parser.add_argument("--dry-run",    action="store_true",
                        help="Validate and print payload without sending to API")
    parser.add_argument("--log-file",   default="logs/trading_bot.log",
                        help="Path to log file (default: logs/trading_bot.log)")
    return parser


def main():
    parser = _build_parser()
    raw    = parser.parse_args()

    # ── Setup logging ─────────────────────────────────────────────────────────
    log_file = raw.log_file
    setup_logging(log_file=log_file)
    logger = logging.getLogger("trading_bot.cli")

    _banner()

    # ── Validate inputs ───────────────────────────────────────────────────────
    try:
        args = validate_order_args(
            symbol     = raw.symbol,
            side       = raw.side,
            order_type = raw.order_type,
            quantity   = raw.quantity,
            price      = raw.price,
            stop_price = raw.stop_price,
        )
    except ValidationError as exc:
        print(f"\n{RED}{BOLD}❌  Validation Error:{RESET} {exc}")
        logger.error("Validation failed: %s", exc)
        sys.exit(1)

    logger.info(
        "CLI invoked | symbol=%s side=%s type=%s qty=%s price=%s stop_price=%s dry_run=%s",
        args["symbol"], args["side"], args["order_type"],
        args["quantity"], args["price"], args["stop_price"], raw.dry_run,
    )

    _print_request_summary(args)

    # ── Dry-run shortcut ──────────────────────────────────────────────────────
    if raw.dry_run:
        _print_dry_run(args)
        logger.info("Dry-run complete — no order sent.")
        sys.exit(0)

    # ── Place the order ───────────────────────────────────────────────────────
    client  = BinanceFuturesClient()
    manager = OrderManager(client)

    try:
        order_type = args["order_type"]
        if order_type == "MARKET":
            resp = manager.market_order(args["symbol"], args["side"], args["quantity"])
        elif order_type == "LIMIT":
            resp = manager.limit_order(args["symbol"], args["side"], args["quantity"], args["price"])
        elif order_type == "STOP_MARKET":
            resp = manager.stop_market_order(args["symbol"], args["side"], args["quantity"], args["stop_price"])
        elif order_type == "STOP":
            resp = manager.stop_limit_order(args["symbol"], args["side"], args["quantity"], args["price"], args["stop_price"])
        else:
            raise ValueError(f"Unhandled order type: {order_type}")

        _print_response(resp)
        logger.info("Order session complete. orderId=%s", resp.get("orderId"))

    except BinanceAPIError as exc:
        print(f"\n{RED}{BOLD}❌  Binance API Error [{exc.code}]:{RESET} {exc.msg}")
        logger.error("BinanceAPIError: code=%s msg=%s", exc.code, exc.msg)
        sys.exit(1)
    except (ConnectionError, TimeoutError) as exc:
        print(f"\n{RED}{BOLD}❌  Network Error:{RESET} {exc}")
        sys.exit(1)
    except Exception as exc:
        print(f"\n{RED}{BOLD}❌  Unexpected Error:{RESET} {exc}")
        logger.exception("Unexpected error during order placement.")
        sys.exit(1)


if __name__ == "__main__":
    main()
