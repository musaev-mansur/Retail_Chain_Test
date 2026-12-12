"""Жизненный цикл партии: создание новой (сброс игры).

Новая партия: Game + OwnerWallet + ларёк → CAPITAL_INIT → стартовая заявка, принятая обычным
PURCHASE (+ доставка), triggered_by=SYSTEM. Остатков «из воздуха» нет: reconcile = 0 сразу.
Старая партия получает is_active=False; её данные не удаляются.
"""

from decimal import Decimal

from django.db import transaction

from apps.catalog.models import Product
from apps.catalog.services.catalog import load_products
from apps.common.enums import Stage, TriggeredBy
from apps.common.errors import InsufficientFunds, InvalidInput
from apps.common.money import is_money
from apps.game.models import Game
from apps.game.services.access import get_active_game
from apps.ledger.models import OperationType, OwnerWallet
from apps.ledger.services.journal import post_operation
from apps.procurement.services.orders import OrderItem, accept_order_locked, create_order_locked
from apps.stores.models import Store, StoreKind
from config.settings import game_rules as rules

__all__ = ["create_new_game", "get_active_game"]


def create_new_game(
    *,
    seed: int = rules.DEFAULT_SEED,
    starting_capital: Decimal = rules.STARTING_CAPITAL,
    starting_order: dict[str, int] | None = None,
) -> Game:
    """starting_order: код товара → количество; None — из game_rules, {} — без стартовой заявки."""
    if starting_capital <= 0 or not is_money(starting_capital):
        raise InvalidInput("Стартовый капитал должен быть больше нуля")
    if seed < 0:
        raise InvalidInput("seed не может быть отрицательным")
    order_spec = rules.STARTING_ORDER if starting_order is None else starting_order

    with transaction.atomic():
        products = _starting_products(order_spec)

        # Архивируем текущую партию (блокировка — чтобы не пересечься с действиями в ней).
        for previous in Game.objects.select_for_update().filter(is_active=True):
            previous.is_active = False
            previous.save(update_fields=["is_active"])

        game = Game.objects.create(seed=seed, starting_capital=starting_capital, stage=Stage.KIOSK)
        OwnerWallet.objects.create(game=game)
        params = rules.STAGE_PARAMS[Stage.KIOSK]
        store = Store.objects.create(
            game=game,
            name=rules.STARTING_STORE_NAME,
            kind=StoreKind.KIOSK,
            opened_on_day=game.current_day,
            daily_rent=params.daily_rent,
            daily_salary=params.daily_salary,
        )
        post_operation(
            store=store,
            op_type=OperationType.CAPITAL_INIT,
            amount=starting_capital,
            game_day=game.current_day,
            triggered_by=TriggeredBy.SYSTEM,
            comment="Стартовый капитал",
        )

        if order_spec:
            order = create_order_locked(
                game,
                store,
                [
                    OrderItem(product_id=products[code].id, qty=qty)
                    for code, qty in order_spec.items()
                ],
                triggered_by=TriggeredBy.SYSTEM,
            )
            result = accept_order_locked(game, order, triggered_by=TriggeredBy.SYSTEM)
            if not result.accepted:
                # Исключение откатывает всю транзакцию: партия не создаётся,
                # прежняя остаётся активной.
                raise InsufficientFunds(
                    f"Стартового капитала не хватает на стартовую заявку. {order.reject_reason}",
                    details={"required": str(order.goods_amount + order.delivery_fee)},
                )
        return game


def _starting_products(order_spec: dict[str, int]) -> dict[str, Product]:
    if not Product.objects.exists():
        load_products()  # новая партия на чистой БД работает без отдельного seed
    products = Product.objects.in_bulk(list(order_spec), field_name="code")
    missing = [code for code in order_spec if code not in products]
    if missing:
        raise InvalidInput("В справочнике нет товаров стартовой заявки", details={"codes": missing})
    return products
