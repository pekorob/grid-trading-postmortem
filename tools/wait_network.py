"""Wait until the network is actually up.

The scheduled task often fires right after the machine wakes, before Wi-Fi and
DNS are ready. Binance fetch gives up after ~25 seconds and would happily build
a post from stale data, so we wait for connectivity first.

Exit code 0 - network is up, 1 - gave up after TIME_LIMIT.
"""
from __future__ import annotations

import socket
import sys
import time

HOSTS = (("api.telegram.org", 443), ("api.binance.com", 443))
TIME_LIMIT = 900  # seconds
STEP = 15


def online() -> bool:
    for host, port in HOSTS:
        try:
            socket.create_connection((host, port), timeout=5).close()
        except OSError:
            return False
    return True


def main() -> int:
    deadline = time.time() + TIME_LIMIT
    waited = 0
    while time.time() < deadline:
        if online():
            print(f"network ok (waited {waited}s)")
            return 0
        time.sleep(STEP)
        waited += STEP
        print(f"network not ready, waited {waited}s", flush=True)
    print("network still unavailable, giving up")
    return 1


if __name__ == "__main__":
    sys.exit(main())
