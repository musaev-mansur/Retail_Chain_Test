"""simulate: детерминизм, сверка после 30 дней, остановка при банкротстве, лимиты."""

from decimal import Decimal
from io import StringIO

import pytest
from django.core.management import call_command
from django.db.models import Count, Sum

from apps.common.errors import InvalidInput
from apps.game.models import Game, GameStatus
from apps.game.services.day_cycle import simulate
from apps.game.services.lifecycle import create_new_game
from apps.ledger.models import ExpenseKind, LostSale, Operation, OperationLine, OperationType
from conftest import withdraw

pytestmark = pytest.mark.django_db


def _journal_fingerprint(game: Game) -> dict:
    """Суммы и количества по дням — не зависят от id объектов в конкретной партии."""
    ops = list(
        Operation.objects.filter(game=game)
        .values("game_day", "type", "expense_kind")
        .annotate(n=Count("id"), total=Sum("amount"))
        .order_by("game_day", "type", "expense_kind")
    )
    lines = list(
        OperationLine.objects.filter(operation__game=game)
        .values("operation__game_day", "operation__type", "product__code")
        .annotate(qty=Sum("qty"), cost=Sum("unit_cost"))
        .order_by("operation__game_day", "operation__type", "product__code")
    )
    lost = list(
        LostSale.objects.filter(store__game=game)
        .values("game_day", "product__code")
        .annotate(qty=Sum("qty"))
        .order_by("game_day", "product__code")
    )
    store = game.stores.get()
    return {"ops": ops, "lines": lines, "lost": lost, "cash": store.cash_balance}


def test_same_seed_and_start_state_give_identical_journal(db):
    first = create_new_game(seed=42)
    simulate(days=10)
    second = create_new_game(seed=42)  # первая уходит в архив
    simulate(days=10)

    assert _journal_fingerprint(first) == _journal_fingerprint(second)


def test_different_seed_gives_different_journal(db):
    first = create_new_game(seed=42)
    simulate(days=10)
    second = create_new_game(seed=43)
    simulate(days=10)

    assert _journal_fingerprint(first) != _journal_fingerprint(second)


def test_seed_override_equals_game_seed(db):
    first = create_new_game(seed=7)
    simulate(days=5, seed=99)
    second = create_new_game(seed=99)
    simulate(days=5)

    assert _journal_fingerprint(first) == _journal_fingerprint(second)
    assert Game.objects.get(pk=first.pk).seed == 7  # seed партии не меняется


def test_simulate_30_days_reconciles(new_game):
    result = simulate(days=30)

    assert result.days_simulated == 30
    assert (result.start_day, result.end_day, result.current_day) == (1, 30, 31)
    assert not result.bankrupt
    assert result.reconcile.ok, result.reconcile.discrepancies
    assert result.operations_count == Operation.objects.filter(batch_id=result.batch_id).count()
    assert result.operations_count > 30  # продажи + аренда каждый день
    assert result.customers_total > 0
    assert "расхождений: 0" in result.message
    assert Operation.objects.filter(game=new_game, expense_kind=ExpenseKind.RENT).count() == 30


def test_bankruptcy_stops_simulation(empty_game, empty_kiosk):
    withdraw(empty_kiosk, "13800.00")  # 1200: аренда 500 → 700 → 200 → банкротство на дне 3

    result = simulate(days=10)

    assert result.bankrupt
    assert (result.days_simulated, result.bankrupt_day, result.stopped_reason) == (
        3,
        3,
        "BANKRUPTCY",
    )
    assert result.message.startswith("Остановлено на дне 3: банкротство.")
    game = Game.objects.get(pk=empty_game.pk)
    assert (game.status, game.current_day) == (GameStatus.BANKRUPT, 3)
    rents = Operation.objects.filter(game=game, expense_kind=ExpenseKind.RENT)
    assert sorted(rents.values_list("game_day", flat=True)) == [1, 2]  # операции до банкротства
    assert result.reconcile.ok


def test_simulation_totals_match_journal(new_game):
    result = simulate(days=7)

    sales = Operation.objects.filter(batch_id=result.batch_id, type=OperationType.SALE)
    assert result.revenue == sum(op.amount for op in sales)
    assert sum(d.revenue for d in result.days) == result.revenue
    assert sum(d.result for d in result.days) == result.result
    assert result.days[-1].cash_after == new_game.stores.get().cash_balance


@pytest.mark.parametrize("days", [0, 91])
def test_days_limit(new_game, days):
    with pytest.raises(InvalidInput):
        simulate(days=days)


def test_simulate_command(new_game):
    out = StringIO()
    call_command("simulate", "--days", "3", "--seed", "42", stdout=out)

    text = out.getvalue()
    assert "день   1" in text and "день   3" in text
    assert "расхождений: 0" in text
    assert Game.objects.get(pk=new_game.pk).current_day == 4


def test_cash_never_negative_over_long_run(new_game):
    simulate(days=60)
    assert all(
        cash >= Decimal("0")
        for cash in Operation.objects.filter(game=new_game).values_list("cash_after", flat=True)
    )
