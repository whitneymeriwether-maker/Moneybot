"""Pure V3 portfolio planning helpers; no broker or database access."""
from decimal import Decimal, ROUND_DOWN
import re

DEFAULT_UNIVERSE = "SPY,QQQ,IWM,DIA,VTI,XLK,XLF,XLE,XLV,XLI"
CENT = Decimal("0.01")
SHARE_STEP = Decimal("0.000001")

def universe(value=DEFAULT_UNIVERSE):
    symbols = tuple(dict.fromkeys(s.strip().upper() for s in value.split(",")))
    if not 1 <= len(symbols) <= 500 or any(
        not re.fullmatch(r"[A-Z][A-Z0-9.-]{0,9}", s) for s in symbols
    ):
        raise ValueError("Invalid paper universe")
    return symbols

def fractional_buy(cash, price, budget, fee_bps=Decimal("5")):
    """Return quantity, rounded notional and modeled fee within cash/budget."""
    cash, price, budget, fee_bps = map(Decimal, (cash, price, budget, fee_bps))
    if not all(x.is_finite() for x in (cash, price, budget, fee_bps)):
        raise ValueError("Nonfinite paper input")
    if min(cash, budget, fee_bps) < 0 or price <= 0:
        raise ValueError("Invalid paper input")
    limit = min(cash, budget)
    rate = fee_bps / 10000
    # Reserve a cent for each upward rounding operation.
    qty = (max(Decimal(0), limit - 2 * CENT) / (price * (1 + rate))).quantize(
        SHARE_STEP, rounding=ROUND_DOWN)
    from decimal import ROUND_UP
    notional = (qty * price).quantize(CENT, rounding=ROUND_UP)
    fee = (notional * rate).quantize(CENT, rounding=ROUND_UP)
    if notional + fee > limit:
        raise ValueError("Paper allocation exceeded")
    return qty, notional, fee

def rank_momentum(previous, current):
    """Rank only symbols with two positive finite observations."""
    scores = []
    for symbol, value in current.items():
        if symbol not in previous:
            continue
        old, new = Decimal(previous[symbol]), Decimal(value)
        if not all(x.is_finite() and x > 0 for x in (old, new)):
            raise ValueError("Invalid ranking quote")
        scores.append((symbol, new / old - 1))
    return sorted(scores, key=lambda item: (-item[1], item[0]))
