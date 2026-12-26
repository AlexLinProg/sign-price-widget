import json
import threading
import urllib.error
import urllib.request

import pytest

from server.app import Handler, make_server
from server.config import read_env_file
from server.limits import RateLimit
from server.notify import format_lead

LEAD = {
    "order": {"width": 120, "height": 60, "material": "acrylic", "lighting": "inner", "extras": ["mount"]},
    "name": "Иван",
    "contact": "@ivan_test",
    "comment": "на фасад кафе",
    "consent": True,
    "page": "https://reklama.example/vyveski",
}


class FakeNotifier:
    def __init__(self):
        self.sent = []

    def send(self, lead):
        self.sent.append(lead)


@pytest.fixture
def srv(tmp_path, monkeypatch):
    monkeypatch.setattr(Handler, "log_message", lambda *a: None)
    notifier = FakeNotifier()
    server = make_server(
        port=0,
        leads_file=tmp_path / "leads.jsonl",
        notifier=notifier,
        allowed_origins=["https://reklama.example"],
        limiter=RateLimit(limit=3, window=600),
    )
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
    server.notifier = notifier
    server.leads_file = tmp_path / "leads.jsonl"
    yield server
    server.shutdown()
    server.server_close()


def call(srv, method="POST", data=None, raw=None, headers=None, path="/api/lead"):
    port = srv.server_address[1]
    body = raw if raw is not None else (json.dumps(data).encode() if data is not None else None)
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}",
        method=method,
        data=body,
        headers={"Content-Type": "application/json", **(headers or {})},
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, r.headers, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read()


def post(srv, data, **kw):
    status, headers, body = call(srv, data=data, **kw)
    return status, json.loads(body) if body else None


def test_lead_saved_with_server_price(srv):
    # клиент прислал свою цену - сервер её не слушает
    status, body = post(srv, {**LEAD, "price_min": 1})
    assert status == 200 and body == {"id": 1}

    saved = json.loads(srv.leads_file.read_text(encoding="utf-8"))
    assert saved["id"] == 1
    assert saved["material"] == "Акрил 3 мм"
    assert saved["extras"] == ["Монтаж на фасад"]
    assert saved["price_min"] > 1000
    assert srv.notifier.sent[0]["id"] == 1


def test_ids_go_on(srv):
    assert post(srv, LEAD)[1]["id"] == 1
    assert post(srv, LEAD)[1]["id"] == 2


@pytest.mark.parametrize(
    "patch, word",
    [
        ({"consent": False}, "согласие"),
        ({"contact": ""}, "телефон"),
        ({"contact": "12"}, "короткий"),
        ({"order": {"width": 5, "height": 60, "material": "pvc"}}, "см"),
        ({"order": {"width": 120, "height": 60, "material": "banner", "lighting": "inner"}}, "не делаем"),
        ({"comment": "а" * 1100}, "комментарий"),
    ],
)
def test_bad_lead(srv, patch, word):
    status, body = post(srv, {**LEAD, **patch})
    assert status == 400
    assert word in body["error"].lower()
    assert not srv.leads_file.exists()
    assert srv.notifier.sent == []


def test_bad_json(srv):
    status, _, body = call(srv, raw=b"{not json")
    assert status == 400


def test_too_big(srv):
    status, _, _ = call(srv, raw=b"x" * 20_000)
    assert status == 413


def test_honeypot_looks_ok_but_not_saved(srv):
    status, body = post(srv, {**LEAD, "website": "http://spam.example"})
    assert status == 200 and body == {"id": 0}
    assert not srv.leads_file.exists()
    assert srv.notifier.sent == []


def test_rate_limit(srv):
    for _ in range(3):
        assert post(srv, LEAD)[0] == 200
    status, body = post(srv, LEAD)
    assert status == 429
    assert "позже" in body["error"]


def test_cors(srv):
    good = {"Origin": "https://reklama.example"}
    status, headers, _ = call(srv, method="OPTIONS", headers=good)
    assert status == 204
    assert headers["Access-Control-Allow-Origin"] == "https://reklama.example"

    status, headers, _ = call(srv, method="OPTIONS", headers={"Origin": "https://evil.example"})
    assert status == 403

    status, body = post(srv, LEAD, headers={"Origin": "https://evil.example"})
    assert status == 403
    assert not srv.leads_file.exists()


def test_static_has_charset(srv):
    status, headers, body = call(srv, method="GET", path="/widget.js")
    assert status == 200
    assert "charset=utf-8" in headers["Content-Type"]


def test_rate_limit_window():
    now = [0]
    limit = RateLimit(limit=2, window=60, clock=lambda: now[0])
    assert limit.allow("1.1.1.1") and limit.allow("1.1.1.1")
    assert not limit.allow("1.1.1.1")
    assert limit.allow("2.2.2.2")
    now[0] = 61
    assert limit.allow("1.1.1.1")


def test_format_lead():
    text = format_lead(
        {
            "id": 7,
            "width": 120,
            "height": 60,
            "area": 0.72,
            "material": "Акрил",
            "lighting": "Без подсветки",
            "extras": [],
            "price_min": 12300,
            "price_max": 15000,
            "currency": "₽",
            "name": "",
            "contact": "@ivan_test",
            "comment": "",
            "page": "",
        }
    )
    assert "№7" in text
    assert "120 × 60 см (0,72 м²)" in text
    assert "12 300 - 15 000 ₽" in text
    assert "Имя" not in text and "Ещё" not in text


def test_read_env_file(tmp_path):
    f = tmp_path / "settings"
    f.write_text('# комментарий\nPORT=9000\nTG_CHAT_ID="-100123"\nстрока без равно\n', encoding="utf-8")
    assert read_env_file(f) == {"PORT": "9000", "TG_CHAT_ID": "-100123"}
    assert read_env_file(tmp_path / "nope") == {}
