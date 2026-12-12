"""Ошибки бизнес-логики.

Сервисный слой бросает DomainError (или наследника) с машинным кодом и сообщением на русском;
apps.common.exception_handler превращает его в JSON {"code", "message", "details"}.
Конкретные коды (INSUFFICIENT_STOCK, INSUFFICIENT_FUNDS, ...) добавляются в фазе 2.
"""

from typing import Any


class DomainError(Exception):
    """Нарушение бизнес-правила. По умолчанию — 409 Conflict."""

    status_code: int = 409
    code: str = "DOMAIN_ERROR"
    default_message: str = "Операция нарушает бизнес-правила"

    def __init__(
        self,
        message: str | None = None,
        *,
        code: str | None = None,
        status_code: int | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.message = message or self.default_message
        if code is not None:
            self.code = code
        if status_code is not None:
            self.status_code = status_code
        self.details = details or {}
        super().__init__(self.message)


class ImmutableRecordError(DomainError):
    """Попытка изменить или удалить запись append-only журнала."""

    code = "IMMUTABLE_RECORD"
    default_message = "Записи журнала нельзя изменять или удалять"
