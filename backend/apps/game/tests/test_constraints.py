from decimal import Decimal

import pytest
from django.db import IntegrityError, transaction

from apps.game.models import Game, GameStatus

pytestmark = pytest.mark.django_db


def assert_db_rejects(fn, constraint: str) -> None:
    with pytest.raises(IntegrityError, match=constraint), transaction.atomic():
        fn()


def test_only_one_active_game(game):
    assert_db_rejects(
        lambda: Game.objects.create(seed=1, starting_capital=Decimal("100.00")),
        "game_single_active",
    )


def test_inactive_games_are_unlimited(game):
    Game.objects.filter(pk=game.pk).update(is_active=False)
    Game.objects.create(seed=1, starting_capital=Decimal("100.00"))
    Game.objects.create(seed=2, starting_capital=Decimal("100.00"), is_active=False)

    assert Game.objects.filter(is_active=True).count() == 1


def test_bankrupt_status_requires_day(game):
    assert_db_rejects(
        lambda: Game.objects.filter(pk=game.pk).update(status=GameStatus.BANKRUPT),
        "game_bankrupt_day_matches_status",
    )


def test_active_status_cannot_have_bankruptcy_day(game):
    assert_db_rejects(
        lambda: Game.objects.filter(pk=game.pk).update(bankrupt_on_day=5),
        "game_bankrupt_day_matches_status",
    )


def test_bankrupt_with_day_is_valid(game):
    Game.objects.filter(pk=game.pk).update(status=GameStatus.BANKRUPT, bankrupt_on_day=5)
    game.refresh_from_db()
    assert game.status == GameStatus.BANKRUPT


def test_current_day_starts_from_one(game):
    assert_db_rejects(
        lambda: Game.objects.filter(pk=game.pk).update(current_day=0),
        "game_current_day_gte_1",
    )
