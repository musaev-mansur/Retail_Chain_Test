"""Изъятие владельцем: инвариант 6 (касса ↓, кошелёк ↑, не расход, не влияет на результат)."""

from decimal import Decimal

import pytest

from apps.common.errors import InsufficientFunds, InvalidInput
from apps.ledger.models import OperationType, OwnerWallet, OwnerWithdrawal
from apps.reports.services.summary import build_summary
from conftest import cash_of, ledger_snapshot, restock, sell, withdraw

pytestmark = pytest.mark.django_db


def test_withdrawal_moves_money_from_store_to_owner(new_game, kiosk):
    cash_before = cash_of(kiosk)

    op = withdraw(kiosk, "1000.00")

    assert cash_of(kiosk) == cash_before - Decimal("1000.00")
    assert OwnerWallet.objects.get(game=new_game).balance == Decimal("1000.00")
    assert op.type == OperationType.OWNER_WITHDRAWAL
    assert op.amount == Decimal("-1000.00")
    assert OwnerWithdrawal.objects.get(operation=op).amount == Decimal("1000.00")


def test_withdrawal_does_not_change_period_result(empty_game, empty_kiosk):
    restock(empty_kiosk, {"water": 10})
    sell(empty_kiosk, {"water": 4})
    before = build_summary(empty_game)

    withdraw(empty_kiosk, "5000.00")
    after = build_summary(empty_game)

    assert after.result == before.result
    assert after.expenses_total == before.expenses_total
    assert after.withdrawals == before.withdrawals + Decimal("5000.00")
    assert after.cash_end == before.cash_end - Decimal("5000.00")
    assert after.owner_balance == Decimal("5000.00")


def test_withdrawal_beyond_cash_rejected_and_nothing_changes(empty_game, empty_kiosk):
    before = ledger_snapshot(empty_game)

    with pytest.raises(InsufficientFunds):
        withdraw(empty_kiosk, "15000.01")

    assert ledger_snapshot(empty_game) == before
    assert not OwnerWithdrawal.objects.exists()


def test_withdraw_whole_cash_is_allowed(empty_kiosk):
    withdraw(empty_kiosk, "15000.00")
    assert cash_of(empty_kiosk) == Decimal("0.00")


@pytest.mark.parametrize("amount", ["0", "-5", "10.001"])
def test_invalid_withdrawal_amount(empty_kiosk, amount):
    with pytest.raises(InvalidInput):
        withdraw(empty_kiosk, amount)
