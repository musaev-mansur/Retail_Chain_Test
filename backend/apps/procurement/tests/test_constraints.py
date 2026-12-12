from decimal import Decimal

import pytest
from django.db import IntegrityError, transaction

from apps.common.enums import TriggeredBy
from apps.procurement.models import OrderStatus, PurchaseOrder, PurchaseOrderLine

pytestmark = pytest.mark.django_db


def assert_db_rejects(fn, constraint: str) -> None:
    with pytest.raises(IntegrityError, match=constraint), transaction.atomic():
        fn()


@pytest.fixture
def order(store):
    return PurchaseOrder.objects.create(
        store=store,
        triggered_by=TriggeredBy.MANUAL,
        created_day=1,
        delivery_day=2,
        goods_amount=Decimal("200.00"),
        delivery_fee=Decimal("300.00"),
    )


def test_rejected_requires_reason(order):
    assert_db_rejects(
        lambda: PurchaseOrder.objects.filter(pk=order.pk).update(
            status=OrderStatus.REJECTED, processed_day=2
        ),
        "po_reject_reason_iff_rejected",
    )


def test_rejected_with_reason_is_valid(order):
    PurchaseOrder.objects.filter(pk=order.pk).update(
        status=OrderStatus.REJECTED,
        processed_day=2,
        reject_code="INSUFFICIENT_FUNDS",
        reject_reason="Недостаточно средств: нужно 500.00, есть 100.00",
    )
    order.refresh_from_db()
    assert order.status == OrderStatus.REJECTED


def test_processed_order_requires_processed_day(order):
    assert_db_rejects(
        lambda: PurchaseOrder.objects.filter(pk=order.pk).update(status=OrderStatus.DELIVERED),
        "po_processed_day_iff_processed",
    )


def test_delivery_day_not_before_created(store):
    assert_db_rejects(
        lambda: PurchaseOrder.objects.create(
            store=store,
            triggered_by=TriggeredBy.MANUAL,
            created_day=5,
            delivery_day=4,
            goods_amount=Decimal("0"),
            delivery_fee=Decimal("0"),
        ),
        "po_delivery_after_created",
    )


def test_rule_order_requires_rule(store):
    assert_db_rejects(
        lambda: PurchaseOrder.objects.create(
            store=store,
            triggered_by=TriggeredBy.RULE,
            created_day=1,
            delivery_day=2,
            goods_amount=Decimal("0"),
            delivery_fee=Decimal("0"),
        ),
        "po_rule_iff_triggered_by_rule",
    )


def test_delivered_qty_cannot_exceed_requested(order, product):
    assert_db_rejects(
        lambda: PurchaseOrderLine.objects.create(
            order=order,
            product=product,
            qty_requested=5,
            qty_delivered=6,
            unit_price=Decimal("20.00"),
        ),
        "poline_delivered_lte_requested",
    )
