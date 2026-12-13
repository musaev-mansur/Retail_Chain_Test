from rest_framework import serializers

from apps.forecasting.models import AdaptationLog, DemandForecast


class DemandForecastSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    base_demand = serializers.DecimalField(
        source="product.base_demand", max_digits=8, decimal_places=2, read_only=True
    )

    class Meta:
        model = DemandForecast
        fields = (
            "id",
            "store",
            "product",
            "product_name",
            "base_demand",
            "forecast",
            "alpha",
            "observations_count",
            "updated_on_day",
        )
        read_only_fields = fields


class AdaptationLogSerializer(serializers.ModelSerializer):
    product = serializers.IntegerField(source="forecast.product_id", read_only=True)
    product_name = serializers.CharField(source="forecast.product.name", read_only=True)
    kind_display = serializers.CharField(source="get_kind_display", read_only=True)

    class Meta:
        model = AdaptationLog
        fields = (
            "id",
            "product",
            "product_name",
            "game_day",
            "kind",
            "kind_display",
            "old_forecast",
            "new_forecast",
            "alpha",
            "sold",
            "lost",
            "observed",
        )
        read_only_fields = fields


class AdaptationResetSerializer(serializers.Serializer):
    reset = serializers.IntegerField(help_text="Сколько прогнозов сброшено")
    message = serializers.CharField()
