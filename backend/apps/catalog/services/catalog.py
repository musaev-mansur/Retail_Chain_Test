"""Загрузка справочника товаров из JSON-фикстуры (идемпотентно, upsert по code)."""

import json
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from django.db import transaction

from apps.catalog.models import Product
from apps.common.enums import Stage

PRODUCTS_FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "products.json"

_MONEY_FIELDS = ("purchase_price", "base_sale_price", "base_demand")


@dataclass(frozen=True)
class LoadResult:
    created: int
    updated: int


def load_products(path: Path = PRODUCTS_FIXTURE) -> LoadResult:
    """Создаёт новые товары и обновляет существующие по code. Ничего не удаляет.

    Числа в фикстуре — строки, чтобы Decimal был точным (без float).
    """
    items = json.loads(path.read_text(encoding="utf-8"))
    created = updated = 0
    with transaction.atomic():
        for item in items:
            stage = item["available_from_stage"]
            if stage not in Stage.values:
                raise ValueError(f"Товар {item['code']}: неизвестный этап {stage!r}")
            defaults = {
                "name": item["name"],
                "category": item["category"],
                "available_from_stage": stage,
                **{field: Decimal(item[field]) for field in _MONEY_FIELDS},
            }
            _, is_new = Product.objects.update_or_create(code=item["code"], defaults=defaults)
            if is_new:
                created += 1
            else:
                updated += 1
    return LoadResult(created=created, updated=updated)
