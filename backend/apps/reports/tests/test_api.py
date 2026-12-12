import pytest

from apps.stores.models import Store

pytestmark = pytest.mark.django_db


def test_summary_endpoint(api_client, kiosk):
    body = api_client.get("/api/reports/summary/", {"from_day": 1, "to_day": 1}).json()

    assert body["revenue"] == "0.00"
    assert body["expenses"]["DELIVERY"] == "300.00"
    assert body["result"] == "-300.00"
    assert body["purchases"] == "2875.00"
    assert body["cash_end"] == "11825.00"
    assert "Результат = Выручка − Себестоимость − Операционные расходы" in body["formula"]


def test_summary_invalid_period(api_client, kiosk):
    response = api_client.get("/api/reports/summary/", {"from_day": 5, "to_day": 1})

    assert response.status_code == 400


def test_reconcile_endpoint_ok(api_client, kiosk):
    body = api_client.get("/api/reconcile/").json()

    assert body["ok"] is True
    assert body["discrepancies_count"] == 0
    assert body["operations_count"] == 3


def test_reconcile_endpoint_reports_discrepancy(api_client, kiosk):
    Store.objects.filter(pk=kiosk.pk).update(cash_balance="0.00")

    body = api_client.get("/api/reconcile/").json()

    assert body["ok"] is False
    assert body["discrepancies"][0]["kind"] == "CASH"
    assert body["discrepancies"][0]["message"]
