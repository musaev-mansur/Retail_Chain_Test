"""Доступ к активной партии и её точкам + общие блокировки.

Каждое действие, меняющее деньги/остатки, начинается с lock_game_for_action():
блокировка строки Game
сериализует все изменения внутри партии (в т.ч. со сменой дня в фазе 3) и задаёт первый шаг
единого порядка блокировок Game → Store → StoreProduct.
"""

from decimal import Decimal

from apps.common.enums import Stage
from apps.common.errors import EntityNotFound, GameBankrupt, NoActiveGame
from apps.game.models import Game, GameStatus
from apps.stores.models import Store

STAGE_ORDER = {Stage.KIOSK: 0, Stage.SHOP: 1, Stage.CHAIN: 2}


def get_active_game() -> Game:
    game = Game.objects.filter(is_active=True).first()
    if game is None:
        raise NoActiveGame()
    return game


def lock_game_for_action(game_id: int | None = None) -> Game:
    """Блокирует партию (по id или активную) и проверяет, что в неё можно играть."""
    qs = Game.objects.select_for_update()
    game = (
        qs.filter(pk=game_id).first() if game_id is not None else qs.filter(is_active=True).first()
    )
    if game is None:
        raise NoActiveGame() if game_id is None else EntityNotFound("Партия не найдена")
    if not game.is_active:
        raise NoActiveGame("Партия в архиве: действия доступны только в активной партии")
    if game.status == GameStatus.BANKRUPT:
        raise GameBankrupt(
            f"Партия завершена банкротством на дне {game.bankrupt_on_day}. Начните новую игру.",
            details={"bankrupt_on_day": game.bankrupt_on_day},
        )
    return game


def get_store(game: Game, store_id: int, *, for_update: bool = False) -> Store:
    qs = Store.objects.select_for_update() if for_update else Store.objects.all()
    store = qs.filter(pk=store_id, game=game).first()
    if store is None:
        raise EntityNotFound(
            f"Точка #{store_id} не найдена в текущей партии", details={"store_id": store_id}
        )
    return store


def is_stage_reached(game: Game, stage: str) -> bool:
    return STAGE_ORDER[game.stage] >= STAGE_ORDER[stage]


def mark_bankrupt(
    game: Game, *, day: int, store: Store, required: Decimal, available: Decimal, reason: str
) -> None:
    """Фиксирует событие банкротства. Вызывающий держит блокировку game."""
    game.status = GameStatus.BANKRUPT
    game.bankrupt_on_day = day
    game.bankrupt_store = store
    game.bankruptcy_required = required
    game.bankruptcy_available = available
    game.bankruptcy_reason = reason
    game.save(
        update_fields=[
            "status",
            "bankrupt_on_day",
            "bankrupt_store",
            "bankruptcy_required",
            "bankruptcy_available",
            "bankruptcy_reason",
        ]
    )
