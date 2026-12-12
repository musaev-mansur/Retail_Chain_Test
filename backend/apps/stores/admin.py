from typing import Any

from django.contrib import admin

from apps.common.admin import ReadOnlyAdminMixin
from apps.stores.models import Store, StoreProduct


@admin.register(Store)
class StoreAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):
    list_display = ("name", "game", "kind", "cash_balance", "opened_on_day", "daily_rent")
    list_filter = ("kind", "game")
    search_fields = ("name",)
    list_select_related = ("game",)


@admin.register(StoreProduct)
class StoreProductAdmin(admin.ModelAdmin):
    """Остаток и себестоимость — только через журнал; в admin можно менять цену и ассортимент."""

    list_display = ("product", "store", "stock", "capacity", "sale_price", "avg_cost", "is_active")
    list_filter = ("is_active", "store", "product__category")
    search_fields = ("product__name", "store__name")
    list_select_related = ("product", "store")
    fields = ("store", "product", "stock", "capacity", "avg_cost", "sale_price", "is_active")
    readonly_fields = ("store", "product", "stock", "capacity", "avg_cost")

    def has_add_permission(self, request: Any) -> bool:
        return False

    def has_delete_permission(self, request: Any, obj: Any = None) -> bool:
        return False
