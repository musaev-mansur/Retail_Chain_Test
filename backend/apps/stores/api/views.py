from django.db.models import QuerySet
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from apps.automation.services.rules import covering_rules
from apps.catalog.models import Product
from apps.common.api import error_responses
from apps.forecasting.services.demand import expected_demand
from apps.game.services.access import get_active_game
from apps.game.services.progression import open_store
from apps.stores.api.serializers import (
    AssortmentOptionsSerializer,
    OpenStoreResultSerializer,
    OpenStoreSerializer,
    ProductSerializer,
    StoreProductCreateSerializer,
    StoreProductSerializer,
    StoreProductUpdateSerializer,
    StoreSerializer,
)
from apps.stores.models import Store, StoreProduct
from apps.stores.services.assortment import add_product, assortment_options, update_store_product


@extend_schema(tags=["Точки и товары"])
class StoreViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Store.objects.none()  # для схемы; данные — в get_queryset
    serializer_class = StoreSerializer
    search_fields = ("name",)

    def get_queryset(self) -> QuerySet[Store]:
        return Store.objects.filter(game=get_active_game()).order_by("id")

    @extend_schema(
        summary="Открыть новую точку сети",
        description=(
            "Только на этапе «Сеть» (иначе 409 FEATURE_LOCKED). С исходной точки списываются плата "
            "(UPGRADE, инвестиция) и стартовые деньги новой точки (CASH_TRANSFER_OUT → "
            "CASH_TRANSFER_IN). Новая точка — магазин с пустыми полками."
        ),
        request=OpenStoreSerializer,
        responses={201: OpenStoreResultSerializer, **error_responses(400, 404, 409)},
    )
    @action(detail=False, methods=["post"], url_path="open")
    def open(self, request: Request) -> Response:
        data = OpenStoreSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        result = open_store(source_store_id=data.validated_data["source_store"])
        body = {"message": result.message, "store": result.store}
        return Response(OpenStoreResultSerializer(body).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        summary="Варианты ассортимента точки",
        description=(
            "Весь справочник со статусом для точки: IN_ASSORTMENT, AVAILABLE (можно добавить), "
            "LOCKED (откроется на этапе available_from_stage); свободные слоты лимита этапа."
        ),
        responses={200: AssortmentOptionsSerializer, **error_responses(404)},
    )
    @action(detail=True, methods=["get"], url_path="assortment-options")
    def assortment_options(self, request: Request, pk: str | None = None) -> Response:
        options = assortment_options(store_id=int(pk), game=get_active_game())
        return Response(AssortmentOptionsSerializer(options).data)


@extend_schema(tags=["Точки и товары"])
class StoreProductViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    queryset = StoreProduct.objects.none()  # для схемы; данные — в get_queryset
    serializer_class = StoreProductSerializer
    filterset_fields = ("store", "is_active", "product__category")
    search_fields = ("product__name", "product__code")
    ordering_fields = ("product__name", "stock", "sale_price")
    ordering = ("product__name",)
    http_method_names = ("get", "post", "patch", "head", "options")

    def get_queryset(self) -> QuerySet[StoreProduct]:
        return StoreProduct.objects.filter(store__game=get_active_game()).select_related("product")

    def get_serializer(self, *args, **kwargs):
        """Добавляет к товарам вычисляемые поля: ожидаемый спрос и действующее правило."""
        instance = args[0] if args else kwargs.get("instance")
        if instance is not None:
            _enrich(instance if isinstance(instance, list | tuple) else [instance])
        return super().get_serializer(*args, **kwargs)

    @extend_schema(
        summary="Добавить товар в ассортимент",
        description=(
            "Товар появляется с остатком 0 и базовой ценой; на полку — заявкой поставщику. "
            "Проверяется доступность товара на этапе (409 PRODUCT_NOT_AVAILABLE) и свободный "
            "слот лимита этапа (409 PRODUCT_LIMIT_REACHED)."
        ),
        request=StoreProductCreateSerializer,
        responses={201: StoreProductSerializer, **error_responses(400, 404, 409)},
    )
    def create(self, request: Request, *args, **kwargs) -> Response:
        data = StoreProductCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        sp = add_product(
            store_id=data.validated_data["store"], product_id=data.validated_data["product"]
        )
        _enrich([sp])
        return Response(StoreProductSerializer(sp).data, status=status.HTTP_201_CREATED)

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
        _enrich([sp])
        return Response(StoreProductSerializer(sp).data)


@extend_schema(tags=["Точки и товары"])
class ProductViewSet(viewsets.ReadOnlyModelViewSet):
    """Справочник товаров (общий для всех партий)."""

    serializer_class = ProductSerializer
    queryset = Product.objects.all()
    filterset_fields = ("category", "available_from_stage")
    search_fields = ("name", "code", "category")
    ordering_fields = ("name", "purchase_price", "base_demand")


def _enrich(store_products) -> None:
    items = [sp for sp in store_products if isinstance(sp, StoreProduct)]
    if not items:
        return
    game = get_active_game()
    rules_by_sp = covering_rules(items)
    for sp in items:
        sp.expected_demand_value = expected_demand(sp, game)
        sp.automation_rule_id = rules_by_sp.get(sp.id)
