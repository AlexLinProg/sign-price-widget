from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PUBLIC = ROOT / "public"


class Handler(SimpleHTTPRequestHandler):
    # без charset старые сайты в windows-1251 читают русский в виджете кракозябрами
    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".js": "application/javascript; charset=utf-8",
        ".json": "application/json; charset=utf-8",
        ".html": "text/html; charset=utf-8",
    }


def make_server(host="127.0.0.1", port=8000):
    return ThreadingHTTPServer((host, port), partial(Handler, directory=str(PUBLIC)))


if __name__ == "__main__":
    server = make_server()
    print("Демо: http://127.0.0.1:8000/demo.html")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
