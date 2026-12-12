"""Продажа: по текущей sale_price, себестоимость = avg_cost. Многопозиционная продажа атомарна."""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from django.db import transaction

from apps.common.enums import TriggeredBy
from apps.common.errors import InsufficientStock, InvalidInput, ProductNotInStore
from apps.common.money import to_money
from apps.game.services.access import get_store, lock_game_for_action
from apps.ledger.models import Operation, OperationType
from apps.ledger.services.journal import LineSpec, post_operation
from apps.stores.models import StoreProduct


@dataclass(frozen=True)
class SaleItem:
    product_id: int
    qty: int


def sell(
    *,
    store_id: int,
    items: Sequence[SaleItem],
    triggered_by: str = TriggeredBy.MANUAL,
    batch_id: uuid.UUID | None = None,
    comment: str = "",
) -> Operation:
    _validate_items(items)
    with transaction.atomic():
        game = lock_game_for_action()
        store = get_store(game, store_id, for_update=True)
        # Блокируем строки до чтения цены и остатка (тот же порядок, что в post_operation).
        store_products = {
            sp.product_id: sp
            for sp in StoreProduct.objects.select_for_update()
            .select_related("product")
            .filter(store=store, product_id__in=[i.product_id for i in items])
            .order_by("id")
        }

        missing = [i.product_id for i in items if i.product_id not in store_products]
        if missing:
            raise ProductNotInStore(
                f"Товара нет в ассортименте точки «{store.name}»",
                details={"product_ids": missing},
            )

        # Все нехватки сразу — одним сообщением; продажа отклоняется целиком.
        shortages = [
            {
                "product_id": i.product_id,
                "product_name": store_products[i.product_id].product.name,
                "required": i.qty,
                "available": store_products[i.product_id].stock,
            }
            for i in items
            if store_products[i.product_id].stock < i.qty
        ]
        if shortages:
            text = "; ".join(
                f"«{s['product_name']}»: нужно {s['required']}, есть {s['available']}"
                for s in shortages
            )
            raise InsufficientStock(
                f"Недостаточно товара: {text}. Продажа не проведена.",
                details={"shortages": shortages},
            )

        lines = [
            LineSpec(
                product_id=i.product_id,
                qty=-i.qty,
                unit_price=store_products[i.product_id].sale_price,
            )
            for i in items
        ]
        amount = to_money(sum((-ln.qty * ln.unit_price for ln in lines), Decimal("0")))
        return post_operation(
            store=store,
            op_type=OperationType.SALE,
            amount=amount,
            game_day=game.current_day,
            triggered_by=triggered_by,
            lines=lines,
            batch_id=batch_id,
            comment=comment,
        )


def _validate_items(items: Sequence[SaleItem]) -> None:
    if not items:
        raise InvalidInput("Выберите хотя бы один товар")
    if any(item.qty <= 0 for item in items):
        raise InvalidInput("Количество должно быть больше нуля")
    ids = [item.product_id for item in items]
    if len(ids) != len(set(ids)):
        raise InvalidInput("Товар повторяется в продаже")
