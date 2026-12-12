from django.db import models
from django.db.models import F, Q


class StoreKind(models.TextChoices):
    KIOSK = "KIOSK", "Ларёк"
    SHOP = "SHOP", "Магазин"


class Store(models.Model):
    """Торговая точка. cash_balance — кэш; источник истины — журнал операций (см. reconcile)."""

    game = models.ForeignKey(
        "game.Game", verbose_name="партия", on_delete=models.PROTECT, related_name="stores"
    )
    name = models.CharField("название", max_length=100)
    kind = models.CharField("формат", max_length=8, choices=StoreKind.choices)
    cash_balance = models.DecimalField(
        "касса", max_digits=14, decimal_places=2, default=0, editable=False
    )
    opened_on_day = models.PositiveIntegerField("открыта в день")
    daily_rent = models.DecimalField("аренда в день", max_digits=14, decimal_places=2)
    daily_salary = models.DecimalField("зарплата в день", max_digits=14, decimal_places=2)
    created_at = models.DateTimeField("создана", auto_now_add=True)

    class Meta:
        verbose_name = "точка"
        verbose_name_plural = "точки"
        ordering = ["game_id", "id"]
        constraints = [
            models.UniqueConstraint(fields=["game", "name"], name="store_unique_name_in_game"),
            models.CheckConstraint(condition=Q(cash_balance__gte=0), name="store_cash_gte_0"),
            models.CheckConstraint(condition=Q(daily_rent__gte=0), name="store_rent_gte_0"),
            models.CheckConstraint(condition=Q(daily_salary__gte=0), name="store_salary_gte_0"),
        ]

    def __str__(self) -> str:
        return self.name


class StoreProduct(models.Model):
    """Товар в точке. stock и avg_cost — кэш; источник истины — строки операций."""

    store = models.ForeignKey(
        Store, verbose_name="точка", on_delete=models.PROTECT, related_name="store_products"
    )
    product = models.ForeignKey(
        "catalog.Product",
        verbose_name="товар",
        on_delete=models.PROTECT,
        related_name="store_products",
    )
    stock = models.IntegerField("остаток, шт.", default=0, editable=False)
    sale_price = models.DecimalField("цена продажи", max_digits=14, decimal_places=2)
    capacity = models.IntegerField("вместимость, шт.")
    avg_cost = models.DecimalField(
        "средняя себестоимость единицы",
        max_digits=14,
        decimal_places=4,
        default=0,
        editable=False,
    )
    is_active = models.BooleanField("в ассортименте", default=True)

    class Meta:
        verbose_name = "товар в точке"
        verbose_name_plural = "товары в точках"
        ordering = ["store_id", "product__name"]
        constraints = [
            models.UniqueConstraint(fields=["store", "product"], name="storeproduct_unique"),
            models.CheckConstraint(condition=Q(stock__gte=0), name="storeproduct_stock_gte_0"),
            models.CheckConstraint(condition=Q(capacity__gt=0), name="storeproduct_capacity_gt_0"),
            models.CheckConstraint(
                condition=Q(stock__lte=F("capacity")), name="storeproduct_stock_lte_capacity"
            ),
            models.CheckConstraint(
                condition=Q(sale_price__gt=0), name="storeproduct_sale_price_gt_0"
            ),
            models.CheckConstraint(
                condition=Q(avg_cost__gte=0), name="storeproduct_avg_cost_gte_0"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.product} @ {self.store}"
