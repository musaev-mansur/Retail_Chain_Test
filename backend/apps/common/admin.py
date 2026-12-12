from typing import Any


class ReadOnlyAdminMixin:
    """Только просмотр: деньги, остатки и журналы меняются исключительно через сервисный слой."""

    def has_add_permission(self, request: Any, obj: Any = None) -> bool:
        return False

    def has_change_permission(self, request: Any, obj: Any = None) -> bool:
        return False

    def has_delete_permission(self, request: Any, obj: Any = None) -> bool:
        return False
