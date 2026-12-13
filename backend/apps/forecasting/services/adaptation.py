"""Адаптация спроса по прошлым продажам (экспоненциальное сглаживание).

По каждой паре (точка, товар) в конце дня:
    observed = продано + упущено (LostSale) — дефицит не занижает прогноз;
    forecast = alpha × observed + (1 − alpha) × forecast;
    старт и сброс — спрос по модели игры (model_demand: база × цена × поток этапа), alpha = 0.3.
Прогноз используется в forecasting.services.demand.expected_demand() → автоправила UP_TO_COVER.
Проведённые операции не меняются. Каждое изменение и сброс пишутся в AdaptationLog.
"""

from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction

from apps.forecasting.models import AdaptationKind, AdaptationLog, DemandForecast
from apps.forecasting.services.demand import model_demand
from apps.game.models import Game
from apps.game.services.access import lock_game_for_action
from apps.stores.models import StoreProduct
from config.settings import game_rules as rules

DayObservations = dict[tuple[int, int], tuple[int, int]]
FORECAST_QUANT = Decimal("0.0001")


def update_forecasts(
    game: Game, *, day: int, observations: DayObservations
) -> list[dict[str, str]]:
    """Хук next_day (шаг 5): вызывающий держит блокировку game."""
    if not observations:
        return []
    store_products = StoreProduct.objects.select_related("product").filter(
        store__game=game, product_id__in={pid for _, pid in observations}
    )
    start = {(sp.store_id, sp.product_id): model_demand(sp, game) for sp in store_products}
    existing = {
        (f.store_id, f.product_id): f
        for f in DemandForecast.objects.select_for_update().filter(store__game=game)
    }
    logs = []
    for key in sorted(observations):
        sold, lost = observations[key]
        forecast = existing.get(key) or DemandForecast.objects.create(
            store_id=key[0],
            product_id=key[1],
            forecast=start[key],
            alpha=rules.DEFAULT_ALPHA,
        )
        old = forecast.forecast
        observed = sold + lost
        new = (forecast.alpha * observed + (1 - forecast.alpha) * old).quantize(
            FORECAST_QUANT, rounding=ROUND_HALF_UP
        )
        forecast.forecast = new
        forecast.observations_count += 1
        forecast.updated_on_day = day
        forecast.save(update_fields=["forecast", "observations_count", "updated_on_day"])
        logs.append(
            AdaptationLog(
                forecast=forecast,
                game_day=day,
                kind=AdaptationKind.UPDATE,
                old_forecast=old,
                new_forecast=new,
                alpha=forecast.alpha,
                sold=sold,
                lost=lost,
                observed=observed,
            )
        )
    AdaptationLog.objects.bulk_create(logs)
    return [
        {"kind": "ADAPTATION", "message": f"Адаптация: обновлено прогнозов спроса — {len(logs)}"}
    ]


def reset_adaptation() -> int:
    """Сброс: прогноз = спрос по модели игры, alpha = по умолчанию, счётчик = 0; запись RESET.

    Журнал операций не трогает. Возвращает число сброшенных прогнозов.
    """
    with transaction.atomic():
        game = lock_game_for_action()
        forecasts = list(
            DemandForecast.objects.select_for_update()
            .select_related("product")
            .filter(store__game=game)
        )
        shelf = {
            (sp.store_id, sp.product_id): sp
            for sp in StoreProduct.objects.select_related("product").filter(store__game=game)
        }
        logs = []
        for forecast in forecasts:
            sp = shelf.get((forecast.store_id, forecast.product_id))
            start = model_demand(sp, game) if sp else forecast.product.base_demand
            logs.append(
                AdaptationLog(
                    forecast=forecast,
                    game_day=game.current_day,
                    kind=AdaptationKind.RESET,
                    old_forecast=forecast.forecast,
                    new_forecast=start,
                    alpha=rules.DEFAULT_ALPHA,
                )
            )
            forecast.forecast = start
            forecast.alpha = rules.DEFAULT_ALPHA
            forecast.observations_count = 0
            forecast.updated_on_day = game.current_day
        DemandForecast.objects.bulk_update(
            forecasts, ["forecast", "alpha", "observations_count", "updated_on_day"]
        )
        AdaptationLog.objects.bulk_create(logs)
        return len(forecasts)
