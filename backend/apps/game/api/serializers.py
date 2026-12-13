from decimal import Decimal

from rest_framework import serializers

from apps.game.models import Game
from apps.ledger.api.serializers import OperationSerializer
from apps.reports.api.serializers import ReconcileReportSerializer
from apps.stores.api.serializers import StoreSerializer
from config.settings import game_rules as rules


class GameSerializer(serializers.ModelSerializer):
    stage_display = serializers.CharField(source="get_stage_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    owner_balance = serializers.DecimalField(
        source="owner_wallet.balance", max_digits=14, decimal_places=2, read_only=True
    )
    stores = StoreSerializer(many=True, read_only=True)

    class Meta:
        model = Game
        fields = (
            "id",
            "seed",
            "current_day",
            "stage",
            "stage_display",
            "status",
            "status_display",
            "starting_capital",
            "is_active",
            "owner_balance",
            "bankrupt_on_day",
            "bankrupt_store",
            "bankruptcy_required",
            "bankruptcy_available",
            "bankruptcy_reason",
            "created_at",
            "stores",
        )
        read_only_fields = fields


class RequirementSerializer(serializers.Serializer):
    code = serializers.CharField(help_text="MIN_CASH | MIN_DAYS | PROFIT_WINDOW")
    label = serializers.CharField()
    unit = serializers.CharField(help_text="money | days")
    current = serializers.CharField(help_text="Текущее значение (деньги — строкой Decimal)")
    required = serializers.CharField()
    met = serializers.BooleanField()
    percent = serializers.IntegerField(help_text="Прогресс 0–100 для полоски")
    hint = serializers.CharField(help_text="Чего не хватает")


class ProgressionSerializer(serializers.Serializer):
    stage = serializers.CharField()
    stage_label = serializers.CharField()
    next_stage = serializers.CharField(allow_null=True)
    next_stage_label = serializers.CharField(allow_null=True)
    requirements = RequirementSerializer(many=True)
    all_met = serializers.BooleanField()
    is_max = serializers.BooleanField()
    upgrade_cost = serializers.DecimalField(
        max_digits=14, decimal_places=2, help_text="Плата за переход (UPGRADE, инвестиция)"
    )
    unlocks = serializers.ListField(child=serializers.CharField(), help_text="Что откроется")


class FeatureStateSerializer(serializers.Serializer):
    code = serializers.CharField(help_text="AUTOMATION | MULTI_STORE")
    label = serializers.CharField()
    available = serializers.BooleanField()
    available_from_stage = serializers.CharField()
    available_from_label = serializers.CharField()


class NetworkSerializer(serializers.Serializer):
    available = serializers.BooleanField(help_text="Этап «Сеть» открыт — можно открывать точки")
    stores_count = serializers.IntegerField()
    max_stores = serializers.IntegerField()
    new_store_fee = serializers.DecimalField(max_digits=14, decimal_places=2)
    working_capital = serializers.DecimalField(max_digits=14, decimal_places=2)


class GameStateSerializer(GameSerializer):
    """Партия + прогресс развития и доступность функций (для экрана «Развитие» и замков в UI)."""

    progression = ProgressionSerializer(read_only=True)
    features = FeatureStateSerializer(many=True, read_only=True)
    network = NetworkSerializer(read_only=True)

    class Meta(GameSerializer.Meta):
        fields = (*GameSerializer.Meta.fields, "progression", "features", "network")
        read_only_fields = fields


class UpgradeResultSerializer(serializers.Serializer):
    message = serializers.CharField()
    from_stage = serializers.CharField()
    to_stage = serializers.CharField()
    cash_before = serializers.DecimalField(max_digits=14, decimal_places=2)
    cash_after = serializers.DecimalField(max_digits=14, decimal_places=2)
    operations = OperationSerializer(many=True)
    game = GameStateSerializer()


class GameResetSerializer(serializers.Serializer):
    confirm = serializers.BooleanField(help_text="Подтверждение: текущая партия уйдёт в архив")
    seed = serializers.IntegerField(min_value=0, required=False)
    starting_capital = serializers.DecimalField(
        max_digits=14, decimal_places=2, min_value=Decimal("0.01"), required=False
    )

    def validate_confirm(self, value: bool) -> bool:
        if not value:
            raise serializers.ValidationError("Подтвердите начало новой игры (confirm=true)")
        return value


# --- Игровой цикл ---------------------------------------------------------------------------

MONEY = {"max_digits": 14, "decimal_places": 2}


class CustomerStatsSerializer(serializers.Serializer):
    total = serializers.IntegerField(help_text="Пришло покупателей")
    served_full = serializers.IntegerField(help_text="Купили всё, что хотели")
    served_partial = serializers.IntegerField(help_text="Купили часть — остального не было")
    left_empty = serializers.IntegerField(help_text="Ушли без покупки")
    units_sold = serializers.IntegerField()
    units_lost = serializers.IntegerField(help_text="Упущенный спрос, шт.")


class DeliveryInfoSerializer(serializers.Serializer):
    order_id = serializers.IntegerField()
    store_id = serializers.IntegerField()
    rule_id = serializers.IntegerField(allow_null=True, help_text="Автоправило, создавшее заявку")
    status = serializers.CharField()
    items_qty = serializers.IntegerField(help_text="Заказано, шт.")
    items_delivered = serializers.IntegerField(help_text="Принято, шт.")
    partial = serializers.BooleanField(help_text="Принято не всё (правило с PARTIAL)")
    goods_amount = serializers.DecimalField(**MONEY)
    delivery_fee = serializers.DecimalField(**MONEY)
    reject_code = serializers.CharField()
    reject_reason = serializers.CharField()


class LostSaleInfoSerializer(serializers.Serializer):
    store_id = serializers.IntegerField()
    product_id = serializers.IntegerField()
    product_name = serializers.CharField()
    qty = serializers.IntegerField()


class DayEventSerializer(serializers.Serializer):
    kind = serializers.CharField(
        help_text=(
            "DELIVERED, REJECTED, SOLD_OUT, BANKRUPTCY, CASH_WARNING, RULE_FIRED, RULE_SKIPPED"
        )
    )
    message = serializers.CharField()


class MorningDeliveriesSerializer(serializers.Serializer):
    day = serializers.IntegerField(help_text="День, к которому относятся доставки (D+1)")
    deliveries = DeliveryInfoSerializer(many=True)
    events = DayEventSerializer(many=True)
    delivered_count = serializers.IntegerField()
    rejected_count = serializers.IntegerField()
    paid = serializers.DecimalField(**MONEY, help_text="Оплачено за доставленные заявки")


class DaySummarySerializer(serializers.Serializer):
    day = serializers.IntegerField(help_text="Обработанный день")
    current_day = serializers.IntegerField(help_text="День партии после обработки")
    batch_id = serializers.UUIDField()
    customers = CustomerStatsSerializer()
    sales_count = serializers.IntegerField(help_text="Чеков (операций SALE) за обработку дня")
    revenue = serializers.DecimalField(**MONEY)
    cogs = serializers.DecimalField(**MONEY)
    expenses = serializers.DictField(child=serializers.DecimalField(**MONEY))
    expenses_total = serializers.DecimalField(**MONEY)
    result = serializers.DecimalField(**MONEY, help_text="Результат дня")
    cash_before = serializers.DecimalField(**MONEY, help_text="Касса до обработки дня")
    cash_end_of_day = serializers.DecimalField(
        **MONEY, help_text="Касса на конец дня D (до утренних доставок)"
    )
    cash_after = serializers.DecimalField(
        **MONEY, help_text="Касса после утренних доставок — начало дня D+1"
    )
    operations_count = serializers.IntegerField(help_text="Операций за обработку (D и утро D+1)")
    morning = MorningDeliveriesSerializer(
        allow_null=True, help_text="Утренние доставки следующего дня (null при банкротстве)"
    )
    lost_sales = LostSaleInfoSerializer(many=True)
    events = DayEventSerializer(many=True)
    bankrupt = serializers.BooleanField()
    bankruptcy_reason = serializers.CharField()
    cash_warning = serializers.BooleanField()


class SimulateRequestSerializer(serializers.Serializer):
    days = serializers.IntegerField(min_value=1, max_value=rules.MAX_SIMULATE_DAYS)
    seed = serializers.IntegerField(
        min_value=0,
        required=False,
        allow_null=True,
        help_text="Подменяет seed партии на этот прогон (по умолчанию — seed партии)",
    )


class SimulatedDaySerializer(serializers.Serializer):
    day = serializers.IntegerField()
    customers = serializers.IntegerField()
    units_sold = serializers.IntegerField()
    units_lost = serializers.IntegerField()
    revenue = serializers.DecimalField(**MONEY)
    result = serializers.DecimalField(**MONEY)
    cash_after = serializers.DecimalField(**MONEY)
    bankrupt = serializers.BooleanField()


class SimulationResultSerializer(serializers.Serializer):
    batch_id = serializers.UUIDField()
    days_requested = serializers.IntegerField()
    days_simulated = serializers.IntegerField()
    start_day = serializers.IntegerField()
    end_day = serializers.IntegerField()
    current_day = serializers.IntegerField()
    bankrupt = serializers.BooleanField()
    bankrupt_day = serializers.IntegerField(allow_null=True)
    stopped_reason = serializers.CharField()
    operations_count = serializers.IntegerField()
    customers_total = serializers.IntegerField()
    units_sold = serializers.IntegerField()
    units_lost = serializers.IntegerField()
    revenue = serializers.DecimalField(**MONEY)
    result = serializers.DecimalField(**MONEY)
    days = SimulatedDaySerializer(many=True)
    reconcile = ReconcileReportSerializer()
    message = serializers.CharField()
