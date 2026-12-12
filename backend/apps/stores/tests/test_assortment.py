from decimal import Decimal

import pytest

from apps.common.errors import InvalidInput, StockNotEmpty
from apps.stores.services.assortment import update_store_product

pytestmark = pytest.mark.django_db


def test_change_sale_price(kiosk):
    sp = kiosk.store_products.get(product__code="water")

    updated = update_store_product(store_product_id=sp.id, sale_price=Decimal("45.50"))

    assert updated.sale_price == Decimal("45.50")


@pytest.mark.parametrize("price", ["0", "-1", "1.001"])
def test_invalid_sale_price(kiosk, price):
    sp = kiosk.store_products.get(product__code="water")
    with pytest.raises(InvalidInput):
        update_store_product(store_product_id=sp.id, sale_price=Decimal(price))


def test_cannot_deactivate_product_with_stock(kiosk):
    sp = kiosk.store_products.get(product__code="water")
    with pytest.raises(StockNotEmpty):
        update_store_product(store_product_id=sp.id, is_active=False)
