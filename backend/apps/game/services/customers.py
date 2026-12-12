"""Генерация покупателей дня — чистые функции без БД (детерминированы от seed).

Модель (согласована с прогнозом спроса в шт./день):
  спрос товара p      = base_demand_p × модификатор_цены_p × модификатор_этапа
  модификатор цены    = (base_sale_price / sale_price) ** PRICE_ELASTICITY, в [MIN, MAX]
  число покупателей   ~ Пуассон(Σ спроса / среднее_число_единиц_в_чеке), среднее = (1 + k) / 2
  чек покупателя      = от 1 до k единиц, каждая выбирается пропорционально спросу товаров
Тогда ожидаемые продажи товара (при достаточном остатке) равны его спросу.

Float здесь допустим: это вероятности и веса, а не деньги. Деньги считаются только в Decimal
при проведении операций.

Детерминизм: random.Random с seed из sha256(seed партии, день, номер точки). Встроенный hash() не
используется — для строк он рандомизирован между запусками интерпретатора (PYTHONHASHSEED).
"""

import hashlib
import math
import random
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from config.settings import game_rules as rules


@dataclass(frozen=True)
class Offer:
    """Товар на полке точки, на который может прийти спрос."""

    product_id: int
    code: str  # для стабильного порядка (не зависит от id в конкретной БД)
    base_demand: Decimal
    base_sale_price: Decimal
    sale_price: Decimal


def day_rng(game_seed: int, day: int, store_number: int) -> random.Random:
    digest = hashlib.sha256(f"{game_seed}:{day}:{store_number}".encode()).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


def price_modifier(base_sale_price: Decimal, sale_price: Decimal) -> float:
    ratio = float(base_sale_price / sale_price)
    value = ratio ** float(rules.PRICE_ELASTICITY)
    return min(max(value, float(rules.PRICE_MODIFIER_MIN)), float(rules.PRICE_MODIFIER_MAX))


def expected_demand(offer: Offer, flow_multiplier: Decimal) -> float:
    """Ожидаемый спрос товара за день, шт."""
    return (
        float(offer.base_demand)
        * price_modifier(offer.base_sale_price, offer.sale_price)
        * float(flow_multiplier)
    )


def poisson(rng: random.Random, lam: float) -> int:
    """Пуассон (алгоритм Кнута) кусками по λ ≤ 30 — без потери точности exp(−λ) при больших λ."""
    if lam <= 0:
        return 0
    total = 0
    remaining = lam
    while remaining > 0:
        chunk = min(remaining, 30.0)
        remaining -= chunk
        limit, k, p = math.exp(-chunk), 0, 1.0
        while True:
            p *= rng.random()
            if p <= limit:
                break
            k += 1
        total += k
    return total


def generate_customers(
    rng: random.Random,
    offers: Sequence[Offer],
    flow_multiplier: Decimal,
    max_items: int = rules.MAX_ITEMS_PER_CUSTOMER,
) -> list[dict[int, int]]:
    """Чеки покупателей дня: список {product_id: желаемое количество}."""
    ordered = sorted(offers, key=lambda o: o.code)
    weights = [expected_demand(o, flow_multiplier) for o in ordered]
    total_demand = sum(weights)
    if total_demand <= 0:
        return []
    mean_items = (1 + max_items) / 2
    count = poisson(rng, total_demand / mean_items)
    product_ids = [o.product_id for o in ordered]
    baskets = []
    for _ in range(count):
        items = rng.randint(1, max_items)
        baskets.append(dict(Counter(rng.choices(product_ids, weights=weights, k=items))))
    return baskets
