"""Ежедневные расходы и банкротство («всё или ничего» на точку)."""

from decimal import Decimal

import pytest

from apps.common.errors import GameBankrupt
from apps.game.models import GameStatus
from apps.ledger.models import ExpenseKind, Operation, OperationType
from apps.ledger.services.expenses import charge_daily_expenses
from apps.reports.services.reconcile import reconcile
from apps.stores.models import Store
from conftest import cash_of, ledger_snapshot, sell, withdraw

pytestmark = pytest.mark.django_db


def test_daily_rent_is_charged(empty_game, empty_kiosk):
    result = charge_daily_expenses(game_id=empty_game.id)

    assert not result.bankrupt
    assert cash_of(empty_kiosk) == Decimal("14500.00")  # аренда ларька 500, зарплаты нет
    [op] = result.operations
    assert (op.type, op.expense_kind, op.amount) == (
        OperationType.EXPENSE,
        ExpenseKind.RENT,
        Decimal("-500.00"),
    )


def test_salary_charged_as_separate_operation(empty_game, empty_kiosk):
    # Зарплата появляется с этапа SHOP (фаза 4); здесь задаём её параметром точки.
    Store.objects.filter(pk=empty_kiosk.pk).update(daily_salary=Decimal("700.00"))

    result = charge_daily_expenses(game_id=empty_game.id)

    assert sorted((op.expense_kind, op.amount) for op in result.operations) == [
        (ExpenseKind.RENT, Decimal("-500.00")),
        (ExpenseKind.SALARY, Decimal("-700.00")),
    ]
    assert cash_of(empty_kiosk) == Decimal("13800.00")


def test_insufficient_cash_for_expenses_means_bankruptcy(empty_game, empty_kiosk):
    withdraw(empty_kiosk, "14700.00")  # в кассе 300, аренда 500
    before = ledger_snapshot(empty_game)

    result = charge_daily_expenses(game_id=empty_game.id)

    assert result.bankrupt
    assert result.operations == []
    assert ledger_snapshot(empty_game) == before  # расход не проведён, касса не ушла в минус

    empty_game.refresh_from_db()
    assert empty_game.status == GameStatus.BANKRUPT
    assert empty_game.bankrupt_on_day == 1
    assert empty_game.bankrupt_store_id == empty_kiosk.id
    assert empty_game.bankruptcy_required == Decimal("500.00")
    assert empty_game.bankruptcy_available == Decimal("300.00")
    assert "нужно 500,00 ₽, есть 300,00 ₽" in empty_game.bankruptcy_reason


def test_all_or_nothing_when_rent_fits_but_salary_does_not(empty_game, empty_kiosk):
    Store.objects.filter(pk=empty_kiosk.pk).update(daily_salary=Decimal("700.00"))
    withdraw(empty_kiosk, "14400.00")  # в кассе 600: аренда 500 влезла бы, но всего нужно 1 200

    result = charge_daily_expenses(game_id=empty_game.id)

    assert result.bankrupt
    assert cash_of(empty_kiosk) == Decimal("600.00")
    assert not Operation.objects.filter(game=empty_game, type=OperationType.EXPENSE).exists()


def test_bankrupt_game_blocks_further_actions(empty_game, empty_kiosk):
    withdraw(empty_kiosk, "14700.00")
    charge_daily_expenses(game_id=empty_game.id)

    with pytest.raises(GameBankrupt):
        withdraw(empty_kiosk, "1.00")
    with pytest.raises(GameBankrupt):
        sell(empty_kiosk, {"water": 1})
    with pytest.raises(GameBankrupt):
        charge_daily_expenses(game_id=empty_game.id)


def test_reconcile_ok_after_bankruptcy(empty_game, empty_kiosk):
    withdraw(empty_kiosk, "14700.00")
    charge_daily_expenses(game_id=empty_game.id)

    assert reconcile(empty_game).ok
