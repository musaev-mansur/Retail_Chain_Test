"""Адаптация: формула на числах, обновление в конце дня, влияние на автоправила, сброс."""

from decimal import Decimal

import pytest
from django.db import transaction

from apps.forecasting.models import AdaptationKind, AdaptationLog, DemandForecast
from apps.forecasting.services.adaptation import reset_adaptation, update_forecasts
from apps.forecasting.services.demand import expected_demand
from apps.game.models import Game
from apps.game.services.day_cycle import next_day
from apps.ledger.models import Operation
from apps.stores.models import StoreProduct
from conftest import ledger_snapshot, pid, restock

pytestmark = pytest.mark.django_db


def observe(store, product_code: str, sold: int, lost: int, day: int = 1) -> None:
    with transaction.atomic():
        game = Game.objects.select_for_update().get(pk=store.game_id)
        update_forecasts(game, day=day, observations={(store.id, pid(product_code)): (sold, lost)})


def forecast_of(store, code: str) -> DemandForecast:
    return DemandForecast.objects.get(store=store, product__code=code)


def test_formula_on_numbers(empty_kiosk):
    restock(empty_kiosk, {"water": 5})  # старт: базовый спрос 14 × цена 1.0 × поток ларька 2.5 = 35

    observe(empty_kiosk, "water", sold=20, lost=6, day=1)
    # 0.3 × (20 + 6) + 0.7 × 35 = 7.8 + 24.5 = 32.3
    assert forecast_of(empty_kiosk, "water").forecast == Decimal("32.3000")

    observe(empty_kiosk, "water", sold=10, lost=0, day=2)
    # 0.3 × 10 + 0.7 × 32.3 = 3 + 22.61 = 25.61
    f = forecast_of(empty_kiosk, "water")
    assert (f.forecast, f.observations_count, f.updated_on_day) == (Decimal("25.6100"), 2, 2)

    first, second = AdaptationLog.objects.filter(forecast=f).order_by("id")
    assert (first.old_forecast, first.new_forecast, first.sold, first.lost, first.observed) == (
        Decimal("35.0000"),
        Decimal("32.3000"),
        20,
        6,
        26,
    )
    assert (second.old_forecast, second.new_forecast) == (Decimal("32.3000"), Decimal("25.6100"))


def test_next_day_updates_forecast_from_sold_and_lost(new_game, kiosk):
    summary = next_day()

    water = forecast_of(kiosk, "water")
    log = AdaptationLog.objects.get(forecast=water)
    lost = next((ls.qty for ls in summary.lost_sales if ls.product_name.startswith("Вода")), 0)
    assert log.lost == lost
    assert log.observed == log.sold + log.lost
    assert water.forecast == (Decimal("0.3") * log.observed + Decimal("0.7") * 35).quantize(
        Decimal("0.0001")
    )
    assert any(e.kind == "ADAPTATION" for e in summary.events)


def test_expected_demand_uses_forecast(empty_game, empty_kiosk):
    restock(empty_kiosk, {"water": 5})
    sp = StoreProduct.objects.get(store=empty_kiosk, product__code="water")
    assert expected_demand(sp, empty_game) == Decimal("35.00")  # без данных: 14 × поток 2.5

    observe(empty_kiosk, "water", sold=50, lost=10)  # 0.3 × 60 + 0.7 × 35 = 42.5

    assert expected_demand(sp, empty_game) == Decimal("42.50")


def test_reset_restores_base_and_keeps_operations(new_game, kiosk):
    for _ in range(3):
        next_day()
    ops_before = list(
        Operation.objects.filter(game=new_game).order_by("id").values_list("id", "amount")
    )
    snapshot = ledger_snapshot(new_game)
    assert forecast_of(kiosk, "water").forecast != Decimal("35.0000")

    count = reset_adaptation()

    assert count == 5
    water = forecast_of(kiosk, "water")
    assert (water.forecast, water.alpha, water.observations_count) == (
        Decimal("35.0000"),  # модель: 14 × 2.5
        Decimal("0.300"),
        0,
    )
    reset_log = AdaptationLog.objects.filter(forecast=water).order_by("-id").first()
    assert reset_log.kind == AdaptationKind.RESET
    assert reset_log.new_forecast == Decimal("35.0000")
    # проведённые операции не изменились
    assert ledger_snapshot(new_game) == snapshot
    assert (
        list(Operation.objects.filter(game=new_game).order_by("id").values_list("id", "amount"))
        == ops_before
    )


def test_api_forecasts_logs_and_reset(api_client, new_game, kiosk):
    next_day()

    forecasts = api_client.get("/api/forecasts/").json()["results"]
    water = next(f for f in forecasts if f["product_name"].startswith("Вода"))
    assert water["base_demand"] == "14.00"
    assert water["observations_count"] == 1
    assert api_client.get("/api/adaptation-logs/", {"kind": "UPDATE"}).json()["count"] == 5

    response = api_client.post("/api/adaptation/reset/")

    assert response.status_code == 200
    assert response.json()["reset"] == 5
    assert api_client.get("/api/adaptation-logs/", {"kind": "RESET"}).json()["count"] == 5
