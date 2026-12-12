from django.contrib import admin

from apps.catalog.models import Product


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    """Справочник — единственное, что свободно редактируется в admin (влияет только на будущее)."""

    list_display = (
        "name",
        "code",
        "category",
        "purchase_price",
        "base_sale_price",
        "base_demand",
        "available_from_stage",
    )
    list_filter = ("category", "available_from_stage")
    search_fields = ("name", "code", "category")
