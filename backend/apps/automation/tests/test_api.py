import pytest

from apps.game.services.day_cycle import next_day
from conftest import pid, restock

pytestmark = pytest.mark.django_db


def _create(api_client, store, **fields):
    body = {
        "store": store.id,
        "product": pid("water"),
        "threshold": 200,
        "action": "FIXED_QTY",
        "order_qty": 20,
    }
    body.update(fields)
    return api_client.post("/api/rules/", body, format="json")


def test_create_list_and_fired_count(api_client, shop_store):
    restock(shop_store, {"water": 5})
    created = _create(api_client, shop_store)
    assert created.status_code == 201, created.json()
    rule = created.json()
    assert (rule["product_name"], rule["action_display"], rule["fired_count"]) == (
        "Вода питьевая 0,5 л",
        "Заказать N шт.",
        0,
    )

    next_day()

    [listed] = api_client.get("/api/rules/").json()["results"]
    assert listed["fired_count"] == 1
    assert listed["last_fired_day"] == 8


def test_disable_instead_of_delete(api_client, shop_store):
    restock(shop_store, {"water": 5})
    rule_id = _create(api_client, shop_store).json()["id"]

    assert api_client.delete(f"/api/rules/{rule_id}/").status_code == 405
    patched = api_client.patch(f"/api/rules/{rule_id}/", {"is_active": False}, format="json")

    assert patched.status_code == 200
    assert patched.json()["is_active"] is False


def test_conflict_is_409(api_client, shop_store):
    restock(shop_store, {"water": 5})
    _create(api_client, shop_store)

    response = _create(api_client, shop_store, threshold=50)

    assert response.status_code == 409
    assert response.json()["code"] == "RULE_CONFLICT"


def test_kiosk_is_feature_locked(api_client, kiosk):
    response = _create(api_client, kiosk)

    assert response.status_code == 409
    assert response.json()["code"] == "FEATURE_LOCKED"


def test_rule_logs_with_filters(api_client, shop_store):
    restock(shop_store, {"water": 5, "gum": 100})
    rule_id = _create(api_client, shop_store, product=None, threshold=10).json()["id"]
    next_day()

    all_logs = api_client.get("/api/rule-logs/", {"rule": rule_id}).json()
    assert all_logs["count"] == 2
    created = api_client.get("/api/rule-logs/", {"result": "ORDER_CREATED"}).json()["results"]
    assert [log["product_name"] for log in created] == ["Вода питьевая 0,5 л"]
    assert created[0]["order_status"] == "DELIVERED"
    skipped = api_client.get("/api/rule-logs/", {"skip_reason": "ABOVE_THRESHOLD"}).json()
    assert [log["product_name"] for log in skipped["results"]] == ["Жевательная резинка"]
    assert api_client.get("/api/rule-logs/", {"day_from": 9}).json()["count"] == 0


def test_store_products_show_covering_rule_and_demand(api_client, shop_store):
    restock(shop_store, {"water": 5})
    rule_id = _create(api_client, shop_store).json()["id"]

    [water] = api_client.get("/api/store-products/", {"store": shop_store.id}).json()["results"]

    assert water["automation_rule"] == rule_id
    assert water["expected_demand"] == "42.00"
