"""Движок автоправил: порог, товар в пути, цель запаса, место, деньги (резерв, REJECT/PARTIAL)."""

from decimal import Decimal

import pytest

from apps.automation.models import RuleTriggerLog, SkipReason, TriggerResult
from apps.automation.services.rules import create_rule, update_rule
from apps.common.enums import TriggeredBy
from apps.game.models import Game
from apps.game.services.day_cycle import next_day
from apps.procurement.models import OrderStatus, PurchaseOrder
from apps.procurement.services.orders import OrderItem, accept_order, create_order
from apps.reports.services.reconcile import reconcile
from apps.stores.models import Store
from conftest import cash_of, pid, restock, run_evening, stock_of, withdraw

pytestmark = pytest.mark.django_db

# Вода в магазине: спрос 14 × поток 3.0 = 42 шт./день; закупка 20 ₽; полка 250.


def water_rule(store: Store, **params):
    defaults = {"threshold": 10, "action": "FIXED_QTY", "order_qty": 20}
    defaults.update(params)
    return create_rule(store_id=store.id, product_id=pid("water"), **defaults)


def logs(rule) -> list[RuleTriggerLog]:
    return list(RuleTriggerLog.objects.filter(rule=rule).order_by("id"))


def rule_orders(rule):
    return PurchaseOrder.objects.filter(rule=rule)


# --- Порог ----------------------------------------------------------------------------------


def test_fires_below_threshold(shop_store):
    restock(shop_store, {"water": 5})
    rule = water_rule(shop_store)

    [event] = run_evening(shop_store)

    assert event["kind"] == "RULE_FIRED"
    assert f"Правило #{rule.id}: Вода питьевая 0,5 л 5 < 10 → заказ 20 шт." in event["message"]
    [order] = rule_orders(rule)
    assert (order.status, order.triggered_by, order.delivery_day) == (
        OrderStatus.CREATED,
        TriggeredBy.RULE,
        Game.objects.get(pk=shop_store.game_id).current_day + 1,
    )
    [log] = logs(rule)
    assert (log.result, log.qty_calculated, log.purchase_order_id) == (
        TriggerResult.ORDER_CREATED,
        20,
        order.id,
    )


def test_does_not_fire_at_or_above_threshold(shop_store):
    restock(shop_store, {"water": 10})
    rule = water_rule(shop_store)

    [event] = run_evening(shop_store)

    assert event["kind"] == "RULE_SKIPPED"
    assert not rule_orders(rule).exists()
    [log] = logs(rule)
    assert (log.result, log.skip_reason) == (TriggerResult.SKIPPED, SkipReason.ABOVE_THRESHOLD)
    assert "остаток 10 ≥ порога 10" in log.message


def test_disabled_rule_is_silent(shop_store):
    restock(shop_store, {"water": 5})
    rule = water_rule(shop_store)
    update_rule(rule_id=rule.id, is_active=False)

    assert run_evening(shop_store) == []
    assert logs(rule) == []


# --- Товар в пути ---------------------------------------------------------------------------


def test_in_transit_counts_and_only_missing_is_ordered(shop_store):
    restock(shop_store, {"water": 5})
    create_order(store_id=shop_store.id, items=[OrderItem(pid("water"), 3)])  # ручная, в пути
    rule = water_rule(shop_store, action="UP_TO_COVER", order_qty=None, cover_days=3)

    run_evening(shop_store)

    [log] = logs(rule)
    assert (log.stock_checked, log.in_transit, log.forecast_used) == (5, 3, Decimal("42.0000"))
    assert log.qty_calculated == 126 - 8  # цель 42 × 3 = 126, эффективный остаток 5 + 3


def test_enough_in_transit_skips_without_duplicate(shop_store):
    restock(shop_store, {"water": 5})
    create_order(store_id=shop_store.id, items=[OrderItem(pid("water"), 10)])
    rule = water_rule(shop_store)

    run_evening(shop_store)

    [log] = logs(rule)
    assert log.skip_reason == SkipReason.IN_TRANSIT
    assert "5 + в пути 10 = 15 ≥ порога 10" in log.message
    assert not rule_orders(rule).exists()


def test_no_duplicate_orders_across_days(shop_store):
    restock(shop_store, {"water": 5})
    rule = water_rule(shop_store, threshold=200, order_qty=30)

    for _ in range(3):
        summary = next_day()
        assert not summary.bankrupt

    per_day = list(rule_orders(rule).values_list("created_day", flat=True))
    assert len(per_day) == len(set(per_day))  # не больше одной заявки правила в день
    assert all(o.status == OrderStatus.DELIVERED for o in rule_orders(rule))


# --- Цель запаса и место ----------------------------------------------------------------------


def test_target_below_threshold_is_skipped_with_explanation(shop_store):
    restock(shop_store, {"water": 5})
    rule = water_rule(shop_store, threshold=50, action="UP_TO_COVER", order_qty=None, cover_days=1)

    run_evening(shop_store)

    [log] = logs(rule)
    assert log.skip_reason == SkipReason.TARGET_BELOW_THRESHOLD
    assert "цель запаса 42 шт." in log.message and "не выше порога 50" in log.message


def test_order_is_cut_to_free_capacity(shop_store):
    restock(shop_store, {"water": 240})
    rule = water_rule(shop_store, threshold=245, order_qty=50)

    run_evening(shop_store)

    [log] = logs(rule)
    assert (log.qty_wanted, log.qty_calculated) == (50, 10)
    assert "частично: 10 из 50 — не хватает места на полке" in log.message


def test_full_shelf_is_skipped(shop_store):
    restock(shop_store, {"water": 250})
    rule = water_rule(shop_store, threshold=300, order_qty=50)

    run_evening(shop_store)

    assert logs(rule)[0].skip_reason == SkipReason.NO_CAPACITY


# --- Деньги ---------------------------------------------------------------------------------


def _leave_cash(store: Store, amount: str) -> None:
    withdraw(store, str(cash_of(store) - Decimal(amount)))


def test_reserve_blocks_order(shop_store):
    restock(shop_store, {"water": 5})
    _leave_cash(shop_store, "11000.00")  # заказ 20 × 20 + доставка 300 = 700
    rule = water_rule(shop_store, reserve_days=3)  # резерв 3 × 3 500 = 10 500

    run_evening(shop_store)

    [log] = logs(rule)
    assert log.skip_reason == SkipReason.RESERVE
    assert "меньше резерва 10 500,00 ₽" in log.message
    assert not rule_orders(rule).exists()


def test_reserve_allows_order_when_enough_left(shop_store):
    restock(shop_store, {"water": 5})
    _leave_cash(shop_store, "11200.00")  # 11 200 − 700 = 10 500 = резерв
    rule = water_rule(shop_store, reserve_days=3)

    run_evening(shop_store)

    assert rule_orders(rule).count() == 1


def test_reject_policy_skips_when_not_enough_money(shop_store):
    restock(shop_store, {"water": 5})
    _leave_cash(shop_store, "1000.00")
    rule = water_rule(shop_store, order_qty=100)  # 2 000 + 300 > 1 000

    run_evening(shop_store)

    [log] = logs(rule)
    assert log.skip_reason == SkipReason.NO_FUNDS
    assert not rule_orders(rule).exists()


def test_partial_policy_orders_what_fits(shop_store):
    restock(shop_store, {"water": 5})
    _leave_cash(shop_store, "1000.00")
    rule = water_rule(shop_store, order_qty=100, on_insufficient_funds="PARTIAL")

    run_evening(shop_store)

    [log] = logs(rule)
    assert (log.qty_wanted, log.qty_calculated) == (100, 35)  # (1 000 − 300) / 20
    assert "частично: 35 из 100 — не хватает денег" in log.message
    assert rule_orders(rule).get().goods_amount == Decimal("700.00")


def test_planned_cash_counts_manual_orders_arriving_tomorrow(shop_store):
    restock(shop_store, {"water": 5, "gum": 5})
    _leave_cash(shop_store, "3000.00")
    create_order(store_id=shop_store.id, items=[OrderItem(pid("water"), 100)])  # 2 300 утром
    rule = create_rule(
        store_id=shop_store.id,
        product_id=pid("gum"),
        threshold=10,
        action="FIXED_QTY",
        order_qty=50,
    )  # 750 + 300 = 1 050 > 3 000 − 2 300

    run_evening(shop_store)

    [log] = logs(rule)
    assert log.skip_reason == SkipReason.NO_FUNDS
    assert "с учётом заявок в пути 700,00 ₽" in log.message


def test_rules_in_one_evening_share_the_planned_cash(shop_store):
    restock(shop_store, {"water": 5, "gum": 5})
    _leave_cash(shop_store, "1500.00")
    first = water_rule(shop_store, order_qty=30)  # 600 + 300 = 900
    second = create_rule(
        store_id=shop_store.id,
        product_id=pid("gum"),
        threshold=10,
        action="FIXED_QTY",
        order_qty=30,
    )  # 450 + 300 = 750 > 1 500 − 900

    run_evening(shop_store)

    assert rule_orders(first).count() == 1
    assert logs(second)[0].skip_reason == SkipReason.NO_FUNDS


# --- Перекрытие и правило «все товары» -------------------------------------------------------


def test_general_rule_one_order_for_all_products_and_override(shop_store):
    restock(shop_store, {"water": 5, "gum": 5, "chips": 100})
    general = create_rule(
        store_id=shop_store.id, product_id=None, threshold=10, action="FIXED_QTY", order_qty=20
    )
    specific = water_rule(shop_store, order_qty=40)

    events = run_evening(shop_store)

    [general_order] = rule_orders(general)
    assert [line.product.code for line in general_order.lines.all()] == ["gum"]
    assert general_order.delivery_fee == Decimal("300.00")  # одна доставка на заявку правила
    assert rule_orders(specific).get().lines.get().qty_requested == 40
    reasons = {log.product.code: log.skip_reason for log in logs(general)}
    assert reasons == {
        "water": SkipReason.OVERRIDDEN,
        "gum": "",
        "chips": SkipReason.ABOVE_THRESHOLD,
    }
    overridden = next(log for log in logs(general) if log.product.code == "water")
    assert f"перекрыто правилом #{specific.id}" in overridden.message
    assert [e["kind"] for e in events] == ["RULE_FIRED", "RULE_FIRED"]


# --- Утро: доставка и политика правила -------------------------------------------------------


def test_morning_delivery_shows_rule(shop_store):
    restock(shop_store, {"water": 5})
    rule = water_rule(shop_store, threshold=200)

    summary = next_day()

    fired = [e for e in summary.events if e.kind == "RULE_FIRED"]
    assert fired and f"Правило #{rule.id}" in fired[0].message
    [delivery] = summary.morning.deliveries
    assert (delivery.rule_id, delivery.status) == (rule.id, OrderStatus.DELIVERED)
    assert f"по правилу #{rule.id}" in summary.morning.events[0].message
    assert reconcile(shop_store.game).ok


@pytest.mark.parametrize(
    ("policy", "accepted", "delivered"), [("PARTIAL", True, 25), ("REJECT", False, 0)]
)
def test_morning_shortage_applies_rule_policy(shop_store, policy, accepted, delivered):
    restock(shop_store, {"water": 5})
    rule = water_rule(shop_store, order_qty=100, on_insufficient_funds=policy)
    run_evening(shop_store)  # заявка на 100 шт. (2 000 + 300)
    order = rule_orders(rule).get()
    _leave_cash(shop_store, "800.00")  # к «утру» денег меньше: (800 − 300) / 20 = 25

    result = accept_order(order_id=order.id)

    assert result.accepted is accepted
    order.refresh_from_db()
    assert order.lines.get().qty_delivered == delivered
    if accepted:
        assert result.partial
        assert stock_of(shop_store, "water") == 5 + 25
        assert cash_of(shop_store) == Decimal("0.00")
    else:
        assert order.status == OrderStatus.REJECTED
    assert reconcile(shop_store.game).ok


def test_manual_orders_stay_all_or_nothing(shop_store):
    _leave_cash(shop_store, "800.00")
    order = create_order(store_id=shop_store.id, items=[OrderItem(pid("water"), 100)])

    result = accept_order(order_id=order.id)

    assert not result.accepted
    assert order.__class__.objects.get(pk=order.pk).status == OrderStatus.REJECTED
