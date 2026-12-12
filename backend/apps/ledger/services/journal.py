"""Модуль журнала — единственная точка записи операций.

post_operations(store, specs) записывает пачку операций одной точки; post_operation(...) — обёртка
для одной операции. Обе в той же транзакции обновляют кэши: Store.cash_balance,
StoreProduct.stock, StoreProduct.avg_cost. Никакой другой код не создаёт операции и не трогает кэши.

Пачка обрабатывается строго последовательно, как цепочка одиночных вызовов: касса и остатки «до»
каждой операции равны «после» предыдущей, средняя себестоимость пересчитывается той же
moving_average_cost, проверки те же (касса ≥ 0, остаток ≥ 0, остаток ≤ вместимости). Отличие только
в количестве SQL: блокировка точки и её товаров — один раз, операции и строки — пакетной вставкой,
кэши — одним обновлением. Нарушение на любой операции пачки откатывает всю пачку (и транзакцию
вызывающего, например весь игровой день).

Блокировки (порядок одинаков во всех сервисах, поэтому дедлоков нет):
    Game (вызывающий сервис) → Store → StoreProduct по возрастанию id.
Повторная блокировка уже заблокированной в этой транзакции строки — no-op.

Проверки здесь — последняя линия защиты; сервисы проверяют то же самое раньше, чтобы дать
игроку понятное сообщение. CHECK-ограничения БД — ещё одна линия за этой.
"""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from django.db import transaction

from apps.automation.models import AutomationRule
from apps.common.enums import TriggeredBy
from apps.common.errors import (
    CapacityExceeded,
    InsufficientFunds,
    InsufficientStock,
    InvalidInput,
    ProductNotInStore,
)
from apps.common.money import format_rub, is_money, moving_average_cost, to_money
from apps.ledger.models import (
    INFLOW_TYPES,
    NO_CASH_TYPES,
    OUTFLOW_TYPES,
    Operation,
    OperationLine,
    OperationType,
)
from apps.procurement.models import PurchaseOrder
from apps.stores.models import Store, StoreProduct

# Типы операций со строками и знак qty в строках.
_INCOMING_LINE_TYPES = (OperationType.PURCHASE, OperationType.TRANSFER_IN)
_OUTGOING_LINE_TYPES = (OperationType.SALE, OperationType.TRANSFER_OUT)
# Для этих типов сумма операции = ± Σ line_amount.
_AMOUNT_FROM_LINES = {OperationType.SALE: 1, OperationType.PURCHASE: -1}


@dataclass(frozen=True)
class LineSpec:
    product_id: int
    qty: int  # знаковый: + приход, − расход
    unit_price: Decimal  # цена продажи/закупки; для перемещений 0
    # Себестоимость входящих единиц (для средней). None → unit_price. Для расхода не задаётся:
    # берётся текущий avg_cost точки.
    unit_cost: Decimal | None = None


@dataclass(frozen=True)
class OperationSpec:
    op_type: str
    amount: Decimal
    game_day: int
    triggered_by: str
    lines: Sequence[LineSpec] = ()
    expense_kind: str = ""
    rule: AutomationRule | None = None
    purchase_order: PurchaseOrder | None = None
    transfer_group: uuid.UUID | None = None
    batch_id: uuid.UUID | None = None
    comment: str = ""


def post_operations(*, store: Store, specs: Sequence[OperationSpec]) -> list[Operation]:
    """Записать пачку операций одной точки. Возвращает операции в порядке specs (с id)."""
    if not specs:
        return []
    for spec in specs:
        _validate_shape(spec.op_type, spec.amount, spec.lines, spec.triggered_by, spec.rule)

    with transaction.atomic():
        locked_store = Store.objects.select_for_update().get(pk=store.pk)
        product_ids = list(dict.fromkeys(ln.product_id for s in specs for ln in s.lines))
        store_products = _lock_store_products(locked_store, product_ids)

        cash = locked_store.cash_balance
        operations: list[Operation] = []
        lines_by_operation: list[list[OperationLine]] = []
        for spec in specs:
            cash_before = cash
            cash_after = cash_before + spec.amount
            if cash_after < 0:
                raise InsufficientFunds(
                    f"Недостаточно средств: нужно {format_rub(-spec.amount)}, "
                    f"есть {format_rub(cash_before)}",
                    details={"required": str(-spec.amount), "available": str(cash_before)},
                )
            # _build_line двигает кэш sp в памяти — следующая операция видит новый остаток.
            line_rows = [_build_line(ln, store_products[ln.product_id]) for ln in spec.lines]
            _validate_amount_matches_lines(spec.op_type, spec.amount, line_rows)
            operations.append(
                Operation(
                    game_id=locked_store.game_id,
                    store=locked_store,
                    type=spec.op_type,
                    expense_kind=spec.expense_kind,
                    game_day=spec.game_day,
                    amount=spec.amount,
                    cash_before=cash_before,
                    cash_after=cash_after,
                    triggered_by=spec.triggered_by,
                    rule=spec.rule,
                    purchase_order=spec.purchase_order,
                    transfer_group=spec.transfer_group,
                    batch_id=spec.batch_id,
                    comment=spec.comment,
                )
            )
            lines_by_operation.append(line_rows)
            cash = cash_after

        # PostgreSQL возвращает id из bulk_create — порядок id совпадает с порядком specs.
        Operation.objects.bulk_create(operations)
        all_lines = []
        for operation, line_rows in zip(operations, lines_by_operation, strict=True):
            for row in line_rows:
                row.operation = operation
            all_lines += line_rows
        OperationLine.objects.bulk_create(all_lines)

        locked_store.cash_balance = cash
        locked_store.save(update_fields=["cash_balance"])
        if store_products:
            StoreProduct.objects.bulk_update(store_products.values(), ["stock", "avg_cost"])

    return operations


def post_operation(
    *,
    store: Store,
    op_type: str,
    amount: Decimal,
    game_day: int,
    triggered_by: str,
    lines: Sequence[LineSpec] = (),
    expense_kind: str = "",
    rule: AutomationRule | None = None,
    purchase_order: PurchaseOrder | None = None,
    transfer_group: uuid.UUID | None = None,
    batch_id: uuid.UUID | None = None,
    comment: str = "",
) -> Operation:
    """Одна операция — обёртка над post_operations."""
    spec = OperationSpec(
        op_type=op_type,
        amount=amount,
        game_day=game_day,
        triggered_by=triggered_by,
        lines=lines,
        expense_kind=expense_kind,
        rule=rule,
        purchase_order=purchase_order,
        transfer_group=transfer_group,
        batch_id=batch_id,
        comment=comment,
    )
    return post_operations(store=store, specs=[spec])[0]


# --- внутреннее -----------------------------------------------------------------------------


def _validate_shape(
    op_type: str,
    amount: Decimal,
    lines: Sequence[LineSpec],
    triggered_by: str,
    rule: AutomationRule | None,
) -> None:
    """Ошибки программиста (не игрока) — ValueError."""
    if not is_money(amount):
        raise ValueError(f"amount должен иметь 2 знака после запятой: {amount}")
    if op_type in INFLOW_TYPES and amount <= 0:
        raise ValueError(f"{op_type}: amount должен быть > 0")
    if op_type in OUTFLOW_TYPES and amount >= 0:
        raise ValueError(f"{op_type}: amount должен быть < 0")
    if op_type in NO_CASH_TYPES and amount != 0:
        raise ValueError(f"{op_type}: amount должен быть 0")
    if (triggered_by == TriggeredBy.RULE) != (rule is not None):
        raise ValueError("rule задаётся тогда и только тогда, когда triggered_by=RULE")

    if op_type in _INCOMING_LINE_TYPES:
        expected_sign = 1
    elif op_type in _OUTGOING_LINE_TYPES:
        expected_sign = -1
    else:
        expected_sign = 0
    if expected_sign and not lines:
        raise ValueError(f"{op_type}: нужны позиции")
    if not expected_sign and lines:
        raise ValueError(f"{op_type}: позиции не допускаются")

    seen: set[int] = set()
    for spec in lines:
        if spec.qty == 0:
            raise InvalidInput("Количество в позиции не может быть 0")
        if (spec.qty > 0) != (expected_sign > 0):
            raise ValueError(f"{op_type}: неверный знак qty={spec.qty}")
        if spec.product_id in seen:
            raise InvalidInput("Товар повторяется в позициях операции")
        if not is_money(spec.unit_price) or spec.unit_price < 0:
            raise ValueError(f"Некорректная цена позиции: {spec.unit_price}")
        seen.add(spec.product_id)


def _lock_store_products(store: Store, product_ids: list[int]) -> dict[int, StoreProduct]:
    if not product_ids:
        return {}
    locked = (
        StoreProduct.objects.select_for_update()
        .select_related("product")
        .filter(store=store, product_id__in=product_ids)
        .order_by("id")
    )
    by_product = {sp.product_id: sp for sp in locked}
    missing = [pid for pid in product_ids if pid not in by_product]
    if missing:
        raise ProductNotInStore(
            f"Товара нет в ассортименте точки «{store.name}»",
            details={"product_ids": missing},
        )
    return by_product


def _build_line(spec: LineSpec, sp: StoreProduct) -> OperationLine:
    """Считает строку и сразу двигает кэш sp (сохраняется вызывающим после записи строк)."""
    stock_before = sp.stock
    stock_after = stock_before + spec.qty
    name = sp.product.name

    if stock_after < 0:
        raise InsufficientStock(
            f"Недостаточно товара «{name}»: нужно {-spec.qty}, есть {stock_before}",
            details={"product_id": sp.product_id, "required": -spec.qty, "available": stock_before},
        )
    if stock_after > sp.capacity:
        raise CapacityExceeded(
            f"«{name}» не помещается: вместимость {sp.capacity}, "
            f"после операции было бы {stock_after}",
            details={"product_id": sp.product_id, "capacity": sp.capacity, "stock": stock_before},
        )

    if spec.qty > 0:
        unit_cost = spec.unit_cost if spec.unit_cost is not None else spec.unit_price
        sp.avg_cost = moving_average_cost(stock_before, sp.avg_cost, spec.qty, unit_cost)
    else:
        unit_cost = sp.avg_cost  # себестоимость списанных единиц = текущая средняя
    sp.stock = stock_after

    return OperationLine(
        product_id=sp.product_id,
        qty=spec.qty,
        unit_price=spec.unit_price,
        unit_cost=unit_cost,
        line_amount=to_money(abs(spec.qty) * spec.unit_price),
        stock_before=stock_before,
        stock_after=stock_after,
    )


def _validate_amount_matches_lines(
    op_type: str, amount: Decimal, line_rows: list[OperationLine]
) -> None:
    sign = _AMOUNT_FROM_LINES.get(op_type)
    if sign is None:
        return
    expected = sign * sum((row.line_amount for row in line_rows), Decimal("0.00"))
    if amount != expected:
        raise ValueError(f"{op_type}: amount {amount} не совпадает с суммой позиций {expected}")
