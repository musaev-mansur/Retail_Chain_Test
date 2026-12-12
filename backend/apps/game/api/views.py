from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.api import error_responses
from apps.game.api.serializers import (
    DaySummarySerializer,
    GameResetSerializer,
    GameSerializer,
    SimulateRequestSerializer,
    SimulationResultSerializer,
)
from apps.game.models import Game
from apps.game.services.access import get_active_game
from apps.game.services.day_cycle import next_day, simulate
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


@extend_schema(tags=["Игра"])
class NextDayView(APIView):
    @extend_schema(
        summary="Следующий день",
        description=(
            "Обрабатывает текущий день в одной транзакции: доставка заявок → покупатели → "
            "ежедневные расходы (при нехватке денег — банкротство, день не сдвигается) → "
            "автоправила → адаптация → переход на следующий день. Возвращает сводку дня."
        ),
        request=None,
        responses={200: DaySummarySerializer, **error_responses(404, 409)},
    )
    def post(self, request: Request) -> Response:
        return Response(DaySummarySerializer(next_day()).data)


@extend_schema(tags=["Игра"])
class SimulateView(APIView):
    @extend_schema(
        summary="Симулировать N дней",
        description=(
            "Повторяет «Следующий день» N раз (каждый день — отдельная транзакция, все операции "
            "с одним batch_id). Останавливается при банкротстве. В конце — сверка с журналом. "
            "N ≤ MAX_SIMULATE_DAYS (90)."
        ),
        request=SimulateRequestSerializer,
        responses={200: SimulationResultSerializer, **error_responses(400, 404, 409)},
    )
    def post(self, request: Request) -> Response:
        data = SimulateRequestSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        result = simulate(days=data.validated_data["days"], seed=data.validated_data.get("seed"))
        return Response(SimulationResultSerializer(result).data)
