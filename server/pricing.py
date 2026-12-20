"""Тот же расчёт, что в public/widget.js. Сервер пересчитывает цену сам, цифрам из браузера не верим."""
import json
from pathlib import Path

PRICES_PATH = Path(__file__).resolve().parent.parent / "public" / "prices.json"


class PriceError(ValueError):
    pass


def load_prices(path=PRICES_PATH):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _find(items, item_id):
    for item in items:
        if item["id"] == item_id:
            return item
    return None


def light_fits(light, material_id):
    return "materials" not in light or material_id in light["materials"]


def _as_cm(value):
    # bool тоже int в питоне, а True см нам не нужен
    if isinstance(value, bool):
        raise PriceError("Размеры нужны в целых сантиметрах")
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if isinstance(value, str) and value.strip().isdigit():
        value = int(value)
    if not isinstance(value, int):
        raise PriceError("Размеры нужны в целых сантиметрах")
    return value


def calc_range(prices, order):
    w = _as_cm(order.get("width"))
    h = _as_cm(order.get("height"))
    lim = prices["size_cm"]
    if not (lim["min"] <= w <= lim["max"] and lim["min"] <= h <= lim["max"]):
        raise PriceError(f"Ширина и высота от {lim['min']} до {lim['max']} см")

    material = _find(prices["materials"], order.get("material"))
    if material is None:
        raise PriceError("Не выбран материал")
    light = _find(prices["lighting"], order.get("lighting") or "none")
    if light is None:
        raise PriceError("Не выбрана подсветка")
    if not light_fits(light, material["id"]):
        raise PriceError(f"«{light['name']}» не делаем для материала «{material['name']}»")

    parts = [material, light]
    for extra_id in order.get("extras") or []:
        extra = _find(prices.get("extras", []), extra_id)
        if extra is None:
            raise PriceError(f"Нет такой услуги: {extra_id}")
        if extra not in parts:
            parts.append(extra)

    # всё в целых: площадь в см², рубли * 10000
    area = w * h
    billed = max(area, round(prices["min_area"] * 10000))
    lo = hi = 0
    for p in parts:
        m2 = p.get("per_m2", [0, 0])
        fx = p.get("fixed", [0, 0])
        lo += m2[0] * billed + fx[0] * 10000
        hi += m2[1] * billed + fx[1] * 10000

    step = (prices.get("round_to") or 1) * 10000
    return {
        "area": area / 10000,
        "billed_area": billed / 10000,
        "min": lo // step * (step // 10000),
        "max": -(-hi // step) * (step // 10000),
    }
