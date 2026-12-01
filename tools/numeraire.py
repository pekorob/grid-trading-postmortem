"""The same result measured in three currencies.

A BNB/ETH grid can be profitable in ETH and lose money in USD at the same time.
This tool shows all three numeraires side by side, because a headline return
without the unit is meaningless.

    python tools/numeraire.py
"""
from __future__ import annotations

import argparse
import json
import os
import urllib.request

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def ethusd_daily(days=60):
    url = f"https://api.binance.com/api/v3/klines?symbol=ETHUSDT&interval=1d&limit={days}"
    data = json.loads(urllib.request.urlopen(url, timeout=30).read())
    return pd.Series({pd.Timestamp(k[0], unit="ms").date(): float(k[4]) for k in data})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=os.path.join(ROOT, "results"))
    args = ap.parse_args()

    d = pd.read_csv(os.path.join(args.results, "live_daily.csv"))
    d["date"] = pd.to_datetime(d["date"]).dt.date
    e = ethusd_daily().reindex(d["date"]).ffill().bfill()

    p0, p1 = float(d["price"].iloc[0]), float(d["price"].iloc[-1])
    e0, e1 = float(e.iloc[0]), float(e.iloc[-1])
    q0, q1 = float(d["equity"].iloc[0]), float(d["equity"].iloc[-1])
    h0, h1 = float(d["hold"].iloc[0]), float(d["hold"].iloc[-1])

    print(f"{d['date'].iloc[0]} .. {d['date'].iloc[-1]}")
    print(f"  BNB/ETH   {p0:.4f} -> {p1:.4f}  ({(p1/p0-1)*100:+.2f}%)")
    print(f"  ETH/USDT  {e0:.2f} -> {e1:.2f}  ({(e1/e0-1)*100:+.2f}%)\n")

    # value of the portfolio in each numeraire, normalised to the first row
    bot = {"ETH": q1 / q0, "BNB": (q1 / p1) / (q0 / p0), "USD": (q1 * e1) / (q0 * e0)}
    hold = {"ETH": h1 / h0, "BNB": (h1 / p1) / (h0 / p0), "USD": (h1 * e1) / (h0 * e0)}

    print(f"{'currency':10} {'bot':>10} {'hold':>10} {'alpha, pp':>11}")
    for c in ("ETH", "BNB", "USD"):
        rb, rh = (bot[c] - 1) * 100, (hold[c] - 1) * 100
        print(f"{c:10} {rb:+9.2f}% {rh:+9.2f}% {rb - rh:+10.2f}")
    print("\nthe alpha survives a change of numeraire; the headline return does not.")


if __name__ == "__main__":
    main()
