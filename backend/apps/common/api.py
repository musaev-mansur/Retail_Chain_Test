"""Общее для API: формат ошибок в Swagger и ответ-итог действий (для тостов в UI)."""

from collections.abc import Iterable
from typing import Any

from drf_spectacular.utils import OpenApiResponse
from rest_framework import serializers


class ErrorSerializer(serializers.Serializer):
    code = serializers.CharField(help_text="Машинный код: INSUFFICIENT_FUNDS, INSUFFICIENT_STOCK…")
    message = serializers.CharField(help_text="Понятное сообщение на русском")
    details = serializers.DictField(help_text="Подробности (суммы, товары, объект)")


def error_responses(*statuses: int) -> dict[int, OpenApiResponse]:
    descriptions = {
        400: "Некорректные данные (VALIDATION_ERROR, INVALID_INPUT)",
        404: "Не найдено (NOT_FOUND, NO_ACTIVE_GAME)",
        409: "Нарушение бизнес-правила (INSUFFICIENT_FUNDS, INSUFFICIENT_STOCK, …)",
    }
    return {
        status: OpenApiResponse(response=ErrorSerializer, description=descriptions[status])
        for status in statuses
    }


def build_action_result(operations: Iterable[Any], message: str, **extra: Any) -> dict[str, Any]:
    """Итог действия: что изменилось (касса до/после, позиции с остатком до/после, id операций)."""
    from apps.ledger.api.serializers import OperationSerializer
    from apps.ledger.models import Operation

    ids = [op.id for op in operations]
    ops = list(
        Operation.objects.filter(pk__in=ids)
        .select_related("store")
        .prefetch_related("lines__product")
        .order_by("id")
    )
    return {
        "message": message,
        "cash_before": str(ops[0].cash_before) if ops else None,
        "cash_after": str(ops[-1].cash_after) if ops else None,
        "operations": OperationSerializer(ops, many=True).data,
        **extra,
    }
