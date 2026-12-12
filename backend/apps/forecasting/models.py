from django.db import models
from django.db.models import Q

from apps.common.models import AppendOnlyModel


class DemandForecast(models.Model):
    """Состояние адаптации по паре (точка, товар): экспоненциальное сглаживание спроса."""

    store = models.ForeignKey(
        "stores.Store", verbose_name="точка", on_delete=models.PROTECT, related_name="forecasts"
    )
    product = models.ForeignKey(
        "catalog.Product", verbose_name="товар", on_delete=models.PROTECT, related_name="forecasts"
    )
    forecast = models.DecimalField("прогноз, шт./день", max_digits=10, decimal_places=4)
    alpha = models.DecimalField("alpha", max_digits=4, decimal_places=3)
    observations_count = models.PositiveIntegerField("наблюдений", default=0)
    updated_on_day = models.PositiveIntegerField("обновлён в день", null=True, blank=True)

    class Meta:
        verbose_name = "прогноз спроса"
        verbose_name_plural = "прогнозы спроса"
        ordering = ["store_id", "product__name"]
        constraints = [
            models.UniqueConstraint(fields=["store", "product"], name="forecast_unique"),
            models.CheckConstraint(condition=Q(forecast__gte=0), name="forecast_value_gte_0"),
            models.CheckConstraint(
                condition=Q(alpha__gt=0, alpha__lte=1), name="forecast_alpha_in_0_1"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.product} @ {self.store}: {self.forecast}"


class AdaptationKind(models.TextChoices):
    UPDATE = "UPDATE", "Обновление"
    RESET = "RESET", "Сброс"


class AdaptationLog(AppendOnlyModel):
    forecast = models.ForeignKey(
        DemandForecast, verbose_name="прогноз", on_delete=models.PROTECT, related_name="logs"
    )
    game_day = models.PositiveIntegerField("игровой день")
    kind = models.CharField("событие", max_length=8, choices=AdaptationKind.choices)
    old_forecast = models.DecimalField("было", max_digits=10, decimal_places=4)
    new_forecast = models.DecimalField("стало", max_digits=10, decimal_places=4)
    alpha = models.DecimalField("alpha", max_digits=4, decimal_places=3)
    sold = models.PositiveIntegerField("продано", null=True, blank=True)
    lost = models.PositiveIntegerField("упущено", null=True, blank=True)
    observed = models.PositiveIntegerField("наблюдаемый спрос", null=True, blank=True)
    created_at = models.DateTimeField("создано", auto_now_add=True)

    class Meta:
        verbose_name = "изменение прогноза"
        verbose_name_plural = "история адаптации"
        ordering = ["-id"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(
                        kind=AdaptationKind.UPDATE,
                        sold__isnull=False,
                        lost__isnull=False,
                        observed__isnull=False,
                    )
                    | Q(kind=AdaptationKind.RESET)
                ),
                name="adaptationlog_update_has_observation",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.get_kind_display()}: {self.old_forecast} → {self.new_forecast}"
