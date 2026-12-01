"""Metrics used to judge a grid: reversion, trend, drawdown, alpha vs holding."""
from __future__ import annotations

import numpy as np
import pandas as pd


def variance_ratio(prices: np.ndarray, k: int) -> float:
    """Var(k-period return) / (k * Var(1-period return)).

    < 1 means mean reversion, ~1 random walk, > 1 trending.
    """
    log_p = np.log(prices)
    r1 = np.diff(log_p)
    rk = (log_p[k:] - log_p[:-k])[::k]
    if len(rk) < 5 or np.var(r1) == 0:
        return float("nan")
    return float(np.var(rk, ddof=1) / (k * np.var(r1, ddof=1)))


def hurst(prices: np.ndarray, ks=(5, 10, 20)) -> float:
    """Hurst exponent from the variance ratio at several horizons."""
    vals = [variance_ratio(prices, k) for k in ks]
    hs = [0.5 + np.log(v) / (2 * np.log(k))
          for k, v in zip(ks, vals) if v == v and v > 0]
    return float(np.mean(hs)) if hs else float("nan")


def trend_r2(prices: np.ndarray) -> float:
    """R^2 of log price against time: how much of the move is a straight line."""
    lp = np.log(prices)
    t = np.arange(len(lp))
    return float(np.corrcoef(t, lp)[0, 1] ** 2)


def deviation_from_ma(prices: np.ndarray, window: int = 90) -> np.ndarray:
    ma = pd.Series(prices).rolling(window).mean()
    return ((pd.Series(prices) / ma - 1) * 100).dropna().to_numpy()


def max_drawdown(curve: np.ndarray) -> float:
    peak = np.maximum.accumulate(curve)
    return float(((curve - peak) / peak).min() * 100)


def annualise(total_return: float, days: float) -> float:
    """Compound a total return over `days` to a yearly figure."""
    years = days / 365.0
    if years <= 0:
        return float("nan")
    return float(((1 + total_return) ** (1 / years) - 1) * 100)


def alpha_vs_hold(curve: np.ndarray, prices: np.ndarray, share: float = 0.5) -> float:
    """Difference in final equity between trading and doing nothing, in units
    of starting capital (1.0 = 100%)."""
    hold = (1 - share) + share * (prices[-1] / prices[0])
    return float(curve[-1] - hold)
