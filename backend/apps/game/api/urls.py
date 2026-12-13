from django.urls import path

from apps.game.api.views import (
    DemoChainView,
    GameResetView,
    GameView,
    NextDayView,
    SimulateView,
    UpgradeView,
)

urlpatterns = [
    path("game/", GameView.as_view(), name="game"),
    path("game/reset/", GameResetView.as_view(), name="game-reset"),
    path("game/next-day/", NextDayView.as_view(), name="game-next-day"),
    path("game/simulate/", SimulateView.as_view(), name="game-simulate"),
    path("game/upgrade/", UpgradeView.as_view(), name="game-upgrade"),
    path("game/demo-chain/", DemoChainView.as_view(), name="game-demo-chain"),
]
