import pytest

pytestmark = pytest.mark.django_db


def test_list_stores_of_active_game(api_client, kiosk):
    body = api_client.get("/api/stores/").json()

    assert [s["id"] for s in body["results"]] == [kiosk.id]
    assert body["results"][0]["cash_balance"] == "11825.00"


def test_list_store_products(api_client, kiosk):
    body = api_client.get("/api/store-products/", {"store": kiosk.id}).json()

    assert body["count"] == 5
    water = next(sp for sp in body["results"] if sp["product_code"] == "water")
    assert (water["stock"], water["capacity"], water["sale_price"]) == (30, 60, "40.00")


def test_patch_sale_price(api_client, kiosk):
    sp_id = kiosk.store_products.get(product__code="water").id

    response = api_client.patch(f"/api/store-products/{sp_id}/", {"sale_price": "42.00"})

    assert response.status_code == 200
    assert response.json()["sale_price"] == "42.00"


def test_patch_cannot_change_stock(api_client, kiosk):
    sp = kiosk.store_products.get(product__code="water")

    api_client.patch(f"/api/store-products/{sp.id}/", {"stock": 999}, format="json")

    sp.refresh_from_db()
    assert sp.stock == 30


def test_deactivate_with_stock_is_409(api_client, kiosk):
    sp_id = kiosk.store_products.get(product__code="water").id

    response = api_client.patch(f"/api/store-products/{sp_id}/", {"is_active": False})

    assert response.status_code == 409
    assert response.json()["code"] == "STOCK_NOT_EMPTY"


def test_list_products(api_client, kiosk):
    body = api_client.get("/api/products/", {"available_from_stage": "KIOSK"}).json()
    assert body["count"] == 8
