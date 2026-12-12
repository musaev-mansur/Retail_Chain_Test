"""ГЛАВНЫЙ ТЕСТ мини-фазы 3.1: пакетная запись даёт тот же журнал, что и поштучная.

Один seed и одно стартовое состояние; игра идёт 8 дней, дозакупка до вместимости в дни 1 и 6:
много чеков, поставки на непустой склад (пересчёт средней), распродажа, частичные чеки и
упущенный спрос между поставками. Сравнивается КАЖДАЯ
операция и КАЖДАЯ строка: суммы, касса до/после, остаток до/после, unit_cost, а также итоговые
остатки и средняя себестоимость, упущенный спрос.
"""

from contextlib import contextmanager
from decimal import Decimal

import pytest
from django.db import connection
from django.test import override_settings

from apps.game.models import Game
from apps.game.services.day_cycle import next_day
from apps.game.services.lifecycle import create_new_game
from apps.ledger.models import LostSale, Operation
from apps.procurement.services.orders import OrderItem, accept_order, create_order
from apps.reports.services.reconcile import reconcile
from apps.stores.models import StoreProduct

pytestmark = pytest.mark.django_db

DAYS = 8
RESTOCK_DAYS = {1, 6}


@contextmanager
def count_queries():
    counter = {"n": 0}

    def wrapper(execute, sql, params, many, context):
        counter["n"] += 1
        return execute(sql, params, many, context)

    with connection.execute_wrapper(wrapper):
        yield counter


def _restock_to_capacity(store) -> None:
    items = [
        OrderItem(sp.product_id, sp.capacity - sp.stock)
        for sp in StoreProduct.objects.filter(store=store).order_by("id")
        if sp.capacity > sp.stock
    ]
    if items:
        accept_order(order_id=create_order(store_id=store.id, items=items).id)


def _play(batch_writes: bool) -> tuple[Game, int]:
    with override_settings(LEDGER_BATCH_WRITES=batch_writes):
        game = create_new_game(seed=42, starting_capital=Decimal("60000.00"))
        store = game.stores.get()
        day_queries = 0
        for day in range(1, DAYS + 1):
            if day in RESTOCK_DAYS:
                _restock_to_capacity(store)
            with count_queries() as counter:
                summary = next_day()
            day_queries += counter["n"]
            assert not summary.bankrupt
    return game, day_queries


def _journal(game: Game) -> dict:
    operations = [
        (
            op.game_day,
            op.type,
            op.expense_kind,
            op.amount,
            op.cash_before,
            op.cash_after,
            op.triggered_by,
            op.purchase_order_id is not None,
            op.comment.replace(f"#{op.purchase_order_id}", "#N")
            if op.purchase_order_id
            else op.comment,
            [
                (
                    ln.product.code,
                    ln.qty,
                    ln.unit_price,
                    ln.unit_cost,
                    ln.line_amount,
                    ln.stock_before,
                    ln.stock_after,
                )
                for ln in op.lines.all()
            ],
        )
        for op in Operation.objects.filter(game=game)
        .order_by("id")
        .prefetch_related("lines__product")
    ]
    shelf = list(
        StoreProduct.objects.filter(store__game=game)
        .order_by("product__code")
        .values_list("product__code", "stock", "avg_cost")
    )
    lost = list(
        LostSale.objects.filter(store__game=game)
        .order_by("game_day", "product__code")
        .values_list("game_day", "product__code", "qty")
    )
    return {"operations": operations, "shelf": shelf, "lost": lost}


def test_batch_and_item_modes_produce_identical_journal():
    item_game, item_queries = _play(batch_writes=False)
    batch_game, batch_queries = _play(batch_writes=True)

    item, batch = _journal(item_game), _journal(batch_game)

    assert len(item["operations"]) > 150  # сценарий содержательный: сотни чеков
    assert sum(1 for op in item["operations"] if op[1] == "SALE") > 100
    assert item["lost"], "в сценарии должен быть упущенный спрос"
    # поштучное сравнение, чтобы при расхождении было видно первую отличающуюся операцию
    for n, (a, b) in enumerate(zip(item["operations"], batch["operations"], strict=True)):
        assert a == b, f"операция №{n} отличается"
    assert item["shelf"] == batch["shelf"]
    assert item["lost"] == batch["lost"]
    assert reconcile(item_game).ok and reconcile(batch_game).ok
    # и ради чего всё: пакетный режим делает в разы меньше SQL-запросов
    assert batch_queries * 3 < item_queries
