"""next_day: порядок шагов, доставки, покупатели, расходы, сводка дня."""

from decimal import Decimal

import pytest

from apps.common.enums import TriggeredBy
from apps.common.errors import GameBankrupt
from apps.game.models import Game, GameStatus
from apps.game.services.day_cycle import next_day
from apps.ledger.models import ExpenseKind, LostSale, Operation, OperationLine, OperationType
from apps.procurement.models import OrderStatus
from apps.procurement.services.orders import OrderItem, create_order
from apps.reports.services.reconcile import reconcile
from conftest import cash_of, pid, restock, sell, stock_of, withdraw

pytestmark = pytest.mark.django_db


def test_next_day_advances_day_and_charges_rent(empty_game, empty_kiosk):
    summary = next_day()

    assert (summary.day, summary.current_day) == (1, 2)
    assert Game.objects.get(pk=empty_game.pk).current_day == 2
    assert summary.expenses[ExpenseKind.RENT] == Decimal("500.00")
    assert summary.cash_before - summary.cash_after == Decimal("500.00")
    assert cash_of(empty_kiosk) == Decimal("14500.00")
    rent = Operation.objects.get(game=empty_game, expense_kind=ExpenseKind.RENT)
    assert (rent.game_day, rent.triggered_by, rent.batch_id) == (
        1,
        TriggeredBy.SIMULATION,
        summary.batch_id,
    )


def test_customers_buy_one_check_per_customer(new_game, kiosk):
    summary = next_day()

    sales = Operation.objects.filter(game=new_game, type=OperationType.SALE, game_day=1)
    assert summary.customers.total > 0
    assert summary.sales_count == sales.count()
    assert summary.customers.served_full + summary.customers.served_partial == sales.count()
    assert all(op.triggered_by == TriggeredBy.SIMULATION for op in sales)
    assert all(op.batch_id == summary.batch_id for op in sales)
    # выручка дня = сумма чеков; проданные штуки = сумма строк
    assert summary.revenue == sum(op.amount for op in sales)
    sold = -sum(line.qty for op in sales for line in op.lines.all())
    assert summary.customers.units_sold == sold
    assert reconcile(new_game).ok


def test_customer_without_stock_leaves_lost_sale_and_cash_unchanged(empty_game, empty_kiosk):
    restock(empty_kiosk, {"water": 2})
    sell(empty_kiosk, {"water": 2})  # вода в ассортименте, но остаток 0
    cash_before = cash_of(empty_kiosk)

    summary = next_day()

    assert summary.customers.total > 0
    assert summary.customers.left_empty == summary.customers.total
    assert summary.sales_count == 0
    assert not Operation.objects.filter(
        game=empty_game, type=OperationType.SALE, game_day=1, batch_id=summary.batch_id
    ).exists()
    lost = LostSale.objects.get(store=empty_kiosk, game_day=1)
    assert lost.qty == summary.customers.units_lost > 0
    assert [ls.qty for ls in summary.lost_sales] == [lost.qty]
    assert cash_of(empty_kiosk) == cash_before - Decimal("500.00")  # только аренда


def test_partial_basket_buys_what_is_available(empty_game, empty_kiosk):
    restock(empty_kiosk, {"water": 1})  # 1 шт. на весь день спроса ~14 шт.

    summary = next_day()

    assert stock_of(empty_kiosk, "water") == 0
    assert summary.customers.units_sold == 1
    assert summary.customers.units_lost > 0
    assert summary.customers.served_partial + summary.customers.served_full == 1
    assert any(e.kind == "SOLD_OUT" for e in summary.events)
    assert reconcile(empty_game).ok


def test_manual_unaccepted_order_delivered_at_start_of_next_day(empty_game, empty_kiosk):
    order = create_order(store_id=empty_kiosk.id, items=[OrderItem(pid("water"), 10)])
    assert order.delivery_day == 2

    day1 = next_day()  # обработка дня 1: заявка ещё в пути
    order.refresh_from_db()
    assert order.status == OrderStatus.CREATED
    assert day1.deliveries == []

    day2 = next_day()  # обработка дня 2 начинается с доставки
    order.refresh_from_db()
    assert order.status == OrderStatus.DELIVERED
    assert order.processed_day == 2
    assert [d.order_id for d in day2.deliveries] == [order.id]
    assert day2.events[0].kind == "DELIVERED"
    first_op_of_day2 = Operation.objects.filter(game=empty_game, game_day=2).order_by("id").first()
    assert first_op_of_day2.type == OperationType.PURCHASE
    assert first_op_of_day2.triggered_by == TriggeredBy.SIMULATION
    assert first_op_of_day2.batch_id == day2.batch_id


def test_rejected_delivery_appears_in_summary(empty_game, empty_kiosk):
    order = create_order(store_id=empty_kiosk.id, items=[OrderItem(pid("water"), 10)])
    next_day()
    withdraw(empty_kiosk, "14400.00")  # остаётся 100 < 500 (товар 200 + доставка 300)

    summary = next_day()

    [delivery] = summary.deliveries
    assert (delivery.order_id, delivery.status, delivery.reject_code) == (
        order.id,
        OrderStatus.REJECTED,
        "INSUFFICIENT_FUNDS",
    )
    assert summary.events[0].kind == "REJECTED"
    assert "нужно 500,00 ₽, есть 100,00 ₽" in summary.events[0].message


def test_bankruptcy_stops_day_without_advancing(empty_game, empty_kiosk):
    withdraw(empty_kiosk, "14700.00")  # 300 < аренды 500

    summary = next_day()

    assert summary.bankrupt
    assert summary.current_day == 1
    assert "нужно 500,00 ₽, есть 300,00 ₽" in summary.bankruptcy_reason
    assert summary.events[-1].kind == "BANKRUPTCY"
    game = Game.objects.get(pk=empty_game.pk)
    assert (game.status, game.current_day, game.bankrupt_on_day) == (GameStatus.BANKRUPT, 1, 1)
    with pytest.raises(GameBankrupt):
        next_day()
    assert reconcile(empty_game).ok


def test_cash_warning_when_less_than_three_days_of_expenses(empty_game, empty_kiosk):
    withdraw(empty_kiosk, "13600.00")  # 1400 → после аренды 900 < 3 × 500

    summary = next_day()

    assert summary.cash_warning
    assert any(e.kind == "CASH_WARNING" for e in summary.events)


def test_hooks_are_called_with_day_observations(monkeypatch, new_game, kiosk):
    """Хуки фаз 5 и 6 получают день и наблюдения (продано, упущено) по паре (точка, товар)."""
    calls = {}

    def fake_rules(game, day, batch_id):
        calls["rules_day"] = day
        return [{"kind": "RULE", "message": "правило сработало"}]

    def fake_adaptation(game, day, observations):
        calls["observations"] = observations
        return [{"kind": "ADAPTATION", "message": "прогноз обновлён"}]

    monkeypatch.setattr("apps.game.services.day_cycle.run_automation_rules", fake_rules)
    monkeypatch.setattr("apps.game.services.day_cycle.update_forecasts", fake_adaptation)

    summary = next_day()

    water = pid("water")
    sold = -sum(
        OperationLine.objects.filter(
            operation__game=new_game, operation__type=OperationType.SALE, product_id=water
        ).values_list("qty", flat=True)
    )
    lost = sum(LostSale.objects.filter(store=kiosk, product_id=water).values_list("qty", flat=True))
    assert calls["rules_day"] == 1
    assert calls["observations"][(kiosk.id, water)] == (sold, lost)
    assert [e.kind for e in summary.events][-2:] == ["RULE", "ADAPTATION"]
