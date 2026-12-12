"""Средняя себестоимость: таблица из плана фазы 2, один в один.

| Шаг                   | Остаток | avg_cost                                   |
|-----------------------|---------|--------------------------------------------|
| поставка 10 × 20      | 10      | 20.0000                                    |
| продажа 4             | 6       | 20.0000 (себестоимость 80.00)              |
| поставка 14 × 25      | 20      | (6×20 + 14×25) / 20 = 470 / 20 = 23.5000   |
| поставка 3 × 30       | 23      | (20×23.5 + 3×30) / 23 = 560 / 23 → 24.3478 |
| продажа 5             | 18      | себестоимость 5 × 24.3478 = 121.739 → 121.74|
"""

from decimal import Decimal

import pytest

from apps.catalog.models import Product
from apps.common.money import to_money
from apps.reports.services.reconcile import reconcile
from apps.reports.services.summary import build_summary
from apps.stores.models import StoreProduct
from conftest import restock, sell

pytestmark = pytest.mark.django_db


def _set_purchase_price(price: str) -> None:
    # Справочник — не деньги и не остатки; цена поставщика меняется только для будущих заявок.
    Product.objects.filter(code="water").update(purchase_price=Decimal(price))


def _water(store) -> StoreProduct:
    return StoreProduct.objects.get(store=store, product__code="water")


def test_moving_average_cost_table(empty_game, empty_kiosk):
    _set_purchase_price("20.00")
    restock(empty_kiosk, {"water": 10})
    assert (_water(empty_kiosk).stock, _water(empty_kiosk).avg_cost) == (10, Decimal("20.0000"))

    sale1 = sell(empty_kiosk, {"water": 4})
    line1 = sale1.lines.get()
    assert (_water(empty_kiosk).stock, _water(empty_kiosk).avg_cost) == (6, Decimal("20.0000"))
    assert line1.unit_cost == Decimal("20.0000")
    assert to_money(abs(line1.qty) * line1.unit_cost) == Decimal("80.00")

    _set_purchase_price("25.00")
    restock(empty_kiosk, {"water": 14})
    assert (_water(empty_kiosk).stock, _water(empty_kiosk).avg_cost) == (20, Decimal("23.5000"))

    _set_purchase_price("30.00")
    restock(empty_kiosk, {"water": 3})
    assert (_water(empty_kiosk).stock, _water(empty_kiosk).avg_cost) == (23, Decimal("24.3478"))

    sale2 = sell(empty_kiosk, {"water": 5})
    line2 = sale2.lines.get()
    assert _water(empty_kiosk).stock == 18
    assert line2.unit_cost == Decimal("24.3478")
    assert to_money(abs(line2.qty) * line2.unit_cost) == Decimal("121.74")

    # Себестоимость проданного за период = 80.00 + 121.739 = 201.739 → 201.74
    assert build_summary(empty_game).cogs == Decimal("201.74")
    # reconcile пересчитывает avg_cost той же функцией — расхождений нет
    assert reconcile(empty_game).ok
