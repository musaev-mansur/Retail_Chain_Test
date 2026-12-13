"""Магазин, 30 дней симуляции: с автоправилом упущенного спроса заметно меньше; сверка = 0."""

from decimal import Decimal

import pytest
from django.db.models import Sum

from apps.automation.services.rules import create_rule
from apps.game.models import Game
from apps.game.services.day_cycle import next_day, simulate
from apps.game.services.lifecycle import create_new_game
from apps.game.services.progression import upgrade_stage
from apps.ledger.models import LostSale
from conftest import restock

pytestmark = pytest.mark.django_db

PRODUCTS = [
    "water",
    "soda",
    "chocolate-bar",
    "chips",
    "gum",
    "bread",
    "milk",
    "eggs",
    "cookies",
    "yogurt",
]


def _shop_with_stock():
    game = create_new_game(seed=7, starting_capital=Decimal("200000.00"), starting_order={})
    for _ in range(7):
        next_day()
    upgrade_stage()
    store = game.stores.get()
    restock(store, dict.fromkeys(PRODUCTS, 100))
    return game, store


def _lost_after_30_days(with_rule: bool) -> tuple[int, object]:
    game, store = _shop_with_stock()
    if with_rule:
        create_rule(
            store_id=store.id,
            product_id=None,  # одно правило на все товары — одна доставка в день
            threshold=30,
            action="UP_TO_COVER",
            cover_days=4,
            on_insufficient_funds="PARTIAL",
            reserve_days=2,
        )
    start_day = Game.objects.get(pk=game.pk).current_day
    result = simulate(days=30)
    assert not result.bankrupt
    lost = (
        LostSale.objects.filter(store=store, game_day__gte=start_day).aggregate(s=Sum("qty"))["s"]
        or 0
    )
    return lost, result


def test_rules_reduce_lost_demand_and_reconcile():
    lost_without, result_without = _lost_after_30_days(with_rule=False)
    lost_with, result_with = _lost_after_30_days(with_rule=True)

    print(
        f"\nупущено без правил: {lost_without} шт., с правилом: {lost_with} шт.; выручка "
        f"{result_without.revenue} → {result_with.revenue}; операций "
        f"{result_without.operations_count} → {result_with.operations_count}"
    )
    assert lost_with < lost_without * 0.5, (lost_with, lost_without)
    assert result_with.revenue > result_without.revenue
    assert result_without.reconcile.ok
    assert result_with.reconcile.ok
