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


# --- Демо: партия на этапе «Сеть» -------------------------------------------------------------

DEMO_SEED = 42
DEMO_MAX_DAYS = 120
_DEMO_RULE = {
    "threshold": 30,
    "action": "UP_TO_COVER",
    "cover_days": 4,
    "on_insufficient_funds": "PARTIAL",
    "reserve_days": 2,
}


def create_demo_chain_game(*, seed: int = DEMO_SEED) -> Game:
    """Новая партия, которую бот доводит до сети через обычные сервисы игры.

    Бот: в ларьке — ежедневная дозакупка (запас на 3 дня спроса в пределах денег); при выполненных
    условиях — расширение, затем ассортимент магазина и одно автоправило «все товары»; на этапе
    «Сеть» — открытие второй точки с тем же правилом и ещё один день. Все действия — обычные
    операции журнала, сверка сходится.
    """
    from apps.automation.services.rules import create_rule
    from apps.game.services.day_cycle import next_day
    from apps.game.services.progression import evaluate_progression, open_store, upgrade_stage

    game = create_new_game(seed=seed)
    store = game.stores.get()
    for _ in range(DEMO_MAX_DAYS):
        game.refresh_from_db()
        if game.stage == Stage.CHAIN:
            break
        if evaluate_progression(game).all_met:
            upgrade_stage()
            game.refresh_from_db()
            if game.stage == Stage.SHOP:
                _demo_fill_assortment(game, store)
                create_rule(store_id=store.id, product_id=None, **_DEMO_RULE)
                _demo_restock(game, store)
            continue
        if game.stage == Stage.KIOSK:
            _demo_restock(game, store)
        if next_day().bankrupt:
            raise InvalidInput("Демо не дошло до сети: банкротство")
    else:
        raise InvalidInput(f"Демо не дошло до сети за {DEMO_MAX_DAYS} дней")

    second = open_store(source_store_id=store.id).store
    _demo_fill_assortment(game, second)
    create_rule(store_id=second.id, product_id=None, **_DEMO_RULE)
    next_day()  # вечером правило новой точки заказывает товар, утром он на полках
    return Game.objects.get(pk=game.pk)


def _demo_value(product: Product) -> Decimal:
    return (product.base_sale_price - product.purchase_price) * product.base_demand


def _demo_fill_assortment(game: Game, store: Store) -> None:
    from apps.game.services.access import is_stage_reached
    from apps.stores.models import StoreProduct
    from apps.stores.services.assortment import add_product

    limit = rules.STAGE_PARAMS[game.stage].max_products
    have = set(
        StoreProduct.objects.filter(store=store, is_active=True).values_list(
            "product_id", flat=True
        )
    )
    candidates = sorted(
        (
            p
            for p in Product.objects.exclude(id__in=have)
            if is_stage_reached(game, p.available_from_stage)
        ),
        key=_demo_value,
        reverse=True,
    )
    for product in candidates[: max(0, limit - len(have))]:
        add_product(store_id=store.id, product_id=product.id)


def _demo_restock(game: Game, store: Store) -> None:
    import math

    from apps.forecasting.services.demand import expected_demand
    from apps.procurement.services.orders import accept_order, create_order
    from apps.stores.models import StoreProduct

    store.refresh_from_db()
    budget = store.cash_balance - (store.daily_rent + store.daily_salary) * 2 - rules.DELIVERY_FEE
    items = []
    shelf = StoreProduct.objects.filter(store=store, is_active=True).select_related("product")
    for sp in sorted(shelf, key=lambda sp: _demo_value(sp.product), reverse=True):
        target = min(sp.capacity, math.ceil(expected_demand(sp, game) * 3))
        qty = min(target - sp.stock, int(budget // sp.product.purchase_price)) if budget > 0 else 0
        if qty > 0:
            items.append(OrderItem(sp.product_id, qty))
            budget -= qty * sp.product.purchase_price
    if items:
        accept_order(order_id=create_order(store_id=store.id, items=items).id)
