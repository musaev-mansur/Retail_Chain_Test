from django.db import DatabaseError, connection
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView


class HealthView(APIView):
    """Проверка живости сервиса и соединения с БД."""

    @extend_schema(
        summary="Проверка состояния сервиса",
        responses={
            200: inline_serializer(
                "Health",
                fields={"status": serializers.CharField(), "db": serializers.CharField()},
            ),
        },
    )
    def get(self, request: Request) -> Response:
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
            db_status = "ok"
        except DatabaseError:
            db_status = "error"

        if db_status == "ok":
            return Response({"status": "ok", "db": db_status})
        return Response(
            {"status": "degraded", "db": db_status},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
