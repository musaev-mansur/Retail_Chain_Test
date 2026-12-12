from decimal import Decimal

import pytest

from apps.common.money import format_rub, moving_average_cost, to_cost, to_money


def test_to_money_rounds_half_up():
    assert to_money(Decimal("121.739")) == Decimal("121.74")
    assert to_money(Decimal("0.005")) == Decimal("0.01")
    assert to_money(Decimal("10")) == Decimal("10.00")


def test_to_cost_has_four_decimals():
    assert to_cost(Decimal("560") / Decimal("23")) == Decimal("24.3478")


@pytest.mark.parametrize(
    ("stock", "avg", "qty", "cost", "expected"),
    [
        (0, Decimal("0"), 10, Decimal("20.00"), Decimal("20.0000")),  # пустой склад → цена закупки
        (6, Decimal("20.0000"), 14, Decimal("25.00"), Decimal("23.5000")),  # (120 + 350) / 20
        (20, Decimal("23.5000"), 3, Decimal("30.00"), Decimal("24.3478")),  # 560 / 23
        (
            0,
            Decimal("99.0000"),
            5,
            Decimal("10.00"),
            Decimal("10.0000"),
        ),  # старый avg при 0 не влияет
    ],
)
def test_moving_average_cost(stock, avg, qty, cost, expected):
    assert moving_average_cost(stock, avg, qty, cost) == expected


def test_moving_average_requires_incoming_qty():
    with pytest.raises(ValueError):
        moving_average_cost(5, Decimal("10"), 0, Decimal("10"))


@pytest.mark.parametrize(
    ("amount", "expected"),
    [
        (Decimal("500"), "500,00 ₽"),
        (Decimal("1250.5"), "1 250,50 ₽"),
        (Decimal("1234567.89"), "1 234 567,89 ₽"),
        (Decimal("-300"), "−300,00 ₽"),
    ],
)
def test_format_rub(amount, expected):
    assert format_rub(amount) == expected
