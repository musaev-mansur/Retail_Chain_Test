"""Заявки поставщику: создание (вариант C по вместимости), приёмка, отклонение.

Инварианты 1, 3, 4.
"""

from decimal import Decimal

import pytest

from apps.catalog.models import Product
from apps.common.enums import TriggeredBy
from apps.common.errors import (
    CapacityExceeded,
    InvalidInput,
    OrderNotPending,
    ProductLimitReached,
    ProductNotAvailable,
)
from apps.ledger.models import ExpenseKind, OperationType
from apps.procurement.models import OrderStatus
from apps.procurement.services.orders import OrderItem, accept_order, create_order
from apps.stores.models import StoreProduct
from apps.stores.services.assortment import update_store_product
from conftest import cash_of, ledger_snapshot, pid, sell, stock_of, withdraw

pytestmark = pytest.mark.django_db


def _order(store, items: dict[str, int]):
    return create_order(
        store_id=store.id, items=[OrderItem(product_id=pid(c), qty=q) for c, q in items.items()]
    )


# --- Создание -------------------------------------------------------------------------------


def test_create_order_is_pending_until_next_day(empty_game, empty_kiosk):
    order = _order(empty_kiosk, {"water": 10, "gum": 5})

    assert order.status == OrderStatus.CREATED
    assert order.triggered_by == TriggeredBy.MANUAL
    assert (order.created_day, order.delivery_day) == (1, 2)
    assert order.goods_amount == Decimal("275.00")  # 10×20 + 5×15
    assert order.delivery_fee == Decimal("300.00")
    assert cash_of(empty_kiosk) == Decimal("15000.00")  # оплата только при приёмке


def test_create_order_adds_product_to_assortment_with_zero_stock(empty_kiosk):
    _order(empty_kiosk, {"water": 10})

    sp = StoreProduct.objects.get(store=empty_kiosk, product__code="water")
    assert sp.stock == 0
    assert sp.sale_price == Product.objects.get(code="water").base_sale_price
    assert sp.capacity == 60


def test_product_limit_reached(kiosk):
    # в ларьке уже 5 товаров из стартовой заявки — лимит этапа
    with pytest.raises(ProductLimitReached) as exc:
        _order(kiosk, {"ice-cream": 5})
    assert "5" in exc.value.message


def test_deactivated_product_frees_assortment_slot(kiosk):
    sell(kiosk, {"gum": 20})  # распродать, чтобы можно было вывести из ассортимента
    gum = kiosk.store_products.get(product__code="gum")
    update_store_product(store_product_id=gum.id, is_active=False)

    order = _order(kiosk, {"ice-cream": 5})

    assert order.status == OrderStatus.CREATED


def test_ordering_inactive_product_reactivates_it(kiosk):
    sell(kiosk, {"gum": 20})
    gum = kiosk.store_products.get(product__code="gum")
    update_store_product(store_product_id=gum.id, is_active=False)

    _order(kiosk, {"gum": 5})

    gum.refresh_from_db()
    assert gum.is_active


def test_product_not_available_at_stage(empty_kiosk):
    with pytest.raises(ProductNotAvailable):
        _order(empty_kiosk, {"milk": 5})  # молоко — с этапа «Магазин»


def test_capacity_exceeded_at_creation(empty_kiosk):
    with pytest.raises(CapacityExceeded) as exc:
        _order(empty_kiosk, {"water": 61})
    assert "влезет максимум 60 шт." in exc.value.message


def test_capacity_counts_stock_and_orders_in_transit(kiosk):
    _order(kiosk, {"water": 20})  # на складе 30, в пути 20 → свободно 10

    with pytest.raises(CapacityExceeded) as exc:
        _order(kiosk, {"water": 11})

    assert "влезет максимум 10 шт." in exc.value.message
    assert exc.value.details["in_transit"] == 20


@pytest.mark.parametrize("items", [[], [OrderItem(product_id=1, qty=0)]])
def test_invalid_order_input(empty_kiosk, items):
    with pytest.raises(InvalidInput):
        create_order(store_id=empty_kiosk.id, items=items)


# --- Приёмка --------------------------------------------------------------------------------


def test_accept_increases_stock_and_decreases_cash(empty_kiosk):
    order = _order(empty_kiosk, {"water": 10})

    result = accept_order(order_id=order.id)

    assert result.accepted
    assert stock_of(empty_kiosk, "water") == 10
    assert cash_of(empty_kiosk) == Decimal("15000.00") - Decimal("200.00") - Decimal("300.00")
    purchase, delivery = result.operations
    assert (purchase.type, purchase.amount) == (OperationType.PURCHASE, Decimal("-200.00"))
    assert (delivery.expense_kind, delivery.amount) == (ExpenseKind.DELIVERY, Decimal("-300.00"))
    assert purchase.purchase_order_id == delivery.purchase_order_id == order.id

    order.refresh_from_db()
    assert order.status == OrderStatus.DELIVERED
    assert order.processed_day == 1
    assert order.lines.get().qty_delivered == 10


def test_accept_with_insufficient_funds_rejects_and_changes_nothing(empty_game, empty_kiosk):
    withdraw(empty_kiosk, "14900.00")  # в кассе 100, нужно 200 + 300
    order = _order(empty_kiosk, {"water": 10})
    before = ledger_snapshot(empty_game)

    result = accept_order(order_id=order.id)

    assert not result.accepted
    assert result.operations == []
    assert ledger_snapshot(empty_game) == before

    order.refresh_from_db()  # REJECTED закоммичен, а не откатился
    assert order.status == OrderStatus.REJECTED
    assert order.reject_code == "INSUFFICIENT_FUNDS"
    assert order.reject_reason == "Недостаточно средств: нужно 500,00 ₽, есть 100,00 ₽"
    assert order.processed_day == 1
    assert order.lines.get().qty_delivered == 0


def test_rejected_order_keeps_product_in_assortment(empty_kiosk):
    withdraw(empty_kiosk, "14900.00")
    order = _order(empty_kiosk, {"water": 10})
    accept_order(order_id=order.id)

    sp = StoreProduct.objects.get(store=empty_kiosk, product__code="water")
    assert (sp.stock, sp.is_active) == (0, True)


def test_accept_twice_is_forbidden(empty_kiosk):
    order = _order(empty_kiosk, {"water": 10})
    accept_order(order_id=order.id)

    with pytest.raises(OrderNotPending):
        accept_order(order_id=order.id)


def test_rejected_order_cannot_be_accepted_again(empty_kiosk):
    withdraw(empty_kiosk, "14900.00")
    order = _order(empty_kiosk, {"water": 10})
    accept_order(order_id=order.id)

    with pytest.raises(OrderNotPending):
        accept_order(order_id=order.id)


def test_capacity_safety_net_at_acceptance(empty_game, empty_kiosk):
    """Страховка варианта C: если к приёмке товар не влезает — REJECTED/CAPACITY_EXCEEDED."""
    order = _order(empty_kiosk, {"water": 40})
    # имитируем изменение вместимости между созданием и приёмкой (параметр полки, не остаток)
    StoreProduct.objects.filter(store=empty_kiosk, product__code="water").update(capacity=30)
    before = ledger_snapshot(empty_game)

    result = accept_order(order_id=order.id)

    assert not result.accepted
    order.refresh_from_db()
    assert order.status == OrderStatus.REJECTED
    assert order.reject_code == "CAPACITY_EXCEEDED"
    assert ledger_snapshot(empty_game) == before
