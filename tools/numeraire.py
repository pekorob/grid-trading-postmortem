"""The same result measured from both sides of the pair.

A BNB/ETH grid can be up in ETH and down in BNB at the same time. Both are
correct: they are the same portfolio seen from two sides. This tool prints both,
because a headline return without a unit is meaningless.

Dollars are deliberately not included: the market-wide move is a stochastic
factor the strategy neither controls nor predicts.

    python tools/numeraire.py
"""
from __future__ import annotations

import argparse
import os

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=os.path.join(ROOT, "results"))
    args = ap.parse_args()

    d = pd.read_csv(os.path.join(args.results, "live_daily.csv"))
    p0, p1 = float(d["price"].iloc[0]), float(d["price"].iloc[-1])
    q0, q1 = float(d["equity"].iloc[0]), float(d["equity"].iloc[-1])
    h0, h1 = float(d["hold"].iloc[0]), float(d["hold"].iloc[-1])

    # value in the quote currency is the equity itself; in the base currency
    # divide by the price of the base in the quote
    bot = {"ETH": q1 / q0, "BNB": (q1 / p1) / (q0 / p0)}
    hold = {"ETH": h1 / h0, "BNB": (h1 / p1) / (h0 / p0)}

    print(f"{d['date'].iloc[0]} .. {d['date'].iloc[-1]}")
    print(f"  BNB/ETH {p0:.4f} -> {p1:.4f}  ({(p1/p0-1)*100:+.2f}%)\n")
    print(f"{'currency':10} {'bot':>10} {'hold':>10} {'alpha, pp':>11}")
    for c in ("ETH", "BNB"):
        rb, rh = (bot[c] - 1) * 100, (hold[c] - 1) * 100
        print(f"{c:10} {rb:+9.2f}% {rh:+9.2f}% {rb - rh:+10.2f}")
    print("\nthe alpha survives a change of numeraire; the headline return does not.")


if __name__ == "__main__":
    main()
