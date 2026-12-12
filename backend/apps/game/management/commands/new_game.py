from decimal import Decimal, InvalidOperation
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from apps.common.errors import DomainError
from apps.game.services.lifecycle import create_new_game
from apps.reports.services.reconcile import reconcile
from config.settings import game_rules as rules


def report_new_game(command: BaseCommand, game) -> None:
    store = game.stores.get()
    report = reconcile(game)
    command.stdout.write(
        command.style.SUCCESS(
            f"Новая партия #{game.id}: seed {game.seed}, "
            f"стартовый капитал {game.starting_capital}, "
            f"точка «{store.name}», касса {store.cash_balance}. "
            f"Операций: {report.operations_count}, расхождений: {len(report.discrepancies)}"
        )
    )


class Command(BaseCommand):
    help = "Начинает новую партию (текущая уходит в архив, ничего не удаляется)."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--seed", type=int, default=rules.DEFAULT_SEED)
        parser.add_argument("--capital", type=str, default=str(rules.STARTING_CAPITAL))

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            capital = Decimal(options["capital"])
        except InvalidOperation as exc:
            raise CommandError(f"Некорректный капитал: {options['capital']}") from exc
        try:
            game = create_new_game(seed=options["seed"], starting_capital=capital)
        except DomainError as exc:
            raise CommandError(exc.message) from exc
        report_new_game(self, game)
