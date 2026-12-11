"""Pure research signals; no market requests, orders or ledger writes."""
import os
import re
from decimal import Decimal, ROUND_DOWN

DEFAULT_UNIVERSE = "SPY,QQQ,IWM,DIA,VTI,XLK,XLF,XLE,XLV,XLI,AAPL,MSFT,NVDA,AMZN,GOOGL,META"
D = Decimal

def universe(value=None):
    raw = os.environ.get("V3_PAPER_UNIVERSE", DEFAULT_UNIVERSE) if value is None else value
    symbols = tuple(dict.fromkeys(s.strip().upper() for s in raw.split(",")))
    if not 1 <= len(symbols) <= 500 or any(not re.fullmatch(r"[A-Z][A-Z0-9.]{0,9}", s) for s in symbols):
        raise ValueError("Invalid V3 paper universe")
    return symbols

def rank_opportunities(histories):
    """Histories must be verified chronological prices through decision time.
    Scores are dimensionless; no future observations or execution assumptions.
    """
    ranked = []
    for symbol, history in histories.items():
        prices = [D(str(p)) for p in history]
        if any(not p.is_finite() or p <= 0 for p in prices):
            raise ValueError("Invalid observation")
        if len(prices) < 6:
            continue
        prior, current = prices[-6:-1], prices[-1]
        mean = sum(prior) / len(prior)
        scores = {
            "momentum": current / prior[0] - 1,
            "mean_reversion": 1 - current / mean,
            "breakout": current / max(prior) - 1,
        }
        for strategy, score in scores.items():
            if score >= D("0.001"):
                ranked.append((symbol, strategy, score))
    return sorted(ranked, key=lambda item: (-item[2], item[0], item[1]))

def fractional_quantity(budget, price, fee_bps=D("10")):
    budget, price, fee_bps = map(lambda v: D(str(v)), (budget, price, fee_bps))
    if any(not v.is_finite() for v in (budget, price, fee_bps)) or budget < 0 or price <= 0 or not 0 <= fee_bps <= 1000:
        raise ValueError("Invalid sizing inputs")
    return (budget / (price * (1 + fee_bps / 10000))).quantize(D("0.000001"), rounding=ROUND_DOWN)
