"""CHECK-ограничения журнала срабатывают на уровне БД (ORM-валидация не вызывается)."""

import uuid
from decimal import Decimal

import pytest
from django.db import IntegrityError, transaction

from apps.common.enums import TriggeredBy
from apps.ledger.models import ExpenseKind, OperationType, OwnerWallet
from conftest import make_line, make_operation

pytestmark = pytest.mark.django_db


def assert_db_rejects(fn, constraint: str) -> None:
    with pytest.raises(IntegrityError, match=constraint), transaction.atomic():
        fn()


# --- Operation ----------------------------------------------------------------------------


def test_cash_after_must_equal_cash_before_plus_amount(store):
    assert_db_rejects(
        lambda: make_operation(store, cash_after=Decimal("99.99")),
        "operation_cash_after_eq_before_plus_amount",
    )


def test_cash_after_cannot_be_negative(store):
    assert_db_rejects(
        lambda: make_operation(
            store,
            type=OperationType.UPGRADE,
            amount=Decimal("-100.00"),
            cash_before=Decimal("50.00"),
            cash_after=Decimal("-50.00"),
        ),
        "operation_cash_after_gte_0",
    )


@pytest.mark.parametrize(
    ("op_type", "amount", "extra"),
    [
        (OperationType.SALE, Decimal("-10.00"), {}),
        (OperationType.CAPITAL_INIT, Decimal("0.00"), {}),
        (OperationType.UPGRADE, Decimal("10.00"), {}),
        (OperationType.OWNER_WITHDRAWAL, Decimal("10.00"), {}),
        (OperationType.TRANSFER_OUT, Decimal("10.00"), {"transfer_group": uuid.uuid4()}),
    ],
)
def test_amount_sign_must_match_type(store, op_type, amount, extra):
    assert_db_rejects(
        lambda: make_operation(
            store,
            type=op_type,
            amount=amount,
            cash_before=Decimal("100.00"),
            cash_after=Decimal("100.00") + amount,
            **extra,
        ),
        "operation_amount_sign_matches_type",
    )


def test_expense_requires_kind(store):
    assert_db_rejects(
        lambda: make_operation(
            store,
            type=OperationType.EXPENSE,
            amount=Decimal("-10.00"),
            cash_before=Decimal("100.00"),
            cash_after=Decimal("90.00"),
        ),
        "operation_expense_kind_iff_expense",
    )


def test_non_expense_cannot_have_kind(store):
    assert_db_rejects(
        lambda: make_operation(store, expense_kind=ExpenseKind.RENT),
        "operation_expense_kind_iff_expense",
    )


def test_rule_trigger_requires_rule(store):
    assert_db_rejects(
        lambda: make_operation(store, triggered_by=TriggeredBy.RULE),
        "operation_rule_iff_triggered_by_rule",
    )


def test_purchase_requires_purchase_order(store):
    assert_db_rejects(
        lambda: make_operation(
            store,
            type=OperationType.PURCHASE,
            amount=Decimal("-10.00"),
            cash_before=Decimal("100.00"),
            cash_after=Decimal("90.00"),
        ),
        "operation_purchase_requires_order",
    )


def test_transfer_requires_group(store):
    assert_db_rejects(
        lambda: make_operation(
            store,
            type=OperationType.CASH_TRANSFER_IN,
            amount=Decimal("10.00"),
            cash_before=Decimal("0.00"),
            cash_after=Decimal("10.00"),
        ),
        "operation_transfer_group_iff_transfer",
    )


# --- OperationLine ------------------------------------------------------------------------


def test_stock_after_must_equal_stock_before_plus_qty(operation, product):
    assert_db_rejects(
        lambda: make_line(operation, product, stock_after=11),
        "operationline_stock_after_eq_before_plus_qty",
    )


def test_line_stock_after_cannot_be_negative(operation, product):
    assert_db_rejects(
        lambda: make_line(
            operation,
            product,
            qty=-5,
            stock_before=3,
            stock_after=-2,
            line_amount=Decimal("100.00"),
        ),
        "operationline_stock_after_gte_0",
    )


def test_line_qty_cannot_be_zero(operation, product):
    assert_db_rejects(
        lambda: make_line(operation, product, qty=0, stock_after=0, line_amount=Decimal("0")),
        "operationline_qty_nonzero",
    )


def test_line_amount_must_equal_abs_qty_times_price(operation, product):
    assert_db_rejects(
        lambda: make_line(operation, product, line_amount=Decimal("199.99")),
        "operationline_amount_eq_qty_x_price",
    )


def test_line_amount_uses_abs_qty_for_outflow(operation, product):
    line = make_line(
        operation, product, qty=-3, stock_before=10, stock_after=7, line_amount=Decimal("60.00")
    )
    assert line.pk is not None


# --- OwnerWallet --------------------------------------------------------------------------


def test_owner_wallet_balance_cannot_be_negative(game):
    wallet = OwnerWallet.objects.create(game=game)
    assert_db_rejects(
        lambda: OwnerWallet.objects.filter(pk=wallet.pk).update(balance=Decimal("-0.01")),
        "ownerwallet_balance_gte_0",
    )
