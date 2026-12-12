from django.db import models
from django.db.models import F, Q

from apps.common.enums import Stage


class Product(models.Model):
    """Справочник товаров (общий для всех партий)."""

    code = models.SlugField("код", max_length=50, unique=True)
    name = models.CharField("название", max_length=120)
    category = models.CharField("категория", max_length=60, db_index=True)
    purchase_price = models.DecimalField(
        "закупочная цена у поставщика", max_digits=14, decimal_places=2
    )
    base_sale_price = models.DecimalField(
        "базовая цена продажи",
        max_digits=14,
        decimal_places=2,
        help_text="Опорная цена: при ней модификатор спроса = 1. Начальная цена в точке.",
    )
    base_demand = models.DecimalField("базовый спрос, шт./день", max_digits=8, decimal_places=2)
    available_from_stage = models.CharField(
        "доступен с этапа", max_length=8, choices=Stage.choices, default=Stage.KIOSK
    )

    class Meta:
        verbose_name = "товар"
        verbose_name_plural = "товары"
        ordering = ["category", "name"]
        constraints = [
            models.CheckConstraint(
                condition=Q(purchase_price__gt=0), name="product_purchase_price_gt_0"
            ),
            models.CheckConstraint(
                condition=Q(base_sale_price__gt=F("purchase_price")),
                name="product_base_sale_price_gt_purchase",
            ),
            models.CheckConstraint(
                condition=Q(base_demand__gte=0), name="product_base_demand_gte_0"
            ),
        ]

    def __str__(self) -> str:
        return self.name
