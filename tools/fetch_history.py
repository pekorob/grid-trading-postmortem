# -*- coding: utf-8 -*-
"""One-off: seed grid-postmortem/data with 730d 1m klines (parallel)."""
import json
import os
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "grid-postmortem", "src"))

PAIRS = ["BNBETH", "ETHBTC", "BNBUSDT"]
DAYS = 730
OUT = os.path.join("grid-postmortem", "data")
THREADS = 8


def chunk(pair, start, end):
    rows, cur = [], start
    while cur < end:
        url = (f"https://api.binance.com/api/v3/klines?symbol={pair}"
               f"&interval=1m&startTime={cur}&limit=1000")
        data = None
        for a in range(8):
            try:
                data = json.loads(urllib.request.urlopen(url, timeout=30).read())
                break
            except Exception:
                time.sleep(1.2 * (a + 1))
        if not data:
            break
        rows.extend((int(k[0]), float(k[4])) for k in data)
        cur = int(data[-1][0]) + 60000
        time.sleep(0.02)
    return rows


def fetch(pair):
    end = int(time.time() * 1000) // 60000 * 60000
    start = end - DAYS * 24 * 60 * 60000
    span = (end - start) // THREADS
    with ThreadPoolExecutor(max_workers=THREADS) as ex:
        jobs = [ex.submit(chunk, pair,
                          start + i * span,
                          end if i == THREADS - 1 else start + (i + 1) * span)
                for i in range(THREADS)]
        rows = []
        for j in jobs:
            rows.extend(j.result())
    rows = sorted(set(rows))
    path = os.path.join(OUT, f"{pair}_1m_{DAYS}d.csv")
    with open(path, "w", encoding="utf-8") as f:
        f.write("t,close\n")
        for t, c in rows:
            f.write(f"{t},{c}\n")
    print(f"{pair}: {len(rows)} bars -> {path}", flush=True)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    t0 = time.time()
    for p in PAIRS:
        fetch(p)
        print(f"  {time.time()-t0:.0f}s", flush=True)
