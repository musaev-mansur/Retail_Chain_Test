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


# --- 400: некорректный ввод ------------------------------------------------------------------


class InvalidInput(DomainError):
    status_code = 400
    code = "INVALID_INPUT"
    default_message = "Некорректные данные"


# --- 404 -------------------------------------------------------------------------------------


class EntityNotFound(DomainError):
    status_code = 404
    code = "NOT_FOUND"
    default_message = "Объект не найден"


class NoActiveGame(DomainError):
    status_code = 404
    code = "NO_ACTIVE_GAME"
    default_message = "Нет активной партии. Начните новую игру."


# --- 409: нарушение бизнес-правил ------------------------------------------------------------


class InsufficientFunds(DomainError):
    code = "INSUFFICIENT_FUNDS"
    default_message = "Недостаточно средств"


class InsufficientStock(DomainError):
    code = "INSUFFICIENT_STOCK"
    default_message = "Недостаточно товара на остатке"


class CapacityExceeded(DomainError):
    code = "CAPACITY_EXCEEDED"
    default_message = "Товар не помещается на полку"


class ProductLimitReached(DomainError):
    code = "PRODUCT_LIMIT_REACHED"
    default_message = "Достигнут лимит ассортимента для текущего этапа"


class ProductNotAvailable(DomainError):
    code = "PRODUCT_NOT_AVAILABLE"
    default_message = "Товар недоступен на текущем этапе"


class ProductNotInStore(DomainError):
    code = "PRODUCT_NOT_IN_STORE"
    default_message = "Товара нет в ассортименте точки"


class StockNotEmpty(DomainError):
    code = "STOCK_NOT_EMPTY"
    default_message = "Нельзя вывести из ассортимента товар с ненулевым остатком"


class OrderNotPending(DomainError):
    code = "ORDER_NOT_PENDING"
    default_message = "Заявка уже обработана"


class GameBankrupt(DomainError):
    code = "GAME_BANKRUPT"
    default_message = "Партия завершена банкротством. Начните новую игру."


class StageRequirementsNotMet(DomainError):
    code = "STAGE_REQUIREMENTS_NOT_MET"
    default_message = "Условия перехода на следующий этап не выполнены"


class MaxStageReached(DomainError):
    code = "MAX_STAGE_REACHED"
    default_message = "Достигнут последний этап развития"


class FeatureLocked(DomainError):
    code = "FEATURE_LOCKED"
    default_message = "Функция недоступна на текущем этапе"


class AlreadyInAssortment(DomainError):
    code = "ALREADY_IN_ASSORTMENT"
    default_message = "Товар уже в ассортименте точки"


class RuleConflict(DomainError):
    code = "RULE_CONFLICT"
    default_message = "Для этого товара уже есть активное правило"


class StoreLimitReached(DomainError):
    code = "STORE_LIMIT_REACHED"
    default_message = "Достигнут предел числа точек"
