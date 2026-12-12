from django.contrib import admin

from apps.common.admin import ReadOnlyAdminMixin
from apps.procurement.models import PurchaseOrder, PurchaseOrderLine


class PurchaseOrderLineInline(ReadOnlyAdminMixin, admin.TabularInline):
    model = PurchaseOrderLine
    extra = 0


@admin.register(PurchaseOrder)
class PurchaseOrderAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):
    """Статусы заявок меняются только сервисом (приёмка = движение денег)."""

    list_display = (
        "id",
        "store",
        "status",
        "triggered_by",
        "rule",
        "created_day",
        "delivery_day",
        "processed_day",
        "goods_amount",
        "delivery_fee",
        "reject_code",
    )
    list_filter = ("status", "triggered_by", "store", "reject_code")
    search_fields = ("reject_reason", "lines__product__name")
    list_select_related = ("store", "rule")
    inlines = (PurchaseOrderLineInline,)


@admin.register(PurchaseOrderLine)
class PurchaseOrderLineAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):
    list_display = ("order", "product", "qty_requested", "qty_delivered", "unit_price")
    list_filter = ("order__status",)
    search_fields = ("product__name",)
