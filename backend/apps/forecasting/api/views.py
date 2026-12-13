from django.db.models import QuerySet
from drf_spectacular.utils import extend_schema
from rest_framework import viewsets
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.api import error_responses
from apps.forecasting.api.serializers import (
    AdaptationLogSerializer,
    AdaptationResetSerializer,
    DemandForecastSerializer,
)
from apps.forecasting.models import AdaptationLog, DemandForecast
from apps.forecasting.services.adaptation import reset_adaptation
from apps.game.services.access import get_active_game


@extend_schema(tags=["Адаптация"])
class DemandForecastViewSet(viewsets.ReadOnlyModelViewSet):
    """Прогнозы спроса (параметры адаптации) активной партии."""

    queryset = DemandForecast.objects.none()  # для схемы; данные — в get_queryset
    serializer_class = DemandForecastSerializer
    filterset_fields = ("store", "product")
    ordering = ("product__name",)

    def get_queryset(self) -> QuerySet[DemandForecast]:
        return DemandForecast.objects.filter(store__game=get_active_game()).select_related(
            "product"
        )


@extend_schema(tags=["Адаптация"])
class AdaptationLogViewSet(viewsets.ReadOnlyModelViewSet):
    """История изменений прогноза: было → стало, на каких данных; сбросы."""

    queryset = AdaptationLog.objects.none()  # для схемы; данные — в get_queryset
    serializer_class = AdaptationLogSerializer
    filterset_fields = ("kind", "forecast__product", "forecast__store", "game_day")
    ordering = ("-id",)

    def get_queryset(self) -> QuerySet[AdaptationLog]:
        return AdaptationLog.objects.filter(forecast__store__game=get_active_game()).select_related(
            "forecast__product"
        )


@extend_schema(tags=["Адаптация"])
class AdaptationResetView(APIView):
    @extend_schema(
        summary="Сбросить адаптацию",
        description=(
            "Прогноз каждого товара = спрос по модели игры (база × цена × поток этапа), alpha = по "
            "умолчанию, счётчик наблюдений = 0; "
            "в лог — запись RESET. Журнал операций не меняется."
        ),
        request=None,
        responses={200: AdaptationResetSerializer, **error_responses(404, 409)},
    )
    def post(self, request: Request) -> Response:
        count = reset_adaptation()
        return Response({"reset": count, "message": f"Адаптация сброшена: прогнозов — {count}"})
