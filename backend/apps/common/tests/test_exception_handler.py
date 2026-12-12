from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.test import APIRequestFactory
from rest_framework.views import APIView

from apps.common.errors import DomainError

factory = APIRequestFactory()


class _InsufficientFunds(DomainError):
    code = "INSUFFICIENT_FUNDS"
    default_message = "Недостаточно средств"


class _DomainErrorView(APIView):
    def post(self, request):
        raise _InsufficientFunds(
            "Недостаточно средств: нужно 400.00, есть 100.00",
            details={"required": "400.00", "available": "100.00"},
        )


class _ValidationView(APIView):
    class _Input(serializers.Serializer):
        qty = serializers.IntegerField(min_value=1)

    def post(self, request):
        self._Input(data=request.data).is_valid(raise_exception=True)
        return Response({})


def test_domain_error_rendered_with_code_message_details():
    response = _DomainErrorView.as_view()(factory.post("/x/", {}, format="json"))

    assert response.status_code == 409
    assert response.data == {
        "code": "INSUFFICIENT_FUNDS",
        "message": "Недостаточно средств: нужно 400.00, есть 100.00",
        "details": {"required": "400.00", "available": "100.00"},
    }


def test_domain_error_status_can_be_overridden():
    class _BadInput(DomainError):
        status_code = 400
        code = "BAD_INPUT"

    class _View(APIView):
        def post(self, request):
            raise _BadInput()

    response = _View.as_view()(factory.post("/x/", {}, format="json"))

    assert response.status_code == 400
    assert response.data["code"] == "BAD_INPUT"
    assert response.data["message"] == DomainError.default_message


def test_validation_error_wrapped_in_common_format():
    response = _ValidationView.as_view()(factory.post("/x/", {"qty": 0}, format="json"))

    assert response.status_code == 400
    assert response.data["code"] == "VALIDATION_ERROR"
    assert "qty" in response.data["details"]
