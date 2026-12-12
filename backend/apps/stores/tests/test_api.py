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


@pytest.fixture
def empty_store(db):
    from decimal import Decimal

    from apps.game.services.lifecycle import create_new_game

    return create_new_game(
        seed=1, starting_capital=Decimal("20000.00"), starting_order={}
    ).stores.get()


def _product_id(code):
    from apps.catalog.models import Product

    return Product.objects.get(code=code).id


def test_add_product_to_assortment(api_client, empty_store):
    response = api_client.post(
        "/api/store-products/",
        {"store": empty_store.id, "product": _product_id("water")},
        format="json",
    )

    assert response.status_code == 201, response.json()
    body = response.json()
    assert (body["product_code"], body["stock"], body["sale_price"]) == ("water", 0, "40.00")

    again = api_client.post(
        "/api/store-products/",
        {"store": empty_store.id, "product": _product_id("water")},
        format="json",
    )
    assert again.status_code == 409
    assert again.json()["code"] == "ALREADY_IN_ASSORTMENT"


def test_add_locked_product_is_409(api_client, empty_store):
    response = api_client.post(
        "/api/store-products/",
        {"store": empty_store.id, "product": _product_id("milk")},
        format="json",
    )

    assert response.status_code == 409
    assert response.json()["code"] == "PRODUCT_NOT_AVAILABLE"
    assert "Магазин" in response.json()["message"]


def test_assortment_options(api_client, kiosk):
    body = api_client.get(f"/api/stores/{kiosk.id}/assortment-options/").json()

    assert (body["slots_limit"], body["slots_used"], body["slots_free"]) == (5, 5, 0)
    status = {o["product"]["code"]: o["status"] for o in body["options"]}
    assert status["water"] == "IN_ASSORTMENT"
    assert status["ice-cream"] == "AVAILABLE"
    assert status["milk"] == "LOCKED"
    milk = next(o for o in body["options"] if o["product"]["code"] == "milk")
    assert milk["available_from_label"] == "Магазин"
