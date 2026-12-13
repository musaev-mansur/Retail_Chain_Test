"""Автоправила: создание, изменение, включение/выключение.

Правила открываются с этапа «Магазин» (require_feature AUTOMATION — при создании и включении).
Конфликты (вариант B): правило на конкретный товар перекрывает правило «все товары»; два активных
правила одного уровня в точке (оба на один товар или оба «на все») — 409 RULE_CONFLICT.
Удаления нет: на правило ссылаются журнал и заявки — его выключают.
"""

from dataclasses import dataclass

from django.db import transaction

from apps.automation.models import AutomationRule, InsufficientFundsPolicy, RuleAction
from apps.catalog.models import Product
from apps.common.errors import EntityNotFound, InvalidInput, ProductNotInStore, RuleConflict
from apps.game.models import Game
from apps.game.services.access import get_store, lock_game_for_action
from apps.game.services.progression import require_feature
from apps.stores.models import Store, StoreProduct

AUTOMATION = "AUTOMATION"


@dataclass(frozen=True)
class RuleParams:
    product_id: int | None
    threshold: int
    action: str
    order_qty: int | None
    cover_days: int | None
    on_insufficient_funds: str
    reserve_days: int | None
    is_active: bool


def create_rule(
    *,
    store_id: int,
    product_id: int | None,
    threshold: int,
    action: str,
    order_qty: int | None = None,
    cover_days: int | None = None,
    on_insufficient_funds: str = InsufficientFundsPolicy.REJECT,
    reserve_days: int | None = None,
    is_active: bool = True,
) -> AutomationRule:
    params = RuleParams(
        product_id,
        threshold,
        action,
        order_qty,
        cover_days,
        on_insufficient_funds,
        reserve_days,
        is_active,
    )
    with transaction.atomic():
        game = lock_game_for_action()
        require_feature(game, AUTOMATION)
        store = get_store(game, store_id, for_update=True)
        _validate(game, store, params)
        return AutomationRule.objects.create(
            store=store,
            product_id=params.product_id,
            threshold=params.threshold,
            action=params.action,
            order_qty=params.order_qty,
            cover_days=params.cover_days,
            on_insufficient_funds=params.on_insufficient_funds,
            reserve_days=params.reserve_days,
            is_active=params.is_active,
        )


def update_rule(*, rule_id: int, **changes) -> AutomationRule:
    """Частичное изменение (в т.ч. is_active). Включение проверяет этап и конфликт."""
    allowed = set(RuleParams.__dataclass_fields__)
    unknown = set(changes) - allowed
    if unknown:
        raise InvalidInput("Неизвестные поля правила", details={"fields": sorted(unknown)})
    with transaction.atomic():
        game = lock_game_for_action()
        rule = (
            AutomationRule.objects.select_for_update()
            .select_related("store")
            .filter(pk=rule_id, store__game=game)
            .first()
        )
        if rule is None:
            raise EntityNotFound(f"Правило #{rule_id} не найдено", details={"rule_id": rule_id})
        params = RuleParams(
            product_id=changes.get("product_id", rule.product_id),
            threshold=changes.get("threshold", rule.threshold),
            action=changes.get("action", rule.action),
            order_qty=changes.get("order_qty", rule.order_qty),
            cover_days=changes.get("cover_days", rule.cover_days),
            on_insufficient_funds=changes.get("on_insufficient_funds", rule.on_insufficient_funds),
            reserve_days=changes.get("reserve_days", rule.reserve_days),
            is_active=changes.get("is_active", rule.is_active),
        )
        # Смена действия: лишний параметр прошлого действия сбрасываем, а не требуем от клиента.
        if params.action == RuleAction.FIXED_QTY and "cover_days" not in changes:
            params = _replace(params, cover_days=None)
        if params.action == RuleAction.UP_TO_COVER and "order_qty" not in changes:
            params = _replace(params, order_qty=None)
        if params.is_active:
            require_feature(game, AUTOMATION)  # включать и править активные — только с «Магазина»
        _validate(game, rule.store, params, exclude_rule_id=rule.id)
        for field, value in params.__dict__.items():
            setattr(rule, field, value)
        rule.save()
        return rule


def _replace(params: RuleParams, **fields) -> RuleParams:
    return RuleParams(**{**params.__dict__, **fields})


def _validate(
    game: Game, store: Store, params: RuleParams, *, exclude_rule_id: int | None = None
) -> None:
    if params.threshold < 1:
        raise InvalidInput(
            "Порог — не меньше 1 шт.: правило срабатывает, когда остаток ниже порога"
        )
    if params.action not in RuleAction.values:
        raise InvalidInput("Неизвестное действие правила", details={"action": params.action})
    if params.on_insufficient_funds not in InsufficientFundsPolicy.values:
        raise InvalidInput("Неизвестная политика при нехватке денег")
    if params.action == RuleAction.FIXED_QTY:
        if not params.order_qty or params.order_qty < 1:
            raise InvalidInput("Для «Заказать N шт.» укажите количество от 1")
        if params.cover_days is not None:
            raise InvalidInput("Для «Заказать N шт.» не задаётся число дней запаса")
    else:
        if not params.cover_days or params.cover_days < 1:
            raise InvalidInput("Для «Довести запас» укажите число дней от 1")
        if params.order_qty is not None:
            raise InvalidInput("Для «Довести запас» количество не задаётся — оно считается")
    if params.reserve_days is not None and params.reserve_days < 1:
        raise InvalidInput("Резерв — на 1 день расходов и больше (или без резерва)")

    if params.product_id is not None:
        product = Product.objects.filter(pk=params.product_id).first()
        if product is None:
            raise EntityNotFound("Товар не найден", details={"product_id": params.product_id})
        if not StoreProduct.objects.filter(store=store, product=product, is_active=True).exists():
            raise ProductNotInStore(
                f"«{product.name}» нет в ассортименте точки «{store.name}» — "
                "сначала добавьте товар",
                details={"product_id": product.id},
            )

    if params.is_active:
        same_level = AutomationRule.objects.filter(
            store=store, is_active=True, product_id=params.product_id
        )
        if exclude_rule_id is not None:
            same_level = same_level.exclude(pk=exclude_rule_id)
        conflict = same_level.first()
        if conflict is not None:
            target = "все товары" if params.product_id is None else "этот товар"
            raise RuleConflict(
                f"На {target} уже действует правило #{conflict.id}. Выключите его или измените, "
                "чтобы не было двух правил одного уровня.",
                details={"conflicting_rule_id": conflict.id},
            )


def covering_rules(store_products) -> dict[int, int]:
    """{store_product.id: id правила, которое реально действует на товар} — с учётом перекрытия:
    правило на товар важнее правила «все товары». Для иконки «под правилом» в таблице товаров."""
    store_ids = {sp.store_id for sp in store_products}
    active = AutomationRule.objects.filter(store_id__in=store_ids, is_active=True)
    specific = {(r.store_id, r.product_id): r.id for r in active if r.product_id is not None}
    general = {r.store_id: r.id for r in active if r.product_id is None}
    result = {}
    for sp in store_products:
        rule_id = specific.get((sp.store_id, sp.product_id)) or general.get(sp.store_id)
        if rule_id is not None and sp.is_active:
            result[sp.id] = rule_id
    return result
