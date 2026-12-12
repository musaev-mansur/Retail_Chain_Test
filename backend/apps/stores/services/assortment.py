"""Ассортимент точки: цена продажи и вывод товара из ассортимента (денег и остатков не касается)."""

from decimal import Decimal

from django.db import transaction

from apps.common.errors import EntityNotFound, InvalidInput, StockNotEmpty
from apps.common.money import is_money
from apps.game.services.access import lock_game_for_action
from apps.stores.models import StoreProduct


def update_store_product(
    *, store_product_id: int, sale_price: Decimal | None = None, is_active: bool | None = None
) -> StoreProduct:
    if sale_price is not None and (sale_price <= 0 or not is_money(sale_price)):
        raise InvalidInput(
            "Цена продажи должна быть больше нуля, не больше двух знаков после запятой",
            details={"sale_price": str(sale_price)},
        )
    with transaction.atomic():
        game = lock_game_for_action()
        sp = (
            StoreProduct.objects.select_for_update()
            .select_related("product", "store")
            .filter(pk=store_product_id, store__game=game)
            .first()
        )
        if sp is None:
            raise EntityNotFound("Товар точки не найден", details={"id": store_product_id})

        fields = []
        if sale_price is not None:
            sp.sale_price = sale_price
            fields.append("sale_price")
        if is_active is not None and is_active != sp.is_active:
            if not is_active and sp.stock > 0:
                raise StockNotEmpty(
                    f"«{sp.product.name}»: на складе {sp.stock} шт. Сначала распродайте остаток.",
                    details={"stock": sp.stock},
                )
            sp.is_active = is_active
            fields.append("is_active")
        if fields:
            sp.save(update_fields=fields)
        return sp
