from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.api import error_responses
from apps.game.api.serializers import (
    DaySummarySerializer,
    GameResetSerializer,
    GameStateSerializer,
    SimulateRequestSerializer,
    SimulationResultSerializer,
    UpgradeResultSerializer,
)
from apps.game.models import Game
from apps.game.services.access import get_active_game
from apps.game.services.day_cycle import next_day, simulate
from apps.game.services.lifecycle import create_demo_chain_game, create_new_game
from apps.game.services.progression import (
    evaluate_progression,
    feature_states,
    network_info,
    upgrade_stage,
)


def _serialize(game: Game) -> dict:
    """Партия + прогресс развития и доступность функций (считает сервис, не сериализатор)."""
    game = Game.objects.select_related("owner_wallet").prefetch_related("stores").get(pk=game.pk)
    game.progression = evaluate_progression(game)
    game.features = feature_states(game)
    game.network = network_info(game)
    return GameStateSerializer(game).data


@extend_schema(tags=["Игра"])
class GameView(APIView):
    @extend_schema(
        summary="Текущая партия",
        responses={200: GameStateSerializer, **error_responses(404)},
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
        responses={201: GameStateSerializer, **error_responses(400, 409)},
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


@extend_schema(tags=["Игра"])
class UpgradeView(APIView):
    @extend_schema(
        summary="Перейти на следующий этап",
        description=(
            "Ларёк → магазин: плата проводится операцией UPGRADE (инвестиция — в результат "
            "периода не входит), точка получает параметры магазина. Магазин → сеть: открывается "
            "этап (плата за новую точку — при её открытии). Без выполненных условий — "
            "409 STAGE_REQUIREMENTS_NOT_MET со списком невыполненных в details.unmet."
        ),
        request=None,
        responses={200: UpgradeResultSerializer, **error_responses(404, 409)},
    )
    def post(self, request: Request) -> Response:
        result = upgrade_stage()
        body = UpgradeResultSerializer(
            {
                "message": result.message,
                "from_stage": result.from_stage,
                "to_stage": result.to_stage,
                "cash_before": result.cash_before,
                "cash_after": result.cash_after,
                "operations": result.operations,
                "game": None,
            }
        ).data
        body["game"] = _serialize(result.game)
        return Response(body)


@extend_schema(tags=["Игра"])
class DemoChainView(APIView):
    @extend_schema(
        summary="Демо: партия на этапе «Сеть»",
        description=(
            "Новая партия (текущая — в архив), которую бот доводит до этапа «Сеть» обычными "
            "действиями: дозакупка, расширение, автоправило, открытие второй точки. Все операции "
            "в журнале, сверка сходится. Занимает ~20–30 секунд."
        ),
        request=None,
        responses={201: GameStateSerializer, **error_responses(400, 409)},
    )
    def post(self, request: Request) -> Response:
        return Response(_serialize(create_demo_chain_game()), status=status.HTTP_201_CREATED)
