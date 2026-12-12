"""Заявки поставщику.

Вместимость (вариант C): проверяется при СОЗДАНИИ с учётом остатка и заявок в пути
(stock + in_transit + qty ≤ capacity); при приёмке — страховка:
не влезает → REJECTED/CAPACITY_EXCEEDED.

Деньги проверяются при ПРИЁМКЕ (товар + доставка). Не хватает → заявка REJECTED с причиной;
статус коммитится, касса/остатки/журнал не меняются. Поэтому accept_order не бросает исключение
при отклонении, а возвращает AcceptResult(accepted=False) — иначе откатился бы и статус.
"""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum

from apps.catalog.models import Product
from apps.common.enums import Stage, TriggeredBy
from apps.common.errors import (
    CapacityExceeded,
    EntityNotFound,
    InvalidInput,
    OrderNotPending,
    ProductLimitReached,
    ProductNotAvailable,
)
from apps.common.money import format_rub, to_money
from apps.game.models import Game
from apps.game.services.access import get_store, is_stage_reached, lock_game_for_action
from apps.ledger.models import ExpenseKind, Operation, OperationType
from apps.ledger.services.journal import LineSpec, post_operation
from apps.procurement.models import OrderStatus, PurchaseOrder, PurchaseOrderLine
from apps.stores.models import Store, StoreProduct
from config.settings import game_rules as rules


@dataclass(frozen=True)
class OrderItem:
    product_id: int
    qty: int


@dataclass(frozen=True)
class AcceptResult:
    order: PurchaseOrder
    accepted: bool
    operations: list[Operation] = field(default_factory=list)


# --- Создание -------------------------------------------------------------------------------


def create_order(
    *, store_id: int, items: Sequence[OrderItem], triggered_by: str = TriggeredBy.MANUAL
) -> PurchaseOrder:
    with transaction.atomic():
        game = lock_game_for_action()
        store = get_store(game, store_id, for_update=True)
        return create_order_locked(game, store, items, triggered_by=triggered_by)


def create_order_locked(
    game: Game,
    store: Store,
    items: Sequence[OrderItem],
    *,
    triggered_by: str,
    rule=None,
) -> PurchaseOrder:
    """Вызывающий держит блокировки game и store."""
    _validate_items(items)
    products = Product.objects.in_bulk([item.product_id for item in items])
    missing = [item.product_id for item in items if item.product_id not in products]
    if missing:
        raise EntityNotFound("Товар не найден в справочнике", details={"product_ids": missing})

    for item in items:
        product = products[item.product_id]
        if not is_stage_reached(game, product.available_from_stage):
            required_stage = Stage(product.available_from_stage).label
            raise ProductNotAvailable(
                f"«{product.name}» доступен с этапа «{required_stage}»",
                details={"product_id": product.id, "stage": product.available_from_stage},
            )

    store_products = _ensure_in_assortment(game, store, [products[i.product_id] for i in items])
    in_transit = _in_transit_qty(store, [item.product_id for item in items])
    for item in items:
        sp = store_products[item.product_id]
        free = sp.capacity - sp.stock - in_transit.get(item.product_id, 0)
        if item.qty > free:
            raise CapacityExceeded(
                f"«{sp.product.name}»: влезет максимум {max(free, 0)} шт. "
                f"(вместимость {sp.capacity}, на складе {sp.stock}, "
                f"в пути {in_transit.get(item.product_id, 0)})",
                details={
                    "product_id": item.product_id,
                    "capacity": sp.capacity,
                    "stock": sp.stock,
                    "in_transit": in_transit.get(item.product_id, 0),
                    "max_qty": max(free, 0),
                },
            )

    goods_amount = to_money(
        sum((products[i.product_id].purchase_price * i.qty for i in items), Decimal("0"))
    )
    order = PurchaseOrder.objects.create(
        store=store,
        triggered_by=triggered_by,
        rule=rule,
        created_day=game.current_day,
        delivery_day=game.current_day + rules.DELIVERY_LEAD_DAYS,
        goods_amount=goods_amount,
        delivery_fee=rules.DELIVERY_FEE,
    )
    PurchaseOrderLine.objects.bulk_create(
        PurchaseOrderLine(
            order=order,
            product_id=item.product_id,
            qty_requested=item.qty,
            unit_price=products[item.product_id].purchase_price,
        )
        for item in items
    )
    return order


def _validate_items(items: Sequence[OrderItem]) -> None:
    if not items:
        raise InvalidInput("Заявка должна содержать хотя бы одну позицию")
    if any(item.qty <= 0 for item in items):
        raise InvalidInput("Количество в заявке должно быть больше нуля")
    ids = [item.product_id for item in items]
    if len(ids) != len(set(ids)):
        raise InvalidInput("Товар повторяется в заявке")


def _ensure_in_assortment(
    game: Game, store: Store, products: list[Product]
) -> dict[int, StoreProduct]:
    """Добавляет новые товары в ассортимент (остаток 0) с учётом лимита этапа.

    Слот занимают только активные товары: is_active=False освобождает место.
    Заказ неактивного товара возвращает его в ассортимент (снова занимает слот).
    """
    params = rules.STAGE_PARAMS[game.stage]
    existing = {
        sp.product_id: sp
        for sp in StoreProduct.objects.select_for_update()
        .select_related("product")
        .filter(store=store, product__in=products)
        .order_by("id")
    }
    to_add = [p for p in products if p.id not in existing]
    to_reactivate = [sp for sp in existing.values() if not sp.is_active]

    active_count = StoreProduct.objects.filter(store=store, is_active=True).count()
    needed = len(to_add) + len(to_reactivate)
    if active_count + needed > params.max_products:
        raise ProductLimitReached(
            f"Лимит ассортимента этапа «{Stage(game.stage).label}»: {params.max_products} товаров "
            f"(сейчас {active_count}). Выведите товар с нулевым остатком из ассортимента "
            "или перейдите на следующий этап.",
            details={"limit": params.max_products, "active": active_count, "requested_new": needed},
        )

    for sp in to_reactivate:
        sp.is_active = True
        sp.save(update_fields=["is_active"])
    for product in to_add:
        existing[product.id] = StoreProduct.objects.create(
            store=store,
            product=product,
            sale_price=product.base_sale_price,
            capacity=params.capacity_per_product,
        )
    return existing


def _in_transit_qty(store: Store, product_ids: list[int]) -> dict[int, int]:
    rows = (
        PurchaseOrderLine.objects.filter(
            order__store=store, order__status=OrderStatus.CREATED, product_id__in=product_ids
        )
        .values("product_id")
        .annotate(total=Sum("qty_requested"))
    )
    return {row["product_id"]: row["total"] for row in rows}


# --- Приёмка --------------------------------------------------------------------------------


def accept_order(*, order_id: int, triggered_by: str = TriggeredBy.MANUAL) -> AcceptResult:
    with transaction.atomic():
        game = lock_game_for_action()
        order = (
            PurchaseOrder.objects.select_for_update().filter(pk=order_id, store__game=game).first()
        )
        if order is None:
            raise EntityNotFound(f"Заявка #{order_id} не найдена", details={"order_id": order_id})
        return accept_order_locked(game, order, triggered_by=triggered_by)


def accept_order_locked(
    game: Game,
    order: PurchaseOrder,
    *,
    triggered_by: str,
    batch_id: uuid.UUID | None = None,
) -> AcceptResult:
    """Вызывающий держит блокировки game и order."""
    if order.status != OrderStatus.CREATED:
        raise OrderNotPending(
            f"Заявка #{order.id} уже обработана: {order.get_status_display().lower()}",
            details={"order_id": order.id, "status": order.status},
        )

    store = Store.objects.select_for_update().get(pk=order.store_id)
    lines = list(order.lines.select_related("product").order_by("id"))
    total = order.goods_amount + order.delivery_fee

    if store.cash_balance < total:
        return _reject(
            game,
            order,
            code="INSUFFICIENT_FUNDS",
            reason=(
                f"Недостаточно средств: нужно {format_rub(total)}, "
                f"есть {format_rub(store.cash_balance)}"
            ),
        )

    stocks = {
        sp.product_id: sp
        for sp in StoreProduct.objects.filter(
            store=store, product_id__in=[line.product_id for line in lines]
        )
    }
    for line in lines:
        sp = stocks[line.product_id]
        if sp.stock + line.qty_requested > sp.capacity:
            return _reject(
                game,
                order,
                code="CAPACITY_EXCEEDED",
                reason=(
                    f"«{line.product.name}» не помещается: вместимость {sp.capacity}, "
                    f"на складе {sp.stock}, в заявке {line.qty_requested}"
                ),
            )

    op_triggered_by = TriggeredBy.RULE if order.rule_id else triggered_by
    common = {
        "store": store,
        "game_day": game.current_day,
        "triggered_by": op_triggered_by,
        "rule": order.rule if order.rule_id else None,
        "purchase_order": order,
        "batch_id": batch_id,
    }
    operations = [
        post_operation(
            op_type=OperationType.PURCHASE,
            amount=-order.goods_amount,
            lines=[
                LineSpec(product_id=ln.product_id, qty=ln.qty_requested, unit_price=ln.unit_price)
                for ln in lines
            ],
            comment=f"Приёмка заявки #{order.id}",
            **common,
        )
    ]
    if order.delivery_fee > 0:
        operations.append(
            post_operation(
                op_type=OperationType.EXPENSE,
                expense_kind=ExpenseKind.DELIVERY,
                amount=-order.delivery_fee,
                comment=f"Доставка по заявке #{order.id}",
                **common,
            )
        )

    for line in lines:
        line.qty_delivered = line.qty_requested
    PurchaseOrderLine.objects.bulk_update(lines, ["qty_delivered"])
    order.status = OrderStatus.DELIVERED
    order.processed_day = game.current_day
    order.save(update_fields=["status", "processed_day", "updated_at"])
    return AcceptResult(order=order, accepted=True, operations=operations)


def _reject(game: Game, order: PurchaseOrder, *, code: str, reason: str) -> AcceptResult:
    order.status = OrderStatus.REJECTED
    order.processed_day = game.current_day
    order.reject_code = code
    order.reject_reason = reason
    order.save(
        update_fields=["status", "processed_day", "reject_code", "reject_reason", "updated_at"]
    )
    return AcceptResult(order=order, accepted=False)
