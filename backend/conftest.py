"""Общие фикстуры.

В фазе 1 объекты создаются напрямую через ORM, чтобы проверять ограничения БД.
С фазы 2 состояние с деньгами/остатками создаётся только через сервисы (post_operation).
"""

from decimal import Decimal
from typing import Any

import pytest
from rest_framework.test import APIClient

from apps.catalog.models import Product
from apps.common.enums import Stage, TriggeredBy
from apps.game.models import Game
from apps.ledger.models import Operation, OperationLine, OperationType
from apps.stores.models import Store, StoreKind, StoreProduct


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def game(db) -> Game:
    return Game.objects.create(seed=42, starting_capital=Decimal("15000.00"))


@pytest.fixture
def store(game: Game) -> Store:
    return Store.objects.create(
        game=game,
        name="Ларёк",
        kind=StoreKind.KIOSK,
        opened_on_day=1,
        daily_rent=Decimal("500.00"),
        daily_salary=Decimal("0.00"),
    )


@pytest.fixture
def product(db) -> Product:
    return Product.objects.create(
        code="test-water",
        name="Тестовая вода",
        category="Напитки",
        purchase_price=Decimal("20.00"),
        base_sale_price=Decimal("40.00"),
        base_demand=Decimal("10.00"),
        available_from_stage=Stage.KIOSK,
    )


@pytest.fixture
def store_product(store: Store, product: Product) -> StoreProduct:
    return StoreProduct.objects.create(
        store=store, product=product, sale_price=Decimal("40.00"), capacity=60
    )


def make_operation(store: Store, **overrides: Any) -> Operation:
    """Корректная по всем CHECK операция CAPITAL_INIT; поля можно переопределить."""
    fields: dict[str, Any] = {
        "game": store.game,
        "store": store,
        "type": OperationType.CAPITAL_INIT,
        "game_day": 1,
        "amount": Decimal("100.00"),
        "cash_before": Decimal("0.00"),
        "cash_after": Decimal("100.00"),
        "triggered_by": TriggeredBy.SYSTEM,
    }
    fields.update(overrides)
    return Operation.objects.create(**fields)


def make_line(operation: Operation, product: Product, **overrides: Any) -> OperationLine:
    """Корректная строка прихода +10 шт. по 20 ₽."""
    fields: dict[str, Any] = {
        "operation": operation,
        "product": product,
        "qty": 10,
        "unit_price": Decimal("20.00"),
        "unit_cost": Decimal("20.0000"),
        "line_amount": Decimal("200.00"),
        "stock_before": 0,
        "stock_after": 10,
    }
    fields.update(overrides)
    return OperationLine.objects.create(**fields)


@pytest.fixture
def operation(store: Store) -> Operation:
    return make_operation(store)


@pytest.fixture
def operation_line(operation: Operation, product: Product) -> OperationLine:
    return make_line(operation, product)
