from decimal import Decimal

from rest_framework import serializers

from apps.ledger.models import Operation, OperationLine

MONEY = {"max_digits": 14, "decimal_places": 2}


class OperationLineSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)

    class Meta:
        model = OperationLine
        fields = (
            "id",
            "product",
            "product_name",
            "qty",
            "unit_price",
            "unit_cost",
            "line_amount",
            "stock_before",
            "stock_after",
        )


class OperationSerializer(serializers.ModelSerializer):
    store_name = serializers.CharField(source="store.name", read_only=True)
    type_display = serializers.CharField(source="get_type_display", read_only=True)
    expense_kind_display = serializers.CharField(source="get_expense_kind_display", read_only=True)
    triggered_by_display = serializers.CharField(source="get_triggered_by_display", read_only=True)
    lines = OperationLineSerializer(many=True, read_only=True)

    class Meta:
        model = Operation
        fields = (
            "id",
            "game_day",
            "created_at",
            "store",
            "store_name",
            "type",
            "type_display",
            "expense_kind",
            "expense_kind_display",
            "amount",
            "cash_before",
            "cash_after",
            "triggered_by",
            "triggered_by_display",
            "rule",
            "purchase_order",
            "transfer_group",
            "batch_id",
            "comment",
            "lines",
        )
        read_only_fields = fields


class ActionResultSerializer(serializers.Serializer):
    """Итог действия для тоста: что изменилось."""

    message = serializers.CharField()
    cash_before = serializers.DecimalField(**MONEY)
    cash_after = serializers.DecimalField(**MONEY)
    operations = OperationSerializer(many=True)


class SaleItemSerializer(serializers.Serializer):
    product = serializers.IntegerField(min_value=1, help_text="id товара (Product)")
    qty = serializers.IntegerField(min_value=1)


class SaleRequestSerializer(serializers.Serializer):
    store = serializers.IntegerField(min_value=1)
    items = SaleItemSerializer(many=True, allow_empty=False)
    comment = serializers.CharField(required=False, allow_blank=True, default="")


class WithdrawalRequestSerializer(serializers.Serializer):
    store = serializers.IntegerField(min_value=1)
    amount = serializers.DecimalField(**MONEY, min_value=Decimal("0.01"))
    comment = serializers.CharField(required=False, allow_blank=True, default="")


class WithdrawalResultSerializer(ActionResultSerializer):
    owner_balance = serializers.DecimalField(**MONEY)
