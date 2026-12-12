"""Ассортимент точки: лимит товаров этапа, доступность товаров по этапу, цена продажи.

Денег и остатков не касается: новый товар появляется с остатком 0,
товар на полке — только поставкой.
Слот в лимите этапа занимают только активные товары: is_active=False (при нулевом остатке)
освобождает место, повторное добавление или заказ — возвращает товар в ассортимент.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from django.db import transaction

from apps.catalog.models import Product
from apps.common.enums import Stage
from apps.common.errors import (
    AlreadyInAssortment,
    EntityNotFound,
    InvalidInput,
    ProductLimitReached,
    ProductNotAvailable,
    StockNotEmpty,
)
from apps.common.money import is_money
from apps.game.models import Game
from apps.game.services.access import get_store, is_stage_reached, lock_game_for_action
from apps.stores.models import Store, StoreProduct
from config.settings import game_rules as rules


def ensure_in_assortment(
    game: Game, store: Store, products: Sequence[Product]
) -> dict[int, StoreProduct]:
    """Гарантирует, что товары есть в ассортименте точки (новые — с остатком 0).

    Проверяет доступность товара на этапе и лимит ассортимента. Вызывающий держит блокировки
    game и store. Возвращает {product_id: StoreProduct} (заблокированные строки).
    """
    for product in products:
        if not is_stage_reached(game, product.available_from_stage):
            stage_label = Stage(product.available_from_stage).label
            raise ProductNotAvailable(
                f"«{product.name}» откроется на этапе «{stage_label}»",
                details={"product_id": product.id, "stage": product.available_from_stage},
            )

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


def add_product(*, store_id: int, product_id: int) -> StoreProduct:
    """Добавить товар в ассортимент (остаток 0, цена — базовая). Товар на полке — заказом."""
    with transaction.atomic():
        game = lock_game_for_action()
        store = get_store(game, store_id, for_update=True)
        product = Product.objects.filter(pk=product_id).first()
        if product is None:
            raise EntityNotFound(
                "Товар не найден в справочнике", details={"product_id": product_id}
            )
        current = StoreProduct.objects.filter(store=store, product=product, is_active=True).first()
        if current is not None:
            raise AlreadyInAssortment(
                f"«{product.name}» уже в ассортименте точки «{store.name}»",
                details={"store_product_id": current.id},
            )
        return ensure_in_assortment(game, store, [product])[product.id]


@dataclass(frozen=True)
class AssortmentOption:
    product: Product
    status: str  # IN_ASSORTMENT | AVAILABLE | LOCKED
    available_from_stage: str
    store_product_id: int | None


@dataclass(frozen=True)
class AssortmentOptions:
    store_id: int
    stage: str
    slots_limit: int
    slots_used: int
    options: list[AssortmentOption]

    @property
    def slots_free(self) -> int:
        return max(0, self.slots_limit - self.slots_used)


def assortment_options(*, store_id: int, game: Game) -> AssortmentOptions:
    """Весь справочник со статусом для точки: в ассортименте / можно добавить / откроется позже."""
    store = get_store(game, store_id)
    active = {
        sp.product_id: sp.id
        for sp in StoreProduct.objects.filter(store=store, is_active=True).only("id", "product_id")
    }
    options = []
    for product in Product.objects.order_by("category", "name"):
        if product.id in active:
            status = "IN_ASSORTMENT"
        elif is_stage_reached(game, product.available_from_stage):
            status = "AVAILABLE"
        else:
            status = "LOCKED"
        options.append(
            AssortmentOption(product, status, product.available_from_stage, active.get(product.id))
        )
    return AssortmentOptions(
        store_id=store.id,
        stage=game.stage,
        slots_limit=rules.STAGE_PARAMS[game.stage].max_products,
        slots_used=len(active),
        options=options,
    )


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
