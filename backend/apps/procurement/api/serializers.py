from rest_framework import serializers

from apps.ledger.api.serializers import ActionResultSerializer
from apps.procurement.models import PurchaseOrder, PurchaseOrderLine


class PurchaseOrderLineSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)

    class Meta:
        model = PurchaseOrderLine
        fields = ("id", "product", "product_name", "qty_requested", "qty_delivered", "unit_price")


class PurchaseOrderSerializer(serializers.ModelSerializer):
    store_name = serializers.CharField(source="store.name", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    triggered_by_display = serializers.CharField(source="get_triggered_by_display", read_only=True)
    total_amount = serializers.SerializerMethodField()
    lines = PurchaseOrderLineSerializer(many=True, read_only=True)

    class Meta:
        model = PurchaseOrder
        fields = (
            "id",
            "store",
            "store_name",
            "status",
            "status_display",
            "triggered_by",
            "triggered_by_display",
            "rule",
            "created_day",
            "delivery_day",
            "processed_day",
            "goods_amount",
            "delivery_fee",
            "total_amount",
            "reject_code",
            "reject_reason",
            "created_at",
            "lines",
        )
        read_only_fields = fields

    def get_total_amount(self, order: PurchaseOrder) -> str:
        return str(order.goods_amount + order.delivery_fee)


class OrderItemSerializer(serializers.Serializer):
    product = serializers.IntegerField(min_value=1)
    qty = serializers.IntegerField(min_value=1)


class OrderCreateSerializer(serializers.Serializer):
    store = serializers.IntegerField(min_value=1)
    items = OrderItemSerializer(many=True, allow_empty=False)


class AcceptResultSerializer(ActionResultSerializer):
    order = PurchaseOrderSerializer()
