from django.urls import path

from apps.game.api.views import GameResetView, GameView

urlpatterns = [
    path("game/", GameView.as_view(), name="game"),
    path("game/reset/", GameResetView.as_view(), name="game-reset"),
]
