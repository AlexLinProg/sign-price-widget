import json
import logging
import threading
import urllib.request

log = logging.getLogger("sign-calc")


def money(n):
    return f"{n:,}".replace(",", " ")


def format_lead(lead):
    area = f"{lead['area']:g}".replace(".", ",")
    lines = [
        f"Новая заявка №{lead['id']}",
        f"Вывеска {lead['width']} × {lead['height']} см ({area} м²)",
        f"Материал: {lead['material']}",
        f"Подсветка: {lead['lighting']}",
    ]
    if lead["extras"]:
        lines.append("Ещё: " + ", ".join(lead["extras"]))
    lines.append(f"Цена в калькуляторе: {money(lead['price_min'])} - {money(lead['price_max'])} {lead['currency']}")
    lines.append("")
    if lead["name"]:
        lines.append(f"Имя: {lead['name']}")
    lines.append(f"Контакт: {lead['contact']}")
    if lead["comment"]:
        lines.append(f"Комментарий: {lead['comment']}")
    if lead["page"]:
        lines.append(f"Страница: {lead['page']}")
    return "\n".join(lines)


class TelegramNotifier:
    def __init__(self, token, chat_id):
        self.token = token
        self.chat_id = chat_id

    def send(self, lead):
        # в отдельном потоке, чтобы человек на сайте не ждал телеграм
        threading.Thread(target=self._send, args=(lead,), daemon=True).start()

    def _send(self, lead):
        body = json.dumps({"chat_id": self.chat_id, "text": format_lead(lead)}).encode("utf-8")
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{self.token}/sendMessage",
            data=body,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                r.read()
        except OSError as e:
            # заявка уже лежит в leads.jsonl, так что просто пишем в лог
            log.error("Не ушло в Telegram, заявка №%s: %s", lead["id"], e)
