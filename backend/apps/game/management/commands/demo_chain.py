from typing import Any

from django.core.management.base import BaseCommand, CommandError

from apps.common.errors import DomainError
from apps.game.services.lifecycle import create_demo_chain_game
from apps.reports.services.reconcile import reconcile


class Command(BaseCommand):
    help = (
        "Демо: новая партия, которую бот доводит до этапа «Сеть» и открывает вторую точку "
        "(обычные операции; текущая партия уходит в архив)."
    )

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            game = create_demo_chain_game()
        except DomainError as exc:
            raise CommandError(exc.message) from exc
        report = reconcile(game)
        stores = ", ".join(f"{s.name} ({s.cash_balance} ₽)" for s in game.stores.order_by("id"))
        self.stdout.write(
            self.style.SUCCESS(
                f"Демо-партия #{game.id}: день {game.current_day}, "
                f"этап {game.get_stage_display()}, "
                f"точки: {stores}. Операций: {report.operations_count}, "
                f"расхождений: {len(report.discrepancies)}"
            )
        )
