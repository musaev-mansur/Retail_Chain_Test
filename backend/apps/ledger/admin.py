from django.contrib import admin

from apps.common.admin import ReadOnlyAdminMixin
from apps.ledger.models import LostSale, Operation, OperationLine, OwnerWallet, OwnerWithdrawal


class OperationLineInline(ReadOnlyAdminMixin, admin.TabularInline):
    model = OperationLine
    extra = 0
    fields = (
        "product",
        "qty",
        "unit_price",
        "unit_cost",
        "line_amount",
        "stock_before",
        "stock_after",
    )
    readonly_fields = fields


@admin.register(Operation)
class OperationAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):
    list_display = (
        "id",
        "game_day",
        "store",
        "type",
        "expense_kind",
        "amount",
        "cash_before",
        "cash_after",
        "triggered_by",
        "rule",
    )
    list_filter = ("type", "expense_kind", "triggered_by", "store", "game")
    search_fields = ("comment", "lines__product__name")
    list_select_related = ("store", "rule")
    inlines = (OperationLineInline,)


@admin.register(OperationLine)
class OperationLineAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):
    list_display = (
        "operation",
        "product",
        "qty",
        "unit_price",
        "unit_cost",
        "line_amount",
        "stock_before",
        "stock_after",
    )
    list_filter = ("operation__type", "operation__store")
    search_fields = ("product__name",)
    list_select_related = ("operation", "product")


@admin.register(OwnerWallet)
class OwnerWalletAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):
    list_display = ("game", "balance")
    list_filter = ("game__is_active",)
    search_fields = ("game__id",)


@admin.register(OwnerWithdrawal)
class OwnerWithdrawalAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):
    list_display = ("id", "wallet", "amount", "game_day", "operation", "created_at")
    list_filter = ("wallet__game",)
    search_fields = ("operation__comment",)


@admin.register(LostSale)
class LostSaleAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):
    list_display = ("game_day", "store", "product", "qty")
    list_filter = ("store", "product__category")
    search_fields = ("product__name",)
    list_select_related = ("store", "product")
