from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.api import error_responses
from apps.reports.api.serializers import (
    PeriodSummarySerializer,
    ReconcileReportSerializer,
    SummaryQuerySerializer,
)
from apps.reports.services.reconcile import reconcile
from apps.reports.services.summary import build_summary


@extend_schema(tags=["Отчёты и сверка"])
class SummaryView(APIView):
    @extend_schema(
        summary="Итоги за период",
        description=(
            "Результат = Выручка − Себестоимость проданного (средняя) − Операционные расходы "
            "(аренда, зарплата, доставка). Инвестиции (UPGRADE) и изъятия владельца показаны "
            "отдельно и в результат не входят. По умолчанию — вся партия по всем точкам."
        ),
        parameters=[SummaryQuerySerializer],
        responses={200: PeriodSummarySerializer, **error_responses(400, 404)},
    )
    def get(self, request: Request) -> Response:
        query = SummaryQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        params = query.validated_data
        summary = build_summary(
            store_id=params.get("store"),
            from_day=params.get("from_day"),
            to_day=params.get("to_day"),
        )
        return Response(PeriodSummarySerializer(summary).data)


@extend_schema(tags=["Отчёты и сверка"])
class ReconcileView(APIView):
    @extend_schema(
        summary="Сверка с журналом",
        description=(
            "Пересчитывает из журнала операций кассы, остатки, сумму у владельца и среднюю "
            "себестоимость, проверяет непрерывность цепочек «до/после». Ожидается 0 расхождений."
        ),
        responses={200: ReconcileReportSerializer, **error_responses(404)},
    )
    def get(self, request: Request) -> Response:
        return Response(ReconcileReportSerializer(reconcile()).data)
