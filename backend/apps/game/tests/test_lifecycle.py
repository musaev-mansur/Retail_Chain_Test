"""Создание партии: CAPITAL_INIT + стартовая заявка через обычный PURCHASE; reconcile = 0 сразу."""

from decimal import Decimal
from io import StringIO

import pytest
from django.core.management import call_command

from apps.common.enums import Stage, TriggeredBy
from apps.common.errors import InsufficientFunds
from apps.game.models import Game, GameStatus
from apps.game.services.lifecycle import create_new_game, get_active_game
from apps.ledger.models import ExpenseKind, Operation, OperationType, OwnerWallet
from apps.procurement.models import OrderStatus, PurchaseOrder
from apps.reports.services.reconcile import reconcile
from config.settings import game_rules as rules
from conftest import cash_of, stock_of

pytestmark = pytest.mark.django_db

# Стартовая заявка по умолчанию: 30×20 + 20×35 + 20×30 + 15×45 + 20×15 = 2 875 ₽, доставка 300 ₽.
STARTING_GOODS = Decimal("2875.00")


def test_new_game_creates_kiosk_with_starting_capital_and_stock(new_game, kiosk):
    assert new_game.is_active
    assert new_game.status == GameStatus.ACTIVE
    assert new_game.stage == Stage.KIOSK
    assert new_game.current_day == 1
    assert kiosk.daily_rent == rules.STAGE_PARAMS[Stage.KIOSK].daily_rent

    assert cash_of(kiosk) == rules.STARTING_CAPITAL - STARTING_GOODS - rules.DELIVERY_FEE
    assert cash_of(kiosk) == Decimal("11825.00")
    for code, qty in rules.STARTING_ORDER.items():
        assert stock_of(kiosk, code) == qty


def test_new_game_journal_is_capital_init_then_regular_purchase(new_game, kiosk):
    ops = list(Operation.objects.filter(game=new_game).order_by("id"))

    assert [(op.type, op.expense_kind) for op in ops] == [
        (OperationType.CAPITAL_INIT, ""),
        (OperationType.PURCHASE, ""),
        (OperationType.EXPENSE, ExpenseKind.DELIVERY),
    ]
    assert all(op.triggered_by == TriggeredBy.SYSTEM for op in ops)
    assert ops[0].amount == rules.STARTING_CAPITAL
    assert ops[1].amount == -STARTING_GOODS
    assert ops[1].purchase_order_id == ops[2].purchase_order_id is not None

    order = PurchaseOrder.objects.get(pk=ops[1].purchase_order_id)
    assert order.status == OrderStatus.DELIVERED
    assert order.triggered_by == TriggeredBy.SYSTEM


def test_new_game_reconciles_immediately(new_game):
    report = reconcile(new_game)

    assert report.ok, report.discrepancies
    assert report.operations_count == 3


def test_new_game_has_empty_owner_wallet(new_game):
    assert OwnerWallet.objects.get(game=new_game).balance == Decimal("0.00")


def test_new_game_archives_previous(new_game):
    second = create_new_game(seed=7)

    new_game.refresh_from_db()
    assert not new_game.is_active
    assert get_active_game() == second
    # старая партия и её журнал не тронуты
    assert Operation.objects.filter(game=new_game).count() == 3
    assert reconcile(new_game).ok


def test_capital_too_small_for_starting_order_creates_nothing(new_game):
    games_before = Game.objects.count()

    with pytest.raises(InsufficientFunds):
        create_new_game(seed=1, starting_capital=Decimal("1000.00"))

    assert Game.objects.count() == games_before
    assert get_active_game() == new_game  # прежняя партия осталась активной


def test_new_game_command(db):
    out = StringIO()
    call_command("new_game", "--seed", "99", "--capital", "20000", stdout=out)

    game = get_active_game()
    assert game.seed == 99
    assert game.starting_capital == Decimal("20000.00")
    assert "расхождений: 0" in out.getvalue()


def test_seed_demo_creates_game_once(db):
    call_command("seed_demo", stdout=StringIO())
    first = get_active_game()

    call_command("seed_demo", stdout=StringIO())
    assert get_active_game() == first

    call_command("seed_demo", "--force", stdout=StringIO())
    assert get_active_game() != first
