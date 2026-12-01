"""Post the daily log to a Telegram channel via the Bot API.

Setup (once):
  1. Create a bot with @BotFather, copy the token.
  2. Add the bot to your channel as an administrator with "Post messages".
  3. Put the token into a file OUTSIDE this repository, e.g.
         C:\\Users\\you\\telegram_token.txt
     or export TELEGRAM_BOT_TOKEN.
  4. Channel id is either @username (public channel) or a number like -1001234567890.

Usage:
    python tools/post_to_telegram.py --chat @one_bot_90_days --dry-run
    python tools/post_to_telegram.py --chat @one_bot_90_days

The token is never written to the repository.
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import os
import sys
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


def send_text(token: str, chat: str, text: str) -> dict:
    data = json.dumps({"chat_id": chat, "text": text, "parse_mode": "HTML",
                       "disable_web_page_preview": True}).encode()
    req = urllib.request.Request(API.format(token=token, method="sendMessage"), data=data,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def send_photo(token: str, chat: str, image_path: str, caption: str) -> dict:
    boundary = uuid.uuid4().hex
    body = bytearray()

    def field(name: str, value: str):
        body.extend(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n"
                    f"{value}\r\n".encode())

    field("chat_id", chat)
    field("caption", caption)
    field("parse_mode", "HTML")

    ctype = mimetypes.guess_type(image_path)[0] or "image/png"
    fname = os.path.basename(image_path)
    body.extend(f"--{boundary}\r\nContent-Disposition: form-data; name=\"photo\"; "
                f"filename=\"{fname}\"\r\nContent-Type: {ctype}\r\n\r\n".encode())
    with open(image_path, "rb") as fh:
        body.extend(fh.read())
    body.extend(f"\r\n--{boundary}--\r\n".encode())

    req = urllib.request.Request(
        API.format(token=token, method="sendPhoto"), data=bytes(body),
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=os.path.join(ROOT, "results"))
    ap.add_argument("--token-file", default=os.path.join(ROOT, "..", "telegram_token.txt"))
    ap.add_argument("--chat", default=os.environ.get("TELEGRAM_CHAT_ID", ""))
    ap.add_argument("--photo", default=os.path.join(ROOT, "docs", "figures", "live_equity.png"))
    ap.add_argument("--no-photo", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    post = build_post(args.results)
    chat = read_chat(args.chat)

    if args.dry_run:
        print("--- будет отправлено ---")
        print(post)
        print("--- фото:", "нет" if args.no_photo else os.path.normpath(args.photo))
        if not chat:
            print("--- chat не задан, при реальной отправке будет ошибка")
        return

    if not chat:
        raise SystemExit("укажи --chat @channel, переменную TELEGRAM_CHAT_ID "
                         "или файл telegram_chat.txt рядом с репозиторием")

    token = read_token(args.token_file)

    try:
        use_photo = not args.no_photo and os.path.exists(args.photo)
        resp = (send_photo(token, chat, args.photo, post) if use_photo
                else send_text(token, chat, post))
    except urllib.error.HTTPError as e:
        print("Telegram вернул ошибку:", e.code, e.read().decode("utf-8", "replace")[:400])
        raise SystemExit(1)

    if resp.get("ok"):
        kind = "фото + подпись" if not args.no_photo else "текст"
        print(f"отправлено ({kind}) в {chat}")
    else:
        print("не отправлено:", resp)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
