import pytest

from apps.game.services.lifecycle import get_active_game

pytestmark = pytest.mark.django_db


def test_get_game(api_client, new_game):
    body = api_client.get("/api/game/").json()

    assert body["id"] == new_game.id
    assert body["stage"] == "KIOSK"
    assert body["status"] == "ACTIVE"
    assert body["current_day"] == 1
    assert body["owner_balance"] == "0.00"
    assert body["stores"][0]["cash_balance"] == "11825.00"


def test_get_game_without_active_game(api_client, db):
    response = api_client.get("/api/game/")

    assert response.status_code == 404
    assert response.json()["code"] == "NO_ACTIVE_GAME"


def test_reset_requires_confirmation(api_client, new_game):
    response = api_client.post("/api/game/reset/", {"confirm": False}, format="json")

    assert response.status_code == 400
    assert get_active_game() == new_game


def test_reset_creates_new_game(api_client, new_game):
    response = api_client.post(
        "/api/game/reset/",
        {"confirm": True, "seed": 7, "starting_capital": "20000.00"},
        format="json",
    )

    assert response.status_code == 201, response.json()
    game = get_active_game()
    assert game.id != new_game.id
    assert response.json()["id"] == game.id
    assert (game.seed, str(game.starting_capital)) == (7, "20000.00")


def test_next_day_endpoint_returns_day_summary(api_client, new_game):
    response = api_client.post("/api/game/next-day/")

    assert response.status_code == 200, response.json()
    body = response.json()
    assert (body["day"], body["current_day"]) == (1, 2)
    assert body["customers"]["total"] >= body["customers"]["served_full"]
    assert body["expenses"]["RENT"] == "500.00"
    assert body["morning"]["day"] == 2
    assert set(body) >= {
        "revenue",
        "result",
        "cash_before",
        "cash_after",
        "morning",
        "lost_sales",
        "events",
        "bankrupt",
        "cash_warning",
        "batch_id",
    }


def test_next_day_on_bankrupt_game_is_409(api_client, empty_kiosk):
    from conftest import withdraw

    withdraw(empty_kiosk, "14700.00")
    assert api_client.post("/api/game/next-day/").json()["bankrupt"] is True

    response = api_client.post("/api/game/next-day/")

    assert response.status_code == 409
    assert response.json()["code"] == "GAME_BANKRUPT"


def test_simulate_endpoint(api_client, new_game):
    response = api_client.post("/api/game/simulate/", {"days": 5, "seed": 42}, format="json")

    assert response.status_code == 200, response.json()
    body = response.json()
    assert body["days_simulated"] == 5
    assert len(body["days"]) == 5
    assert body["reconcile"]["ok"] is True
    assert body["reconcile"]["discrepancies_count"] == 0
    assert "расхождений: 0" in body["message"]


def test_simulate_endpoint_days_limit(api_client, new_game):
    response = api_client.post("/api/game/simulate/", {"days": 91}, format="json")

    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_ERROR"
