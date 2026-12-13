"""Движок автоправил — шаг 4 next_day: вечером, после ежедневных расходов, заявки — на утро.

Для каждой точки активные правила проверяются в стабильном порядке (по id). По каждому товару:
  1. эффективный остаток = на складе + в пути (заявки CREATED); если он не ниже порога — пропуск
     (ABOVE_THRESHOLD или IN_TRANSIT, если порог «закрывает» именно товар в пути);
  2. сколько нужно: FIXED_QTY → N шт.; UP_TO_COVER → ceil(спрос × дни) − эффективный остаток,
     где спрос — forecasting.services.demand.expected_demand (в фазе 6 — прогноз). Если цель запаса
     не выше порога, правило бессмысленно — пропуск TARGET_BELOW_THRESHOLD (спрос меняется от цены
     и этапа, поэтому проверяется здесь, а не при сохранении правила);
  3. обрезка по месту на полке с учётом товара в пути (нет места — NO_CAPACITY);
  4. деньги: «плановая касса» = касса − стоимость всех заявок CREATED (утром их оплатят первыми,
     доставки идут по id заявки) − заявки, созданные правилами этим вечером. Резерв правила
     (расходы на N дней) нельзя тратить. Не хватает: REJECT — пропуск (NO_FUNDS / RESERVE),
     PARTIAL — сколько хватает.
Одно правило — одна заявка (правило «все товары» — одна заявка на все свои товары: одна доставка).
Правило на конкретный товар перекрывает правило «все товары» по этому товару (OVERRIDDEN).
Каждая проверка пишется в RuleTriggerLog — и срабатывание, и пропуск с причиной.
"""

import math
import uuid
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal

from apps.automation.models import (
    AutomationRule,
    InsufficientFundsPolicy,
    RuleAction,
    RuleTriggerLog,
    SkipReason,
    TriggerResult,
)
from apps.common.enums import Stage, TriggeredBy
from apps.common.money import format_rub
from apps.forecasting.services.demand import expected_demand
from apps.game.models import Game
from apps.game.services.access import is_stage_reached
from apps.procurement.models import OrderStatus, PurchaseOrder, PurchaseOrderLine
from apps.procurement.services.orders import OrderItem, create_order_locked
from apps.stores.models import Store, StoreProduct
from config.settings import game_rules as rules

ZERO = Decimal("0.00")


@dataclass
class _Candidate:
    sp: StoreProduct
    stock: int
    in_transit: int
    demand: Decimal
    target: int | None  # цель запаса для UP_TO_COVER
    wanted: int  # сколько нужно до обрезок
    qty: int  # сколько заказываем (после обрезки по месту и деньгам)


class _StoreEvening:
    """Состояние точки на вечер: полка, товар в пути, плановая касса, накопленные записи лога."""

    def __init__(self, game: Game, store: Store, day: int) -> None:
        self.game, self.store, self.day = game, store, day
        self.shelf = {
            sp.product_id: sp
            for sp in StoreProduct.objects.select_related("product")
            .filter(store=store, is_active=True)
            .order_by("id")
        }
        pending = PurchaseOrder.objects.filter(store=store, status=OrderStatus.CREATED)
        self.in_transit: Counter[int] = Counter()
        for line in PurchaseOrderLine.objects.filter(order__in=pending):
            self.in_transit[line.product_id] += line.qty_requested
        pending_cost = sum((o.goods_amount + o.delivery_fee for o in pending), ZERO)
        self.planned_cash = store.cash_balance - pending_cost
        self.daily_costs = store.daily_rent + store.daily_salary
        self.logs: list[RuleTriggerLog] = []

    def log(
        self,
        rule: AutomationRule,
        product_id: int,
        *,
        message: str,
        reason: str = "",
        stock: int = 0,
        in_transit: int = 0,
        demand: Decimal | None = None,
        wanted: int = 0,
        qty: int = 0,
        order: PurchaseOrder | None = None,
    ) -> None:
        self.logs.append(
            RuleTriggerLog(
                rule=rule,
                product_id=product_id,
                game_day=self.day,
                stock_checked=stock,
                in_transit=in_transit,
                threshold=rule.threshold,
                forecast_used=demand,
                qty_wanted=wanted,
                qty_calculated=qty,
                result=TriggerResult.ORDER_CREATED if order else TriggerResult.SKIPPED,
                skip_reason="" if order else reason,
                purchase_order=order,
                message=message,
            )
        )


def run_automation_rules(game: Game, *, day: int, batch_id: uuid.UUID) -> list[dict[str, str]]:
    """Вызывающий (next_day) держит блокировку game. Возвращает события для сводки дня."""
    if not is_stage_reached(game, Stage.SHOP):
        return []
    events: list[dict[str, str]] = []
    for store in Store.objects.select_for_update().filter(game=game).order_by("id"):
        active = list(
            AutomationRule.objects.filter(store=store, is_active=True)
            .select_related("product")
            .order_by("id")
        )
        if not active:
            continue
        evening = _StoreEvening(game, store, day)
        specific = {r.product_id: r for r in active if r.product_id is not None}
        for rule in active:
            events.append(_run_rule(evening, rule, specific))
        RuleTriggerLog.objects.bulk_create(evening.logs)
    return events


def _run_rule(
    evening: _StoreEvening, rule: AutomationRule, specific: dict[int, AutomationRule]
) -> dict[str, str]:
    targets = [rule.product_id] if rule.product_id is not None else list(evening.shelf)
    candidates: list[_Candidate] = []
    skips: Counter[str] = Counter()
    first_skip = ""

    def skip(product_id: int, reason: str, message: str, **fields) -> None:
        nonlocal first_skip
        evening.log(rule, product_id, reason=reason, message=message, **fields)
        skips[reason] += 1
        first_skip = first_skip or message

    for product_id in targets:
        sp = evening.shelf.get(product_id)
        if sp is None:
            skip(product_id, SkipReason.NOT_IN_ASSORTMENT, "товара нет в ассортименте точки")
            continue
        name = sp.product.name
        if rule.product_id is None and product_id in specific:
            skip(
                product_id,
                SkipReason.OVERRIDDEN,
                f"{name}: перекрыто правилом #{specific[product_id].id} на этот товар",
            )
            continue
        stock, transit = sp.stock, evening.in_transit[product_id]
        effective = stock + transit
        demand = expected_demand(sp, evening.game)
        state = {"stock": stock, "in_transit": transit, "demand": demand}
        if effective >= rule.threshold:
            if stock < rule.threshold:
                skip(
                    product_id,
                    SkipReason.IN_TRANSIT,
                    f"{name}: {stock} + в пути {transit} = {effective} ≥ порога {rule.threshold}",
                    **state,
                )
            else:
                skip(
                    product_id,
                    SkipReason.ABOVE_THRESHOLD,
                    f"{name}: остаток {stock} ≥ порога {rule.threshold}",
                    **state,
                )
            continue

        target = None
        if rule.action == RuleAction.FIXED_QTY:
            wanted = rule.order_qty
        else:
            target = math.ceil(demand * rule.cover_days)
            if target <= rule.threshold:
                skip(
                    product_id,
                    SkipReason.TARGET_BELOW_THRESHOLD,
                    f"{name}: цель запаса {target} шт. (спрос ~{demand}/день × {rule.cover_days} "
                    f"дн.) не выше порога {rule.threshold} — правило ничего не закажет; увеличьте "
                    "дни запаса или снизьте порог",
                    **state,
                )
                continue
            wanted = target - effective
        free = sp.capacity - effective
        if free <= 0:
            skip(
                product_id,
                SkipReason.NO_CAPACITY,
                f"{name}: полка заполнена (вместимость {sp.capacity}, на складе {stock}, "
                f"в пути {transit})",
                wanted=wanted,
                **state,
            )
            continue
        candidates.append(_Candidate(sp, stock, transit, demand, target, wanted, min(wanted, free)))

    ordered = _fit_budget(evening, rule, candidates, skip) if candidates else []
    if ordered:
        return _place_order(evening, rule, ordered)
    return _skipped_event(rule, skips, first_skip)


def _cost(candidates: list[_Candidate]) -> Decimal:
    goods = sum((c.qty * c.sp.product.purchase_price for c in candidates), ZERO)
    return goods + rules.DELIVERY_FEE


def _fit_budget(evening: _StoreEvening, rule: AutomationRule, candidates, skip) -> list[_Candidate]:
    """Деньги: плановая касса минус резерв правила.

    REJECT — всё или ничего, PARTIAL — сколько хватает.
    """
    reserve = evening.daily_costs * rule.reserve_days if rule.reserve_days else ZERO
    available = evening.planned_cash - reserve
    full_cost = _cost(candidates)
    if full_cost <= available:
        return candidates

    reason = (
        SkipReason.RESERVE
        if reserve > 0 and full_cost <= evening.planned_cash
        else SkipReason.NO_FUNDS
    )
    if reason == SkipReason.RESERVE:
        why = (
            f"после оплаты {format_rub(full_cost)} в кассе осталось бы "
            f"{format_rub(evening.planned_cash - full_cost)} — "
            f"меньше резерва {format_rub(reserve)} "
            f"(расходы на {rule.reserve_days} дн.)"
        )
    else:
        why = (
            f"нужно {format_rub(full_cost)} с доставкой, в кассе с учётом заявок в пути "
            f"{format_rub(evening.planned_cash)}"
        )

    ordered: list[_Candidate] = []
    if rule.on_insufficient_funds == InsufficientFundsPolicy.PARTIAL:
        budget = available - rules.DELIVERY_FEE
        for c in candidates:
            price = c.sp.product.purchase_price
            take = min(c.qty, int(budget // price)) if budget > 0 else 0
            if take > 0:
                c.qty = take
                budget -= take * price
                ordered.append(c)
    for c in candidates:
        if c not in ordered:
            skip(
                c.sp.product_id,
                reason,
                f"{c.sp.product.name}: {why}",
                stock=c.stock,
                in_transit=c.in_transit,
                demand=c.demand,
                wanted=c.wanted,
            )
    return ordered


def _place_order(
    evening: _StoreEvening, rule: AutomationRule, ordered: list[_Candidate]
) -> dict[str, str]:
    order = create_order_locked(
        evening.game,
        evening.store,
        [OrderItem(c.sp.product_id, c.qty) for c in ordered],
        triggered_by=TriggeredBy.RULE,
        rule=rule,
    )
    total = order.goods_amount + order.delivery_fee
    evening.planned_cash -= total
    parts = []
    for c in ordered:
        evening.in_transit[c.sp.product_id] += c.qty
        transit = f" + в пути {c.in_transit}" if c.in_transit else ""
        text = f"{c.sp.product.name} {c.stock}{transit} < {rule.threshold} → заказ {c.qty} шт."
        if c.target is not None:
            text += f" (до запаса на {rule.cover_days} дн. ≈ {c.target} шт.)"
        if c.qty < c.wanted:
            text += f", частично: {c.qty} из {c.wanted} — {_shortage_reason(c)}"
        parts.append(text)
        evening.log(
            rule,
            c.sp.product_id,
            message=text,
            stock=c.stock,
            in_transit=c.in_transit,
            demand=c.demand,
            wanted=c.wanted,
            qty=c.qty,
            order=order,
        )
    return {
        "kind": "RULE_FIRED",
        "message": f"Правило #{rule.id}: {'; '.join(parts)} → заявка #{order.id}, "
        f"~{format_rub(total)} с доставкой, придёт утром",
    }


def _shortage_reason(c: _Candidate) -> str:
    free = c.sp.capacity - c.stock - c.in_transit
    return "не хватает места на полке" if c.qty == free else "не хватает денег"


_REASON_SHORT = {
    SkipReason.ABOVE_THRESHOLD: "выше порога",
    SkipReason.IN_TRANSIT: "хватает с учётом пути",
    SkipReason.TARGET_BELOW_THRESHOLD: "цель ниже порога",
    SkipReason.NO_CAPACITY: "нет места",
    SkipReason.RESERVE: "резерв денег",
    SkipReason.NO_FUNDS: "не хватает денег",
    SkipReason.OVERRIDDEN: "перекрыто правилом на товар",
    SkipReason.NOT_IN_ASSORTMENT: "нет в ассортименте",
}


def _skipped_event(rule: AutomationRule, skips: Counter[str], first: str) -> dict[str, str]:
    if not skips:
        return {
            "kind": "RULE_SKIPPED",
            "message": f"Правило #{rule.id}: в ассортименте нет товаров",
        }
    if sum(skips.values()) == 1:
        return {"kind": "RULE_SKIPPED", "message": f"Правило #{rule.id}: {first}"}
    summary = ", ".join(f"{_REASON_SHORT[r]} — {n}" for r, n in skips.most_common())
    return {
        "kind": "RULE_SKIPPED",
        "message": f"Правило #{rule.id} (все товары): заказ не нужен — {summary}",
    }
