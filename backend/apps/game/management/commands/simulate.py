import time
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from apps.common.errors import DomainError
from apps.game.services.day_cycle import simulate
from apps.game.services.lifecycle import get_active_game
from config.settings import game_rules as rules


class Command(BaseCommand):
    help = (
        "Симулирует N дней активной партии (цикл «Следующий день»), затем сверка с журналом. "
        f"N ≤ {rules.MAX_SIMULATE_DAYS}."
    )

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--days", type=int, required=True)
        parser.add_argument(
            "--seed", type=int, default=None, help="Подменить seed партии на этот прогон"
        )

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            get_active_game()
            started = time.perf_counter()
            result = simulate(days=options["days"], seed=options["seed"])
            elapsed = time.perf_counter() - started
        except DomainError as exc:
            raise CommandError(exc.message) from exc

        for d in result.days:
            self.stdout.write(
                f"  день {d.day:>3}: покупателей {d.customers:>3}, продано {d.units_sold:>3} шт., "
                f"упущено {d.units_lost:>3} шт., выручка {d.revenue:>9}, результат {d.result:>9}, "
                f"касса {d.cash_after:>10}" + ("  ← БАНКРОТСТВО" if d.bankrupt else "")
            )
        style = self.style.ERROR if result.bankrupt else self.style.SUCCESS
        self.stdout.write(style(result.message))
        self.stdout.write(f"Время: {elapsed:.2f} с ({result.operations_count} операций)")
        if not result.reconcile.ok:
            for d in result.reconcile.discrepancies:
                self.stdout.write(self.style.ERROR(f"  {d.kind}: {d.message}"))
            raise CommandError("Сверка выявила расхождения")
