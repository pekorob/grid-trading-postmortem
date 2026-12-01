"""Build the daily Telegram post from the live test log.

    python tools/daily_post.py              # print to stdout
    python tools/daily_post.py --save       # also write results/post.txt

The text is ready for Telegram with parse_mode=HTML.
"""
from __future__ import annotations

import argparse
import os

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def fmt_pct(x: float, sign: bool = True) -> str:
    return f"{x:+.2f}%" if sign else f"{x:.2f}%"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=os.path.join(ROOT, "results"))
    ap.add_argument("--save", action="store_true")
    args = ap.parse_args()

    daily = pd.read_csv(os.path.join(args.results, "live_daily.csv"))
    trades = pd.read_csv(os.path.join(args.results, "live_trades.csv"))

    daily["date"] = pd.to_datetime(daily["date"])
    trades["date"] = pd.to_datetime(trades["t"], unit="ms").dt.normalize()

    last = daily.iloc[-1]
    day_no = (last["date"] - daily["date"].iloc[0]).days + 1
    today = trades[trades["date"] == last["date"]]

    equity = daily["equity"]
    peak = equity.cummax()
    dd = ((equity - peak) / peak).iloc[-1] * 100

    lines = []
    lines.append(f"📊 <b>День {day_no}</b>. BNB/ETH {last['price']:.4f}")
    lines.append("")
    lines.append(f"Стратегия: <b>{fmt_pct((last['equity'] - 1) * 100)}</b>")
    lines.append(f"Удержание: {fmt_pct((last['hold'] - 1) * 100)}")
    alpha = (last["equity"] - last["hold"]) * 100
    lines.append(f"Альфа: <b>{alpha:+.2f} п.п.</b>")

    if len(daily) > 7:
        week = (equity.iloc[-1] / equity.iloc[-8] - 1) * 100
        lines.append(f"За неделю: {fmt_pct(week)}")

    lines.append("")
    if len(today):
        for _, t in today.iterrows():
            arrow = "🟢 BUY" if t["side"] == "BUY" else "🔴 SELL"
            lines.append(f"{arrow} {t['price']:.4f} · {t['qty']:.3f} BNB")
    else:
        lines.append("Сегодня сделок не было")
    lines.append(f"Всего сделок: {len(trades)}")

    if dd < -0.05:
        lines.append("")
        lines.append(f"Просадка от пика: {dd:.1f}%")

    lines.append("")
    lines.append("<i>Не сигнал. Публичный дневник форвард-теста стратегии.</i>")

    post = "\n".join(lines)
    print(post)

    if args.save:
        out = os.path.join(args.results, "post.txt")
        open(out, "w", encoding="utf-8").write(post)
        print(f"\n--- saved to {out}", flush=True)


if __name__ == "__main__":
    main()
