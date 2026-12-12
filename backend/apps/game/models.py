from django.db import models
from django.db.models import Q

from apps.common.enums import Stage


class GameStatus(models.TextChoices):
    ACTIVE = "ACTIVE", "Идёт"
    BANKRUPT = "BANKRUPT", "Банкротство"


class Game(models.Model):
    """Одна партия.

    Сброс игры = новая Game, старая получает is_active=False (ничего не удаляется).
    """

    seed = models.PositiveIntegerField("seed генератора")
    current_day = models.PositiveIntegerField("текущий игровой день", default=1)
    stage = models.CharField("этап", max_length=8, choices=Stage.choices, default=Stage.KIOSK)
    status = models.CharField(
        "статус", max_length=10, choices=GameStatus.choices, default=GameStatus.ACTIVE
    )
    starting_capital = models.DecimalField("стартовый капитал", max_digits=14, decimal_places=2)
    is_active = models.BooleanField("активная партия", default=True)

    # Событие банкротства: расход, который увёл бы кассу в минус, не проводится — фиксируется здесь.
    bankrupt_on_day = models.PositiveIntegerField("день банкротства", null=True, blank=True)
    bankrupt_store = models.ForeignKey(
        "stores.Store",
        verbose_name="точка банкротства",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    bankruptcy_required = models.DecimalField(
        "нужно было", max_digits=14, decimal_places=2, null=True, blank=True
    )
    bankruptcy_available = models.DecimalField(
        "было в наличии", max_digits=14, decimal_places=2, null=True, blank=True
    )
    bankruptcy_reason = models.TextField("причина банкротства", blank=True, default="")

    created_at = models.DateTimeField("создана", auto_now_add=True)

    class Meta:
        verbose_name = "партия"
        verbose_name_plural = "партии"
        ordering = ["-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["is_active"],
                condition=Q(is_active=True),
                name="game_single_active",
            ),
            models.CheckConstraint(condition=Q(current_day__gte=1), name="game_current_day_gte_1"),
            models.CheckConstraint(
                condition=Q(starting_capital__gt=0), name="game_starting_capital_gt_0"
            ),
            models.CheckConstraint(
                condition=(
                    Q(status=GameStatus.ACTIVE, bankrupt_on_day__isnull=True)
                    | Q(status=GameStatus.BANKRUPT, bankrupt_on_day__isnull=False)
                ),
                name="game_bankrupt_day_matches_status",
            ),
        ]

    def __str__(self) -> str:
        return f"Партия #{self.pk} (день {self.current_day}, {self.get_stage_display()})"
