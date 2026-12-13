from rest_framework import serializers

from apps.automation.models import (
    AutomationRule,
    InsufficientFundsPolicy,
    RuleAction,
    RuleTriggerLog,
)


class AutomationRuleSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(
        source="product.name", read_only=True, allow_null=True, default=None
    )
    action_display = serializers.CharField(source="get_action_display", read_only=True)
    on_insufficient_funds_display = serializers.CharField(
        source="get_on_insufficient_funds_display", read_only=True
    )
    fired_count = serializers.IntegerField(
        read_only=True, default=0, help_text="Сколько заявок создало правило"
    )
    last_fired_day = serializers.IntegerField(
        read_only=True, allow_null=True, default=None, help_text="День последнего срабатывания"
    )

    class Meta:
        model = AutomationRule
        fields = (
            "id",
            "store",
            "product",
            "product_name",
            "threshold",
            "action",
            "action_display",
            "order_qty",
            "cover_days",
            "on_insufficient_funds",
            "on_insufficient_funds_display",
            "reserve_days",
            "is_active",
            "created_at",
            "fired_count",
            "last_fired_day",
        )
        read_only_fields = fields


class RuleWriteSerializer(serializers.Serializer):
    """Создание и изменение (PATCH — частично). Бизнес-проверки — в сервисе."""

    store = serializers.IntegerField(min_value=1)
    product = serializers.IntegerField(
        min_value=1, allow_null=True, help_text="id товара; null — правило на все товары точки"
    )
    threshold = serializers.IntegerField(min_value=1, help_text="Срабатывает, если остаток ниже")
    action = serializers.ChoiceField(choices=RuleAction.choices)
    order_qty = serializers.IntegerField(min_value=1, required=False, allow_null=True)
    cover_days = serializers.IntegerField(min_value=1, required=False, allow_null=True)
    on_insufficient_funds = serializers.ChoiceField(
        choices=InsufficientFundsPolicy.choices, required=False
    )
    reserve_days = serializers.IntegerField(
        min_value=1,
        required=False,
        allow_null=True,
        help_text="Не заказывать, если после оплаты останется меньше расходов на N дней",
    )
    is_active = serializers.BooleanField(required=False)


class RuleTriggerLogSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    result_display = serializers.CharField(source="get_result_display", read_only=True)
    skip_reason_display = serializers.CharField(source="get_skip_reason_display", read_only=True)
    order_status = serializers.CharField(
        source="purchase_order.status", read_only=True, allow_null=True, default=None
    )
    order_reject_reason = serializers.CharField(
        source="purchase_order.reject_reason", read_only=True, allow_null=True, default=None
    )

    class Meta:
        model = RuleTriggerLog
        fields = (
            "id",
            "rule",
            "product",
            "product_name",
            "game_day",
            "stock_checked",
            "in_transit",
            "threshold",
            "forecast_used",
            "qty_wanted",
            "qty_calculated",
            "result",
            "result_display",
            "skip_reason",
            "skip_reason_display",
            "purchase_order",
            "order_status",
            "order_reject_reason",
            "message",
            "created_at",
        )
        read_only_fields = fields
