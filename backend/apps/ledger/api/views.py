from django.db.models import QuerySet
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.api import build_action_result, error_responses
from apps.common.money import format_rub
from apps.game.services.access import get_active_game
from apps.ledger.api.filters import OperationFilter
from apps.ledger.api.serializers import (
    ActionResultSerializer,
    OperationSerializer,
    SaleRequestSerializer,
    WithdrawalRequestSerializer,
    WithdrawalResultSerializer,
)
from apps.ledger.models import Operation, OwnerWallet
from apps.ledger.services.sales import SaleItem, sell
from apps.ledger.services.withdrawals import withdraw


@extend_schema(tags=["Журнал операций"])
class OperationViewSet(viewsets.ReadOnlyModelViewSet):
    """Журнал операций активной партии. Только чтение: операции создаются действиями."""

    queryset = Operation.objects.none()  # для схемы; данные — в get_queryset
    serializer_class = OperationSerializer
    filterset_class = OperationFilter
    search_fields = ("comment", "lines__product__name")
    ordering_fields = ("id", "game_day", "amount", "created_at")
    ordering = ("-id",)

    def get_queryset(self) -> QuerySet[Operation]:
        return (
            Operation.objects.filter(game=get_active_game())
            .select_related("store")
            .prefetch_related("lines__product")
        )


@extend_schema(tags=["Действия"])
class SaleView(APIView):
    @extend_schema(
        summary="Обслужить покупателя у прилавка (ручная продажа)",
        description=(
            "Продажа по текущей цене точки. Несколько позиций — одна операция; если хотя бы "
            "одной не хватает, продажа отклоняется целиком (INSUFFICIENT_STOCK), "
            "ничего не меняется."
        ),
        request=SaleRequestSerializer,
        responses={201: ActionResultSerializer, **error_responses(400, 404, 409)},
    )
    def post(self, request: Request) -> Response:
        data = SaleRequestSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        operation = sell(
            store_id=data.validated_data["store"],
            items=[
                SaleItem(product_id=i["product"], qty=i["qty"])
                for i in data.validated_data["items"]
            ],
            comment=data.validated_data["comment"],
        )
        qty = sum(i["qty"] for i in data.validated_data["items"])
        message = f"Продано {qty} шт., +{format_rub(operation.amount)}"
        return Response(build_action_result([operation], message), status=status.HTTP_201_CREATED)


@extend_schema(tags=["Действия"])
class WithdrawalView(APIView):
    @extend_schema(
        summary="Забрать деньги владельцу",
        description=(
            "Уменьшает кассу точки и увеличивает сумму у владельца. Не расход: на результат "
            "за период не влияет. Касса не может стать отрицательной (INSUFFICIENT_FUNDS)."
        ),
        request=WithdrawalRequestSerializer,
        responses={201: WithdrawalResultSerializer, **error_responses(400, 404, 409)},
    )
    def post(self, request: Request) -> Response:
        data = WithdrawalRequestSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        operation = withdraw(
            store_id=data.validated_data["store"],
            amount=data.validated_data["amount"],
            comment=data.validated_data["comment"],
        )
        wallet = OwnerWallet.objects.get(game_id=operation.game_id)
        body = build_action_result(
            [operation],
            f"Забрано владельцем {format_rub(data.validated_data['amount'])}",
            owner_balance=str(wallet.balance),
        )
        return Response(body, status=status.HTTP_201_CREATED)
