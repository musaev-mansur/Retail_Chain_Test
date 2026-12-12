"""Ежедневные расходы (аренда, зарплата) и банкротство.

«Всё или ничего» на точку: если касса меньше (аренда + зарплата), не проводится ни один расход
этой точки, фиксируется банкротство (день, точка, нужно X, есть Y), касса в минус не уходит.
В CHAIN (фаза 7) перед банкротством будет автоматический CASH_TRANSFER от самой богатой точки.
"""

import uuid
from dataclasses import dataclass, field

from django.db import transaction

from apps.common.enums import TriggeredBy
from apps.common.money import format_rub
from apps.game.models import Game
from apps.game.services.access import lock_game_for_action, mark_bankrupt
from apps.ledger.models import ExpenseKind, Operation, OperationType
from apps.ledger.services.journal import post_operation
from apps.stores.models import Store


@dataclass(frozen=True)
class DailyExpensesResult:
    operations: list[Operation] = field(default_factory=list)
    bankrupt: bool = False
    message: str = ""


def charge_daily_expenses(
    *,
    game_id: int,
    triggered_by: str = TriggeredBy.SYSTEM,
    batch_id: uuid.UUID | None = None,
) -> DailyExpensesResult:
    with transaction.atomic():
        game = lock_game_for_action(game_id)
        return charge_daily_expenses_locked(game, triggered_by=triggered_by, batch_id=batch_id)


def charge_daily_expenses_locked(
    game: Game, *, triggered_by: str, batch_id: uuid.UUID | None = None
) -> DailyExpensesResult:
    """Вызывающий держит блокировку game (так вызывает игровой цикл next_day)."""
    day = game.current_day
    operations: list[Operation] = []

    for store in Store.objects.select_for_update().filter(game=game).order_by("id"):
        total = store.daily_rent + store.daily_salary
        if total == 0:
            continue
        if store.cash_balance < total:
            reason = (
                f"Банкротство на дне {day}: точке «{store.name}» не хватило денег на ежедневные "
                f"расходы (аренда {format_rub(store.daily_rent)}, "
                f"зарплата {format_rub(store.daily_salary)}): нужно {format_rub(total)}, "
                f"есть {format_rub(store.cash_balance)}"
            )
            mark_bankrupt(
                game,
                day=day,
                store=store,
                required=total,
                available=store.cash_balance,
                reason=reason,
            )
            return DailyExpensesResult(operations=operations, bankrupt=True, message=reason)

        for kind, value in (
            (ExpenseKind.RENT, store.daily_rent),
            (ExpenseKind.SALARY, store.daily_salary),
        ):
            if value > 0:
                operations.append(
                    post_operation(
                        store=store,
                        op_type=OperationType.EXPENSE,
                        expense_kind=kind,
                        amount=-value,
                        game_day=day,
                        triggered_by=triggered_by,
                        batch_id=batch_id,
                        comment=f"{ExpenseKind(kind).label}, день {day}",
                    )
                )

    return DailyExpensesResult(operations=operations)
