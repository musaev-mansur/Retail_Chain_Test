"""Адаптация спроса — хук игрового цикла (шаг 5 next_day). Реализация — фаза 6.

Контракт: вызывается в транзакции дня под блокировкой game с наблюдениями дня
{(store_id, product_id): (продано, упущено)}; обновляет DemandForecast, пишет AdaptationLog;
возвращает события для сводки дня. Проведённые операции не трогает.
"""

from apps.game.models import Game

DayObservations = dict[tuple[int, int], tuple[int, int]]


def update_forecasts(
    game: Game, *, day: int, observations: DayObservations
) -> list[dict[str, str]]:
    return []
