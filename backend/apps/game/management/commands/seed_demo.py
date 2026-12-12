from typing import Any

from django.core.management.base import BaseCommand, CommandParser

from apps.catalog.services.catalog import load_products
from apps.game.management.commands.new_game import report_new_game
from apps.game.models import Game
from apps.game.services.lifecycle import create_new_game


class Command(BaseCommand):
    help = (
        "Демо-данные: справочник товаров + новая партия (если активной нет). "
        "--force — начать новую партию в любом случае."
    )

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--force", action="store_true", help="Создать новую партию всегда")

    def handle(self, *args: Any, **options: Any) -> None:
        result = load_products()
        self.stdout.write(
            self.style.SUCCESS(
                f"Справочник товаров: создано {result.created}, обновлено {result.updated}"
            )
        )
        active = Game.objects.filter(is_active=True).first()
        if active and not options["force"]:
            self.stdout.write(f"Активная партия #{active.id} уже есть — не трогаем (--force).")
            return
        report_new_game(self, create_new_game())
