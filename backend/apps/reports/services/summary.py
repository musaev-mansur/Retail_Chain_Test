"""Итоги за период.

Результат = Выручка − Себестоимость проданного − Операционные расходы (аренда, зарплата, доставка).
  * Себестоимость — по средней (unit_cost строк продаж), сумма округляется до копеек один раз.
  * UPGRADE — инвестиции, показываются отдельно, в результат не входят.
  * Изъятия владельца — не расход, в результат не входят.
  * Закупки (PURCHASE) — движение денег в товар, не расход периода: в расход товар попадает
    через себестоимость, когда продан.
"""

from dataclasses import dataclass, field
from decimal import Decimal

from django.db.models import DecimalField, ExpressionWrapper, F, Sum
from django.db.models.functions import Abs

from apps.common.errors import InvalidInput
from apps.common.money import format_rub, to_money
from apps.game.models import Game
from apps.game.services.access import get_active_game, get_store
from apps.ledger.models import (
    ExpenseKind,
    LostSale,
    Operation,
    OperationLine,
    OperationType,
    OwnerWithdrawal,
)
from apps.stores.models import Store

ZERO = Decimal("0.00")


@dataclass(frozen=True)
class PeriodSummary:
    game_id: int
    store_id: int | None
    from_day: int
    to_day: int
    revenue: Decimal
    cogs: Decimal
    gross_profit: Decimal
    expenses: dict[str, Decimal]
    expenses_total: Decimal
    result: Decimal
    investments: Decimal
    withdrawals: Decimal
    purchases: Decimal
    capital_injections: Decimal
    cash_end: Decimal
    owner_balance: Decimal
    lost_sales_qty: int
    operations_count: int
    formula: str = field(default="")


def build_summary(
    game: Game | None = None,
    *,
    store_id: int | None = None,
    from_day: int | None = None,
    to_day: int | None = None,
) -> PeriodSummary:
    game = game or get_active_game()
    from_day = 1 if from_day is None else from_day
    to_day = game.current_day if to_day is None else to_day
    if from_day < 1 or to_day < from_day:
        raise InvalidInput(
            f"Некорректный период: с {from_day} по {to_day} день",
            details={"from_day": from_day, "to_day": to_day},
        )

    stores = Store.objects.filter(game=game)
    if store_id is not None:
        stores = stores.filter(pk=get_store(game, store_id).pk)

    ops = Operation.objects.filter(store__in=stores, game_day__gte=from_day, game_day__lte=to_day)
    totals: dict[tuple[str, str], Decimal] = {
        (row["type"], row["expense_kind"]): row["total"]
        for row in ops.values("type", "expense_kind").annotate(total=Sum("amount"))
    }

    def total_of(op_type: str, kind: str = "") -> Decimal:
        return totals.get((op_type, kind), ZERO)

    revenue = total_of(OperationType.SALE)
    cogs_raw = OperationLine.objects.filter(
        operation__in=ops.filter(type=OperationType.SALE)
    ).aggregate(
        s=Sum(
            ExpressionWrapper(
                Abs(F("qty")) * F("unit_cost"),
                output_field=DecimalField(max_digits=20, decimal_places=4),
            )
        )
    )["s"]
    cogs = to_money(cogs_raw or 0)
    expenses = {kind: ZERO - total_of(OperationType.EXPENSE, kind) for kind in ExpenseKind.values}
    expenses_total = sum(expenses.values(), ZERO)
    gross_profit = revenue - cogs
    result = gross_profit - expenses_total

    summary = PeriodSummary(
        game_id=game.id,
        store_id=store_id,
        from_day=from_day,
        to_day=to_day,
        revenue=revenue,
        cogs=cogs,
        gross_profit=gross_profit,
        expenses=expenses,
        expenses_total=expenses_total,
        result=result,
        investments=ZERO - total_of(OperationType.UPGRADE),
        withdrawals=ZERO - total_of(OperationType.OWNER_WITHDRAWAL),
        purchases=ZERO - total_of(OperationType.PURCHASE),
        capital_injections=total_of(OperationType.CAPITAL_INIT),
        cash_end=_cash_at_end_of_day(stores, to_day),
        owner_balance=_owner_balance_at(game, store_id, to_day),
        lost_sales_qty=LostSale.objects.filter(
            store__in=stores, game_day__gte=from_day, game_day__lte=to_day
        ).aggregate(s=Sum("qty"))["s"]
        or 0,
        operations_count=ops.count(),
        formula=(
            "Результат = Выручка − Себестоимость − Операционные расходы = "
            f"{format_rub(revenue)} − {format_rub(cogs)} − {format_rub(expenses_total)} = "
            f"{format_rub(result)}. Инвестиции и изъятия владельца в результат не входят."
        ),
    )
    return summary


def _cash_at_end_of_day(stores, day: int) -> Decimal:
    """Σ по точкам: cash_after последней операции не позже day (касса на конец дня)."""
    total = ZERO
    for store in stores:
        last = (
            Operation.objects.filter(store=store, game_day__lte=day)
            .order_by("-id")
            .values_list("cash_after", flat=True)
            .first()
        )
        total += last if last is not None else ZERO
    return total


def _owner_balance_at(game: Game, store_id: int | None, day: int) -> Decimal:
    qs = OwnerWithdrawal.objects.filter(wallet__game=game, game_day__lte=day)
    if store_id is not None:
        qs = qs.filter(operation__store_id=store_id)
    return qs.aggregate(s=Sum("amount"))["s"] or ZERO
