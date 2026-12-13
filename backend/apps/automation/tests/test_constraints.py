import pytest
from django.db import IntegrityError, transaction

from apps.automation.models import AutomationRule, RuleAction, RuleTriggerLog, TriggerResult
from apps.common.errors import ImmutableRecordError

pytestmark = pytest.mark.django_db


def assert_db_rejects(fn, constraint: str) -> None:
    with pytest.raises(IntegrityError, match=constraint), transaction.atomic():
        fn()


@pytest.mark.parametrize(
    "params",
    [
        {"action": RuleAction.FIXED_QTY},  # нет order_qty
        {"action": RuleAction.FIXED_QTY, "order_qty": 0},
        {"action": RuleAction.UP_TO_COVER},  # нет cover_days
        {"action": RuleAction.UP_TO_COVER, "cover_days": 3, "order_qty": 10},  # лишний параметр
    ],
)
def test_rule_action_params_must_be_consistent(store, params):
    assert_db_rejects(
        lambda: AutomationRule.objects.create(store=store, threshold=10, **params),
        "rule_action_params_consistent",
    )


def test_valid_rules(store, product):
    AutomationRule.objects.create(
        store=store, product=product, threshold=10, action=RuleAction.FIXED_QTY, order_qty=20
    )
    AutomationRule.objects.create(
        store=store, threshold=5, action=RuleAction.UP_TO_COVER, cover_days=3
    )
    assert AutomationRule.objects.count() == 2


def test_trigger_log_is_append_only(store, product):
    rule = AutomationRule.objects.create(
        store=store, threshold=10, action=RuleAction.FIXED_QTY, order_qty=20
    )
    log = RuleTriggerLog.objects.create(
        rule=rule,
        product=product,
        game_day=1,
        stock_checked=15,
        threshold=10,
        qty_calculated=0,
        result=TriggerResult.SKIPPED,
        skip_reason="IN_TRANSIT",
        message="Уже есть заявка в пути",
    )
    with pytest.raises(ImmutableRecordError):
        RuleTriggerLog.objects.filter(pk=log.pk).update(message="x")
    with pytest.raises(ImmutableRecordError):
        log.delete()


def test_created_result_requires_order(store, product):
    rule = AutomationRule.objects.create(
        store=store, threshold=10, action=RuleAction.FIXED_QTY, order_qty=20
    )
    assert_db_rejects(
        lambda: RuleTriggerLog.objects.create(
            rule=rule,
            product=product,
            game_day=1,
            stock_checked=4,
            threshold=10,
            qty_calculated=20,
            result=TriggerResult.ORDER_CREATED,
            message="заказ",
        ),
        "ruletriggerlog_order_iff_created",
    )
