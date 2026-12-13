"""Сервис правил: этап (FEATURE_LOCKED), конфликты (вариант B), проверки параметров."""

import pytest

from apps.automation.models import RuleAction
from apps.automation.services.rules import create_rule, update_rule
from apps.common.errors import FeatureLocked, InvalidInput, ProductNotInStore, RuleConflict
from conftest import pid, restock

pytestmark = pytest.mark.django_db


def make(store, product=None, **params):
    defaults = {"threshold": 10, "action": RuleAction.FIXED_QTY, "order_qty": 20}
    defaults.update(params)
    product_id = pid(product) if product else None
    return create_rule(store_id=store.id, product_id=product_id, **defaults)


def test_automation_locked_in_kiosk(kiosk):
    with pytest.raises(FeatureLocked) as exc:
        make(kiosk, "water")
    assert "откроются на этапе «Магазин»" in exc.value.message


def test_two_rules_for_same_product_conflict(shop_store):
    restock(shop_store, {"water": 5})
    first = make(shop_store, "water")

    with pytest.raises(RuleConflict) as exc:
        make(shop_store, "water", threshold=50)
    assert exc.value.details == {"conflicting_rule_id": first.id}


def test_two_general_rules_conflict(shop_store):
    make(shop_store)
    with pytest.raises(RuleConflict):
        make(shop_store, threshold=99)


def test_general_and_specific_rules_coexist(shop_store):
    restock(shop_store, {"water": 5})
    make(shop_store)
    make(shop_store, "water")  # конкретное перекрывает общее — не конфликт


def test_disabled_rule_does_not_conflict_but_enabling_it_does(shop_store):
    restock(shop_store, {"water": 5})
    first = make(shop_store, "water")
    update_rule(rule_id=first.id, is_active=False)
    make(shop_store, "water")  # второе правило можно, первое выключено

    with pytest.raises(RuleConflict):
        update_rule(rule_id=first.id, is_active=True)


def test_rule_requires_product_in_assortment(shop_store):
    with pytest.raises(ProductNotInStore):
        make(shop_store, "milk")


@pytest.mark.parametrize(
    "params",
    [
        {"action": RuleAction.FIXED_QTY, "order_qty": None},
        {"action": RuleAction.UP_TO_COVER, "order_qty": None, "cover_days": None},
        {"threshold": 0},
        {"reserve_days": 0},
    ],
)
def test_invalid_params(shop_store, params):
    with pytest.raises(InvalidInput):
        make(shop_store, **params)


def test_switching_action_drops_other_parameter(shop_store):
    rule = make(shop_store)

    updated = update_rule(rule_id=rule.id, action=RuleAction.UP_TO_COVER, cover_days=3)

    assert (updated.action, updated.cover_days, updated.order_qty) == ("UP_TO_COVER", 3, None)
