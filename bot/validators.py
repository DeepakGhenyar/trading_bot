"""
validators.py – Input validation for CLI arguments.
"""

VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP_MARKET", "STOP"}
# Commonly traded USDT-M futures pairs
KNOWN_SYMBOLS = {
    "BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT",
    "ADAUSDT", "DOGEUSDT", "AVAXUSDT", "DOTUSDT", "LINKUSDT",
}


class ValidationError(ValueError):
    """Raised when user-provided input fails validation."""


def validate_symbol(symbol: str) -> str:
    symbol = symbol.strip().upper()
    if not symbol:
        raise ValidationError("Symbol cannot be empty.")
    if not symbol.endswith("USDT"):
        raise ValidationError(f"Symbol '{symbol}' does not end with USDT. Only USDT-M futures are supported.")
    return symbol


def validate_side(side: str) -> str:
    side = side.strip().upper()
    if side not in VALID_SIDES:
        raise ValidationError(f"Invalid side '{side}'. Must be one of: {', '.join(VALID_SIDES)}")
    return side


def validate_order_type(order_type: str) -> str:
    order_type = order_type.strip().upper()
    if order_type not in VALID_ORDER_TYPES:
        raise ValidationError(
            f"Invalid order type '{order_type}'. Must be one of: {', '.join(VALID_ORDER_TYPES)}"
        )
    return order_type


def validate_quantity(quantity: str) -> float:
    try:
        qty = float(quantity)
    except (TypeError, ValueError):
        raise ValidationError(f"Quantity '{quantity}' is not a valid number.")
    if qty <= 0:
        raise ValidationError(f"Quantity must be greater than 0, got {qty}.")
    return qty


def validate_price(price: str) -> float:
    try:
        p = float(price)
    except (TypeError, ValueError):
        raise ValidationError(f"Price '{price}' is not a valid number.")
    if p <= 0:
        raise ValidationError(f"Price must be greater than 0, got {p}.")
    return p


def validate_order_args(symbol: str, side: str, order_type: str, quantity: str,
                         price=None, stop_price=None) -> dict:
    """
    Validate all CLI arguments together and return a cleaned dict.
    Raises ValidationError with a clear message on any failure.
    """
    result = {
        "symbol":     validate_symbol(symbol),
        "side":       validate_side(side),
        "order_type": validate_order_type(order_type),
        "quantity":   validate_quantity(quantity),
        "price":      None,
        "stop_price": None,
    }

    if result["order_type"] == "LIMIT":
        if price is None:
            raise ValidationError("--price is required for LIMIT orders.")
        result["price"] = validate_price(price)

    if result["order_type"] == "STOP_MARKET":
        if stop_price is None:
            raise ValidationError("--stop-price is required for STOP_MARKET orders.")
        result["stop_price"] = validate_price(stop_price)

    if result["order_type"] == "STOP":
        if price is None:
            raise ValidationError("--price (limit price) is required for STOP orders.")
        if stop_price is None:
            raise ValidationError("--stop-price (trigger price) is required for STOP orders.")
        result["price"]      = validate_price(price)
        result["stop_price"] = validate_price(stop_price)

    return result
