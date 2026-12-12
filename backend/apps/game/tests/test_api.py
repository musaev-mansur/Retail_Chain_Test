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
