"""post_operation — единственная точка записи журнала: before/after, кэши, проверки."""

from decimal import Decimal

import pytest

from apps.common.enums import TriggeredBy
from apps.common.errors import CapacityExceeded, InsufficientFunds, InsufficientStock
from apps.ledger.models import OperationType
from apps.ledger.services.journal import LineSpec, post_operation
from conftest import cash_of, ledger_snapshot, pid, restock, stock_of

pytestmark = pytest.mark.django_db


def test_upgrade_like_outflow_updates_cash_and_records_before_after(empty_kiosk):
    op = post_operation(
        store=empty_kiosk,
        op_type=OperationType.UPGRADE,
        amount=Decimal("-1000.00"),
        game_day=1,
        triggered_by=TriggeredBy.MANUAL,
    )

    assert (op.cash_before, op.cash_after) == (Decimal("15000.00"), Decimal("14000.00"))
    assert cash_of(empty_kiosk) == Decimal("14000.00")


def test_outflow_beyond_cash_is_rejected_and_changes_nothing(empty_game, empty_kiosk):
    before = ledger_snapshot(empty_game)

    with pytest.raises(InsufficientFunds) as exc:
        post_operation(
            store=empty_kiosk,
            op_type=OperationType.UPGRADE,
            amount=Decimal("-15000.01"),
            game_day=1,
            triggered_by=TriggeredBy.MANUAL,
        )

    assert exc.value.message == "Недостаточно средств: нужно 15 000,01 ₽, есть 15 000,00 ₽"
    assert exc.value.details == {"required": "15000.01", "available": "15000.00"}
    assert ledger_snapshot(empty_game) == before


def test_sale_line_records_stock_before_after_and_unit_cost(empty_kiosk):
    restock(empty_kiosk, {"water": 10})

    op = post_operation(
        store=empty_kiosk,
        op_type=OperationType.SALE,
        amount=Decimal("120.00"),
        game_day=1,
        triggered_by=TriggeredBy.MANUAL,
        lines=[LineSpec(product_id=pid("water"), qty=-3, unit_price=Decimal("40.00"))],
    )
    line = op.lines.get()

    assert (line.stock_before, line.stock_after) == (10, 7)
    assert line.unit_cost == Decimal("20.0000")
    assert line.line_amount == Decimal("120.00")
    assert stock_of(empty_kiosk, "water") == 7


def test_negative_stock_is_rejected_and_changes_nothing(empty_game, empty_kiosk):
    restock(empty_kiosk, {"water": 2})
    before = ledger_snapshot(empty_game)

    with pytest.raises(InsufficientStock):
        post_operation(
            store=empty_kiosk,
            op_type=OperationType.SALE,
            amount=Decimal("120.00"),
            game_day=1,
            triggered_by=TriggeredBy.MANUAL,
            lines=[LineSpec(product_id=pid("water"), qty=-3, unit_price=Decimal("40.00"))],
        )

    assert ledger_snapshot(empty_game) == before


def test_amount_must_match_lines(empty_kiosk):
    restock(empty_kiosk, {"water": 5})

    with pytest.raises(ValueError, match="не совпадает"):
        post_operation(
            store=empty_kiosk,
            op_type=OperationType.SALE,
            amount=Decimal("1.00"),
            game_day=1,
            triggered_by=TriggeredBy.MANUAL,
            lines=[LineSpec(product_id=pid("water"), qty=-1, unit_price=Decimal("40.00"))],
        )


def test_line_sign_must_match_type(empty_kiosk):
    restock(empty_kiosk, {"water": 5})

    with pytest.raises(ValueError, match="знак"):
        post_operation(
            store=empty_kiosk,
            op_type=OperationType.SALE,
            amount=Decimal("40.00"),
            game_day=1,
            triggered_by=TriggeredBy.MANUAL,
            lines=[LineSpec(product_id=pid("water"), qty=1, unit_price=Decimal("40.00"))],
        )


def test_capacity_checked_in_journal(empty_game, empty_kiosk):
    """Последняя линия защиты: даже если сервис пропустил, журнал не даст превысить вместимость."""
    from apps.procurement.models import PurchaseOrder

    restock(empty_kiosk, {"water": 50})  # вместимость ларька — 60
    order = PurchaseOrder.objects.filter(store=empty_kiosk).first()
    before = ledger_snapshot(empty_game)

    with pytest.raises(CapacityExceeded):
        post_operation(
            store=empty_kiosk,
            op_type=OperationType.PURCHASE,
            amount=Decimal("-220.00"),
            game_day=1,
            triggered_by=TriggeredBy.MANUAL,
            purchase_order=order,
            lines=[LineSpec(product_id=pid("water"), qty=11, unit_price=Decimal("20.00"))],
        )

    assert ledger_snapshot(empty_game) == before
