"""Общие фикстуры.

Два набора:
- «сырые» (game, store, product, make_operation...) — создают объекты напрямую через ORM. Только для
  тестов ограничений БД и append-only (фаза 1), где нужно обойти сервисы.
- «игровые» (new_game, empty_game, kiosk, restock, ...) — деньги и остатки создаются ТОЛЬКО через
  сервисы. Все тесты бизнес-логики используют их.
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


# =========================================================================================
# Игровые фикстуры: только через сервисы
# =========================================================================================


@pytest.fixture
def new_game(db) -> Game:
    """Партия по умолчанию: стартовый капитал + стартовая заявка из game_rules."""
    from apps.game.services.lifecycle import create_new_game

    return create_new_game(seed=42)


@pytest.fixture
def empty_game(db) -> Game:
    """Партия без стартовой заявки: касса = стартовый капитал (15 000), склад пуст."""
    from apps.game.services.lifecycle import create_new_game

    return create_new_game(seed=42, starting_capital=Decimal("15000.00"), starting_order={})


@pytest.fixture
def kiosk(new_game: Game) -> Store:
    return new_game.stores.get()


@pytest.fixture
def empty_kiosk(empty_game: Game) -> Store:
    return empty_game.stores.get()


def pid(code: str) -> int:
    return Product.objects.only("id").get(code=code).id


def restock(store: Store, items: dict[str, int]):
    """Создать заявку и сразу принять её (через сервисы). Возвращает AcceptResult."""
    from apps.procurement.services.orders import OrderItem, accept_order, create_order

    order = create_order(
        store_id=store.id, items=[OrderItem(product_id=pid(c), qty=q) for c, q in items.items()]
    )
    result = accept_order(order_id=order.id)
    assert result.accepted, result.order.reject_reason
    return result


def sell(store: Store, items: dict[str, int]) -> Operation:
    from apps.ledger.services.sales import SaleItem
    from apps.ledger.services.sales import sell as sell_service

    return sell_service(
        store_id=store.id, items=[SaleItem(product_id=pid(c), qty=q) for c, q in items.items()]
    )


def withdraw(store: Store, amount: str) -> Operation:
    from apps.ledger.services.withdrawals import withdraw as withdraw_service

    return withdraw_service(store_id=store.id, amount=Decimal(amount))


def stock_of(store: Store, code: str) -> int:
    return StoreProduct.objects.get(store=store, product__code=code).stock


def cash_of(store: Store) -> Decimal:
    return Store.objects.get(pk=store.pk).cash_balance


def ledger_snapshot(game: Game) -> dict[str, Any]:
    """Всё, что не должно меняться при отклонённой операции: кассы, остатки, журнал, кошелёк."""
    from apps.ledger.models import OwnerWallet

    return {
        "cash": list(
            Store.objects.filter(game=game).order_by("id").values_list("id", "cash_balance")
        ),
        "stock": list(
            StoreProduct.objects.filter(store__game=game)
            .order_by("id")
            .values_list("id", "stock", "avg_cost")
        ),
        "operations": Operation.objects.filter(game=game).count(),
        "lines": OperationLine.objects.filter(operation__game=game).count(),
        "wallet": OwnerWallet.objects.get(game=game).balance,
    }
