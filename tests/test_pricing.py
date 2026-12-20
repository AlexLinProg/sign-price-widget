import json
from pathlib import Path

import pytest

from server.pricing import PriceError, calc_range, load_prices

CASES = json.loads((Path(__file__).parent / "cases.json").read_text(encoding="utf-8"))
PRICES = load_prices()


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_cases(case):
    if case.get("error"):
        with pytest.raises(PriceError):
            calc_range(PRICES, case["order"])
        return
    got = calc_range(PRICES, case["order"])
    for key, value in case["expect"].items():
        assert got[key] == value, key


def test_min_not_above_max():
    for material in PRICES["materials"]:
        for light in PRICES["lighting"]:
            if "materials" in light and material["id"] not in light["materials"]:
                continue
            order = {"width": 150, "height": 70, "material": material["id"], "lighting": light["id"]}
            r = calc_range(PRICES, order)
            assert 0 < r["min"] <= r["max"]


def test_bool_is_not_a_size():
    with pytest.raises(PriceError):
        calc_range(PRICES, {"width": True, "height": 60, "material": "pvc"})
