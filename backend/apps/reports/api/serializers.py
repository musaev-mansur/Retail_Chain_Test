from rest_framework import serializers

MONEY = {"max_digits": 14, "decimal_places": 2}


class SummaryQuerySerializer(serializers.Serializer):
    store = serializers.IntegerField(min_value=1, required=False)
    from_day = serializers.IntegerField(min_value=1, required=False)
    to_day = serializers.IntegerField(min_value=1, required=False)


class PeriodSummarySerializer(serializers.Serializer):
    game_id = serializers.IntegerField()
    store_id = serializers.IntegerField(allow_null=True)
    from_day = serializers.IntegerField()
    to_day = serializers.IntegerField()
    revenue = serializers.DecimalField(**MONEY, help_text="Выручка (Σ SALE)")
    cogs = serializers.DecimalField(**MONEY, help_text="Себестоимость проданного (по средней)")
    gross_profit = serializers.DecimalField(**MONEY, help_text="Выручка − себестоимость")
    expenses = serializers.DictField(
        child=serializers.DecimalField(**MONEY),
        help_text="Расходы по видам: RENT, SALARY, DELIVERY",
    )
    expenses_total = serializers.DecimalField(**MONEY)
    result = serializers.DecimalField(**MONEY, help_text="Выручка − себестоимость − расходы")
    investments = serializers.DecimalField(**MONEY, help_text="UPGRADE — не расход периода")
    withdrawals = serializers.DecimalField(**MONEY, help_text="Изъятия владельца — не расход")
    purchases = serializers.DecimalField(**MONEY, help_text="Закупки товара (движение денег)")
    capital_injections = serializers.DecimalField(**MONEY)
    cash_end = serializers.DecimalField(**MONEY, help_text="Касса на конец to_day")
    owner_balance = serializers.DecimalField(**MONEY, help_text="У владельца на конец to_day")
    lost_sales_qty = serializers.IntegerField()
    operations_count = serializers.IntegerField()
    formula = serializers.CharField()


class DiscrepancySerializer(serializers.Serializer):
    kind = serializers.CharField()
    object_type = serializers.CharField()
    object_id = serializers.IntegerField()
    expected = serializers.CharField(help_text="Значение по журналу")
    actual = serializers.CharField(help_text="Значение в кэше")
    message = serializers.CharField()


class ReconcileReportSerializer(serializers.Serializer):
    game_id = serializers.IntegerField()
    ok = serializers.BooleanField()
    operations_count = serializers.IntegerField()
    stores_checked = serializers.IntegerField()
    store_products_checked = serializers.IntegerField()
    discrepancies_count = serializers.SerializerMethodField()
    discrepancies = DiscrepancySerializer(many=True)

    def get_discrepancies_count(self, report) -> int:
        return len(report.discrepancies)
