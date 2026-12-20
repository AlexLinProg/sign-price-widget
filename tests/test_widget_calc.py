"""Гоняем те же примеры через JS из виджета, чтобы браузер и сервер не разошлись в цене."""
import json
from pathlib import Path

import pytest

mini_racer = pytest.importorskip("py_mini_racer")

ROOT = Path(__file__).resolve().parent.parent
CASES = json.loads((ROOT / "tests" / "cases.json").read_text(encoding="utf-8"))
PRICES = (ROOT / "public" / "prices.json").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def js():
    ctx = mini_racer.MiniRacer()
    ctx.eval((ROOT / "public" / "widget.js").read_text(encoding="utf-8"))
    ctx.eval(f"var PRICES = {PRICES};")
    return ctx


def run(js, order):
    code = f"""(function () {{
      try {{ return JSON.stringify(SignCalc.calcRange(PRICES, {json.dumps(order)})); }}
      catch (e) {{ return JSON.stringify({{error: e.message}}); }}
    }})()"""
    return json.loads(js.eval(code))


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_same_as_python(js, case):
    got = run(js, case["order"])
    if case.get("error"):
        assert "error" in got
        return
    for key, value in case["expect"].items():
        assert got[key] == value, key
