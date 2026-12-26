import json
import logging
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from .config import ROOT, load_config
from .leads import LeadError, LeadStore, clean_lead
from .limits import RateLimit
from .notify import TelegramNotifier
from .pricing import load_prices

PUBLIC = ROOT / "public"
MAX_BODY = 10_000
log = logging.getLogger("sign-calc")


class Handler(SimpleHTTPRequestHandler):
    # без charset старые сайты в windows-1251 читают русский в виджете кракозябрами
    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".js": "application/javascript; charset=utf-8",
        ".json": "application/json; charset=utf-8",
        ".html": "text/html; charset=utf-8",
    }

    def __init__(self, *args, store, limiter, notifier=None, allowed_origins=(), trust_proxy=False, **kwargs):
        self.store = store
        self.limiter = limiter
        self.notifier = notifier
        self.allowed_origins = allowed_origins
        self.trust_proxy = trust_proxy
        super().__init__(*args, **kwargs)

    def client_ip(self):
        # за nginx настоящий адрес только в заголовке, иначе все заявки будут "с одного IP"
        if self.trust_proxy and self.headers.get("X-Real-IP"):
            return self.headers["X-Real-IP"].strip()
        return self.client_address[0]

    def origin_ok(self):
        origin = self.headers.get("Origin")
        if not origin:
            return True
        if "*" in self.allowed_origins or origin.rstrip("/") in self.allowed_origins:
            return True
        # виджет открыт с этого же сервера (как demo.html)
        return urlsplit(origin).netloc == self.headers.get("Host")

    def send_cors(self):
        origin = self.headers.get("Origin")
        if origin and self.origin_ok():
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")

    def do_OPTIONS(self):
        if self.path != "/api/lead" or not self.origin_ok():
            self.send_response(403)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self.send_response(204)
        self.send_cors()
        self.send_header("Access-Control-Allow-Methods", "POST")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Max-Age", "86400")
        self.end_headers()

    def send_json(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path != "/api/lead":
            self.send_json(404, {"error": "Нет такого адреса"})
            return
        if not self.origin_ok():
            self.send_json(403, {"error": "Этот сайт не может отправлять заявки"})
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

        # ловушка заполнена - это бот. Отвечаем как будто всё ок, пусть не ищет обход
        if isinstance(data, dict) and data.get("website"):
            log.info("Бот в ловушке, IP %s", self.client_ip())
            self.send_json(200, {"id": 0})
            return

        # прайс читаем на каждую заявку: поправил файл, и сервер сразу считает по-новому
        try:
            lead = clean_lead(data, load_prices())
        except LeadError as e:
            self.send_json(400, {"error": str(e)})
            return
        if not self.limiter.allow(self.client_ip()):
            self.send_json(429, {"error": "Слишком много заявок подряд, попробуйте чуть позже или позвоните нам"})
            return
        lead = self.store.add(lead)
        if self.notifier:
            self.notifier.send(lead)
        self.send_json(200, {"id": lead["id"]})


def make_server(
    host="127.0.0.1",
    port=8000,
    leads_file=ROOT / "leads.jsonl",
    notifier=None,
    allowed_origins=(),
    trust_proxy=False,
    limiter=None,
):
    handler = partial(
        Handler,
        directory=str(PUBLIC),
        store=LeadStore(leads_file),
        limiter=limiter or RateLimit(),
        notifier=notifier,
        allowed_origins=tuple(allowed_origins),
        trust_proxy=trust_proxy,
    )
    return ThreadingHTTPServer((host, port), handler)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    cfg = load_config()
    notifier = None
    if cfg["tg_token"] and cfg["tg_chat_id"]:
        notifier = TelegramNotifier(cfg["tg_token"], cfg["tg_chat_id"])
    else:
        print("Telegram не настроен, заявки только в", cfg["leads_file"])
    server = make_server(
        cfg["host"],
        cfg["port"],
        cfg["leads_file"],
        notifier,
        cfg["allowed_origins"],
        cfg["trust_proxy"],
    )
    print(f"Демо: http://{cfg['host']}:{cfg['port']}/demo.html")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
