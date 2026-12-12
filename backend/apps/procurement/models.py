from django.db import models
from django.db.models import F, Q

from apps.common.enums import TriggeredBy


class OrderStatus(models.TextChoices):
    CREATED = "CREATED", "Создана"
    DELIVERED = "DELIVERED", "Доставлена"
    REJECTED = "REJECTED", "Отклонена"


class PurchaseOrder(models.Model):
    """Заявка поставщику. Оплата (PURCHASE + EXPENSE/DELIVERY) — в момент приёмки."""

    store = models.ForeignKey(
        "stores.Store",
        verbose_name="точка",
        on_delete=models.PROTECT,
        related_name="purchase_orders",
    )
    status = models.CharField(
        "статус", max_length=10, choices=OrderStatus.choices, default=OrderStatus.CREATED
    )
    triggered_by = models.CharField("инициатор", max_length=10, choices=TriggeredBy.choices)
    rule = models.ForeignKey(
        "automation.AutomationRule",
        verbose_name="правило",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="purchase_orders",
    )
    created_day = models.PositiveIntegerField("создана в день")
    delivery_day = models.PositiveIntegerField("плановый день доставки")
    processed_day = models.PositiveIntegerField("обработана в день", null=True, blank=True)
    goods_amount = models.DecimalField("сумма товаров (по заявке)", max_digits=14, decimal_places=2)
    delivery_fee = models.DecimalField("стоимость доставки", max_digits=14, decimal_places=2)
    reject_code = models.CharField("код отказа", max_length=40, blank=True, default="")
    reject_reason = models.TextField("причина отказа", blank=True, default="")
    created_at = models.DateTimeField("создана", auto_now_add=True)
    updated_at = models.DateTimeField("изменена", auto_now=True)

    class Meta:
        verbose_name = "заявка поставщику"
        verbose_name_plural = "заявки поставщику"
        ordering = ["-id"]
        indexes = [
            models.Index(fields=["store", "status"], name="po_store_status_idx"),
            models.Index(fields=["status", "delivery_day"], name="po_status_delivery_idx"),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(goods_amount__gte=0), name="po_goods_amount_gte_0"),
            models.CheckConstraint(condition=Q(delivery_fee__gte=0), name="po_delivery_fee_gte_0"),
            models.CheckConstraint(
                condition=Q(delivery_day__gte=F("created_day")), name="po_delivery_after_created"
            ),
            models.CheckConstraint(
                condition=(
                    Q(status=OrderStatus.CREATED, processed_day__isnull=True)
                    | (~Q(status=OrderStatus.CREATED) & Q(processed_day__isnull=False))
                ),
                name="po_processed_day_iff_processed",
            ),
            models.CheckConstraint(
                condition=(
                    (Q(status=OrderStatus.REJECTED) & ~Q(reject_reason=""))
                    | (~Q(status=OrderStatus.REJECTED) & Q(reject_reason=""))
                ),
                name="po_reject_reason_iff_rejected",
            ),
            models.CheckConstraint(
                condition=(
                    Q(triggered_by=TriggeredBy.RULE, rule__isnull=False)
                    | (~Q(triggered_by=TriggeredBy.RULE) & Q(rule__isnull=True))
                ),
                name="po_rule_iff_triggered_by_rule",
            ),
        ]

    def __str__(self) -> str:
        return f"Заявка #{self.pk} ({self.get_status_display()})"


class PurchaseOrderLine(models.Model):
    order = models.ForeignKey(
        PurchaseOrder, verbose_name="заявка", on_delete=models.CASCADE, related_name="lines"
    )
    product = models.ForeignKey(
        "catalog.Product",
        verbose_name="товар",
        on_delete=models.PROTECT,
        related_name="purchase_order_lines",
    )
    qty_requested = models.PositiveIntegerField("заказано, шт.")
    qty_delivered = models.PositiveIntegerField("доставлено, шт.", default=0)
    unit_price = models.DecimalField("закупочная цена", max_digits=14, decimal_places=2)

    class Meta:
        verbose_name = "позиция заявки"
        verbose_name_plural = "позиции заявок"
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(fields=["order", "product"], name="poline_unique_product"),
            models.CheckConstraint(
                condition=Q(qty_requested__gt=0), name="poline_qty_requested_gt_0"
            ),
            models.CheckConstraint(
                condition=Q(qty_delivered__lte=F("qty_requested")),
                name="poline_delivered_lte_requested",
            ),
            models.CheckConstraint(condition=Q(unit_price__gt=0), name="poline_unit_price_gt_0"),
        ]

    def __str__(self) -> str:
        return f"{self.product} × {self.qty_requested}"
