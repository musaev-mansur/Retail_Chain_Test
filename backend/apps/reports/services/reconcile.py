"""Сверка: пересчёт кэшей из журнала операций и список расхождений (ожидается пустой).

Проверки:
  CASH          Store.cash_balance == Σ amount операций точки
  CASH_CHAIN    cash_before каждой операции == cash_after предыдущей (первая — с 0)
  STOCK         StoreProduct.stock == Σ qty строк по (точка, товар)
  STOCK_CHAIN   stock_before каждой строки == stock_after предыдущей (первая — с 0)
  UNIT_COST     себестоимость расхода в строке == средней на тот момент
  AVG_COST      StoreProduct.avg_cost == средняя, пересчитанная из журнала
  OWNER_WALLET  OwnerWallet.balance == Σ OwnerWithdrawal == −Σ amount операций OWNER_WITHDRAWAL

avg_cost пересчитывается той же функцией common.money.moving_average_cost, что и в журнале,
поэтому допуск AVG_COST_TOLERANCE равен нулю: любое отличие — настоящее расхождение.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal

from django.db.models import Sum

from apps.common.money import moving_average_cost
from apps.game.models import Game
from apps.game.services.access import get_active_game
from apps.ledger.models import Operation, OperationLine, OperationType, OwnerWallet, OwnerWithdrawal
from apps.stores.models import Store, StoreProduct

AVG_COST_TOLERANCE = Decimal("0")
ZERO = Decimal("0.00")


@dataclass(frozen=True)
class Discrepancy:
    kind: str
    object_type: str
    object_id: int
    expected: str  # по журналу
    actual: str  # в кэше / в записи
    message: str


@dataclass
class ReconcileReport:
    game_id: int
    operations_count: int = 0
    stores_checked: int = 0
    store_products_checked: int = 0
    discrepancies: list[Discrepancy] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.discrepancies


def reconcile(game: Game | None = None) -> ReconcileReport:
    game = game or get_active_game()
    report = ReconcileReport(game_id=game.id)
    stores = list(Store.objects.filter(game=game).order_by("id"))
    report.stores_checked = len(stores)
    report.operations_count = Operation.objects.filter(game=game).count()

    for store in stores:
        _check_cash(store, report)
    _check_stock_and_cost(game, report)
    _check_owner_wallet(game, report)
    return report


def _check_cash(store: Store, report: ReconcileReport) -> None:
    rows = (
        Operation.objects.filter(store=store)
        .order_by("id")
        .values_list("id", "amount", "cash_before", "cash_after")
    )
    running = ZERO
    for op_id, amount, cash_before, cash_after in rows:
        if cash_before != running:
            report.discrepancies.append(
                Discrepancy(
                    "CASH_CHAIN",
                    "operation",
                    op_id,
                    str(running),
                    str(cash_before),
                    f"Операция #{op_id}: касса до {cash_before}, по журналу {running}",
                )
            )
        running += amount
        if cash_after != running:
            report.discrepancies.append(
                Discrepancy(
                    "CASH_CHAIN",
                    "operation",
                    op_id,
                    str(running),
                    str(cash_after),
                    f"Операция #{op_id}: касса после {cash_after}, по журналу {running}",
                )
            )
    if store.cash_balance != running:
        report.discrepancies.append(
            Discrepancy(
                "CASH",
                "store",
                store.id,
                str(running),
                str(store.cash_balance),
                f"Точка «{store.name}»: касса {store.cash_balance}, по журналу {running}",
            )
        )


def _check_stock_and_cost(game: Game, report: ReconcileReport) -> None:
    lines = (
        OperationLine.objects.filter(operation__game=game)
        .order_by("operation_id", "id")
        .values_list(
            "id",
            "operation__store_id",
            "product_id",
            "qty",
            "unit_cost",
            "stock_before",
            "stock_after",
        )
    )
    # (store_id, product_id) → [stock, avg_cost], пересчитанные из журнала
    replay: dict[tuple[int, int], list] = defaultdict(lambda: [0, Decimal("0")])
    for line_id, store_id, product_id, qty, unit_cost, stock_before, stock_after in lines:
        state = replay[(store_id, product_id)]
        stock, avg = state
        if stock_before != stock or stock_after != stock + qty:
            report.discrepancies.append(
                Discrepancy(
                    "STOCK_CHAIN",
                    "operation_line",
                    line_id,
                    str(stock),
                    str(stock_before),
                    f"Строка #{line_id}: остаток до {stock_before}, по журналу {stock}",
                )
            )
        if qty > 0:
            avg = moving_average_cost(stock, avg, qty, unit_cost)
        elif unit_cost != avg:
            report.discrepancies.append(
                Discrepancy(
                    "UNIT_COST",
                    "operation_line",
                    line_id,
                    str(avg),
                    str(unit_cost),
                    f"Строка #{line_id}: себестоимость {unit_cost}, средняя была {avg}",
                )
            )
        state[0], state[1] = stock + qty, avg

    store_products = StoreProduct.objects.filter(store__game=game).select_related(
        "product", "store"
    )
    seen: set[tuple[int, int]] = set()
    for sp in store_products:
        report.store_products_checked += 1
        key = (sp.store_id, sp.product_id)
        seen.add(key)
        stock, avg = replay.get(key, (0, Decimal("0")))
        label = f"«{sp.product.name}» в «{sp.store.name}»"
        if sp.stock != stock:
            report.discrepancies.append(
                Discrepancy(
                    "STOCK",
                    "store_product",
                    sp.id,
                    str(stock),
                    str(sp.stock),
                    f"{label}: остаток {sp.stock}, по журналу {stock}",
                )
            )
        if abs(sp.avg_cost - avg) > AVG_COST_TOLERANCE:
            report.discrepancies.append(
                Discrepancy(
                    "AVG_COST",
                    "store_product",
                    sp.id,
                    f"{avg:.4f}",
                    f"{sp.avg_cost:.4f}",
                    f"{label}: средняя себестоимость {sp.avg_cost}, по журналу {avg:.4f}",
                )
            )
    for store_id, product_id in replay.keys() - seen:
        report.discrepancies.append(
            Discrepancy(
                "STOCK",
                "store_product",
                0,
                str(replay[(store_id, product_id)][0]),
                "нет записи",
                f"В журнале есть движения товара #{product_id} в точке #{store_id}, "
                "но нет записи об этом товаре в точке",
            )
        )


def _check_owner_wallet(game: Game, report: ReconcileReport) -> None:
    wallet = OwnerWallet.objects.filter(game=game).first()
    if wallet is None:
        return
    by_withdrawals = (
        OwnerWithdrawal.objects.filter(wallet=wallet).aggregate(s=Sum("amount"))["s"] or ZERO
    )
    by_operations = ZERO - (
        Operation.objects.filter(game=game, type=OperationType.OWNER_WITHDRAWAL).aggregate(
            s=Sum("amount")
        )["s"]
        or ZERO
    )
    if wallet.balance != by_withdrawals or by_withdrawals != by_operations:
        report.discrepancies.append(
            Discrepancy(
                "OWNER_WALLET",
                "owner_wallet",
                wallet.id,
                str(by_operations),
                str(wallet.balance),
                f"У владельца {wallet.balance}, по изъятиям {by_withdrawals}, "
                f"по операциям журнала {by_operations}",
            )
        )
