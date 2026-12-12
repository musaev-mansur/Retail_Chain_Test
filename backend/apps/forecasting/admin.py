from django.contrib import admin

from apps.common.admin import ReadOnlyAdminMixin
from apps.forecasting.models import AdaptationLog, DemandForecast


@admin.register(DemandForecast)
class DemandForecastAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):
    list_display = ("product", "store", "forecast", "alpha", "observations_count", "updated_on_day")
    list_filter = ("store", "product__category")
    search_fields = ("product__name", "store__name")
    list_select_related = ("product", "store")


@admin.register(AdaptationLog)
class AdaptationLogAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):
    list_display = (
        "id",
        "game_day",
        "forecast",
        "kind",
        "old_forecast",
        "new_forecast",
        "sold",
        "lost",
        "observed",
    )
    list_filter = ("kind", "forecast__store")
    search_fields = ("forecast__product__name",)
    list_select_related = ("forecast__product", "forecast__store")
