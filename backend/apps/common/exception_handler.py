"""Единый формат ошибок API: {"code": str, "message": str, "details": dict}."""

from typing import Any

from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

from apps.common.errors import DomainError


def api_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    if isinstance(exc, DomainError):
        return Response(
            {"code": exc.code, "message": exc.message, "details": exc.details},
            status=exc.status_code,
        )

    response = drf_exception_handler(exc, context)
    if response is None:
        # Необработанное исключение — пусть Django вернёт 500 и залогирует трейсбек.
        return None

    if isinstance(exc, exceptions.ValidationError):
        response.data = {
            "code": "VALIDATION_ERROR",
            "message": "Некорректные данные запроса",
            "details": response.data,
        }
        response.status_code = status.HTTP_400_BAD_REQUEST
    elif isinstance(exc, exceptions.APIException):
        detail = response.data.get("detail", "") if isinstance(response.data, dict) else ""
        response.data = {
            "code": str(exc.default_code).upper(),
            "message": str(detail) or str(exc.default_detail),
            "details": {},
        }
    return response
