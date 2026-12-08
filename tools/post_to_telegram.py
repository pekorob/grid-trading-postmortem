"""Post the daily log to a Telegram channel via the Bot API.

Sends one message with two charts (trades with the armed levels + equity vs
holding) and the text as the caption.

Setup (once):
  1. Create a bot with @BotFather, copy the token.
  2. Add the bot to your channel as an administrator with "Post messages".
  3. Put the token into a file OUTSIDE this repository, e.g.
         C:\\Users\\you\\telegram_token.txt
  4. Channel id is either @username (public channel) or a number like -1001234567890.

Usage:
    python tools/post_to_telegram.py --dry-run
    python tools/post_to_telegram.py

The token is never written to the repository.
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import os
import sys
import time
import urllib.error
import urllib.request
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from daily_post import build_post  # noqa: E402

API = "https://api.telegram.org/bot{token}/{method}"


def read_token(path: str | None) -> str:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if token:
        return token
    if path and os.path.exists(path):
        return open(path, encoding="utf-8-sig").read().strip()
    raise SystemExit("нет токена: укажи --token-file или переменную TELEGRAM_BOT_TOKEN")


def read_chat(arg: str) -> str:
    if arg:
        return arg
    if os.environ.get("TELEGRAM_CHAT_ID"):
        return os.environ["TELEGRAM_CHAT_ID"]
    path = os.path.join(ROOT, "..", "telegram_chat.txt")
    if os.path.exists(path):
        return open(path, encoding="utf-8-sig").read().strip()
    return ""


def _post(token: str, method: str, data: bytes, headers: dict,
          attempts: int = 8, delay: float = 15.0) -> dict:
    """Retry on network errors: the scheduled run often starts before Wi-Fi is up."""
    last = "нет попыток"
    for attempt in range(1, attempts + 1):
        try:
            req = urllib.request.Request(API.format(token=token, method=method),
                                         data=data, headers=headers)
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")
            if e.code != 429 and e.code < 500:
                print("Telegram вернул ошибку:", e.code, body[:300])
                raise SystemExit(1)
            last = f"HTTP {e.code} {body[:200]}"
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            last = str(e)[:200]

        if attempt < attempts:
            print(f"попытка {attempt}/{attempts} не удалась: {last}. "
                  f"повтор через {delay:.0f} с", flush=True)
            time.sleep(delay)
            delay = min(delay * 2, 120)

    print(f"не удалось отправить за {attempts} попыток: {last}")
    raise SystemExit(1)


def send_text(token: str, chat: str, text: str) -> dict:
    payload = {"chat_id": chat, "text": text, "parse_mode": "HTML",
               "disable_web_page_preview": True}
    return _post(token, "sendMessage", json.dumps(payload).encode(),
                 {"Content-Type": "application/json"})


def _multipart(token: str, method: str, fields: dict, files: dict) -> dict:
    """files: {field_name: path}"""
    boundary = uuid.uuid4().hex
    body = bytearray()
    for name, value in fields.items():
        body.extend(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n"
                    f"{value}\r\n".encode())
    for name, path in files.items():
        ctype = mimetypes.guess_type(path)[0] or "image/png"
        fname = os.path.basename(path)
        body.extend(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"; "
                    f"filename=\"{fname}\"\r\nContent-Type: {ctype}\r\n\r\n".encode())
        with open(path, "rb") as fh:
            body.extend(fh.read())
        body.extend(b"\r\n")
    body.extend(f"--{boundary}--\r\n".encode())
    return _post(token, method, bytes(body),
                 {"Content-Type": f"multipart/form-data; boundary={boundary}"})


def send_photo(token: str, chat: str, image: str, caption: str) -> dict:
    return _multipart(token, "sendPhoto",
                      {"chat_id": chat, "caption": caption, "parse_mode": "HTML"},
                      {"photo": image})


def send_album(token: str, chat: str, images: list[str], caption: str) -> dict:
    """One message, several photos; the caption goes on the first."""
    media = []
    files = {}
    for i, path in enumerate(images):
        item = {"type": "photo", "media": f"attach://photo{i}"}
        if i == 0:
            item["caption"] = caption
            item["parse_mode"] = "HTML"
        media.append(item)
        files[f"photo{i}"] = path
    return _multipart(token, "sendMediaGroup",
                      {"chat_id": chat, "media": json.dumps(media, ensure_ascii=False)},
                      files)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=os.path.join(ROOT, "results"))
    ap.add_argument("--token-file", default=os.path.join(ROOT, "..", "telegram_token.txt"))
    ap.add_argument("--chat", default=os.environ.get("TELEGRAM_CHAT_ID", ""))
    ap.add_argument("--trades-photo", default=os.path.join(ROOT, "docs", "figures", "live_trades.png"))
    ap.add_argument("--equity-photo", default=os.path.join(ROOT, "docs", "figures", "live_equity.png"))
    ap.add_argument("--no-photo", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    post = build_post(args.results)
    chat = read_chat(args.chat)

    images = [] if args.no_photo else [p for p in (args.trades_photo, args.equity_photo)
                                       if os.path.exists(p)]

    if args.dry_run:
        print("--- будет отправлено ---")
        print(post)
        print("--- фото:", ", ".join(os.path.basename(p) for p in images) or "нет")
        if not chat:
            print("--- chat не задан, при реальной отправке будет ошибка")
        return

    if not chat:
        raise SystemExit("укажи --chat @channel, переменную TELEGRAM_CHAT_ID "
                         "или файл telegram_chat.txt рядом с репозиторием")

    token = read_token(args.token_file)

    if len(images) >= 2:
        resp = send_album(token, chat, images, post)
        kind = f"альбом из {len(images)} фото"
    elif len(images) == 1:
        resp = send_photo(token, chat, images[0], post)
        kind = "фото + подпись"
    else:
        resp = send_text(token, chat, post)
        kind = "текст"

    if resp.get("ok"):
        print(f"отправлено ({kind}) в {chat}")
    else:
        print("не отправлено:", resp)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
