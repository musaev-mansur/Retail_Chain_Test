"""Замер производительности игрового цикла (next_day × N дней).

Запуск (из корня репозитория, стек должен быть запущен):

    docker compose exec -T backend python manage.py shell < scripts/benchmark.py

Переменные окружения (через `docker compose exec -e ИМЯ=значение ...`):
    BENCH_MODES  режимы записи журнала через запятую: batch,item (по умолчанию оба)
    BENCH_DAYS   дней в каждом сценарии (по умолчанию 30)

Сценарии:
    А  партия по умолчанию, без дозакупок (товар кончается за 3–4 дня)
    Б  ларёк, каждый день дозакупка до полной вместимости (как будет делать автоправило)
    В  магазин: 15 товаров, полка 250, поток ×2.5, ежедневная дозакупка (этап выставляется
       напрямую — это нагрузочный замер, а не игровой сценарий)

ВНИМАНИЕ: скрипт создаёт новые партии в текущей БД; активная партия уходит в архив
(данные не удаляются). Меряется только время next_day; дозакупки — отдельно.
"""

import os
import time
from contextlib import contextmanager

from django.db import connection
from django.db.models import Sum
from django.test import override_settings

from apps.catalog.models import Product
from apps.common.enums import Stage
from apps.game.models import Game
from apps.game.services.day_cycle import next_day
from apps.game.services.lifecycle import create_new_game
from apps.ledger.models import Operation, OperationType
from apps.procurement.models import OrderStatus, PurchaseOrderLine
from apps.procurement.services.orders import OrderItem, accept_order, create_order
from apps.reports.services.reconcile import reconcile
from apps.stores.models import Store, StoreProduct
from config.settings import game_rules as rules

MODES = [m.strip() for m in os.environ.get("BENCH_MODES", "batch,item").split(",") if m.strip()]
DAYS = int(os.environ.get("BENCH_DAYS", "30"))


@contextmanager
def count_queries():
    counter = {"n": 0}

    def wrapper(execute, sql, params, many, context):
        counter["n"] += 1
        return execute(sql, params, many, context)

    with connection.execute_wrapper(wrapper):
        yield counter


def restock_to_capacity(store: Store) -> None:
    items = []
    for sp in StoreProduct.objects.filter(store=store, is_active=True).order_by("id"):
        transit = (
            PurchaseOrderLine.objects.filter(
                order__store=store, order__status=OrderStatus.CREATED, product=sp.product
            ).aggregate(s=Sum("qty_requested"))["s"]
            or 0
        )
        qty = sp.capacity - sp.stock - transit
        if qty > 0:
            items.append(OrderItem(sp.product_id, qty))
    if items:
        order = create_order(store_id=store.id, items=items)
        accept_order(order_id=order.id)


def scenario_a() -> tuple[Game, bool]:
    return create_new_game(seed=42), False


def scenario_b() -> tuple[Game, bool]:
    return create_new_game(seed=42, starting_capital=rules.STARTING_CAPITAL * 4), True


def scenario_c() -> tuple[Game, bool]:
    game = create_new_game(seed=42, starting_capital=rules.STARTING_CAPITAL * 40)
    Game.objects.filter(pk=game.pk).update(stage=Stage.SHOP)
    store = game.stores.get()
    StoreProduct.objects.filter(store=store).update(capacity=250)
    extra = Product.objects.filter(available_from_stage=Stage.SHOP).order_by("code")[:10]
    order = create_order(store_id=store.id, items=[OrderItem(p.id, 50) for p in extra])
    accept_order(order_id=order.id)
    Store.objects.filter(pk=store.pk).update(daily_rent=rules.STAGE_PARAMS[Stage.SHOP].daily_rent)
    return Game.objects.get(pk=game.pk), True


SCENARIOS = [
    ("А. Партия по умолчанию", scenario_a),
    ("Б. Ларёк + дозакупка", scenario_b),
    ("В. Магазин 15 товаров + дозакупка", scenario_c),
]


def run(label: str, factory, mode: str) -> None:
    with override_settings(LEDGER_BATCH_WRITES=(mode == "batch")):
        game, restock = factory()
        store = game.stores.get()
        ops_before = Operation.objects.filter(game=game).count()
        elapsed, queries, restock_time, days_done = 0.0, 0, 0.0, 0
        for _ in range(DAYS):
            if restock:
                t0 = time.perf_counter()
                restock_to_capacity(store)
                restock_time += time.perf_counter() - t0
            with count_queries() as counter:
                t0 = time.perf_counter()
                summary = next_day()
                elapsed += time.perf_counter() - t0
            queries += counter["n"]
            days_done += 1
            if summary.bankrupt:
                break
        ops = Operation.objects.filter(game=game).count() - ops_before
        checks = Operation.objects.filter(game=game, type=OperationType.SALE).count()
        report = reconcile(game)
    print(
        f"{label:<36} | {mode:<5} | дней {days_done:>2} | операций {ops:>5} (чеков {checks:>5}) | "
        f"next_day {elapsed:6.2f} с | SQL {queries:>6} ({queries / max(checks, 1):4.1f}/чек) | "
        f"дозакупки {restock_time:5.2f} с | расхождений {len(report.discrepancies)}"
    )


print(f"Режимы: {', '.join(MODES)}; дней: {DAYS}")
for label, factory in SCENARIOS:
    for mode in MODES:
        run(label, factory, mode)
