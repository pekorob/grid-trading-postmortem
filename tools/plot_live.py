"""Plot the live forward test: equity vs simply holding.

Reads results/live_daily.csv (written by the forward test) and renders
docs/figures/live_equity.png.

    python tools/plot_live.py
"""
from __future__ import annotations

import os

import pandas as pd
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, "results", "live_daily.csv")
OUT = os.path.join(ROOT, "docs", "figures", "live_equity.png")


def font(size, bold=False):
    name = "arialbd.ttf" if bold else "arial.ttf"
    for candidate in (name, "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default()


def main():
    df = pd.read_csv(SRC)
    df["date"] = pd.to_datetime(df["date"])
    n = len(df)
    W, H = 2000, 900
    x0, y0, w, h = 110, 100, W - 170, 700

    lo = min(df["equity"].min(), df["hold"].min()) * 0.998
    hi = max(df["equity"].max(), df["hold"].max()) * 1.002
    fx = lambda i: x0 + i / max(n - 1, 1) * w
    fy = lambda v: y0 + h - (v - lo) / (hi - lo) * h

    img = Image.new("RGB", (W, H), "white")
    dr = ImageDraw.Draw(img)
    dr.text((90, 20), "Live forward test: grid vs simply holding 50/50",
            font=font(30, True), fill=(20, 20, 20))

    for k in range(6):
        v = lo + (hi - lo) * k / 5
        y = fy(v)
        dr.line([(x0, y), (x0 + w, y)], fill=(235, 235, 235))
        dr.text((10, y - 11), f"{v:.4f}", font=font(20), fill=(95, 95, 95))

    step = max(1, n // 7)
    for i in range(0, n, step):
        x = fx(i)
        dr.line([(x, y0), (x, y0 + h)], fill=(244, 244, 244))
        dr.text((x - 30, y0 + h + 8), df["date"].iloc[i].strftime("%d.%m"),
                font=font(20), fill=(95, 95, 95))

    dr.line([(fx(i), fy(1.0)) for i in range(n)], fill=(200, 200, 200), width=1)
    dr.line([(fx(i), fy(df["hold"].iloc[i])) for i in range(n)], fill=(230, 140, 20), width=4)
    dr.line([(fx(i), fy(df["equity"].iloc[i])) for i in range(n)], fill=(30, 80, 160), width=4)

    dr.line([(x0 + 40, y0 + 40), (x0 + 95, y0 + 40)], fill=(30, 80, 160), width=4)
    dr.text((x0 + 105, y0 + 28), f"grid  {(df['equity'].iloc[-1]-1)*100:+.2f}%",
            font=font(24), fill=(20, 20, 20))
    dr.line([(x0 + 40, y0 + 82), (x0 + 95, y0 + 82)], fill=(230, 140, 20), width=4)
    dr.text((x0 + 105, y0 + 70), f"hold  {(df['hold'].iloc[-1]-1)*100:+.2f}%",
            font=font(24), fill=(20, 20, 20))

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    img.save(OUT)
    print(f"saved {OUT}  ({n} days)")


if __name__ == "__main__":
    main()
