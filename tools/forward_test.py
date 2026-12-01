"""Paper forward test: run the same configuration on data it was not tuned on.

The first run fixes the start time and the configuration in `state.json`.
Every later run re-downloads missing bars and replays the whole period from
scratch, so the result is deterministic and a missed day repairs itself.

    python tools/forward_test.py --pair BNBETH

Files are written next to this script under `forward/`.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

from strategies import band_ladder  # noqa: E402

WIDTHS = (0.01, 0.02, 0.03, 0.04)
TRANCHE = 0.10
FEE = 0.001


def bars_path(out, pair):
    return os.path.join(out, f"{pair}_bars.csv")


def download_since(pair: str, since_ms: int) -> list[tuple[int, float]]:
    import urllib.request
    rows, cur, now = [], since_ms - 60000, int(time.time() * 1000)
    while cur < now:
        url = (f"https://api.binance.com/api/v3/klines?symbol={pair}"
               f"&interval=1m&startTime={cur}&limit=1000")
        for attempt in range(6):
            try:
                with urllib.request.urlopen(url, timeout=30) as fh:
                    batch = json.loads(fh.read())
                break
            except Exception:
                time.sleep(1.5 * (attempt + 1))
        else:
            break
        if not batch:
            break
        rows.extend((int(k[0]), float(k[4])) for k in batch)
        cur = int(batch[-1][0]) + 60000
        if len(batch) < 1000:
            break
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pair", default="BNBETH")
    ap.add_argument("--out", default=os.path.join(HERE, "..", "results"))
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    state_file = os.path.join(args.out, "live_state.json")
    if os.path.exists(state_file):
        state = json.load(open(state_file, encoding="utf-8"))
    else:
        state = {"pair": args.pair, "created": int(time.time() * 1000) // 60000 * 60000,
                 "widths": list(WIDTHS), "tranche": TRANCHE, "fee": FEE}
        json.dump(state, open(state_file, "w", encoding="utf-8"), indent=2)
        print(f"start: {pd.Timestamp(state['created'], unit='ms')}")

    path = bars_path(args.out, args.pair)
    bars = pd.read_csv(path) if os.path.exists(path) else pd.DataFrame(columns=["t", "close"])
    since = state["created"] if bars.empty else max(state["created"], int(bars["t"].max()) + 60000)
    new = download_since(args.pair, since) if since < int(time.time() * 1000) else []
    if new:
        bars = (pd.concat([bars, pd.DataFrame(new, columns=["t", "close"])], ignore_index=True)
                .drop_duplicates("t").sort_values("t"))
        bars.to_csv(path, index=False)
    bars = bars[bars["t"] >= state["created"]].reset_index(drop=True)
    if bars.empty:
        print("no data yet")
        return

    prices = bars["close"].to_numpy(float)
    res = band_ladder(prices, tuple(state["widths"]), state["tranche"], state["fee"])

    frame = pd.DataFrame({
        "date": pd.to_datetime(bars["t"], unit="ms").dt.floor("D"),
        "price": prices,
        "equity": res.equity,
    })
    daily = frame.groupby("date").last().reset_index()
    hold = 0.5 + 0.5 * (daily["price"] / prices[0])
    daily["hold"] = hold
    daily["alpha"] = daily["equity"] - hold
    daily["date"] = daily["date"].dt.date.astype(str)
    daily.to_csv(os.path.join(args.out, "live_daily.csv"), index=False)

    pd.DataFrame([(bars["t"].iloc[i], s, p, q) for i, s, p, q in res.trades],
                 columns=["t", "side", "price", "qty"]).to_csv(
        os.path.join(args.out, "live_trades.csv"), index=False)

    # current ladder state: the levels that are armed for the next bar
    levels = {
        "date": str(pd.to_datetime(bars["t"].iloc[-1], unit="ms").date()),
        "price": round(float(prices[-1]), 8),
        "base": round(float(res.base), 8),
        "depth": int(res.depth),
        "width_pct": round(float(res.width) * 100, 2),
        "next_buy": round(float(res.next_buy), 8),
        "next_sell": round(float(res.next_sell), 8),
    }
    with open(os.path.join(args.out, "live_levels.json"), "w", encoding="utf-8") as fh:
        json.dump(levels, fh, ensure_ascii=False, indent=2)
    print(f"  levels: buy {levels['next_buy']:.4f} / sell {levels['next_sell']:.4f} "
          f"(band {levels['width_pct']:.1f}%)")

    days = (bars["t"].iloc[-1] - state["created"]) / 86400000
    print(f"{args.pair}: {days:.1f} days, {len(bars)} bars, {len(res.trades)} trades")
    print(f"  bot   {res.final:.4f} ({(res.final-1)*100:+.2f}%)")
    print(f"  hold  {hold.iloc[-1]:.4f} ({(hold.iloc[-1]-1)*100:+.2f}%)")
    print(f"  alpha {(res.final-hold.iloc[-1])*100:+.2f} pp")


if __name__ == "__main__":
    main()
