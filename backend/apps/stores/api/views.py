from django.db.models import QuerySet
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, viewsets
from rest_framework.request import Request
from rest_framework.response import Response

from apps.catalog.models import Product
from apps.common.api import error_responses
from apps.game.services.access import get_active_game
from apps.stores.api.serializers import (
    ProductSerializer,
    StoreProductSerializer,
    StoreProductUpdateSerializer,
    StoreSerializer,
)
from apps.stores.models import Store, StoreProduct
from apps.stores.services.assortment import update_store_product


@extend_schema(tags=["Точки и товары"])
class StoreViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Store.objects.none()  # для схемы; данные — в get_queryset
    serializer_class = StoreSerializer
    search_fields = ("name",)

    def get_queryset(self) -> QuerySet[Store]:
        return Store.objects.filter(game=get_active_game()).order_by("id")


@extend_schema(tags=["Точки и товары"])
class StoreProductViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    queryset = StoreProduct.objects.none()  # для схемы; данные — в get_queryset
    serializer_class = StoreProductSerializer
    filterset_fields = ("store", "is_active", "product__category")
    search_fields = ("product__name", "product__code")
    ordering_fields = ("product__name", "stock", "sale_price")
    ordering = ("product__name",)
    http_method_names = ("get", "patch", "head", "options")

    def get_queryset(self) -> QuerySet[StoreProduct]:
        return StoreProduct.objects.filter(store__game=get_active_game()).select_related("product")

    @extend_schema(
        summary="Изменить цену продажи / участие в ассортименте",
        description=(
            "Остаток и себестоимость через API не меняются. Вывести из ассортимента "
            "(is_active=false) можно только товар с нулевым остатком — это освобождает слот "
            "в лимите ассортимента этапа."
        ),
        request=StoreProductUpdateSerializer,
        responses={200: StoreProductSerializer, **error_responses(400, 404, 409)},
    )
    def partial_update(self, request: Request, *args, **kwargs) -> Response:
        data = StoreProductUpdateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        sp = update_store_product(store_product_id=int(kwargs["pk"]), **data.validated_data)
        return Response(StoreProductSerializer(sp).data)


@extend_schema(tags=["Точки и товары"])
class ProductViewSet(viewsets.ReadOnlyModelViewSet):
    """Справочник товаров (общий для всех партий)."""

    serializer_class = ProductSerializer
    queryset = Product.objects.all()
    filterset_fields = ("category", "available_from_stage")
    search_fields = ("name", "code", "category")
    ordering_fields = ("name", "purchase_price", "base_demand")
