from decimal import Decimal

from rest_framework import serializers

from apps.game.models import Game
from apps.stores.api.serializers import StoreSerializer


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
