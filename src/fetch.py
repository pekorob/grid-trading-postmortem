"""Download and cache Binance 1-minute klines (public data, no keys)."""
from __future__ import annotations

import json
import os
import time
import urllib.request

import pandas as pd

BASE = "https://api.binance.com/api/v3/klines"


def _get(url: str, retries: int = 6) -> list:
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(url, timeout=30) as fh:
                return json.loads(fh.read())
        except Exception:
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"request failed: {url}")


def fetch_klines(symbol: str, days: int, data_dir: str = "data",
                 interval: str = "1m", verbose: bool = False) -> pd.DataFrame:
    """Return a DataFrame with columns [t, close] for the last `days` days.

    Results are cached on disk, so re-runs are free.
    """
    os.makedirs(data_dir, exist_ok=True)
    path = os.path.join(data_dir, f"{symbol}_{interval}_{days}d.csv")
    if os.path.exists(path):
        df = pd.read_csv(path)
        if len(df) > 100:
            return df

    end = int(time.time() * 1000) // 60000 * 60000
    cur = end - days * 24 * 60 * 60000
    rows: list[tuple[int, float]] = []
    while cur < end:
        batch = _get(f"{BASE}?symbol={symbol}&interval={interval}&startTime={cur}&limit=1000")
        if not batch:
            break
        rows.extend((int(k[0]), float(k[4])) for k in batch)
        cur = int(batch[-1][0]) + 60000
        if verbose and len(rows) % 50000 < 1000:
            print(f"  {symbol}: {len(rows)} bars", flush=True)
        time.sleep(0.02)

    df = pd.DataFrame(sorted(set(rows)), columns=["t", "close"])
    df.to_csv(path, index=False)
    return df
