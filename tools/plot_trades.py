"""Render the live trades on the price chart.

Two panels: the whole test period, and the busiest week zoomed in so every fill
is visible. Green triangles are buys, red are sells, dashed lines are the average
entry and exit price.

    python tools/plot_trades.py --pair BNBETH
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "src"))

from fetch import fetch_klines  # noqa: E402

GREEN, RED, BLUE = (0, 150, 60), (200, 25, 25), (30, 80, 160)
W, H = 2200, 1500


def font(size, bold=False):
    name = "arialbd.ttf" if bold else "arial.ttf"
    for candidate in (name, "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default()


def load(pair, results):
    bars_path = os.path.join(results, f"{pair}_bars.csv")
    if os.path.exists(bars_path):
        bars = pd.read_csv(bars_path)
    else:
        state = pd.read_json(os.path.join(results, "live_state.json"), typ="series")
        days = max(1, int((pd.Timestamp.now().timestamp() * 1000 - state["created"]) / 86400000) + 1)
        bars = fetch_klines(pair, days, os.path.join(ROOT, "data"))
    trades = pd.read_csv(os.path.join(results, "live_trades.csv"))
    return bars, trades


def panel(dr, ts, px, trades, box, fmt, title="", zoom=False, levels=None):
    x0, y0, w, h = box
    n = len(px)
    lo, hi = float(px.min()), float(px.max())
    if levels:
        lo = min(lo, min(l[0] for l in levels))
        hi = max(hi, max(l[0] for l in levels))
    pad = (hi - lo) * 0.10
    lo -= pad
    hi += pad
    fx = lambda i: x0 + i / max(n - 1, 1) * w
    fy = lambda v: y0 + h - (v - lo) / (hi - lo) * h
    f = font(20)

    for k in range(6):
        v = lo + (hi - lo) * k / 5
        y = fy(v)
        dr.line([(x0, y), (x0 + w, y)], fill=(235, 235, 235))
        dr.text((8, y - 11), f"{v:.4f}", font=f, fill=(95, 95, 95))
    for k in range(7):
        i = int((n - 1) * k / 6)
        x = fx(i)
        dr.line([(x, y0), (x, y0 + h)], fill=(244, 244, 244))
        dr.text((max(4, x - 32), y0 + h + 8), pd.Timestamp(ts[i], unit="ms").strftime(fmt),
                font=f, fill=(95, 95, 95))

    step = max(1, n // w)
    for c in range(0, n, step):
        seg = px[c:c + step]
        if len(seg):
            dr.line([(fx(c), fy(seg.max())), (fx(c), fy(seg.min()))], fill=(185, 208, 236))
    pts = [(fx(i), fy(px[i])) for i in range(0, n, max(1, n // (w * 2)))]
    if len(pts) > 1:
        dr.line(pts, fill=BLUE, width=2)

    def tri(x, y, up, col, s=10):
        if up:
            dr.polygon([(x, y - s), (x - s * 0.85, y + s * 0.75), (x + s * 0.85, y + s * 0.75)], fill=col)
        else:
            dr.polygon([(x, y + s), (x - s * 0.85, y - s * 0.75), (x + s * 0.85, y - s * 0.75)], fill=col)

    buys, sells = [], []
    for _, r in trades.iterrows():
        if not (ts[0] <= r["t"] <= ts[-1]):
            continue
        i = int(np.searchsorted(ts, r["t"]))
        i = min(i, n - 1)
        tri(fx(i), fy(r["price"]), r["side"] == "BUY", GREEN if r["side"] == "BUY" else RED)
        (buys if r["side"] == "BUY" else sells).append(r["price"])

    for vals, col in ((buys, GREEN), (sells, RED)):
        if vals:
            y = fy(float(np.mean(vals)))
            for xx in range(x0, x0 + w, 14):
                dr.line([(xx, y), (xx + 7, y)], fill=col, width=2)

    # armed levels: published before they trigger
    if levels:
        fl = font(19, True)
        for price, label, col in levels:
            y = fy(price)
            for xx in range(x0, x0 + w, 18):
                dr.line([(xx, y), (xx + 10, y)], fill=col, width=3)
            dr.text((x0 + 10, y - 28), label, font=fl, fill=col)

    if title:
        dr.text((x0, y0 - 34), title, font=font(26, True), fill=(40, 40, 40))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pair", default="BNBETH")
    ap.add_argument("--results", default=os.path.join(ROOT, "results"))
    ap.add_argument("--out", default=os.path.join(ROOT, "docs", "figures", "live_trades.png"))
    args = ap.parse_args()

    bars, trades = load(args.pair, args.results)
    ts = bars["t"].to_numpy()
    px = bars["close"].to_numpy(float)
    n = len(px)

    levels = None
    lv_path = os.path.join(args.results, "live_levels.json")
    if os.path.exists(lv_path):
        lv = json.load(open(lv_path, encoding="utf-8"))
        levels = [(lv["next_buy"], f"BUY {lv['next_buy']:.4f}", GREEN),
                  (lv["next_sell"], f"SELL {lv['next_sell']:.4f}", RED)]

    zoom = min(7 * 1440, n)
    best, best_cnt = 0, -1
    for s in range(0, max(n - zoom, 1), 240):
        c = int(((trades["t"] >= ts[s]) & (trades["t"] < ts[min(s + zoom, n - 1)])).sum())
        if c > best_cnt:
            best_cnt, best = c, s

    img = Image.new("RGB", (W, H), "white")
    dr = ImageDraw.Draw(img)
    dr.text((90, 16), f"{args.pair}: where the grid bought and where it sold",
            font=font(32, True), fill=(20, 20, 20))
    panel(dr, ts, px, trades, (90, 96, W - 150, 560), "%d.%m", "whole test period", levels=levels)

    y = 700
    dr.polygon([(120, y + 4), (110, y + 20), (130, y + 20)], fill=GREEN)
    dr.text((142, y), f"BUY ({int((trades['side'] == 'BUY').sum())})", font=font(22), fill=(20, 20, 20))
    dr.polygon([(340, y + 20), (330, y + 4), (350, y + 4)], fill=RED)
    dr.text((362, y), f"SELL ({int((trades['side'] == 'SELL').sum())})", font=font(22), fill=(20, 20, 20))
    dr.text((560, y), "thick dashes - levels armed now; thin - average entry and exit",
            font=font(22), fill=(90, 90, 90))

    t0 = pd.Timestamp(ts[best], unit="ms")
    t1 = pd.Timestamp(ts[min(best + zoom, n - 1)], unit="ms")
    panel(dr, ts[best:best + zoom], px[best:best + zoom], trades,
          (90, 810, W - 150, 560), "%d.%m %H:%M",
          f"zoom: busiest week ({t0:%d.%m} - {t1:%d.%m})")

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    img.save(args.out)
    print(f"saved {args.out}")


if __name__ == "__main__":
    main()
