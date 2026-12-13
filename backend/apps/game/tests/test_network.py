"""Сеть: открытие точки (плата + стартовые деньги без денег «из воздуха»), симуляция двух точек."""

from decimal import Decimal

import pytest

from apps.catalog.models import Product
from apps.common.enums import Stage
from apps.common.errors import FeatureLocked, InsufficientFunds
from apps.game.models import Game
from apps.game.services.day_cycle import simulate
from apps.game.services.lifecycle import create_demo_chain_game
from apps.game.services.progression import open_store, upgrade_stage
from apps.game.tests.test_progression import _restock_for_days, advance, rich_game
from apps.ledger.models import Operation, OperationType
from apps.reports.services.reconcile import reconcile
from apps.reports.services.summary import build_summary
from apps.stores.models import Store, StoreKind, StoreProduct
from apps.stores.services.assortment import add_product
from config.settings import game_rules as rules
from conftest import cash_of, ledger_snapshot, restock, withdraw

pytestmark = pytest.mark.django_db

FEE = rules.CHAIN_UPGRADE.new_store_fee
CAPITAL = rules.CHAIN_UPGRADE.new_store_working_capital


@pytest.fixture
def chain_store():
    """Точка на этапе «Сеть», дошедшая туда честным путём (как в test_progression)."""
    _game, store = rich_game("400000.00")
    advance(rules.SHOP_UPGRADE.min_days)
    upgrade_stage()  # → SHOP
    for product in Product.objects.filter(available_from_stage__in=[Stage.KIOSK, Stage.SHOP])[:15]:
        add_product(store_id=store.id, product_id=product.id)
    for _ in range(rules.CHAIN_UPGRADE.profit_window_days):
        _restock_for_days(store)
        advance(1)
    upgrade_stage()  # → CHAIN
    return Store.objects.get(pk=store.pk)


def total_cash(game_id: int) -> Decimal:
    return sum(Store.objects.filter(game_id=game_id).values_list("cash_balance", flat=True))


def test_open_store_money_reconciles(chain_store):
    game = Game.objects.get(pk=chain_store.game_id)
    cash_before = cash_of(chain_store)
    total_before = total_cash(game.id)
    summary_before = build_summary(game)

    result = open_store(source_store_id=chain_store.id)

    new = result.store
    assert (new.kind, new.name) == (StoreKind.SHOP, "Магазин №2")
    assert not StoreProduct.objects.filter(store=new).exists()  # пустые полки
    assert cash_of(chain_store) == cash_before - FEE - CAPITAL
    assert cash_of(new) == CAPITAL
    assert total_cash(game.id) == total_before - FEE  # деньги не появились из воздуха

    upgrade, out, in_ = result.operations
    assert (upgrade.type, upgrade.amount, upgrade.store_id) == (
        OperationType.UPGRADE,
        -FEE,
        chain_store.id,
    )
    assert (out.type, out.amount, out.store_id) == (
        OperationType.CASH_TRANSFER_OUT,
        -CAPITAL,
        chain_store.id,
    )
    assert (in_.type, in_.amount, in_.store_id) == (OperationType.CASH_TRANSFER_IN, CAPITAL, new.id)
    assert out.transfer_group == in_.transfer_group is not None

    summary_after = build_summary(game)  # перевод — не доход и не расход, плата — инвестиция
    assert summary_after.result == summary_before.result
    assert summary_after.investments == summary_before.investments + FEE
    assert reconcile(game).ok


def test_open_store_locked_before_chain(kiosk):
    with pytest.raises(FeatureLocked):
        open_store(source_store_id=kiosk.id)


def test_open_store_without_money_changes_nothing(chain_store):
    game = Game.objects.get(pk=chain_store.game_id)
    withdraw(chain_store, str(cash_of(chain_store) - FEE))  # останется только плата, без стартовых
    before = ledger_snapshot(game)

    with pytest.raises(InsufficientFunds):
        open_store(source_store_id=chain_store.id)

    assert ledger_snapshot(game) == before
    assert Store.objects.filter(game=game).count() == 1


def test_simulate_with_two_stores_reconciles(chain_store):
    new = open_store(source_store_id=chain_store.id).store
    restock(new, {"water": 50, "bread": 50})

    result = simulate(days=5)

    assert not result.bankrupt
    assert result.reconcile.ok
    for store in (chain_store, new):  # обе точки торгуют и платят аренду каждый день
        ops = Operation.objects.filter(store=store, batch_id=result.batch_id)
        assert ops.filter(type=OperationType.SALE).exists()
        assert ops.filter(expense_kind="RENT").count() == 5


def test_api_open_store_and_network_info(api_client, chain_store):
    network = api_client.get("/api/game/").json()["network"]
    assert (network["available"], network["stores_count"]) == (True, 1)

    response = api_client.post("/api/stores/open/", {"source_store": chain_store.id}, format="json")

    assert response.status_code == 201, response.json()
    assert response.json()["store"]["name"] == "Магазин №2"
    assert api_client.get("/api/game/").json()["network"]["stores_count"] == 2
    assert api_client.get("/api/reconcile/").json()["ok"] is True


def test_demo_reaches_chain_with_two_stores():
    game = create_demo_chain_game()

    assert game.stage == Stage.CHAIN
    stores = list(game.stores.order_by("id"))
    assert len(stores) == 2
    assert Operation.objects.filter(store=stores[1], type=OperationType.PURCHASE).exists()
    assert reconcile(game).ok
