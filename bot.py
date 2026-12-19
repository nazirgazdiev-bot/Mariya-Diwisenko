import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.request import Request, urlopen

NOTICE = "Бот временно недоступен. По всем вопросам обращайтесь к @ngazdiyev."
BUTTON = {"text": "Написать в поддержку", "url": "https://t.me/ngazdiyev"}


def api(method, **params):
    url = "https://api.telegram.org/bot" + os.environ["BOT_TOKEN"] + "/" + method
    request = Request(url, json.dumps(params).encode(), {"Content-Type": "application/json"})
    with urlopen(request, timeout=40) as response:
        return json.load(response)["result"]


def handle(update):
    callback = update.get("callback_query", {})
    message = update.get("message") or callback.get("message", {})
    chat = message.get("chat", {})
    if callback:
        try:
            api("answerCallbackQuery", callback_query_id=callback["id"], text=NOTICE, show_alert=True)
        except OSError:
            pass
    if chat.get("type") == "private":
        api("sendMessage", chat_id=chat["id"], text=NOTICE,
            reply_markup={"inline_keyboard": [[BUTTON]]})
        print("Maintenance reply delivered", flush=True)


class Health(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health"):
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"status":"maintenance"}')

    def do_POST(self):
        self.send_error(503)

    def log_message(self, *args):
        pass


def main():
    try:
        api("getMe")
    except Exception:
        raise SystemExit("Telegram connection failed")
    server = ThreadingHTTPServer(("0.0.0.0", int(os.getenv("PORT", "8080"))), Health)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print("Maintenance active. Telegram connected.", flush=True)
    offset = 0
    while True:
        try:
            updates = api("getUpdates", offset=offset, timeout=25,
                          allowed_updates=["message", "callback_query"])
            for update in updates:
                offset = update["update_id"] + 1
                handle(update)
        except Exception as error:
            print("Telegram retry", type(error).__name__, getattr(error, "code", ""), flush=True)
            time.sleep(4)


if __name__ == "__main__":
    main()
