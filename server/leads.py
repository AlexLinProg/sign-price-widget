import json
import threading
from datetime import datetime, timezone

from .pricing import PriceError, calc_range


class LeadError(ValueError):
    pass


# эти тексты видит покупатель под формой, поэтому по-человечески, а не "поле contact"
LABELS = {
    "name": "имя",
    "contact": "телефон или Telegram",
    "comment": "комментарий",
    "page": "адрес страницы",
}


def _text(data, key, limit, required=False):
    label = LABELS.get(key, key)
    value = data.get(key) or ""
    if not isinstance(value, str):
        raise LeadError(f"Не получилось прочитать поле «{label}», обновите страницу")
    value = value.strip()
    if required and not value:
        raise LeadError("Оставьте телефон или Telegram, чтобы менеджер мог ответить")
    if len(value) > limit:
        raise LeadError(f"Слишком много текста в поле «{label}», можно до {limit} символов")
    return value


def _name_of(items, item_id):
    for item in items:
        if item["id"] == item_id:
            return item["name"]
    return item_id


def clean_lead(data, prices):
    """Проверяет заявку из виджета и собирает то, что увидит менеджер."""
    if not isinstance(data, dict):
        raise LeadError("Пустая заявка")
    order = data.get("order")
    if not isinstance(order, dict):
        raise LeadError("Нет параметров вывески")
    try:
        price = calc_range(prices, order)
    except PriceError as e:
        raise LeadError(str(e)) from None

    contact = _text(data, "contact", 100, required=True)
    if len(contact) < 5:
        raise LeadError("Контакт слишком короткий, проверьте номер")
    if data.get("consent") is not True:
        raise LeadError("Нужно согласие на обработку персональных данных")

    extras = []
    for extra_id in order.get("extras") or []:
        name = _name_of(prices.get("extras", []), extra_id)
        if name not in extras:
            extras.append(name)

    return {
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "width": int(order["width"]),
        "height": int(order["height"]),
        "area": price["area"],
        "material": _name_of(prices["materials"], order["material"]),
        "lighting": _name_of(prices["lighting"], order.get("lighting") or "none"),
        "extras": extras,
        "price_min": price["min"],
        "price_max": price["max"],
        "currency": prices["currency"],
        "name": _text(data, "name", 80),
        "contact": contact,
        "comment": _text(data, "comment", 1000),
        "page": _text(data, "page", 300),
    }


class LeadStore:
    """Заявки построчно в JSONL: открыть можно хоть блокнотом, хоть загрузить в таблицу."""

    def __init__(self, path):
        self.path = path
        self.lock = threading.Lock()
        try:
            with open(path, encoding="utf-8") as f:
                self.last_id = sum(1 for line in f if line.strip())
        except FileNotFoundError:
            self.last_id = 0

    def add(self, lead):
        with self.lock:
            self.last_id += 1
            lead = {"id": self.last_id, **lead}
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(json.dumps(lead, ensure_ascii=False) + "\n")
        return lead
