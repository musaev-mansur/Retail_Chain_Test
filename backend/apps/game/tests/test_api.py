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


def test_game_includes_progression_and_features(api_client, new_game):
    body = api_client.get("/api/game/").json()

    progression = body["progression"]
    assert (progression["stage"], progression["next_stage"]) == ("KIOSK", "SHOP")
    assert progression["upgrade_cost"] == "25000.00"
    assert [r["code"] for r in progression["requirements"]] == ["MIN_CASH", "MIN_DAYS"]
    assert progression["all_met"] is False
    assert progression["unlocks"]
    assert {f["code"]: f["available"] for f in body["features"]} == {
        "AUTOMATION": False,
        "MULTI_STORE": False,
    }


def test_upgrade_endpoint_refuses_with_unmet_list(api_client, new_game):
    response = api_client.post("/api/game/upgrade/")

    assert response.status_code == 409
    body = response.json()
    assert body["code"] == "STAGE_REQUIREMENTS_NOT_MET"
    assert body["message"].startswith("Нельзя перейти на этап «Магазин»")
    assert [u["code"] for u in body["details"]["unmet"]] == ["MIN_CASH", "MIN_DAYS"]


def test_upgrade_endpoint_success(api_client, db):
    from decimal import Decimal

    from apps.game.services.day_cycle import next_day
    from apps.game.services.lifecycle import create_new_game

    create_new_game(seed=1, starting_capital=Decimal("60000.00"), starting_order={})
    for _ in range(7):
        next_day()

    response = api_client.post("/api/game/upgrade/")

    assert response.status_code == 200, response.json()
    body = response.json()
    assert (body["from_stage"], body["to_stage"]) == ("KIOSK", "SHOP")
    assert body["operations"][0]["type"] == "UPGRADE"
    assert body["operations"][0]["amount"] == "-25000.00"
    assert body["game"]["stage"] == "SHOP"
    assert body["game"]["stores"][0]["kind"] == "SHOP"
    assert body["game"]["progression"]["next_stage"] == "CHAIN"
