from django.contrib import admin

from apps.common.admin import ReadOnlyAdminMixin
from apps.game.models import Game


@admin.register(Game)
class GameAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):
    list_display = ("id", "is_active", "status", "stage", "current_day", "seed", "created_at")
    list_filter = ("is_active", "status", "stage")
    search_fields = ("id", "seed", "bankruptcy_reason")
