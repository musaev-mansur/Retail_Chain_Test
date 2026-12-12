"""Результат за период (инвариант 7) = Выручка − Себестоимость − Операционные расходы.

UPGRADE — инвестиции, не расход. Изъятия не входят.
"""

from decimal import Decimal

import pytest

from apps.common.enums import TriggeredBy
from apps.common.errors import InvalidInput
from apps.game.models import Game
from apps.ledger.models import ExpenseKind, OperationType
from apps.ledger.services.expenses import charge_daily_expenses
from apps.ledger.services.journal import post_operation
from apps.reports.services.summary import build_summary
from conftest import restock, sell, withdraw

pytestmark = pytest.mark.django_db


@pytest.fixture
def day_one(empty_game, empty_kiosk):
    """Поставка 10 воды по 20 (+300 доставка), продажа 4 по 40, аренда 500, изъятие 1000."""
    restock(empty_kiosk, {"water": 10})
    sell(empty_kiosk, {"water": 4})
    charge_daily_expenses(game_id=empty_game.id)
    withdraw(empty_kiosk, "1000.00")
    return empty_game


def test_summary_formula_on_known_numbers(day_one):
    s = build_summary(day_one)

    assert s.revenue == Decimal("160.00")
    assert s.cogs == Decimal("80.00")
    assert s.gross_profit == Decimal("80.00")
    assert s.expenses == {
        ExpenseKind.RENT: Decimal("500.00"),
        ExpenseKind.SALARY: Decimal("0.00"),
        ExpenseKind.DELIVERY: Decimal("300.00"),
    }
    assert s.expenses_total == Decimal("800.00")
    assert s.result == Decimal("-720.00")  # 160 − 80 − 800
    assert s.investments == Decimal("0.00")
    assert s.withdrawals == Decimal("1000.00")
    assert s.purchases == Decimal("200.00")
    assert s.cash_end == Decimal("13160.00")  # 15000 − 200 − 300 + 160 − 500 − 1000
    assert s.owner_balance == Decimal("1000.00")


def test_upgrade_is_investment_not_expense(day_one, empty_kiosk):
    before = build_summary(day_one)
    post_operation(
        store=empty_kiosk,
        op_type=OperationType.UPGRADE,
        amount=Decimal("-5000.00"),
        game_day=1,
        triggered_by=TriggeredBy.MANUAL,
    )

    after = build_summary(day_one)

    assert after.investments == Decimal("5000.00")
    assert after.result == before.result
    assert after.expenses_total == before.expenses_total
    assert after.cash_end == before.cash_end - Decimal("5000.00")


def test_period_filter_by_days(day_one, empty_kiosk):
    Game.objects.filter(pk=day_one.pk).update(current_day=2)  # смена дня — фаза 3 (next_day)
    sell(empty_kiosk, {"water": 2})

    day2 = build_summary(day_one, from_day=2, to_day=2)
    day1 = build_summary(day_one, from_day=1, to_day=1)

    assert (day2.revenue, day2.cogs, day2.result) == (
        Decimal("80.00"),
        Decimal("40.00"),
        Decimal("40.00"),
    )
    assert day1.revenue == Decimal("160.00")
    assert day1.cash_end == Decimal("13160.00")  # касса на конец 1-го дня
    assert day2.cash_end == Decimal("13240.00")


def test_summary_by_store(day_one, empty_kiosk):
    assert build_summary(day_one, store_id=empty_kiosk.id).result == Decimal("-720.00")


def test_invalid_period(day_one):
    with pytest.raises(InvalidInput):
        build_summary(day_one, from_day=3, to_day=2)
