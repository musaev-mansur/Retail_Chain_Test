"""Продажа: инварианты 1 и 2; многопозиционная продажа атомарна."""

from decimal import Decimal

import pytest

from apps.common.enums import TriggeredBy
from apps.common.errors import InsufficientStock, InvalidInput, ProductNotInStore
from apps.ledger.models import OperationType
from apps.ledger.services.sales import SaleItem
from apps.ledger.services.sales import sell as sell_service
from apps.stores.services.assortment import update_store_product
from conftest import cash_of, ledger_snapshot, pid, restock, sell, stock_of

pytestmark = pytest.mark.django_db


def test_sale_decreases_stock_and_increases_cash(kiosk):
    cash_before = cash_of(kiosk)

    op = sell(kiosk, {"water": 3})

    assert stock_of(kiosk, "water") == 27
    assert cash_of(kiosk) == cash_before + Decimal("120.00")  # 3 × 40
    assert op.type == OperationType.SALE
    assert op.triggered_by == TriggeredBy.MANUAL
    assert op.amount == Decimal("120.00")
    assert (op.cash_before, op.cash_after) == (cash_before, cash_before + Decimal("120.00"))


def test_sale_uses_current_sale_price(kiosk):
    sp = kiosk.store_products.get(product__code="water")
    update_store_product(store_product_id=sp.id, sale_price=Decimal("55.00"))

    op = sell(kiosk, {"water": 2})

    assert op.amount == Decimal("110.00")
    assert op.lines.get().unit_price == Decimal("55.00")


def test_multi_item_sale_is_one_operation(kiosk):
    op = sell(kiosk, {"water": 2, "gum": 3})

    assert op.lines.count() == 2
    assert op.amount == Decimal("185.00")  # 2×40 + 3×35
    assert stock_of(kiosk, "water") == 28
    assert stock_of(kiosk, "gum") == 17


def test_oversell_is_rejected_and_nothing_changes(new_game, kiosk):
    before = ledger_snapshot(new_game)

    with pytest.raises(InsufficientStock) as exc:
        sell(kiosk, {"water": 31})

    assert "«Вода питьевая 0,5 л»: нужно 31, есть 30" in exc.value.message
    assert ledger_snapshot(new_game) == before


def test_multi_item_sale_with_one_short_item_rejected_entirely(new_game, kiosk):
    before = ledger_snapshot(new_game)

    with pytest.raises(InsufficientStock) as exc:
        sell(kiosk, {"water": 1, "chips": 100, "gum": 1})

    assert [d["product_id"] for d in exc.value.details["shortages"]] == [pid("chips")]
    assert ledger_snapshot(new_game) == before  # вода и жвачка тоже не проданы


def test_sell_product_not_in_store(kiosk):
    with pytest.raises(ProductNotInStore):
        sell(kiosk, {"ice-cream": 1})


@pytest.mark.parametrize(
    "items",
    [
        [],
        [SaleItem(product_id=1, qty=0)],
        [SaleItem(product_id=1, qty=1), SaleItem(product_id=1, qty=2)],
    ],
)
def test_invalid_sale_input(kiosk, items):
    with pytest.raises(InvalidInput):
        sell_service(store_id=kiosk.id, items=items)


def test_sold_out_then_restock_then_sell(empty_kiosk):
    restock(empty_kiosk, {"water": 2})
    sell(empty_kiosk, {"water": 2})
    assert stock_of(empty_kiosk, "water") == 0

    with pytest.raises(InsufficientStock):
        sell(empty_kiosk, {"water": 1})
