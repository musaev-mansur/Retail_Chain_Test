"""Этапы: условия с прогрессом, апгрейд (инвестиция, не расход), лимиты, FEATURE_LOCKED."""

import math
from decimal import Decimal

import pytest

from apps.catalog.models import Product
from apps.common.enums import Stage, TriggeredBy
from apps.common.errors import (
    FeatureLocked,
    MaxStageReached,
    ProductLimitReached,
    ProductNotAvailable,
    StageRequirementsNotMet,
)
from apps.game.models import Game
from apps.game.services.day_cycle import next_day
from apps.game.services.lifecycle import create_new_game
from apps.game.services.progression import (
    evaluate_progression,
    feature_states,
    require_feature,
    upgrade_stage,
)
from apps.ledger.models import Operation, OperationType
from apps.procurement.services.orders import OrderItem, accept_order, create_order
from apps.reports.services.reconcile import reconcile
from apps.reports.services.summary import build_summary
from apps.stores.models import Store, StoreKind, StoreProduct
from apps.stores.services.assortment import add_product
from config.settings import game_rules as rules
from conftest import cash_of, ledger_snapshot, pid

pytestmark = pytest.mark.django_db

SHOP = rules.STAGE_PARAMS[Stage.SHOP]


def advance(days: int) -> None:
    for _ in range(days):
        assert not next_day().bankrupt


def rich_game(capital: str) -> tuple[Game, Store]:
    """Партия без стартовой заявки с большим капиталом: условия по кассе выполнимы сразу."""
    game = create_new_game(seed=42, starting_capital=Decimal(capital), starting_order={})
    return game, game.stores.get()


@pytest.fixture
def shop_ready():
    """Ларёк, где выполнены условия перехода: касса ≥ 50 000 и прожито 7 дней."""
    game, store = rich_game("60000.00")
    advance(rules.SHOP_UPGRADE.min_days)  # 7 × аренда 500 → касса 56 500
    return Game.objects.get(pk=game.pk), Store.objects.get(pk=store.pk)


def fresh(game: Game) -> Game:
    return Game.objects.get(pk=game.pk)


# --- Прогресс ------------------------------------------------------------------------------


def test_kiosk_progression_shows_requirements_with_progress(new_game):
    progression = evaluate_progression(new_game)

    assert (progression.stage, progression.next_stage) == (Stage.KIOSK, Stage.SHOP)
    cash, days = progression.requirements
    assert (cash.code, cash.current, cash.required, cash.met) == (
        "MIN_CASH",
        "11825.00",
        "50000.00",
        False,
    )
    assert cash.percent == 23  # 11 825 / 50 000
    assert cash.hint == "не хватает 38 175,00 ₽"
    assert (days.code, days.current, days.required, days.met) == ("MIN_DAYS", "0", "7", False)
    assert progression.upgrade_cost == rules.SHOP_UPGRADE.fee
    assert not progression.all_met
    assert any("До 15 товаров" in item for item in progression.unlocks)
    assert "Автоправила закупки" in progression.unlocks


def test_shop_ready_has_all_requirements_met(shop_ready):
    game, _ = shop_ready
    progression = evaluate_progression(game)

    assert progression.all_met
    assert [r.met for r in progression.requirements] == [True, True]


# --- Переход без условий -------------------------------------------------------------------


def test_upgrade_without_requirements_is_refused_and_changes_nothing(new_game):
    before = ledger_snapshot(new_game)

    with pytest.raises(StageRequirementsNotMet) as exc:
        upgrade_stage()

    assert [u["code"] for u in exc.value.details["unmet"]] == ["MIN_CASH", "MIN_DAYS"]
    assert exc.value.details["target_stage"] == Stage.SHOP
    assert "не хватает 38 175,00 ₽" in exc.value.message
    assert ledger_snapshot(new_game) == before
    assert fresh(new_game).stage == Stage.KIOSK
    assert new_game.stores.get().kind == StoreKind.KIOSK


def test_cash_without_days_is_not_enough():
    game, _ = rich_game("60000.00")  # касса есть, дней — 0

    with pytest.raises(StageRequirementsNotMet) as exc:
        upgrade_stage()

    assert [u["code"] for u in exc.value.details["unmet"]] == ["MIN_DAYS"]
    assert fresh(game).stage == Stage.KIOSK


# --- Апгрейд при выполненных условиях -------------------------------------------------------


def test_upgrade_to_shop_is_investment_and_reconfigures_store(shop_ready):
    game, store = shop_ready
    sp = add_product(store_id=store.id, product_id=pid("water"))  # товар на полке 60 шт.
    cash_before = cash_of(store)
    summary_before = build_summary(fresh(game))

    result = upgrade_stage()

    # операция UPGRADE: касса уменьшилась на плату
    [operation] = result.operations
    assert (operation.type, operation.amount, operation.triggered_by) == (
        OperationType.UPGRADE,
        -rules.SHOP_UPGRADE.fee,
        TriggeredBy.MANUAL,
    )
    assert cash_of(store) == cash_before - rules.SHOP_UPGRADE.fee
    assert (result.cash_before, result.cash_after) == (cash_before, cash_of(store))
    # результат периода не изменился: плата — инвестиция, а не расход
    summary_after = build_summary(fresh(game))
    assert summary_after.result == summary_before.result
    assert summary_after.expenses_total == summary_before.expenses_total
    assert summary_after.investments == summary_before.investments + rules.SHOP_UPGRADE.fee
    # точка стала магазином
    game, store = fresh(game), Store.objects.get(pk=store.pk)
    assert game.stage == Stage.SHOP
    assert (store.kind, store.name) == (StoreKind.SHOP, rules.SHOP_STORE_NAME)
    assert (store.daily_rent, store.daily_salary) == (SHOP.daily_rent, SHOP.daily_salary)
    assert StoreProduct.objects.get(pk=sp.pk).capacity == SHOP.capacity_per_product
    assert reconcile(game).ok


def test_upgrade_changes_customer_flow_and_expenses(shop_ready):
    _game, _store = shop_ready
    upgrade_stage()

    summary = next_day()

    assert summary.expenses["RENT"] == SHOP.daily_rent
    assert summary.expenses["SALARY"] == SHOP.daily_salary


def test_upgrade_twice_without_new_requirements_is_refused(shop_ready):
    upgrade_stage()  # → SHOP; для CHAIN касса и прибыль не выполнены

    with pytest.raises(StageRequirementsNotMet) as exc:
        upgrade_stage()

    assert exc.value.details["target_stage"] == Stage.CHAIN
    assert {u["code"] for u in exc.value.details["unmet"]} == {"MIN_CASH", "PROFIT_WINDOW"}


# --- Лимиты ассортимента по этапу -----------------------------------------------------------


def test_kiosk_assortment_limit_and_stage_availability():
    _game, store = rich_game("20000.00")
    kiosk_products = Product.objects.filter(available_from_stage=Stage.KIOSK).order_by("code")
    for product in kiosk_products[:5]:
        add_product(store_id=store.id, product_id=product.id)

    with pytest.raises(ProductLimitReached):
        add_product(store_id=store.id, product_id=kiosk_products[5].id)  # 6-й товар
    with pytest.raises(ProductNotAvailable) as exc:
        add_product(store_id=store.id, product_id=pid("milk"))
    assert "откроется на этапе «Магазин»" in exc.value.message


def test_shop_allows_more_products_and_shop_catalog(shop_ready):
    _game, store = shop_ready
    upgrade_stage()
    available = Product.objects.filter(available_from_stage__in=[Stage.KIOSK, Stage.SHOP])
    for product in available.order_by("code")[: SHOP.max_products]:
        add_product(store_id=store.id, product_id=product.id)

    assert StoreProduct.objects.filter(store=store, is_active=True).count() == SHOP.max_products
    assert StoreProduct.objects.filter(store=store, product__code="milk").exists()
    with pytest.raises(ProductLimitReached):
        add_product(store_id=store.id, product_id=available.order_by("code")[15].id)
    with pytest.raises(ProductNotAvailable):
        add_product(store_id=store.id, product_id=pid("shampoo"))  # с этапа «Сеть»


# --- Функции по этапам ----------------------------------------------------------------------


def test_automation_is_locked_in_kiosk(new_game):
    with pytest.raises(FeatureLocked) as exc:
        require_feature(new_game, "AUTOMATION")

    assert exc.value.code == "FEATURE_LOCKED"
    assert exc.value.details == {
        "feature": "AUTOMATION",
        "required_stage": Stage.SHOP,
        "current_stage": Stage.KIOSK,
    }
    assert "откроются на этапе «Магазин»" in exc.value.message


def test_features_unlock_with_shop(shop_ready):
    game, _ = shop_ready
    upgrade_stage()
    game = fresh(game)

    require_feature(game, "AUTOMATION")  # не бросает
    with pytest.raises(FeatureLocked):
        require_feature(game, "MULTI_STORE")
    states = {f.code: f.available for f in feature_states(game)}
    assert states == {"AUTOMATION": True, "MULTI_STORE": False}


# --- SHOP → CHAIN ---------------------------------------------------------------------------


def _restock_for_days(store: Store, cover_days: int = 3) -> None:
    flow = SHOP.customer_flow_multiplier
    items = []
    for sp in StoreProduct.objects.filter(store=store, is_active=True).select_related("product"):
        target = min(sp.capacity, math.ceil(sp.product.base_demand * flow * cover_days))
        if target > sp.stock:
            items.append(OrderItem(sp.product_id, target - sp.stock))
    if items:
        accept_order(order_id=create_order(store_id=store.id, items=items).id)


def test_chain_requires_profit_window_then_opens_without_operation():
    game, store = rich_game("400000.00")
    advance(rules.SHOP_UPGRADE.min_days)
    upgrade_stage()  # → SHOP
    for product in Product.objects.filter(available_from_stage__in=[Stage.KIOSK, Stage.SHOP])[:15]:
        add_product(store_id=store.id, product_id=product.id)

    # за 7 дней до апгрейда были только расходы — прибыли нет
    with pytest.raises(StageRequirementsNotMet) as exc:
        upgrade_stage()
    assert [u["code"] for u in exc.value.details["unmet"]] == ["PROFIT_WINDOW"]

    for _ in range(rules.CHAIN_UPGRADE.profit_window_days):
        _restock_for_days(store)
        advance(1)
    game = fresh(game)
    window = rules.CHAIN_UPGRADE.profit_window_days
    assert (
        build_summary(game, from_day=game.current_day - window, to_day=game.current_day - 1).result
        > 0
    )

    operations_before = Operation.objects.filter(game=game).count()
    cash_before = cash_of(store)
    result = upgrade_stage()

    assert (result.from_stage, result.to_stage) == (Stage.SHOP, Stage.CHAIN)
    assert result.operations == []  # плата за новую точку — при её открытии (фаза 7)
    assert Operation.objects.filter(game=game).count() == operations_before
    assert cash_of(store) == cash_before
    assert fresh(game).stage == Stage.CHAIN
    with pytest.raises(MaxStageReached):
        upgrade_stage()
    assert reconcile(game).ok
