"""Игровой цикл: next_day (один день = одна транзакция) и simulate (N дней подряд).

Порядок обработки текущего дня D:
  1. покупатели (детерминированно от seed, дня и номера точки);
  2. ежедневные расходы — при нехватке денег банкротство и остановка (день не сдвигается,
     утренних доставок нет);
  3. автоправила (хук, фаза 5) — создают заявки на завтра;
  4. адаптация спроса (хук, фаза 6);
  5. current_day = D + 1;
  6. утро дня D+1: доставка заявок с delivery_day ≤ D+1 — от автоправил и ручных, которые игрок не
     принял сам. После нажатия «Следующий день» игрок уже видит товар на полке.
Операции утренних доставок относятся к дню D+1 (game_day = D+1) и в результат дня D не входят.
Все операции проходят через модуль журнала (post_operations) и помечаются одним batch_id.
"""

import uuid
from collections import Counter
from dataclasses import dataclass, field
from decimal import Decimal

from django.conf import settings
from django.db import transaction

from apps.automation.services.rules_engine import run_automation_rules
from apps.common.enums import TriggeredBy
from apps.common.errors import InvalidInput
from apps.common.money import format_rub
from apps.forecasting.services.adaptation import update_forecasts
from apps.game.models import Game
from apps.game.services.access import get_active_game, lock_game_for_action
from apps.game.services.customers import Offer, day_rng, generate_customers
from apps.ledger.models import LostSale, Operation, OperationType
from apps.ledger.services.expenses import charge_daily_expenses_locked
from apps.ledger.services.journal import LineSpec, OperationSpec, post_operations
from apps.procurement.models import OrderStatus, PurchaseOrder
from apps.procurement.services.orders import accept_order_locked
from apps.reports.services.reconcile import ReconcileReport, reconcile
from apps.reports.services.summary import build_summary
from apps.stores.models import Store, StoreProduct
from config.settings import game_rules as rules

ZERO = Decimal("0.00")


# --- Сводка дня (для UI) --------------------------------------------------------------------


@dataclass
class CustomerStats:
    total: int = 0  # пришло покупателей
    served_full: int = 0  # купили всё, что хотели
    served_partial: int = 0  # купили часть (остального не было)
    left_empty: int = 0  # ушли без покупки
    units_sold: int = 0
    units_lost: int = 0


@dataclass(frozen=True)
class DeliveryInfo:
    order_id: int
    store_id: int
    rule_id: int | None  # какое автоправило создало заявку (None — ручная/системная)
    status: str
    items_qty: int
    items_delivered: int
    partial: bool
    goods_amount: Decimal
    delivery_fee: Decimal
    reject_code: str
    reject_reason: str


@dataclass(frozen=True)
class LostSaleInfo:
    store_id: int
    product_id: int
    product_name: str
    qty: int


@dataclass(frozen=True)
class DayEvent:
    kind: str  # DELIVERED, REJECTED, SOLD_OUT, BANKRUPTCY, CASH_WARNING, RULE…, ADAPTATION…
    message: str


@dataclass
class MorningDeliveries:
    """Утренние доставки следующего дня (выполняются в конце обработки дня D)."""

    day: int  # D+1 — день, к которому относятся операции доставки
    deliveries: list[DeliveryInfo] = field(default_factory=list)
    events: list[DayEvent] = field(default_factory=list)
    delivered_count: int = 0
    rejected_count: int = 0
    paid: Decimal = ZERO  # оплачено за доставленные заявки (товар + доставка)


@dataclass
class DaySummary:
    day: int
    current_day: int  # день партии после обработки (D+1, при банкротстве — D)
    batch_id: uuid.UUID
    customers: CustomerStats
    sales_count: int
    revenue: Decimal
    cogs: Decimal
    expenses: dict[str, Decimal]
    expenses_total: Decimal
    result: Decimal
    cash_before: Decimal  # сумма касс точек до обработки дня
    cash_end_of_day: Decimal  # после расходов дня D, до утренних доставок
    cash_after: Decimal  # после утренних доставок — то, что игрок видит в начале дня D+1
    operations_count: int  # всех операций за обработку (день D + утро D+1)
    morning: MorningDeliveries | None = None  # None при банкротстве
    lost_sales: list[LostSaleInfo] = field(default_factory=list)
    events: list[DayEvent] = field(default_factory=list)
    bankrupt: bool = False
    bankruptcy_reason: str = ""
    cash_warning: bool = False


# --- next_day -------------------------------------------------------------------------------


def next_day(
    *,
    seed: int | None = None,
    batch_id: uuid.UUID | None = None,
    triggered_by: str = TriggeredBy.SIMULATION,
) -> DaySummary:
    """Обработать текущий день активной партии. seed — подмена seed партии для генератора."""
    batch_id = batch_id or uuid.uuid4()
    with transaction.atomic():
        game = lock_game_for_action()
        day = game.current_day
        rng_seed = game.seed if seed is None else seed
        cash_before = _total_cash(game)
        operations_before = Operation.objects.filter(game=game).count()
        events: list[DayEvent] = []

        customers, sales_count, observations, lost = _serve_customers(
            game, day, rng_seed, triggered_by, batch_id, events
        )

        expenses = charge_daily_expenses_locked(game, triggered_by=triggered_by, batch_id=batch_id)
        if expenses.bankrupt:
            events.append(DayEvent("BANKRUPTCY", expenses.message))
        else:
            events += [
                DayEvent(e["kind"], e["message"])
                for e in run_automation_rules(game, day=day, batch_id=batch_id)
            ]
            events += [
                DayEvent(e["kind"], e["message"])
                for e in update_forecasts(game, day=day, observations=observations)
            ]
        period = build_summary(game, from_day=day, to_day=day)
        cash_end_of_day = _total_cash(game)
        morning = None
        if not expenses.bankrupt:
            game.current_day = day + 1
            game.save(update_fields=["current_day"])
            morning = _deliver_due_orders(game, game.current_day, triggered_by, batch_id)

        cash_warning = _cash_warning(game, events) if not expenses.bankrupt else False
        return DaySummary(
            day=day,
            current_day=game.current_day,
            batch_id=batch_id,
            customers=customers,
            sales_count=sales_count,
            revenue=period.revenue,
            cogs=period.cogs,
            expenses=period.expenses,
            expenses_total=period.expenses_total,
            result=period.result,
            cash_before=cash_before,
            cash_end_of_day=cash_end_of_day,
            cash_after=_total_cash(game),
            operations_count=Operation.objects.filter(game=game).count() - operations_before,
            morning=morning,
            lost_sales=lost,
            events=events,
            bankrupt=expenses.bankrupt,
            bankruptcy_reason=expenses.message if expenses.bankrupt else "",
            cash_warning=cash_warning,
        )


def _total_cash(game: Game) -> Decimal:
    return sum(Store.objects.filter(game=game).values_list("cash_balance", flat=True), ZERO)


def _deliver_due_orders(
    game: Game, day: int, triggered_by: str, batch_id: uuid.UUID
) -> MorningDeliveries:
    """Доставка заявок с delivery_day ≤ day (день уже сдвинут на утро D+1)."""
    morning = MorningDeliveries(day=day)
    orders = (
        PurchaseOrder.objects.select_for_update()
        .filter(store__game=game, status=OrderStatus.CREATED, delivery_day__lte=day)
        .order_by("id")
    )
    for order in orders:
        result = accept_order_locked(game, order, triggered_by=triggered_by, batch_id=batch_id)
        lines = list(order.lines.all())
        items_qty = sum(line.qty_requested for line in lines)
        delivered = sum(line.qty_delivered for line in lines)
        morning.deliveries.append(
            DeliveryInfo(
                order_id=order.id,
                store_id=order.store_id,
                rule_id=order.rule_id,
                status=order.status,
                items_qty=items_qty,
                items_delivered=delivered,
                partial=result.partial,
                goods_amount=order.goods_amount,
                delivery_fee=order.delivery_fee,
                reject_code=order.reject_code,
                reject_reason=order.reject_reason,
            )
        )
        source = f" по правилу #{order.rule_id}" if order.rule_id else ""
        if result.accepted:
            paid = -sum((op.amount for op in result.operations), ZERO)
            morning.delivered_count += 1
            morning.paid += paid
            amount = (
                f"{delivered} шт."
                if not result.partial
                else f"частично {delivered} из {items_qty} шт. (не хватило денег)"
            )
            morning.events.append(
                DayEvent(
                    "DELIVERED",
                    f"Утро дня {day}: заявка #{order.id}{source} доставлена — {amount}, "
                    f"{format_rub(-paid)}",
                )
            )
        else:
            morning.rejected_count += 1
            morning.events.append(
                DayEvent(
                    "REJECTED",
                    f"Утро дня {day}: заявка #{order.id}{source} отклонена — {order.reject_reason}",
                )
            )
    return morning


def _serve_customers(
    game: Game,
    day: int,
    rng_seed: int,
    triggered_by: str,
    batch_id: uuid.UUID,
    events: list[DayEvent],
) -> tuple[CustomerStats, int, dict[tuple[int, int], tuple[int, int]], list[LostSaleInfo]]:
    """Покупатели всех точек. Каждый покупатель с покупкой — одна операция SALE (один чек).

    Чеки точки собираются в список и записываются одной пачкой post_operations (или по одному,
    если LEDGER_BATCH_WRITES=False) — результат в журнале одинаков.
    """
    batch_writes = getattr(settings, "LEDGER_BATCH_WRITES", True)
    stats = CustomerStats()
    sales_count = 0
    observations: dict[tuple[int, int], tuple[int, int]] = {}
    lost_info: list[LostSaleInfo] = []
    flow = rules.STAGE_PARAMS[game.stage].customer_flow_multiplier

    stores = Store.objects.select_for_update().filter(game=game).order_by("id")
    for store_number, store in enumerate(stores, start=1):
        shelf = list(
            StoreProduct.objects.select_for_update()
            .select_related("product")
            .filter(store=store, is_active=True)
            .order_by("id")
        )
        if not shelf:
            continue
        offers = [
            Offer(
                product_id=sp.product_id,
                code=sp.product.code,
                base_demand=sp.product.base_demand,
                base_sale_price=sp.product.base_sale_price,
                sale_price=sp.sale_price,
            )
            for sp in shelf
        ]
        baskets = generate_customers(day_rng(rng_seed, day, store_number), offers, flow)
        stock = {sp.product_id: sp.stock for sp in shelf}
        price = {sp.product_id: sp.sale_price for sp in shelf}
        names = {sp.product_id: sp.product.name for sp in shelf}
        sold: Counter[int] = Counter()
        lost: Counter[int] = Counter()
        checks: list[OperationSpec] = []

        for basket in baskets:
            stats.total += 1
            lines = []
            missing = False
            for product_id, wanted in sorted(basket.items()):
                take = min(wanted, stock[product_id])
                if take < wanted:
                    lost[product_id] += wanted - take
                    missing = True
                if take > 0:
                    lines.append(
                        LineSpec(product_id=product_id, qty=-take, unit_price=price[product_id])
                    )
                    stock[product_id] -= take
                    sold[product_id] += take
                    if stock[product_id] == 0:
                        events.append(
                            DayEvent(
                                "SOLD_OUT", f"«{names[product_id]}» закончился в «{store.name}»"
                            )
                        )
            if not lines:
                stats.left_empty += 1
                continue
            check = OperationSpec(
                op_type=OperationType.SALE,
                amount=sum((-ln.qty * ln.unit_price for ln in lines), ZERO),
                game_day=day,
                triggered_by=triggered_by,
                lines=lines,
                batch_id=batch_id,
                comment="Покупатель",
            )
            if batch_writes:
                checks.append(check)
            else:
                post_operations(store=store, specs=[check])
            sales_count += 1
            if missing:
                stats.served_partial += 1
            else:
                stats.served_full += 1

        post_operations(store=store, specs=checks)
        LostSale.objects.bulk_create(
            LostSale(store=store, product_id=pid, game_day=day, qty=qty, batch_id=batch_id)
            for pid, qty in sorted(lost.items())
        )
        stats.units_sold += sum(sold.values())
        stats.units_lost += sum(lost.values())
        lost_info += [
            LostSaleInfo(store.id, pid, names[pid], qty) for pid, qty in sorted(lost.items())
        ]
        for sp in shelf:
            observations[(store.id, sp.product_id)] = (sold[sp.product_id], lost[sp.product_id])

    return stats, sales_count, observations, lost_info


def _cash_warning(game: Game, events: list[DayEvent]) -> bool:
    warning = False
    for store in Store.objects.filter(game=game).order_by("id"):
        daily = store.daily_rent + store.daily_salary
        horizon = daily * rules.CASH_WARNING_DAYS
        if daily > 0 and store.cash_balance < horizon:
            warning = True
            events.append(
                DayEvent(
                    "CASH_WARNING",
                    f"«{store.name}»: в кассе {format_rub(store.cash_balance)} — меньше расходов "
                    f"на {rules.CASH_WARNING_DAYS} дня ({format_rub(horizon)})",
                )
            )
    return warning


# --- simulate -------------------------------------------------------------------------------


@dataclass(frozen=True)
class SimulatedDay:
    day: int
    customers: int
    units_sold: int
    units_lost: int
    revenue: Decimal
    result: Decimal
    cash_after: Decimal
    bankrupt: bool


@dataclass
class SimulationResult:
    batch_id: uuid.UUID
    days_requested: int
    days_simulated: int
    start_day: int
    end_day: int  # последний обработанный день
    current_day: int
    bankrupt: bool
    bankrupt_day: int | None
    stopped_reason: str
    operations_count: int
    customers_total: int
    units_sold: int
    units_lost: int
    revenue: Decimal
    result: Decimal
    days: list[SimulatedDay]
    reconcile: ReconcileReport
    message: str


def simulate(*, days: int, seed: int | None = None) -> SimulationResult:
    """N раз next_day (каждый день — своя транзакция), остановка при банкротстве, затем сверка."""
    if not 1 <= days <= rules.MAX_SIMULATE_DAYS:
        raise InvalidInput(
            f"Количество дней — от 1 до {rules.MAX_SIMULATE_DAYS}",
            details={"days": days, "max": rules.MAX_SIMULATE_DAYS},
        )
    if seed is not None and seed < 0:
        raise InvalidInput("seed не может быть отрицательным")

    batch_id = uuid.uuid4()
    start_day = get_active_game().current_day
    summaries: list[DaySummary] = []
    for _ in range(days):
        summary = next_day(seed=seed, batch_id=batch_id)
        summaries.append(summary)
        if summary.bankrupt:
            break

    game = Game.objects.get(pk=get_active_game().pk)
    last = summaries[-1]
    period = build_summary(game, from_day=start_day, to_day=last.day)
    report = reconcile(game)
    operations_count = Operation.objects.filter(batch_id=batch_id).count()
    message = (
        f"Остановлено на дне {last.day}: банкротство. "
        if last.bankrupt
        else f"Симуляция {len(summaries)} дн. (дни {start_day}–{last.day}). "
    ) + f"Операций: {operations_count}, расхождений: {len(report.discrepancies)}"

    return SimulationResult(
        batch_id=batch_id,
        days_requested=days,
        days_simulated=len(summaries),
        start_day=start_day,
        end_day=last.day,
        current_day=game.current_day,
        bankrupt=last.bankrupt,
        bankrupt_day=last.day if last.bankrupt else None,
        stopped_reason="BANKRUPTCY" if last.bankrupt else "",
        operations_count=operations_count,
        customers_total=sum(s.customers.total for s in summaries),
        units_sold=sum(s.customers.units_sold for s in summaries),
        units_lost=sum(s.customers.units_lost for s in summaries),
        revenue=period.revenue,
        result=period.result,
        days=[
            SimulatedDay(
                day=s.day,
                customers=s.customers.total,
                units_sold=s.customers.units_sold,
                units_lost=s.customers.units_lost,
                revenue=s.revenue,
                result=s.result,
                cash_after=s.cash_after,
                bankrupt=s.bankrupt,
            )
            for s in summaries
        ],
        reconcile=report,
        message=message,
    )
