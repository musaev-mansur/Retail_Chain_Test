import json
from decimal import Decimal
from io import StringIO

import pytest
from django.core.management import call_command

from apps.catalog.models import Product
from apps.catalog.services.catalog import PRODUCTS_FIXTURE, load_products

pytestmark = pytest.mark.django_db

FIXTURE_ITEMS = json.loads(PRODUCTS_FIXTURE.read_text(encoding="utf-8"))


def test_seed_demo_loads_catalog():
    out = StringIO()
    call_command("seed_demo", stdout=out)

    assert Product.objects.count() == len(FIXTURE_ITEMS)
    assert f"создано {len(FIXTURE_ITEMS)}" in out.getvalue()


def test_seed_is_idempotent():
    load_products()
    second = load_products()

    assert second.created == 0
    assert second.updated == len(FIXTURE_ITEMS)
    assert Product.objects.count() == len(FIXTURE_ITEMS)


def test_prices_loaded_as_exact_decimals():
    load_products()
    water = Product.objects.get(code="water")

    assert water.purchase_price == Decimal("20.00")
    assert water.base_sale_price == Decimal("40.00")


def test_seed_does_not_overwrite_unrelated_products():
    Product.objects.create(
        code="custom",
        name="Свой товар",
        category="Прочее",
        purchase_price=Decimal("1.00"),
        base_sale_price=Decimal("2.00"),
        base_demand=Decimal("1.00"),
    )
    load_products()

    assert Product.objects.filter(code="custom").exists()
