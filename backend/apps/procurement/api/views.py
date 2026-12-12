import django_filters
from django.db.models import QuerySet
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from apps.common.api import ErrorSerializer, build_action_result, error_responses
from apps.common.money import format_rub
from apps.game.services.access import get_active_game
from apps.procurement.api.serializers import (
    AcceptResultSerializer,
    OrderCreateSerializer,
    PurchaseOrderSerializer,
)
from apps.procurement.models import PurchaseOrder
from apps.procurement.services.orders import OrderItem, accept_order, create_order


class PurchaseOrderFilter(django_filters.FilterSet):
    store = django_filters.NumberFilter(field_name="store_id")

    class Meta:
        model = PurchaseOrder
        fields = ("status", "store", "triggered_by")


@extend_schema(tags=["Закупки"])
class PurchaseOrderViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    queryset = PurchaseOrder.objects.none()  # для схемы; данные — в get_queryset
    serializer_class = PurchaseOrderSerializer
    filterset_class = PurchaseOrderFilter
    search_fields = ("lines__product__name", "reject_reason")
    ordering_fields = ("id", "created_day", "delivery_day")
    ordering = ("-id",)

    def get_queryset(self) -> QuerySet[PurchaseOrder]:
        return (
            PurchaseOrder.objects.filter(store__game=get_active_game())
            .select_related("store")
            .prefetch_related("lines__product")
        )

    @extend_schema(
        summary="Создать заявку поставщику",
        description=(
            "Заявка создаётся со статусом CREATED; деньги не списываются. Её можно принять сразу "
            "(accept) или она будет доставлена в начале следующего дня. Проверяются: доступность "
            "товара на этапе, лимит ассортимента, вместимость с учётом заявок в пути."
        ),
        request=OrderCreateSerializer,
        responses={201: PurchaseOrderSerializer, **error_responses(400, 404, 409)},
    )
    def create(self, request: Request, *args, **kwargs) -> Response:
        data = OrderCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        order = create_order(
            store_id=data.validated_data["store"],
            items=[
                OrderItem(product_id=i["product"], qty=i["qty"])
                for i in data.validated_data["items"]
            ],
        )
        return Response(self._serialize(order), status=status.HTTP_201_CREATED)

    @extend_schema(
        summary="Принять поставку",
        description=(
            "Оплата товара и доставки в одной транзакции (PURCHASE + EXPENSE/DELIVERY). "
            "Если денег не хватает — заявка получает статус REJECTED с причиной, касса и остатки "
            "не меняются, ответ 409 INSUFFICIENT_FUNDS с заявкой в details.order."
        ),
        request=None,
        responses={
            200: AcceptResultSerializer,
            409: OpenApiResponse(
                ErrorSerializer,
                description="Отклонено (INSUFFICIENT_FUNDS / CAPACITY_EXCEEDED, заявка в "
                "details.order) или уже обработана (ORDER_NOT_PENDING)",
            ),
            **error_responses(404),
        },
    )
    @action(detail=True, methods=["post"])
    def accept(self, request: Request, pk: str | None = None) -> Response:
        result = accept_order(order_id=int(pk))
        order_data = self._serialize(result.order)
        if not result.accepted:
            return Response(
                {
                    "code": result.order.reject_code,
                    "message": result.order.reject_reason,
                    "details": {"order": order_data},
                },
                status=status.HTTP_409_CONFLICT,
            )
        order = result.order
        qty = sum(line["qty_delivered"] for line in order_data["lines"])
        total = order.goods_amount + order.delivery_fee
        message = (
            f"Поставка принята: {qty} шт., {format_rub(-total)} "
            f"(товар {format_rub(order.goods_amount)} + доставка {format_rub(order.delivery_fee)})"
        )
        return Response(build_action_result(result.operations, message, order=order_data))

    def _serialize(self, order: PurchaseOrder) -> dict:
        order = self.get_queryset().get(pk=order.pk)
        return PurchaseOrderSerializer(order).data
