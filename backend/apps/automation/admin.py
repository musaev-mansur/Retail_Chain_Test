from typing import Any

from django.contrib import admin

from apps.automation.models import AutomationRule, RuleTriggerLog
from apps.common.admin import ReadOnlyAdminMixin


@admin.register(AutomationRule)
class AutomationRuleAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "store",
        "product",
        "threshold",
        "action",
        "order_qty",
        "cover_days",
        "on_insufficient_funds",
        "is_active",
    )
    list_filter = ("is_active", "action", "on_insufficient_funds", "store")
    search_fields = ("product__name", "store__name")
    list_select_related = ("store", "product")

    def has_delete_permission(self, request: Any, obj: Any = None) -> bool:
        # На правила ссылается журнал — вместо удаления деактивируйте (is_active=False).
        return False


@admin.register(RuleTriggerLog)
class RuleTriggerLogAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):
    list_display = (
        "id",
        "game_day",
        "rule",
        "product",
        "stock_checked",
        "threshold",
        "qty_calculated",
        "result",
        "purchase_order",
    )
    list_filter = ("result", "rule")
    search_fields = ("message", "product__name")
    list_select_related = ("rule", "product", "purchase_order")
