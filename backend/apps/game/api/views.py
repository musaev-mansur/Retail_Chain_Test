from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.api import error_responses
from apps.game.api.serializers import GameResetSerializer, GameSerializer
from apps.game.models import Game
from apps.game.services.access import get_active_game
from apps.game.services.lifecycle import create_new_game


def _serialize(game: Game) -> dict:
    game = Game.objects.select_related("owner_wallet").prefetch_related("stores").get(pk=game.pk)
    return GameSerializer(game).data


@extend_schema(tags=["Игра"])
class GameView(APIView):
    @extend_schema(
        summary="Текущая партия",
        responses={200: GameSerializer, **error_responses(404)},
    )
    def get(self, request: Request) -> Response:
        return Response(_serialize(get_active_game()))


@extend_schema(tags=["Игра"])
class GameResetView(APIView):
    @extend_schema(
        summary="Сбросить игру (новая партия)",
        description=(
            "Создаёт новую партию: стартовый капитал (CAPITAL_INIT) и стартовая заявка обычным "
            "PURCHASE. Текущая партия получает is_active=false — её данные не удаляются."
        ),
        request=GameResetSerializer,
        responses={201: GameSerializer, **error_responses(400, 409)},
    )
    def post(self, request: Request) -> Response:
        data = GameResetSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        params = {k: v for k, v in data.validated_data.items() if k != "confirm"}
        game = create_new_game(**params)
        return Response(_serialize(game), status=status.HTTP_201_CREATED)
