from django.db import models
from django.db.models import Q

from apps.common.models import AppendOnlyModel


class RuleAction(models.TextChoices):
    FIXED_QTY = "FIXED_QTY", "Заказать N шт."
    UP_TO_FORECAST = "UP_TO_FORECAST", "До уровня прогноз × N дней"


class InsufficientFundsPolicy(models.TextChoices):
    REJECT = "REJECT", "Отклонить заявку"
    PARTIAL = "PARTIAL", "Закупить на сколько хватает"


class AutomationRule(models.Model):
    """Если stock < threshold — в конце дня создать заявку на завтра.

    Сработавшие правила не удаляются (на них ссылается журнал) — только деактивируются.
    """

    store = models.ForeignKey(
        "stores.Store", verbose_name="точка", on_delete=models.PROTECT, related_name="rules"
    )
    product = models.ForeignKey(
        "catalog.Product",
        verbose_name="товар",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="rules",
        help_text="Пусто — правило для всех товаров точки",
    )
    threshold = models.PositiveIntegerField("порог: остаток меньше, шт.")
    action = models.CharField("действие", max_length=16, choices=RuleAction.choices)
    order_qty = models.PositiveIntegerField("заказать, шт.", null=True, blank=True)
    cover_days = models.PositiveIntegerField("покрыть дней спроса", null=True, blank=True)
    on_insufficient_funds = models.CharField(
        "при нехватке денег",
        max_length=8,
        choices=InsufficientFundsPolicy.choices,
        default=InsufficientFundsPolicy.REJECT,
    )
    is_active = models.BooleanField("активно", default=True)
    created_at = models.DateTimeField("создано", auto_now_add=True)

    class Meta:
        verbose_name = "автоправило"
        verbose_name_plural = "автоправила"
        ordering = ["id"]
        constraints = [
            # isnull=False обязателен: «NULL > 0» даёт NULL, а CHECK пропускает NULL.
            models.CheckConstraint(
                condition=(
                    Q(
                        action=RuleAction.FIXED_QTY,
                        order_qty__isnull=False,
                        order_qty__gt=0,
                        cover_days__isnull=True,
                    )
                    | Q(
                        action=RuleAction.UP_TO_FORECAST,
                        cover_days__isnull=False,
                        cover_days__gt=0,
                        order_qty__isnull=True,
                    )
                ),
                name="rule_action_params_consistent",
            ),
        ]

    def __str__(self) -> str:
        target = self.product or "все товары"
        return f"Правило #{self.pk}: {target} < {self.threshold}"


class TriggerResult(models.TextChoices):
    ORDER_CREATED = "ORDER_CREATED", "Создана заявка"
    SKIPPED = "SKIPPED", "Пропущено"


class RuleTriggerLog(AppendOnlyModel):
    """Срабатывание правила: что проверялось и что сделано.

    Итог заявки (доставлена / отклонена) — в purchase_order.status.
    """

    rule = models.ForeignKey(
        AutomationRule,
        verbose_name="правило",
        on_delete=models.PROTECT,
        related_name="trigger_logs",
    )
    product = models.ForeignKey(
        "catalog.Product", verbose_name="товар", on_delete=models.PROTECT, related_name="+"
    )
    game_day = models.PositiveIntegerField("игровой день")
    stock_checked = models.IntegerField("остаток при проверке")
    threshold = models.PositiveIntegerField("порог")
    forecast_used = models.DecimalField(
        "прогноз", max_digits=10, decimal_places=4, null=True, blank=True
    )
    qty_calculated = models.PositiveIntegerField("рассчитано к заказу, шт.")
    result = models.CharField("результат", max_length=16, choices=TriggerResult.choices)
    purchase_order = models.ForeignKey(
        "procurement.PurchaseOrder",
        verbose_name="заявка",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="trigger_logs",
    )
    message = models.TextField("сообщение")
    created_at = models.DateTimeField("создано", auto_now_add=True)

    class Meta:
        verbose_name = "срабатывание правила"
        verbose_name_plural = "срабатывания правил"
        ordering = ["-id"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(result=TriggerResult.ORDER_CREATED, purchase_order__isnull=False)
                    | Q(result=TriggerResult.SKIPPED, purchase_order__isnull=True)
                ),
                name="ruletriggerlog_order_iff_created",
            ),
        ]

    def __str__(self) -> str:
        return f"Правило #{self.rule_id}, день {self.game_day}: {self.get_result_display()}"
