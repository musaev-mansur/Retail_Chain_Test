"""post_operations: пачка = последовательность одиночных операций; нарушение — откат всей пачки."""

from decimal import Decimal

import pytest

from apps.common.enums import TriggeredBy
from apps.common.errors import InsufficientFunds, InsufficientStock
from apps.game.models import Game
from apps.ledger.models import LostSale, Operation, OperationType
from apps.ledger.services.journal import LineSpec, OperationSpec, post_operations
from apps.procurement.services.orders import OrderItem, create_order
from apps.reports.services.reconcile import reconcile
from apps.stores.models import StoreProduct
from conftest import cash_of, ledger_snapshot, pid, restock, stock_of

pytestmark = pytest.mark.django_db


def _sale(qty: int, price: str = "40.00") -> OperationSpec:
    return OperationSpec(
        op_type=OperationType.SALE,
        amount=Decimal(price) * qty,
        game_day=1,
        triggered_by=TriggeredBy.SIMULATION,
        lines=[LineSpec(product_id=pid("water"), qty=-qty, unit_price=Decimal(price))],
    )


def test_batch_chains_cash_and_stock_like_sequential_calls(empty_game, empty_kiosk):
    restock(empty_kiosk, {"water": 10})
    cash_start = cash_of(empty_kiosk)

    ops = post_operations(store=empty_kiosk, specs=[_sale(2), _sale(3), _sale(1)])

    assert [op.id for op in ops] == sorted(op.id for op in ops)  # порядок id = порядок specs
    assert [(op.cash_before, op.cash_after) for op in ops] == [
        (cash_start, cash_start + 80),
        (cash_start + 80, cash_start + 200),
        (cash_start + 200, cash_start + 240),
    ]
    lines = [op.lines.get() for op in ops]
    assert [(ln.stock_before, ln.stock_after) for ln in lines] == [(10, 8), (8, 5), (5, 4)]
    assert all(ln.unit_cost == Decimal("20.0000") for ln in lines)
    assert stock_of(empty_kiosk, "water") == 4
    assert cash_of(empty_kiosk) == cash_start + 240
    assert reconcile(empty_game).ok


def test_batch_recalculates_avg_cost_sequentially(empty_game, empty_kiosk):
    order = create_order(store_id=empty_kiosk.id, items=[OrderItem(pid("water"), 20)])

    def purchase(qty: int, price: str) -> OperationSpec:
        return OperationSpec(
            op_type=OperationType.PURCHASE,
            amount=-Decimal(price) * qty,
            game_day=1,
            triggered_by=TriggeredBy.MANUAL,
            purchase_order=order,
            lines=[LineSpec(product_id=pid("water"), qty=qty, unit_price=Decimal(price))],
        )

    post_operations(store=empty_kiosk, specs=[purchase(10, "20.00"), purchase(10, "25.00")])

    sp = StoreProduct.objects.get(store=empty_kiosk, product__code="water")
    assert (sp.stock, sp.avg_cost) == (20, Decimal("22.5000"))  # (10×20 + 10×25) / 20
    assert reconcile(empty_game).ok


def test_stock_violation_in_middle_rolls_back_whole_batch(empty_game, empty_kiosk):
    restock(empty_kiosk, {"water": 5})
    before = ledger_snapshot(empty_game)

    with pytest.raises(InsufficientStock):
        post_operations(store=empty_kiosk, specs=[_sale(2), _sale(4), _sale(1)])  # 2-я: 3 < 4

    assert ledger_snapshot(empty_game) == before


def test_cash_violation_in_middle_rolls_back_whole_batch(empty_game, empty_kiosk):
    restock(empty_kiosk, {"water": 5})
    before = ledger_snapshot(empty_game)
    upgrade = OperationSpec(
        op_type=OperationType.UPGRADE,
        amount=-(cash_of(empty_kiosk) + Decimal("80.01")),  # не хватит даже после продажи на 80
        game_day=1,
        triggered_by=TriggeredBy.MANUAL,
    )

    with pytest.raises(InsufficientFunds):
        post_operations(store=empty_kiosk, specs=[_sale(2), upgrade])

    assert ledger_snapshot(empty_game) == before


def test_violation_mid_day_rolls_back_whole_day(monkeypatch, new_game, kiosk):
    """Если в середине дня что-то нарушает инвариант — откатывается весь день, как и раньше."""
    from apps.game.services import day_cycle

    before = ledger_snapshot(new_game)
    lost_before = LostSale.objects.count()

    def broken_expenses(game, **kwargs):
        raise InsufficientStock("сбой в середине дня")

    monkeypatch.setattr(day_cycle, "charge_daily_expenses_locked", broken_expenses)

    with pytest.raises(InsufficientStock):
        day_cycle.next_day()  # покупатели уже «проведены» пачкой — и всё откатилось

    assert ledger_snapshot(new_game) == before
    assert LostSale.objects.count() == lost_before
    assert Game.objects.get(pk=new_game.pk).current_day == 1
    assert not Operation.objects.filter(game=new_game, type=OperationType.SALE).exists()
