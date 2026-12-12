"""Журнал операций — источник истины для касс и остатков.

Operation / OperationLine / OwnerWithdrawal: только добавление
(модель + QuerySet + триггер PostgreSQL).
Записывать их должен только ledger.services.journal.post_operation() (фаза 2).
"""

from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Abs

from apps.common.enums import TriggeredBy
from apps.common.models import AppendOnlyModel


class OperationType(models.TextChoices):
    CAPITAL_INIT = "CAPITAL_INIT", "Стартовый капитал"
    SALE = "SALE", "Продажа"
    PURCHASE = "PURCHASE", "Поставка"
    EXPENSE = "EXPENSE", "Расход"
    UPGRADE = "UPGRADE", "Инвестиция (развитие)"
    TRANSFER_OUT = "TRANSFER_OUT", "Перемещение товара: отправка"
    TRANSFER_IN = "TRANSFER_IN", "Перемещение товара: приёмка"
    CASH_TRANSFER_OUT = "CASH_TRANSFER_OUT", "Перевод денег: списание"
    CASH_TRANSFER_IN = "CASH_TRANSFER_IN", "Перевод денег: зачисление"
    OWNER_WITHDRAWAL = "OWNER_WITHDRAWAL", "Изъятие владельцем"


# Знак amount по типу операции (проверяется CHECK-ограничением).
INFLOW_TYPES = (OperationType.CAPITAL_INIT, OperationType.SALE, OperationType.CASH_TRANSFER_IN)
OUTFLOW_TYPES = (
    OperationType.PURCHASE,
    OperationType.EXPENSE,
    OperationType.UPGRADE,
    OperationType.CASH_TRANSFER_OUT,
    OperationType.OWNER_WITHDRAWAL,
)
NO_CASH_TYPES = (OperationType.TRANSFER_OUT, OperationType.TRANSFER_IN)
# Парные операции между точками: обе половины несут один transfer_group.
TRANSFER_TYPES = (
    OperationType.TRANSFER_OUT,
    OperationType.TRANSFER_IN,
    OperationType.CASH_TRANSFER_OUT,
    OperationType.CASH_TRANSFER_IN,
)


class ExpenseKind(models.TextChoices):
    RENT = "RENT", "Аренда"
    SALARY = "SALARY", "Зарплата"
    DELIVERY = "DELIVERY", "Доставка"


class Operation(AppendOnlyModel):
    game = models.ForeignKey(
        "game.Game", verbose_name="партия", on_delete=models.PROTECT, related_name="operations"
    )
    store = models.ForeignKey(
        "stores.Store", verbose_name="точка", on_delete=models.PROTECT, related_name="operations"
    )
    type = models.CharField("тип", max_length=20, choices=OperationType.choices)
    expense_kind = models.CharField(
        "вид расхода", max_length=10, choices=ExpenseKind.choices, blank=True, default=""
    )
    game_day = models.PositiveIntegerField("игровой день")
    created_at = models.DateTimeField("создана", auto_now_add=True)

    amount = models.DecimalField(
        "сумма", max_digits=14, decimal_places=2, help_text="Знак по типу: + приход, − расход"
    )
    cash_before = models.DecimalField("касса до", max_digits=14, decimal_places=2)
    cash_after = models.DecimalField("касса после", max_digits=14, decimal_places=2)

    triggered_by = models.CharField("инициатор", max_length=10, choices=TriggeredBy.choices)
    rule = models.ForeignKey(
        "automation.AutomationRule",
        verbose_name="правило",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="operations",
    )
    purchase_order = models.ForeignKey(
        "procurement.PurchaseOrder",
        verbose_name="заявка",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="operations",
    )
    transfer_group = models.UUIDField(
        "группа перемещения",
        null=True,
        blank=True,
        db_index=True,
        help_text="Общий идентификатор у пары OUT/IN",
    )
    batch_id = models.UUIDField("пакет генерации", null=True, blank=True, db_index=True)
    comment = models.TextField("комментарий", blank=True, default="")

    class Meta:
        verbose_name = "операция"
        verbose_name_plural = "операции"
        ordering = ["-id"]
        indexes = [
            models.Index(fields=["game", "game_day"], name="operation_game_day_idx"),
            models.Index(fields=["store", "game_day"], name="operation_store_day_idx"),
            models.Index(fields=["type"], name="operation_type_idx"),
            models.Index(fields=["triggered_by"], name="operation_triggered_by_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(cash_after=F("cash_before") + F("amount")),
                name="operation_cash_after_eq_before_plus_amount",
            ),
            models.CheckConstraint(
                condition=Q(cash_before__gte=0), name="operation_cash_before_gte_0"
            ),
            models.CheckConstraint(
                condition=Q(cash_after__gte=0), name="operation_cash_after_gte_0"
            ),
            models.CheckConstraint(
                condition=(
                    Q(type__in=INFLOW_TYPES, amount__gt=0)
                    | Q(type__in=OUTFLOW_TYPES, amount__lt=0)
                    | Q(type__in=NO_CASH_TYPES, amount=0)
                ),
                name="operation_amount_sign_matches_type",
            ),
            models.CheckConstraint(
                condition=(
                    (Q(type=OperationType.EXPENSE) & ~Q(expense_kind=""))
                    | (~Q(type=OperationType.EXPENSE) & Q(expense_kind=""))
                ),
                name="operation_expense_kind_iff_expense",
            ),
            models.CheckConstraint(
                condition=(
                    Q(triggered_by=TriggeredBy.RULE, rule__isnull=False)
                    | (~Q(triggered_by=TriggeredBy.RULE) & Q(rule__isnull=True))
                ),
                name="operation_rule_iff_triggered_by_rule",
            ),
            models.CheckConstraint(
                condition=(
                    (~Q(type=OperationType.PURCHASE) & ~Q(expense_kind=ExpenseKind.DELIVERY))
                    | Q(purchase_order__isnull=False)
                ),
                name="operation_purchase_requires_order",
            ),
            models.CheckConstraint(
                condition=(
                    Q(type__in=TRANSFER_TYPES, transfer_group__isnull=False)
                    | (~Q(type__in=TRANSFER_TYPES) & Q(transfer_group__isnull=True))
                ),
                name="operation_transfer_group_iff_transfer",
            ),
        ]

    def __str__(self) -> str:
        return f"#{self.pk} {self.get_type_display()} {self.amount} ₽ (день {self.game_day})"


class OperationLine(AppendOnlyModel):
    """Позиция операции. qty знаковый: + приход на склад, − расход со склада."""

    operation = models.ForeignKey(
        Operation, verbose_name="операция", on_delete=models.PROTECT, related_name="lines"
    )
    product = models.ForeignKey(
        "catalog.Product",
        verbose_name="товар",
        on_delete=models.PROTECT,
        related_name="operation_lines",
    )
    qty = models.IntegerField("количество (±)")
    unit_price = models.DecimalField(
        "цена за единицу",
        max_digits=14,
        decimal_places=2,
        help_text="Цена продажи / закупки. Для перемещений — 0 (денег нет).",
    )
    unit_cost = models.DecimalField(
        "себестоимость единицы",
        max_digits=14,
        decimal_places=4,
        help_text="avg_cost на момент операции; по нему считается себестоимость проданного",
    )
    line_amount = models.DecimalField(
        "сумма строки", max_digits=14, decimal_places=2, help_text="|qty| × unit_price"
    )
    stock_before = models.IntegerField("остаток до")
    stock_after = models.IntegerField("остаток после")

    class Meta:
        verbose_name = "позиция операции"
        verbose_name_plural = "позиции операций"
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["operation", "product"], name="operationline_unique_product"
            ),
            models.CheckConstraint(condition=~Q(qty=0), name="operationline_qty_nonzero"),
            models.CheckConstraint(
                condition=Q(stock_after=F("stock_before") + F("qty")),
                name="operationline_stock_after_eq_before_plus_qty",
            ),
            models.CheckConstraint(
                condition=Q(stock_before__gte=0), name="operationline_stock_before_gte_0"
            ),
            models.CheckConstraint(
                condition=Q(stock_after__gte=0), name="operationline_stock_after_gte_0"
            ),
            models.CheckConstraint(
                condition=Q(unit_price__gte=0), name="operationline_unit_price_gte_0"
            ),
            models.CheckConstraint(
                condition=Q(unit_cost__gte=0), name="operationline_unit_cost_gte_0"
            ),
            models.CheckConstraint(
                condition=Q(line_amount=Abs(F("qty")) * F("unit_price")),
                name="operationline_amount_eq_qty_x_price",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.product} {self.qty:+d} × {self.unit_price}"


class OwnerWallet(models.Model):
    """Деньги, которые игрок забрал себе. Отдельно от касс точек. balance — кэш."""

    game = models.OneToOneField(
        "game.Game", verbose_name="партия", on_delete=models.PROTECT, related_name="owner_wallet"
    )
    balance = models.DecimalField(
        "у владельца", max_digits=14, decimal_places=2, default=0, editable=False
    )

    class Meta:
        verbose_name = "кошелёк владельца"
        verbose_name_plural = "кошельки владельца"
        constraints = [
            models.CheckConstraint(condition=Q(balance__gte=0), name="ownerwallet_balance_gte_0"),
        ]

    def __str__(self) -> str:
        return f"Кошелёк партии #{self.game_id}: {self.balance} ₽"


class OwnerWithdrawal(AppendOnlyModel):
    wallet = models.ForeignKey(
        OwnerWallet, verbose_name="кошелёк", on_delete=models.PROTECT, related_name="withdrawals"
    )
    operation = models.OneToOneField(
        Operation, verbose_name="операция", on_delete=models.PROTECT, related_name="withdrawal"
    )
    amount = models.DecimalField("сумма", max_digits=14, decimal_places=2)
    game_day = models.PositiveIntegerField("игровой день")
    created_at = models.DateTimeField("создано", auto_now_add=True)

    class Meta:
        verbose_name = "изъятие владельцем"
        verbose_name_plural = "изъятия владельцем"
        ordering = ["-id"]
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="ownerwithdrawal_amount_gt_0"),
        ]

    def __str__(self) -> str:
        return f"Изъятие {self.amount} ₽ (день {self.game_day})"


class LostSale(AppendOnlyModel):
    """Упущенный спрос: покупатель пришёл, товара не было. Не денежная операция."""

    store = models.ForeignKey(
        "stores.Store", verbose_name="точка", on_delete=models.PROTECT, related_name="lost_sales"
    )
    product = models.ForeignKey(
        "catalog.Product", verbose_name="товар", on_delete=models.PROTECT, related_name="lost_sales"
    )
    game_day = models.PositiveIntegerField("игровой день")
    qty = models.PositiveIntegerField("не хватило, шт.")
    batch_id = models.UUIDField("пакет генерации", null=True, blank=True, db_index=True)
    created_at = models.DateTimeField("создано", auto_now_add=True)

    class Meta:
        verbose_name = "упущенная продажа"
        verbose_name_plural = "упущенные продажи"
        ordering = ["-id"]
        indexes = [
            models.Index(
                fields=["store", "product", "game_day"], name="lostsale_store_prod_day_idx"
            ),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(qty__gt=0), name="lostsale_qty_gt_0"),
        ]

    def __str__(self) -> str:
        return f"{self.product}: −{self.qty} шт. (день {self.game_day})"
