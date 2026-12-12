"""Изъятие владельцем: касса точки ↓, OwnerWallet ↑. Не расход — в результат периода не входит."""

from decimal import Decimal

from django.db import transaction

from apps.common.enums import TriggeredBy
from apps.common.errors import InvalidInput
from apps.common.money import is_money
from apps.game.services.access import get_store, lock_game_for_action
from apps.ledger.models import Operation, OperationType, OwnerWallet, OwnerWithdrawal
from apps.ledger.services.journal import post_operation


def withdraw(*, store_id: int, amount: Decimal, comment: str = "") -> Operation:
    if amount <= 0 or not is_money(amount):
        raise InvalidInput(
            "Сумма изъятия должна быть больше нуля, не больше двух знаков после запятой",
            details={"amount": str(amount)},
        )
    with transaction.atomic():
        game = lock_game_for_action()
        store = get_store(game, store_id, for_update=True)
        operation = post_operation(
            store=store,
            op_type=OperationType.OWNER_WITHDRAWAL,
            amount=-amount,
            game_day=game.current_day,
            triggered_by=TriggeredBy.MANUAL,
            comment=comment or "Владелец забрал деньги",
        )
        # Порядок блокировок: Game → Store (→ StoreProduct) → OwnerWallet.
        wallet = OwnerWallet.objects.select_for_update().get(game=game)
        OwnerWithdrawal.objects.create(
            wallet=wallet, operation=operation, amount=amount, game_day=game.current_day
        )
        wallet.balance += amount
        wallet.save(update_fields=["balance"])
        return operation
