"""Автоправила — хук игрового цикла (шаг 4 next_day). Реализация — фаза 5.

Контракт: вызывается в транзакции дня под блокировкой game, после расходов; создаёт заявки
на завтра и пишет RuleTriggerLog; возвращает события для сводки дня.
"""

import uuid

from apps.game.models import Game


def run_automation_rules(game: Game, *, day: int, batch_id: uuid.UUID) -> list[dict[str, str]]:
    return []
