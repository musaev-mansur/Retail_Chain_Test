"""CHECK-ограничения кассы и остатков — на уровне БД (обход сервисов через QuerySet.update)."""

from decimal import Decimal

import pytest
from django.db import IntegrityError, transaction

from apps.stores.models import Store, StoreProduct

pytestmark = pytest.mark.django_db


def assert_db_rejects(fn, constraint: str) -> None:
    with pytest.raises(IntegrityError, match=constraint), transaction.atomic():
        fn()


def test_store_cash_cannot_be_negative(store):
    assert_db_rejects(
        lambda: Store.objects.filter(pk=store.pk).update(cash_balance=Decimal("-0.01")),
        "store_cash_gte_0",
    )
    store.refresh_from_db()
    assert store.cash_balance == Decimal("0.00")


def test_stock_cannot_be_negative(store_product):
    assert_db_rejects(
        lambda: StoreProduct.objects.filter(pk=store_product.pk).update(stock=-1),
        "storeproduct_stock_gte_0",
    )
    store_product.refresh_from_db()
    assert store_product.stock == 0


def test_stock_cannot_exceed_capacity(store_product):
    assert_db_rejects(
        lambda: StoreProduct.objects.filter(pk=store_product.pk).update(stock=61),
        "storeproduct_stock_lte_capacity",
    )


def test_sale_price_must_be_positive(store_product):
    assert_db_rejects(
        lambda: StoreProduct.objects.filter(pk=store_product.pk).update(sale_price=Decimal("0")),
        "storeproduct_sale_price_gt_0",
    )


def test_store_product_unique_per_store(store_product):
    assert_db_rejects(
        lambda: StoreProduct.objects.create(
            store=store_product.store,
            product=store_product.product,
            sale_price=Decimal("10.00"),
            capacity=10,
        ),
        "storeproduct_unique",
    )
