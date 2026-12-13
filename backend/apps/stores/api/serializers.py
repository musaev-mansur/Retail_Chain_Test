from decimal import Decimal

from rest_framework import serializers

from apps.catalog.models import Product
from apps.common.enums import Stage
from apps.stores.models import Store, StoreProduct


class StoreSerializer(serializers.ModelSerializer):
    kind_display = serializers.CharField(source="get_kind_display", read_only=True)

    class Meta:
        model = Store
        fields = (
            "id",
            "name",
            "kind",
            "kind_display",
            "cash_balance",
            "opened_on_day",
            "daily_rent",
            "daily_salary",
        )
        read_only_fields = fields


class StoreProductSerializer(serializers.ModelSerializer):
    product_code = serializers.CharField(source="product.code", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)
    category = serializers.CharField(source="product.category", read_only=True)
    purchase_price = serializers.DecimalField(
        source="product.purchase_price", max_digits=14, decimal_places=2, read_only=True
    )
    expected_demand = serializers.DecimalField(
        source="expected_demand_value",
        max_digits=10,
        decimal_places=2,
        read_only=True,
        allow_null=True,
        default=None,
        help_text="Ожидаемый спрос, шт./день (то же, что использует автоправило)",
    )
    automation_rule = serializers.IntegerField(
        source="automation_rule_id",
        read_only=True,
        allow_null=True,
        default=None,
        help_text="Действующее на товар активное правило (с учётом перекрытия)",
    )

    class Meta:
        model = StoreProduct
        fields = (
            "id",
            "store",
            "product",
            "product_code",
            "product_name",
            "category",
            "stock",
            "capacity",
            "sale_price",
            "purchase_price",
            "avg_cost",
            "is_active",
            "expected_demand",
            "automation_rule",
        )
        read_only_fields = fields


class StoreProductUpdateSerializer(serializers.Serializer):
    """Меняются только цена и участие в ассортименте; остаток — только через журнал."""

    sale_price = serializers.DecimalField(
        max_digits=14, decimal_places=2, min_value=Decimal("0.01"), required=False
    )
    # allow_null + default=None: в form-data отсутствующий чекбокс DRF иначе считает False —
    # смена цены «выводила бы» товар из ассортимента. None = не менять.
    is_active = serializers.BooleanField(required=False, allow_null=True, default=None)


class ProductSerializer(serializers.ModelSerializer):
    class Meta:
        model = Product
        fields = (
            "id",
            "code",
            "name",
            "category",
            "purchase_price",
            "base_sale_price",
            "base_demand",
            "available_from_stage",
        )
        read_only_fields = fields


class OpenStoreSerializer(serializers.Serializer):
    source_store = serializers.IntegerField(
        min_value=1, help_text="Точка, с которой списываются плата и стартовые деньги"
    )


class OpenStoreResultSerializer(serializers.Serializer):
    message = serializers.CharField()
    store = StoreSerializer()


class StoreProductCreateSerializer(serializers.Serializer):
    store = serializers.IntegerField(min_value=1)
    product = serializers.IntegerField(min_value=1, help_text="id товара справочника")


class AssortmentOptionSerializer(serializers.Serializer):
    product = ProductSerializer()
    status = serializers.ChoiceField(
        choices=["IN_ASSORTMENT", "AVAILABLE", "LOCKED"],
        help_text="В ассортименте / можно добавить / откроется на более позднем этапе",
    )
    available_from_stage = serializers.CharField()
    available_from_label = serializers.SerializerMethodField()
    store_product_id = serializers.IntegerField(allow_null=True)

    def get_available_from_label(self, option) -> str:
        return Stage(option.available_from_stage).label


class AssortmentOptionsSerializer(serializers.Serializer):
    store_id = serializers.IntegerField()
    stage = serializers.CharField()
    slots_limit = serializers.IntegerField()
    slots_used = serializers.IntegerField()
    slots_free = serializers.IntegerField()
    options = AssortmentOptionSerializer(many=True)
