from decimal import Decimal

import pytest

from apps.procurement.models import OrderStatus
from conftest import ledger_snapshot, pid, withdraw

pytestmark = pytest.mark.django_db


def _create(api_client, store, items):
    return api_client.post(
        "/api/purchase-orders/",
        {"store": store.id, "items": [{"product": pid(c), "qty": q} for c, q in items.items()]},
        format="json",
    )


def test_create_and_accept_order(api_client, empty_kiosk):
    created = _create(api_client, empty_kiosk, {"water": 10})
    assert created.status_code == 201, created.json()
    order = created.json()
    assert order["status"] == OrderStatus.CREATED
    assert order["total_amount"] == "500.00"
    assert order["lines"][0]["product_name"] == "Вода питьевая 0,5 л"

    accepted = api_client.post(f"/api/purchase-orders/{order['id']}/accept/")

    assert accepted.status_code == 200, accepted.json()
    body = accepted.json()
    assert body["order"]["status"] == OrderStatus.DELIVERED
    assert (
        body["message"]
        == "Поставка принята: 10 шт., −500,00 ₽ (товар 200,00 ₽ + доставка 300,00 ₽)"
    )
    assert (body["cash_before"], body["cash_after"]) == ("15000.00", "14500.00")
    purchase, delivery = body["operations"]
    assert purchase["lines"][0]["stock_after"] == 10
    assert delivery["expense_kind"] == "DELIVERY"


def test_accept_insufficient_funds_returns_409_with_order(api_client, empty_game, empty_kiosk):
    withdraw(empty_kiosk, "14900.00")
    order_id = _create(api_client, empty_kiosk, {"water": 10}).json()["id"]
    before = ledger_snapshot(empty_game)

    response = api_client.post(f"/api/purchase-orders/{order_id}/accept/")

    assert response.status_code == 409
    body = response.json()
    assert body["code"] == "INSUFFICIENT_FUNDS"
    assert body["message"] == "Недостаточно средств: нужно 500,00 ₽, есть 100,00 ₽"
    order = body["details"]["order"]
    assert (order["id"], order["status"]) == (order_id, OrderStatus.REJECTED)
    assert order["reject_reason"] == body["message"]
    assert ledger_snapshot(empty_game) == before

    # отклонение видно в списке заявок
    listed = api_client.get("/api/purchase-orders/", {"status": "REJECTED"}).json()
    assert [o["id"] for o in listed["results"]] == [order_id]


def test_create_order_capacity_exceeded(api_client, empty_kiosk):
    response = _create(api_client, empty_kiosk, {"water": 100})

    assert response.status_code == 409
    assert response.json()["code"] == "CAPACITY_EXCEEDED"


def test_accept_twice_is_409(api_client, empty_kiosk):
    order_id = _create(api_client, empty_kiosk, {"water": 1}).json()["id"]
    api_client.post(f"/api/purchase-orders/{order_id}/accept/")

    response = api_client.post(f"/api/purchase-orders/{order_id}/accept/")

    assert response.status_code == 409
    assert response.json()["code"] == "ORDER_NOT_PENDING"


def test_goods_amount_is_decimal_string(api_client, empty_kiosk):
    order = _create(api_client, empty_kiosk, {"water": 3, "gum": 1}).json()
    assert Decimal(order["goods_amount"]) == Decimal("75.00")
