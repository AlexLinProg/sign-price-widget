import json
import logging
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from .config import ROOT, load_config
from .leads import LeadError, LeadStore, clean_lead
from .notify import TelegramNotifier
from .pricing import load_prices

PUBLIC = ROOT / "public"
MAX_BODY = 10_000


class Handler(SimpleHTTPRequestHandler):
    # без charset старые сайты в windows-1251 читают русский в виджете кракозябрами
    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".js": "application/javascript; charset=utf-8",
        ".json": "application/json; charset=utf-8",
        ".html": "text/html; charset=utf-8",
    }

    def __init__(self, *args, store, notifier=None, **kwargs):
        self.store = store
        self.notifier = notifier
        super().__init__(*args, **kwargs)

    def send_json(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path != "/api/lead":
            self.send_json(404, {"error": "Нет такого адреса"})
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if not 0 < length <= MAX_BODY:
            self.send_json(413, {"error": "Слишком большая заявка"})
            return
        try:
            data = json.loads(self.rfile.read(length))
        except (ValueError, UnicodeDecodeError):
            self.send_json(400, {"error": "Не получилось прочитать заявку"})
            return

        # прайс читаем на каждую заявку: поправил файл, и сервер сразу считает по-новому
        try:
            lead = clean_lead(data, load_prices())
        except LeadError as e:
            self.send_json(400, {"error": str(e)})
            return
        lead = self.store.add(lead)
        if self.notifier:
            self.notifier.send(lead)
        self.send_json(200, {"id": lead["id"]})


def make_server(host="127.0.0.1", port=8000, leads_file=ROOT / "leads.jsonl", notifier=None):
    handler = partial(Handler, directory=str(PUBLIC), store=LeadStore(leads_file), notifier=notifier)
    return ThreadingHTTPServer((host, port), handler)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    cfg = load_config()
    notifier = None
    if cfg["tg_token"] and cfg["tg_chat_id"]:
        notifier = TelegramNotifier(cfg["tg_token"], cfg["tg_chat_id"])
    else:
        print("Telegram не настроен, заявки только в", cfg["leads_file"])
    server = make_server(cfg["host"], cfg["port"], cfg["leads_file"], notifier)
    print(f"Демо: http://{cfg['host']}:{cfg['port']}/demo.html")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
