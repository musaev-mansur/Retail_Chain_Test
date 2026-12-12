"""API продаж, изъятий и журнала: ответ-итог для тостов, ошибки с кодом и текстом на русском."""

from decimal import Decimal

import pytest

from apps.ledger.models import OperationType
from conftest import cash_of, ledger_snapshot, pid

pytestmark = pytest.mark.django_db


def test_post_sale_returns_change_summary(api_client, kiosk):
    cash_before = cash_of(kiosk)

    response = api_client.post(
        "/api/sales/",
        {"store": kiosk.id, "items": [{"product": pid("water"), "qty": 3}]},
        format="json",
    )

    assert response.status_code == 201, response.json()
    body = response.json()
    assert body["message"] == "Продано 3 шт., +120,00 ₽"
    assert body["cash_before"] == str(cash_before)
    assert body["cash_after"] == str(cash_before + Decimal("120.00"))
    [op] = body["operations"]
    assert op["type"] == OperationType.SALE
    assert op["amount"] == "120.00"
    [line] = op["lines"]
    assert line["product_name"] == "Вода питьевая 0,5 л"
    assert (line["qty"], line["stock_before"], line["stock_after"]) == (-3, 30, 27)


def test_post_sale_insufficient_stock_is_409_and_nothing_changes(api_client, new_game, kiosk):
    before = ledger_snapshot(new_game)

    response = api_client.post(
        "/api/sales/",
        {"store": kiosk.id, "items": [{"product": pid("water"), "qty": 100}]},
        format="json",
    )

    assert response.status_code == 409
    body = response.json()
    assert body["code"] == "INSUFFICIENT_STOCK"
    assert body["message"].startswith("Недостаточно товара")
    assert ledger_snapshot(new_game) == before


def test_post_sale_validation_error(api_client, kiosk):
    response = api_client.post(
        "/api/sales/",
        {"store": kiosk.id, "items": [{"product": pid("water"), "qty": 0}]},
        format="json",
    )

    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_post_sale_unknown_store_is_404(api_client, kiosk):
    response = api_client.post(
        "/api/sales/",
        {"store": 999999, "items": [{"product": pid("water"), "qty": 1}]},
        format="json",
    )

    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"


def test_post_withdrawal(api_client, kiosk):
    response = api_client.post(
        "/api/withdrawals/", {"store": kiosk.id, "amount": "500.00"}, format="json"
    )

    assert response.status_code == 201
    body = response.json()
    assert body["message"] == "Забрано владельцем 500,00 ₽"
    assert body["owner_balance"] == "500.00"
    assert body["cash_after"] == "11325.00"


def test_post_withdrawal_insufficient_funds(api_client, kiosk):
    response = api_client.post(
        "/api/withdrawals/", {"store": kiosk.id, "amount": "999999.00"}, format="json"
    )

    assert response.status_code == 409
    assert response.json()["code"] == "INSUFFICIENT_FUNDS"
    assert (
        response.json()["message"] == "Недостаточно средств: нужно 999 999,00 ₽, есть 11 825,00 ₽"
    )


def test_operations_list_paginated_with_lines_and_filters(api_client, kiosk):
    response = api_client.get("/api/operations/")

    assert response.status_code == 200
    body = response.json()
    assert body["count"] == 3
    assert body["results"][0]["type"] == "EXPENSE"  # новые сверху

    purchases = api_client.get("/api/operations/", {"type": "PURCHASE"}).json()
    assert purchases["count"] == 1
    assert len(purchases["results"][0]["lines"]) == 5

    by_product = api_client.get("/api/operations/", {"search": "Вода"}).json()
    assert by_product["count"] == 1


def test_operations_are_read_only(api_client, kiosk):
    op_id = api_client.get("/api/operations/").json()["results"][0]["id"]

    assert api_client.delete(f"/api/operations/{op_id}/").status_code == 405
    assert api_client.patch(f"/api/operations/{op_id}/", {"comment": "x"}).status_code == 405
    assert api_client.post("/api/operations/", {}).status_code == 405
