"""Three grid implementations, sharing one portfolio accounting model.

All strategies start from a 50/50 portfolio (half quote, half base) and trade a
fixed fraction of current equity per fill. Fees are charged on every fill.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

DEFAULT_FEE = 0.001


@dataclass
class Result:
    equity: np.ndarray
    trades: list = field(default_factory=list)   # (bar index, side, price, qty)
    eth: float = 0.0
    bnb: float = 0.0
    base: float = 0.0
    depth: int = 0
    width: float = 0.0
    next_buy: float = 0.0
    next_sell: float = 0.0

    @property
    def final(self) -> float:
        return float(self.equity[-1])


class Portfolio:
    """Cash (quote) and inventory (base), marked to market at every bar."""

    def __init__(self, quote: float = 0.5, base: float = 0.5, fee: float = DEFAULT_FEE):
        self.eth = quote
        self.bnb = base
        self.fee = fee

    def buy(self, price: float, qty: float) -> float:
        qty = min(qty, self.eth / (price * (1 + self.fee)))
        if qty <= 0:
            return 0.0
        cost = qty * price
        self.eth -= cost + cost * self.fee
        self.bnb += qty
        return qty

    def sell(self, price: float, qty: float) -> float:
        qty = min(qty, self.bnb)
        if qty <= 0:
            return 0.0
        proceeds = qty * price
        self.bnb -= qty
        self.eth += proceeds - proceeds * self.fee
        return qty

    def equity(self, price: float) -> float:
        return self.eth + self.bnb * price


def _init(prices: np.ndarray, fee: float) -> Portfolio:
    return Portfolio(0.5, 0.5 / prices[0], fee)


def coded_ladder(prices: np.ndarray, steps=(0.005, 0.01, 0.02),
                 tranche: float = 0.10, fee: float = DEFAULT_FEE) -> Result:
    """The bot as it was actually written.

    Opposite side is rebuilt from the fill price; when the deepest rung fills the
    whole ladder is re-anchored to the current price and the position is kept.
    """
    pf = _init(prices, fee)
    trades = []
    base = prices[0]
    buys = [base * (1 - s) for s in steps]
    sells = [base * (1 + s) for s in steps]
    ib = isl = 0
    equity = np.empty(len(prices))

    for i, p in enumerate(prices):
        eq = pf.equity(p)
        if isl < len(sells) and p >= sells[isl]:
            q = pf.sell(p, tranche * eq / p)
            if q:
                trades.append((i, "SELL", p, q))
            if isl < len(steps) - 1:
                isl += 1
                ib = 0
                buys = [p * (1 - s) for s in steps]
            else:
                base = p
                buys = [base * (1 - s) for s in steps]
                sells = [base * (1 + s) for s in steps]
                ib = isl = 0
        elif ib < len(buys) and p <= buys[ib]:
            q = pf.buy(p, tranche * eq / p)
            if q:
                trades.append((i, "BUY", p, q))
            if ib < len(steps) - 1:
                ib += 1
                isl = 0
                sells = [p * (1 + s) for s in steps]
            else:
                base = p
                buys = [base * (1 - s) for s in steps]
                sells = [base * (1 + s) for s in steps]
                ib = isl = 0
        equity[i] = pf.equity(p)

    return Result(equity, trades, pf.eth, pf.bnb)


def band_ladder(prices: np.ndarray, widths=(0.01, 0.02, 0.03, 0.04),
                tranche: float = 0.10, fee: float = DEFAULT_FEE,
                hot: np.ndarray | None = None) -> Result:
    """The design as intended: the band widens with depth.

    Depth 0 trades a +/-widths[0] band, a fill moves one level deeper and
    re-anchors the band to the fill price. A fill at the deepest level rebuilds
    the ladder at the current price. `hot` marks bars where new entries are
    skipped (volatility filter); exits are always allowed.
    """
    pf = _init(prices, fee)
    trades = []
    base = prices[0]
    depth = 0
    equity = np.empty(len(prices))

    for i, p in enumerate(prices):
        eq = pf.equity(p)
        w = widths[depth]
        if p >= base * (1 + w):
            q = pf.sell(p, tranche * eq / p)
            if q:
                trades.append((i, "SELL", p, q))
            base = p
            depth = max(depth - 1, 0)
        elif p <= base * (1 - w):
            if hot is not None and hot[i]:
                base = p                       # ignore the move, re-anchor only
            else:
                q = pf.buy(p, tranche * eq / p)
                if q:
                    trades.append((i, "BUY", p, q))
                base = p
                depth = 0 if depth == len(widths) - 1 else depth + 1
        equity[i] = pf.equity(p)

    return Result(equity, trades, pf.eth, pf.bnb, base=base, depth=depth,
                  width=widths[depth], next_buy=base * (1 - widths[depth]),
                  next_sell=base * (1 + widths[depth]))


def static_grid(prices: np.ndarray, step: float = 0.005, levels: int = 6,
                tranche: float = 0.05, fee: float = DEFAULT_FEE) -> Result:
    """Plain grid: buy on a down-cross of a level, sell on the up-cross."""
    pf = _init(prices, fee)
    trades = []
    base = prices[0]
    grid = [base * (1 + step * k) for k in range(-levels, levels + 1)]
    long_at = {lv: False for lv in grid}
    prev = base
    equity = np.empty(len(prices))

    for i, p in enumerate(prices):
        for lv in grid:
            if prev > lv >= p and not long_at[lv]:
                q = pf.buy(lv, tranche * pf.equity(p) / lv)
                if q:
                    trades.append((i, "BUY", lv, q))
                long_at[lv] = True
            elif prev < lv <= p and long_at[lv]:
                q = pf.sell(lv, tranche * pf.equity(p) / lv)
                if q:
                    trades.append((i, "SELL", lv, q))
                long_at[lv] = False
        prev = p
        equity[i] = pf.equity(p)

    return Result(equity, trades, pf.eth, pf.bnb)


def hold_return(prices: np.ndarray, share: float = 0.5) -> float:
    """Final value of a portfolio that never trades."""
    return (1 - share) + share * (prices[-1] / prices[0])
