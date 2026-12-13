from django.db import models
from django.db.models import Q

from apps.common.models import AppendOnlyModel


class RuleAction(models.TextChoices):
    FIXED_QTY = "FIXED_QTY", "Заказать N шт."
    UP_TO_COVER = "UP_TO_COVER", "Довести запас до спроса × N дней"


class InsufficientFundsPolicy(models.TextChoices):
    REJECT = "REJECT", "Не заказывать"
    PARTIAL = "PARTIAL", "Закупить на сколько хватает"


class AutomationRule(models.Model):
    """Если (остаток + в пути) < threshold — в конце дня создать заявку на завтра.

    product = null — правило на все товары точки; правило на конкретный товар его перекрывает.
    Сработавшие правила не удаляются (на них ссылается журнал) — только выключаются.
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
    reserve_days = models.PositiveIntegerField(
        "резерв: расходы на N дней",
        null=True,
        blank=True,
        help_text="Не заказывать, если после оплаты в кассе останется меньше аренды и зарплаты "
        "на N дней. Пусто — без резерва.",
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
                        action=RuleAction.UP_TO_COVER,
                        cover_days__isnull=False,
                        cover_days__gt=0,
                        order_qty__isnull=True,
                    )
                ),
                name="rule_action_params_consistent",
            ),
            models.CheckConstraint(condition=Q(threshold__gt=0), name="rule_threshold_gt_0"),
            models.CheckConstraint(
                condition=Q(reserve_days__isnull=True) | Q(reserve_days__gt=0),
                name="rule_reserve_days_gt_0",
            ),
            # Не больше одного активного правила на товар и одного «на все товары» в точке.
            models.UniqueConstraint(
                fields=["store", "product"],
                condition=Q(is_active=True, product__isnull=False),
                name="rule_single_active_per_product",
            ),
            models.UniqueConstraint(
                fields=["store"],
                condition=Q(is_active=True, product__isnull=True),
                name="rule_single_active_for_all",
            ),
        ]

    def __str__(self) -> str:
        target = self.product or "все товары"
        return f"Правило #{self.pk}: {target} < {self.threshold}"


class TriggerResult(models.TextChoices):
    ORDER_CREATED = "ORDER_CREATED", "Создана заявка"
    SKIPPED = "SKIPPED", "Пропущено"


class SkipReason(models.TextChoices):
    ABOVE_THRESHOLD = "ABOVE_THRESHOLD", "Остаток не ниже порога"
    IN_TRANSIT = "IN_TRANSIT", "С учётом товара в пути запаса хватает"
    TARGET_BELOW_THRESHOLD = "TARGET_BELOW_THRESHOLD", "Цель запаса не выше порога"
    NO_CAPACITY = "NO_CAPACITY", "Нет места на полке"
    RESERVE = "RESERVE", "Резерв денег на расходы"
    NO_FUNDS = "NO_FUNDS", "Не хватает денег"
    OVERRIDDEN = "OVERRIDDEN", "Перекрыто правилом на товар"
    NOT_IN_ASSORTMENT = "NOT_IN_ASSORTMENT", "Товара нет в ассортименте"


class RuleTriggerLog(AppendOnlyModel):
    """Проверка правила по товару за вечер: срабатывание (заявка) или пропуск с причиной.

    Итог заявки (доставлена / отклонена / частично) — в purchase_order.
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
    in_transit = models.PositiveIntegerField("в пути", default=0)
    threshold = models.PositiveIntegerField("порог")
    forecast_used = models.DecimalField(
        "ожидаемый спрос, шт./день", max_digits=10, decimal_places=4, null=True, blank=True
    )
    qty_wanted = models.PositiveIntegerField("нужно было, шт.", default=0)
    qty_calculated = models.PositiveIntegerField("заказано, шт.")
    result = models.CharField("результат", max_length=16, choices=TriggerResult.choices)
    skip_reason = models.CharField(
        "причина пропуска", max_length=24, choices=SkipReason.choices, blank=True, default=""
    )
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
        indexes = [
            models.Index(fields=["rule", "game_day"], name="ruletriggerlog_rule_day_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(result=TriggerResult.ORDER_CREATED, purchase_order__isnull=False)
                    | Q(result=TriggerResult.SKIPPED, purchase_order__isnull=True)
                ),
                name="ruletriggerlog_order_iff_created",
            ),
            models.CheckConstraint(
                condition=(
                    (Q(result=TriggerResult.SKIPPED) & ~Q(skip_reason=""))
                    | Q(result=TriggerResult.ORDER_CREATED, skip_reason="")
                ),
                name="ruletriggerlog_skip_reason_iff_skipped",
            ),
        ]

    def __str__(self) -> str:
        return f"Правило #{self.rule_id}, день {self.game_day}: {self.get_result_display()}"
