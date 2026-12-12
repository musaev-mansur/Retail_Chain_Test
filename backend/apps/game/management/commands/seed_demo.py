from typing import Any

from django.core.management.base import BaseCommand

from apps.catalog.services.catalog import load_products


class Command(BaseCommand):
    help = "Загружает демо-данные. Сейчас: справочник товаров (создание партии — в фазе 2)."

    def handle(self, *args: Any, **options: Any) -> None:
        result = load_products()
        self.stdout.write(
            self.style.SUCCESS(
                f"Справочник товаров: создано {result.created}, обновлено {result.updated}"
            )
        )
